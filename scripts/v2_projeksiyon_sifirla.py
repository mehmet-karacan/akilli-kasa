#!/usr/bin/env python3
"""Turetilmis canonical katmani sifirla (gecis plani G10 provasi).

**Kaynak kanit zincirine DOKUNMAZ.** `kaynak_dosya`, `kaynak_isleme`,
`belge_siniflandirma`, `belge_ozeti`, `kaynak_kayit` ve karantina
kayitlari oldugu gibi kalir. Silinen her sey onlardan yeniden
uretilebilir; mimarinin temel iddiasi budur ve bu betik o iddianin
sinandigi yerdir.

Neden gerekli: canonical katman IMMUTABLE ve APPEND_ONLY tablolardan
olusur. Bu, gunluk isleyiste dogru korumadir ama projeksiyon MANTIGI
duzeldiginde eski turetilmis satirlari yerinde birakir. Ornegin urun
kimligi dosya basindan maskeli referansa tasindiginda eski urunler ve
onlara bagli islem ayaklari yanlis kimlige isaret eder ve `islem_ayagi`
IMMUTABLE oldugu icin yeniden yonlendirilemez.

Betik korumalari GECICI olarak devre disi birakir; bu yuzden ACIK ONAY
ister ve tablo listesi SABITTIR.
"""

from __future__ import annotations

import argparse
import sys

from sqlalchemy import text

from akilli_kasa.v2 import metadata as _metadata  # noqa: F401
from akilli_kasa.v2.oturum import v2_engine_olustur
from akilli_kasa.v2.temel import Base
from akilli_kasa.v2.yapilandirma import v2_ayarlarini_al

#: Silinecek turetilmis tablolar.
#:
#: Liste SABITTIR: hangi tablolarin turetilmis oldugu bir KARARDIR ve
#: sema degistikce kendiliginden buyumemelidir. Ama SILME SIRASI elle
#: tutulmaz; dis anahtar bagimliliklarindan uretilir. Elle tutulan bir
#: sira, yeni bir tablo eklendiginde sessizce eskir ve betik ilk
#: kosuda dis anahtar ihlaliyle patlar. (Nitekim patladi: kredi
#: sozlesmesi listede yoktu.)
TURETILMIS_TABLOLAR: frozenset[str] = frozenset(
    {
        "islem_kaynagi",
        "islem_ayagi_bileseni",
        "islem_ayagi",
        "islem_etiketi",
        "islem",
        "mutabakat_karari",
        "mutabakat_adayi",
        "hesap_ekstresi_satiri",
        "hesap_ekstresi",
        "kart_ekstresi_satiri",
        "kart_ekstresi",
        "bordro_kalemi",
        "bordro_kaydi",
        "yukumluluk_islem_eslesmesi",
        "yukumluluk_donemi",
        "yukumluluk",
        "kredi_taksiti_bileseni",
        "kredi_plan_taksiti",
        "kredi_odeme_plani",
        "kredi_sozlesmesi",
        "finansal_urun_referansi",
        "finansal_urun_sahibi",
        "banka_hesabi",
        "kart",
        "kisi",
        "kart_hesabi",
        "finansal_urun",
        "istihdam",
        "personel",
    }
)

#: Kanittan YENIDEN URETILEMEYEN, kullanici kararindan dogan tablolar.
#:
#: Bunlar da silinir cunku turetilmis satirlara FK ile baglidirlar ve
#: onlarsiz duramazlar. Ama silinmeleri BEDELSIZ DEGILDIR: bir kart
#: atamasi ya da mutabakat karari kanittan geri getirilemez, kullanici
#: onu yeniden vermek zorunda kalir. Betik bu bedeli SAYARAK bildirir;
#: sessizce silmek, "her sey kanittan yeniden uretilebilir" iddiasini
#: dogru olmadigi bir yere kadar genisletmek olurdu.
KULLANICI_KARARI_TABLOLARI: frozenset[str] = frozenset(
    {"kart", "kisi", "mutabakat_karari", "mutabakat_adayi"}
)


