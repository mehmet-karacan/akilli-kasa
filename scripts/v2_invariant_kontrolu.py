#!/usr/bin/env python3
"""V2 domain invariant ve yetim FK kontrolu (gecis plani G7).

SALT OKUNUR: hicbir yazma yapmaz.

Kontroller gecis planinin 10. bolumundeki listeden gelir. Her kontrol
SIFIR dondurmelidir; sifirdan farkli sonuc cutover'i DURDURUR.

`G7.6` (kanitsiz finansal kayit) mimarinin temel ilkesinin (K-04)
dogrudan sinamasidir ve tek basina cutover'i durdurur.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass

from sqlalchemy import create_engine, text

from akilli_kasa.v2.yapilandirma import v2_ayarlarini_al


@dataclass(frozen=True, slots=True)
class Kontrol:
    """Tek bir invariant kontrolu. Beklenen sonuc daima SIFIRDIR."""

    kimlik: str
    aciklama: str
    sorgu: str


#: Yapisal kontroller (G7.1 - G7.5).
YAPISAL_KONTROLLER: tuple[Kontrol, ...] = (
    Kontrol(
        "G7.1",
        "Yetim dis anahtar",
        "SELECT count(*) FROM pg_constraint con "
        "JOIN pg_namespace ns ON ns.oid = con.connamespace "
        "WHERE ns.nspname = 'public' AND con.contype = 'f' AND con.confrelid = 0",
    ),
    Kontrol(
        "G7.4",
        "CHECK kisiti olmayan durum alani",
        """
        SELECT count(*) FROM information_schema.columns c
        WHERE c.table_schema = 'public'
          AND (c.column_name = 'durum' OR c.column_name LIKE '%\\_durumu')
          AND NOT EXISTS (
            SELECT 1 FROM information_schema.constraint_column_usage ccu
            JOIN information_schema.table_constraints tc
              ON tc.constraint_name = ccu.constraint_name
            WHERE ccu.table_name = c.table_name
              AND ccu.column_name = c.column_name
              AND tc.constraint_type = 'CHECK'
          )
        """,
    ),
    Kontrol(
        "G7.5",
        "float tipli kolon",
        "SELECT count(*) FROM information_schema.columns "
        "WHERE table_schema = 'public' AND data_type IN ('double precision', 'real')",
    ),
)

#: Domain invariantlari (gecis plani 10.2).
DOMAIN_KONTROLLERI: tuple[Kontrol, ...] = (
    Kontrol(
        "I-C1",
        "islem_ayagi olmayan islem",
        "SELECT count(*) FROM islem i WHERE NOT EXISTS "
        "(SELECT 1 FROM islem_ayagi a WHERE a.islem_id = i.id)",
    ),
    Kontrol(
        "I-C2",
        "TRANSFER olup tek yonlu ayagi olan islem",
        """
        SELECT count(*) FROM islem i WHERE i.olay_turu = 'TRANSFER' AND (
            NOT EXISTS (SELECT 1 FROM islem_ayagi a WHERE a.islem_id = i.id AND a.yon = '+')
            OR NOT EXISTS (SELECT 1 FROM islem_ayagi a WHERE a.islem_id = i.id AND a.yon = '-')
        )
        """,
    ),
    Kontrol(
        "I-C3",
        "Tek para birimli transferde artı/eksi toplami esit degil",
        """
        SELECT count(*) FROM (
            SELECT a.islem_id
            FROM islem_ayagi a
            JOIN islem i ON i.id = a.islem_id
            WHERE i.olay_turu = 'TRANSFER'
            GROUP BY a.islem_id
            HAVING count(DISTINCT a.para_birimi) = 1
               AND abs(
                     coalesce(sum(a.tutar) FILTER (WHERE a.yon = '+'), 0)
                   - coalesce(sum(a.tutar) FILTER (WHERE a.yon = '-'), 0)
                   ) > 0.01
        ) AS ihlal
        """,
    ),
    Kontrol(
        "I-K2",
        "Kalan anapara artan kredi plani",
        """
        SELECT count(*) FROM (
            SELECT t.kredi_odeme_plani_id
            FROM kredi_plan_taksiti t
            WHERE EXISTS (
                SELECT 1 FROM kredi_plan_taksiti s
                WHERE s.kredi_odeme_plani_id = t.kredi_odeme_plani_id
                  AND s.taksit_sirasi > t.taksit_sirasi
                  AND s.kalan_anapara > t.kalan_anapara
            )
            GROUP BY t.kredi_odeme_plani_id
        ) AS ihlal
        """,
    ),
    Kontrol(
        "I-B1",
        "Alacakli ve borclu ayni kisi",
        "SELECT count(*) FROM kisi_borc_iliskisi WHERE alacakli_kisi_id = borclu_kisi_id",
    ),
    Kontrol(
        "I-P3",
        "Ayni istihdam ve donem icin birden fazla bordro",
        """
        SELECT count(*) FROM (
            SELECT istihdam_id, donem_yili, donem_ayi
            FROM bordro_kaydi
            GROUP BY istihdam_id, donem_yili, donem_ayi
            HAVING count(*) > 1
        ) AS ihlal
        """,
    ),
    Kontrol(
        "I-S1",
        "Gozlem zamani olmayan snapshot",
        "SELECT count(*) FROM hesap_bakiye_goruntusu WHERE gozlem_zamani IS NULL",
    ),
    Kontrol(
        "I-A2",
        "Kaniti olmayan oneri",
        "SELECT count(*) FROM onerim o WHERE NOT EXISTS "
        "(SELECT 1 FROM onerim_kaniti k WHERE k.onerim_id = o.id)",
    ),
)

#: Kanit kapsami kontrolleri (G7.6 - G7.8).
KANIT_KONTROLLERI: tuple[Kontrol, ...] = (
    Kontrol(
        "G7.6",
        "Kanitsiz islem (mimarinin temel ilkesi)",
        "SELECT count(*) FROM islem i WHERE NOT EXISTS "
        "(SELECT 1 FROM islem_kaynagi k WHERE k.islem_id = i.id)",
    ),
    Kontrol(
        "G7.7",
        "kaynak_kayit'i olmayan hesap ekstresi satiri",
        "SELECT count(*) FROM hesap_ekstresi_satiri WHERE kaynak_kayit_id IS NULL",
    ),
    Kontrol(
        "G7.8",
        "Kanitsiz yukumluluk donemi",
        "SELECT count(*) FROM yukumluluk_donemi d "
        "JOIN yukumluluk y ON y.id = d.yukumluluk_id "
        "WHERE d.kaynak_kayit_id IS NULL AND y.kaynak_kayit_id IS NULL",
    ),
    Kontrol(
        "I-K3",
        "Son taksitten sonra kalan anapara sifir degil",
        # Kalan anapara plan belgesinde YAZMAZ; taksit basina anapara
        # paylarindan turetilir. Turetim dogruysa son taksitten sonra
        # kalan TAM OLARAK sifirdir. Sifir cikmiyorsa ya bir taksidin
        # anapara ayrisimi eksiktir ya da siralama bozulmustur.
        """
        SELECT count(*) FROM (
            SELECT DISTINCT ON (t.kredi_odeme_plani_id) t.kalan_anapara
            FROM kredi_plan_taksiti t
            ORDER BY t.kredi_odeme_plani_id, t.taksit_sirasi DESC
        ) AS son
        WHERE son.kalan_anapara <> 0
        """,
    ),
    Kontrol(
        "I-K5",
        "Taksit bilesenlerinin toplami brut taksitten buyuk",
        # Bilesenler brut taksidi ASAMAZ. Esit olmayabilir: belge her
        # bileseni ayristirmayabilir ve ayrismamis bilesen icin satir
        # YAZILMAZ (bulgu B-18). Ama toplamin brutu asmasi, bir degerin
        # yanlis kolondan okundugunun kanitidir.
        """
        SELECT count(*) FROM (
            SELECT t.id
            FROM kredi_plan_taksiti t
            JOIN kredi_taksiti_bileseni b ON b.kredi_plan_taksiti_id = t.id
            GROUP BY t.id, t.brut_taksit
            HAVING sum(b.tutar) > t.brut_taksit
        ) AS asan
        """,
    ),
    Kontrol(
        "I-H1",
        "Ekstre satirlarinin neti acilis/kapanis farkina esit degil",
        # Bu, ekstre projeksiyonunun TEK GERCEK DOGRULAMASIDIR: acilis
        # bakiyesi bakiye zincirinden turetilir, kapanis belgenin
        # bildirdigi bakiyeyle karsilastirilir ve aradaki butun
        # satirlarin isaretli toplami bu farki KAPATMAK ZORUNDADIR.
        # Yon cozumlemesi ya da bir satirin dusmesi durumunda burasi
        # sifir olmaz.
        """
        SELECT count(*) FROM (
            SELECT he.id
            FROM hesap_ekstresi he
            JOIN hesap_ekstresi_satiri s ON s.hesap_ekstresi_id = he.id
            GROUP BY he.id, he.acilis_bakiyesi, he.kapanis_bakiyesi
            HAVING sum(CASE WHEN s.yon = '+' THEN s.tutar ELSE -s.tutar END)
                   <> he.kapanis_bakiyesi - he.acilis_bakiyesi
        ) AS tutarsiz
        """,
    ),
)

#: Kaynak zinciri butunlugu (Faz E'ye ozel).
KAYNAK_KONTROLLERI: tuple[Kontrol, ...] = (
    Kontrol(
        "E-1",
        "Siniflandirmasi olmayan tamamlanmis isleme",
        "SELECT count(*) FROM kaynak_isleme i WHERE i.durum = 'TAMAMLANDI' "
        "AND NOT EXISTS (SELECT 1 FROM belge_siniflandirma b "
        "WHERE b.kaynak_isleme_id = i.id)",
    ),
    Kontrol(
        "E-2",
        "Ozet hash'i olmayan tamamlanmis isleme",
        "SELECT count(*) FROM kaynak_isleme WHERE durum = 'TAMAMLANDI' AND ozet_hash IS NULL",
    ),
    Kontrol(
        "E-3",
        "Finans disi belgeden turemis canonical islem",
        """
        SELECT count(*) FROM islem_kaynagi ik
        JOIN kaynak_kayit kk ON kk.id = ik.kaynak_kayit_id
        JOIN belge_siniflandirma bs ON bs.id = kk.belge_siniflandirma_id
        WHERE bs.ice_aktarma_politikasi IN
              ('NON_FINANCIAL_ARCHIVE', 'ICE_AKTARILMAYACAK')
        """,
    ),
    Kontrol(
        "E-4",
        "OCR kaynakli olup guven tasimayan kaynak kayit",
        "SELECT count(*) FROM kaynak_kayit WHERE metin_kaynagi = 'OCR' AND ocr_guveni IS NULL",
    ),
    Kontrol(
        "E-5",
        "Zamanli olup tarihsiz kaynak kayit",
        "SELECT count(*) FROM kaynak_kayit WHERE islem_zamani IS NOT NULL AND islem_tarihi IS NULL",
    ),
)

KONTROL_GRUPLARI: tuple[tuple[str, tuple[Kontrol, ...]], ...] = (
    ("Yapisal (G7.1-G7.5)", YAPISAL_KONTROLLER),
    ("Domain invariantlari", DOMAIN_KONTROLLERI),
    ("Kanit kapsami (G7.6-G7.8)", KANIT_KONTROLLERI),
    ("Kaynak zinciri butunlugu", KAYNAK_KONTROLLERI),
)


def calistir(db_url: str) -> int:
    engine = create_engine(db_url)
    ihlal_sayisi = 0

    try:
        with engine.connect() as baglanti:
            for grup_adi, kontroller in KONTROL_GRUPLARI:
                print(f"=== {grup_adi} ===")
                for kontrol in kontroller:
                    sonuc = baglanti.execute(text(kontrol.sorgu)).scalar_one()
                    durum = "OK" if sonuc == 0 else "IHLAL"
                    if sonuc != 0:
                        ihlal_sayisi += 1
                    print(f"  {kontrol.kimlik:6} {kontrol.aciklama:52} {sonuc:6} {durum}")
                print()
    finally:
        engine.dispose()

    if ihlal_sayisi:
        print(f"SONUC: {ihlal_sayisi} invariant ihlali. CUTOVER YAPILAMAZ (G7).")
        return 1
    print("SONUC: Butun invariantlar saglandi (G7).")
    return 0


def main(argv: list[str] | None = None) -> int:
    ayristirici = argparse.ArgumentParser(description=__doc__)
    ayristirici.add_argument("--db-url", default=None)
    secenekler = ayristirici.parse_args(argv)
    db_url = secenekler.db_url or v2_ayarlarini_al().migration_baglantisi()
    return calistir(db_url)


if __name__ == "__main__":
    sys.exit(main())