def silme_sirasi() -> list[str]:
    """Turetilmis tablolari BAGIMLILIK SIRASINA gore dondur.

    SQLAlchemy `sorted_tables` bagimlilik sirasindadir (once bagimsiz);
    silme icin tersi gerekir.
    """

    sirali = [tablo.name for tablo in reversed(Base.metadata.sorted_tables)]
    return [ad for ad in sirali if ad in TURETILMIS_TABLOLAR]


#: Kanit zinciri; bu betik bunlara ASLA dokunmaz.
KORUNAN_ONEK = "kaynak_"


def _listeyi_dogrula() -> None:
    """Kanit tablosunun listeye sizmadigini dogrula."""

    sizan = [ad for ad in sorted(TURETILMIS_TABLOLAR) if ad.startswith(KORUNAN_ONEK)]
    if sizan:
        raise SystemExit(f"Kanit tablosu silme listesinde: {sizan}")


def calistir(db_url: str) -> int:
    _listeyi_dogrula()
    engine = v2_engine_olustur(db_url)

    with engine.begin() as baglanti:
        mevcut = {
            ad
            for (ad,) in baglanti.execute(
                text("SELECT tablename FROM pg_tables WHERE schemaname = current_schema()")
            )
        }
        hedefler = [ad for ad in silme_sirasi() if ad in mevcut]
        eksik = TURETILMIS_TABLOLAR - set(mevcut)
        if eksik:
            print(f"  NOT: semada bulunmayan tablolar atlandi: {sorted(eksik)}")

        onceki = {ad: baglanti.scalar(text(f"SELECT count(*) FROM {ad}")) or 0 for ad in hedefler}
        kararlar = {
            ad: adet for ad, adet in onceki.items() if ad in KULLANICI_KARARI_TABLOLARI and adet
        }

        for ad in hedefler:
            baglanti.execute(text(f"ALTER TABLE {ad} DISABLE TRIGGER USER"))
        try:
            for ad in hedefler:
                baglanti.execute(text(f"DELETE FROM {ad}"))
        finally:
            for ad in hedefler:
                baglanti.execute(text(f"ALTER TABLE {ad} ENABLE TRIGGER USER"))

        kanit = {
            ad: baglanti.scalar(text(f"SELECT count(*) FROM {ad}")) or 0
            for ad in ("kaynak_dosya", "kaynak_isleme", "kaynak_kayit", "belge_ozeti")
            if ad in mevcut
        }

    engine.dispose()

    print("=== TURETILMIS KATMAN SIFIRLANDI ===")
    for ad in hedefler:
        if onceki[ad]:
            print(f"  {ad:26} silinen {onceki[ad]}")
    if kararlar:
        print()
        print("=== SILINEN KULLANICI KARARLARI ===")
        print("  Bunlar kanittan YENIDEN URETILEMEZ; yeniden verilmeleri gerekir:")
        for ad, adet in sorted(kararlar.items()):
            print(f"    {ad:26} {adet}")

    print()
    print("=== KANIT ZINCIRI (DOKUNULMADI) ===")
    for ad, adet in kanit.items():
        print(f"  {ad:26} {adet}")
    print()
    print("Yeniden uretmek icin:  uv run python scripts/v2_projeksiyon.py")
    return 0


def main(argv: list[str] | None = None) -> int:
    ayristirici = argparse.ArgumentParser(description=__doc__)
    ayristirici.add_argument("--db-url", default=None)
    ayristirici.add_argument(
        "--onayla",
        action="store_true",
        help="Turetilmis satirlarin silinecegini ONAYLA. Bu bayrak olmadan hicbir sey silinmez.",
    )
    secenekler = ayristirici.parse_args(argv)
    if not secenekler.onayla:
        print(__doc__)
        print("Hicbir sey silinmedi. Devam etmek icin --onayla verin.")
        return 1
    db_url = secenekler.db_url or v2_ayarlarini_al().migration_baglantisi()
    return calistir(db_url)


if __name__ == "__main__":
    sys.exit(main())
