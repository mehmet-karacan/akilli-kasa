#!/usr/bin/env python3
"""G8 shadow parity raporu (gecis plani bolum 11).

Eski runtime aktif kalirken V2 **paralel** okunur ve ortak olculer iki
tarafta karsilastirilir.

Iki kural bu betigin tamamini belirler:

- **G8.3 — Fark BEKLENIR.** V2 kaynaktan yeniden uretilmistir; legacy
  veri turetilmis ve buyuk olcude kanitsizdir. Sifir fark beklemek
  yanlis hedeftir.
- **G8.4 — Her fark ACIKLANMALIDIR.** Aciklanamayan fark cutover'i
  DURDURUR. Bu yuzden aciklama listesi kodda sabittir ve aciklamasiz
  bir fark bulunursa betik BASARISIZ doner.

Kullanici bir hareket kaybini acikca kabul edebilir
(`--kabul-edilen-hareket`). Kabul BIR SAYIYA baglidir: olculen kayip o
sayiyi asarsa kapi yeniden kapanir. Boylece yeni bir kayip, eski bir
kararla sessizce gecemez.

Eski veritabanina SALT OKUNUR rolle baglanilir (G8.1); yazma yetkisi
konvansiyonla degil, baglantiyla engellenir.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import Engine, create_engine, text

from akilli_kasa.v2.oturum import v2_engine_olustur
from akilli_kasa.v2.yapilandirma import v2_ayarlarini_al

LEGACY_URL_ANAHTARI = "AKILLI_KASA_READONLY_DB_URL"


@dataclass(frozen=True, slots=True)
class Olcu:
    """Iki tarafta ayni anlami tasiyan tek bir olcu."""

    ad: str
    eski_sql: str
    v2_sql: str
    #: Farkin mesru aciklamasi. `None` ise fark cutover'i DURDURUR.
    aciklama: str | None
    #: Aciklamayi DOGRULAYAN sorgu ve hangi tarafta calisacagi.
    #:
    #: Aciklama olmadan fark kabul edilmez; ama aciklamanin kendisi de
    #: bir iddiadir. Olculebilen her iddia OLCULUR; olculemeyen
    #: raporda HIPOTEZ olarak isaretlenir.
    dogrulama: tuple[str, str] | None = None


#: Parity olculeri ve her birinin beklenen fark aciklamasi.
#:
#: Aciklama alani BOS BIRAKILAMAZ. Bir olcu icin fark cikip aciklama
#: yoksa bu, "V2'de bir sey eksik ve nedenini bilmiyoruz" demektir ve
#: kapinin kapali kalmasi gereken tam durum odur.
OLCULER: tuple[Olcu, ...] = (
    Olcu(
        ad="Kaynak dosya sayisi",
        eski_sql="SELECT count(*) FROM kaynak_dosya",
        v2_sql="SELECT count(*) FROM kaynak_dosya",
        # Salt sayi farki BURADA YANILTICIDIR: V2'nin daha cok dosyasi
        # olmasi, legacy'nin dosyalarini kapsadigi anlamina GELMEZ. Iki
        # kume kismen ortusur. Gercek olcu asagidaki `_kaynak_ortusmesi`
        # kontrolundedir ve kapiyi o kapatir.
        aciklama=(
            "Kaynak kumeleri ayni degil; ortusme ayrica olculur. Sayi farkinin "
            "kendisi bir sey soylemez."
        ),
        dogrulama=(
            "ESKI",
            "SELECT 'legacy dosya sha256 sayisi=' || count(DISTINCT sha256) FROM kaynak_dosya",
        ),
    ),
    Olcu(
        ad="Urun sayisi",
        eski_sql="SELECT count(*) FROM finansal_urun",
        v2_sql="SELECT count(*) FROM finansal_urun",
        aciklama=(
            "Legacy urunleri elle acilmisti; V2 urunleri maskeli referans "
            "HMAC'inden turetiliyor. Sayi yakin olsa bile kimlikler ayni "
            "yontemle uretilmedi."
        ),
    ),
    Olcu(
        ad="Islem sayisi",
        eski_sql="SELECT count(*) FROM islem",
        v2_sql="SELECT count(*) FROM islem WHERE durum <> 'IPTAL'",
        aciklama=(
            "Legacy'de donem ici hareketler ve ekstre satirlari ayri islem "
            "olarak sayilmisti; V2'de ayni harcama tek kez projelenir. "
            "Ayrica V2 yalniz KANITLI satirdan islem uretir: tutari "
            "okunamayan ya da sadakat puani olan satir islem uretmez."
        ),
        dogrulama=(
            "V2",
            "SELECT bs.belge_ailesi || '=' || count(*) FROM kaynak_kayit kk "
            "JOIN kaynak_isleme ki ON ki.id = kk.kaynak_isleme_id "
            "JOIN belge_siniflandirma bs ON bs.kaynak_isleme_id = ki.id "
            "WHERE kk.kayit_turu IN ('HESAP_HAREKETI', 'KART_EKSTRESI_SATIRI') "
            "AND ki.id IN (SELECT max(id) FROM kaynak_isleme WHERE durum = 'TAMAMLANDI' "
            "GROUP BY kaynak_dosya_id) GROUP BY bs.belge_ailesi ORDER BY 1",
        ),
    ),
    Olcu(
        ad="Islem ayagi sayisi",
        eski_sql="SELECT count(*) FROM islem_ayagi",
        v2_sql=(
            "SELECT count(*) FROM islem_ayagi a JOIN islem i ON i.id = a.islem_id "
            "WHERE i.durum <> 'IPTAL'"
        ),
        aciklama=(
            "Legacy her islem icin iki ayak yaziyordu (2670 = 2x1335), transfer "
            "olmayan hareketlerde bile. V2'de tek belgeden turemis hareket TEK "
            "AYAKLIDIR; ikinci ayak ancak karsi belge bulunup mutabakat "
            "onaylandiginda eklenir (invariant I-C2)."
        ),
        dogrulama=(
            "ESKI",
            "SELECT 'islem basina ayak sayisi ' || n || ' olan islem=' || count(*) "
            "FROM (SELECT islem_id, count(*) AS n FROM islem_ayagi GROUP BY islem_id) s "
            "GROUP BY n ORDER BY n",
        ),
    ),
    Olcu(
        ad="Hesap ekstresi satiri",
        eski_sql="SELECT count(*) FROM hesap_ekstresi_satiri",
        v2_sql="SELECT count(*) FROM hesap_ekstresi_satiri",
        aciklama=(
            "V2 yalniz bakiye zinciri KANITLANMIS ekstreleri projeler. Zinciri "
            "kanitlanamayan belgenin satirlari kaynak kaniti olarak durur ama "
            "domaine girmez; acilis bakiyesi uydurulmaz."
        ),
        dogrulama=(
            "ESKI",
            "SELECT 'legacy ekstre sayisi=' || count(*) || ' donem=' || "
            "min(donem_baslangic_tarihi) || '..' || max(donem_bitis_tarihi) "
            "FROM hesap_ekstresi",
        ),
    ),
    Olcu(
        ad="Kart ekstresi satiri",
        eski_sql="SELECT count(*) FROM kart_ekstresi_satiri",
        v2_sql="SELECT count(*) FROM kart_ekstresi_satiri",
        aciklama=(
            "V2'de kart ekstresi satiri henuz projelenmiyor: satir bir kart "
            "kimligi ister, kart ise kart hamili kisisini ister ve kisi "
            "cozumlemesi MANUEL ONAY KAPISIDIR (dogrulama V-B2). Satirlarin "
            "tamami kaynak kaniti olarak yazilmis durumda."
        ),
        dogrulama=(
            "V2",
            "SELECT 'kaynak kaydi olarak yazilmis kart satiri=' || count(*) "
            "FROM kaynak_kayit kk JOIN kaynak_isleme ki ON ki.id = kk.kaynak_isleme_id "
            "WHERE kk.kayit_turu = 'KART_EKSTRESI_SATIRI' AND ki.id IN "
            "(SELECT max(id) FROM kaynak_isleme WHERE durum = 'TAMAMLANDI' "
            "GROUP BY kaynak_dosya_id)",
        ),
    ),
    Olcu(
        ad="Bordro donem sayisi",
        eski_sql="SELECT count(*) FROM bordro_kaydi",
        v2_sql="SELECT count(*) FROM bordro_kaydi",
        aciklama=(
            "44 bordronun hicbirinde belge toplam satirinin aritmetik kimligi "
            "saglanmiyor; en az bir okunan sayi gorundugu sey degil. Net maas "
            "UYDURULMADI. Kalemler kaynak kaniti olarak duruyor."
        ),
        dogrulama=(
            "V2",
            "SELECT 'kaynak kaydi olarak yazilmis bordro kalemi=' || count(*) "
            "FROM kaynak_kayit WHERE kayit_turu = 'BORDRO_KALEMI'",
        ),
    ),
    Olcu(
        ad="Kredi plan taksiti",
        eski_sql="SELECT count(*) FROM kredi_plan_taksiti",
        v2_sql="SELECT count(*) FROM kredi_plan_taksiti",
        aciklama=(
            "Elde bulunan plan KALAN plandir (24 taksitten 23'u). V2 yalniz "
            "belgede listelenen taksitleri yazar; odenmis taksitler bu plana "
            "ait degildir (bulgu I-K4)."
        ),
        dogrulama=(
            "ESKI",
            "SELECT 'legacy plan sayisi=' || count(DISTINCT kredi_odeme_plani_id) || "
            "' taksit=' || count(*) FROM kredi_plan_taksiti",
        ),
    ),
    Olcu(
        ad="Toplam cikis tutari",
        eski_sql="SELECT COALESCE(sum(tutar), 0) FROM islem_ayagi WHERE yon = 'AZALIS'",
        v2_sql=(
            "SELECT COALESCE(sum(a.tutar), 0) FROM islem_ayagi a "
            "JOIN islem i ON i.id = a.islem_id WHERE i.durum <> 'IPTAL' AND a.yon = '-'"
        ),
        aciklama=(
            "Legacy'de yon kodlari ARTIS/AZALIS, V2'de +/-. Daha onemlisi: "
            "legacy kart harcamalarinin yonu belge geleneginden okunmuyordu ve "
            "ayni bankanin iki belgesi zit isaret gelenegi kullaniyor. V2 yonu "
            "belgeden KANITLIYOR; sekiz kart belgesinin yedisinde ekstre "
            "kimligi kurusu kurusuna saglaniyor."
        ),
        dogrulama=(
            "ESKI",
            "SELECT 'legacy ' || yon || ' ayak=' || count(*) || ' toplam=' || "
            "round(sum(tutar), 2) FROM islem_ayagi GROUP BY yon ORDER BY yon",
        ),
    ),
    Olcu(
        ad="Toplam giris tutari",
        eski_sql="SELECT COALESCE(sum(tutar), 0) FROM islem_ayagi WHERE yon = 'ARTIS'",
        v2_sql=(
            "SELECT COALESCE(sum(a.tutar), 0) FROM islem_ayagi a "
            "JOIN islem i ON i.id = a.islem_id WHERE i.durum <> 'IPTAL' AND a.yon = '+'"
        ),
        aciklama=(
            "Legacy her islem icin karsi ayak da yaziyordu; giris toplami bu "
            "yuzden gercek girisleri degil cift kayit toplamini gosteriyor. "
            "V2'de karsi ayak ancak mutabakat onaylandiginda yazilir."
        ),
        dogrulama=(
            "ESKI",
            "SELECT 'legacy islem=' || count(*) || ', ayak=' || "
            "(SELECT count(*) FROM islem_ayagi) || ' -> islem basina ' || "
            "round((SELECT count(*) FROM islem_ayagi)::numeric / count(*), 2) "
            "FROM islem",
        ),
    ),
)


@dataclass(frozen=True, slots=True)
class KaynakOrtusmesi:
    """Iki tarafin kaynak dosya kumelerinin ortusmesi."""

    eski_toplam: int
    v2_toplam: int
    ortak: int
    yalniz_eskide: int
    yalniz_v2de: int


def _kaynak_ortusmesi(eski: Engine, yeni: Engine) -> KaynakOrtusmesi:
    """Kaynak dosya kumelerini SHA-256 uzerinden karsilastir.

    Bu, tek bir SQL ifadesiyle yapilamaz: iki AYRI veritabani. Ve salt
    sayi karsilastirmasi yaniltir; V2'nin 81, legacy'nin 51 dosyasi
    olmasi V2'nin ondekileri KAPSADIGI anlamina gelmez.

    Kritik olan sayi `yalniz_eskide`dir: legacy'de islenmis ama mevcut
    kaynak kokunde bulunmayan her dosyanin turemis verisi V2'de YENIDEN
    URETILEMEZ. Cutover'a gecilirse o veri kaybolur.
    """

    sorgu = text("SELECT sha256 FROM kaynak_dosya")
    with eski.connect() as baglanti:
        eski_kume = {satir[0] for satir in baglanti.execute(sorgu)}
    with yeni.connect() as baglanti:
        v2_kume = {satir[0] for satir in baglanti.execute(sorgu)}
    return KaynakOrtusmesi(
        eski_toplam=len(eski_kume),
        v2_toplam=len(v2_kume),
        ortak=len(eski_kume & v2_kume),
        yalniz_eskide=len(eski_kume - v2_kume),
        yalniz_v2de=len(v2_kume - eski_kume),
    )


def _oku(motor: Engine, sql: str) -> Decimal:
    with motor.connect() as baglanti:
        deger = baglanti.execute(text(sql)).scalar()
    return Decimal(str(deger if deger is not None else 0))


def _kanitlari_oku(motor: Engine, sql: str) -> list[str]:
    """Aciklamayi destekleyen olcum satirlarini getir."""

    try:
        with motor.connect() as baglanti:
            return [str(satir[0]) for satir in baglanti.execute(text(sql))]
    except Exception as hata:  # noqa: BLE001 - eski semada tablo olmayabilir
        return [f"olculemedi: {type(hata).__name__}"]


def _bicimle(deger: Decimal) -> str:
    return f"{deger:,.2f}" if deger != deger.to_integral_value() else f"{int(deger):,}"


@dataclass(frozen=True, slots=True)
class HareketKaybi:
    """Legacy'de olup V2 kanitinda karsiligi olmayan hareketler."""

    legacy_toplam: int
    karsiligi_yok: int
    aylara_gore: dict[str, int]


def _hareket_kaybi(eski: Engine, yeni: Engine, tablo: str) -> HareketKaybi:
    """Legacy hareketlerinin V2 kanitinda karsiligi var mi?

    **Asil risk olcusu budur, dosya sayisi degil.** Ayni belge yeniden
    indirildiginde farkli bayt uretir ve farkli bir sha256'ya sahip
    olur; dosya kumelerini karsilastirmak bu yuzden kaybi OLDUGUNDAN
    BUYUK gosterir. Kaybin gercek olcusu, legacy'de gorulen bir
    hareketin V2 kanit zincirinde karsiliginin bulunup bulunmadigidir.

    Karsilastirma (tarih, mutlak tutar) uzerinden ve COKLUK KORUNARAK
    yapilir: ayni gun ayni tutarli iki harcama gercekten olur ve
    kumeye cevirmek bunlari tek sayardi.
    """

    with eski.connect() as baglanti:
        legacy = baglanti.execute(text(f"SELECT islem_zamani::date, abs(tutar) FROM {tablo}")).all()
    with yeni.connect() as baglanti:
        v2_satirlari = baglanti.execute(
            text(
                "SELECT islem_tarihi, abs(tutar) FROM kaynak_kayit "
                "WHERE tutar IS NOT NULL AND islem_tarihi IS NOT NULL"
            )
        ).all()

    havuz = Counter((str(tarih), str(tutar)) for tarih, tutar in v2_satirlari)
    eksik: list[date] = []
    for tarih, tutar in legacy:
        anahtar = (str(tarih), str(tutar))
        if havuz.get(anahtar, 0) > 0:
            havuz[anahtar] -= 1
        else:
            eksik.append(tarih)
    return HareketKaybi(
        legacy_toplam=len(legacy),
        karsiligi_yok=len(eksik),
        aylara_gore=dict(sorted(Counter(f"{t.year}-{t.month:02d}" for t in eksik).items())),
    )


def calistir(eski_url: str, v2_url: str, kabul_edilen: int = 0) -> int:
    eski = create_engine(eski_url)
    yeni = v2_engine_olustur(v2_url)

    satirlar: list[tuple[Olcu, Decimal, Decimal, Decimal]] = []
    for olcu in OLCULER:
        try:
            eski_deger = _oku(eski, olcu.eski_sql)
        except Exception:  # noqa: BLE001 - eski semada tablo olmayabilir
            eski_deger = Decimal(-1)
        yeni_deger = _oku(yeni, olcu.v2_sql)
        satirlar.append((olcu, eski_deger, yeni_deger, yeni_deger - eski_deger))

    print("=== G8 SHADOW PARITY RAPORU ===")
    print(f"  {'Olcu':26} {'Eski':>16} {'V2':>16} {'Fark':>16}")
    for olcu, eski_deger, yeni_deger, fark in satirlar:
        print(
            f"  {olcu.ad:26} {_bicimle(eski_deger):>16} "
            f"{_bicimle(yeni_deger):>16} {_bicimle(fark):>16}"
        )

    print()
    print("=== FARK ACIKLAMALARI (G8.4) ===")
    aciklanmayan: list[str] = []
    for olcu, _, _, fark in satirlar:
        if fark == 0:
            continue
        if olcu.aciklama is None:
            aciklanmayan.append(olcu.ad)
            print(f"  {olcu.ad}: ACIKLAMA YOK -> KAPI KAPALI")
            if olcu.dogrulama is not None:
                taraf, sorgu = olcu.dogrulama
                motor = eski if taraf == "ESKI" else yeni
                for kanit in _kanitlari_oku(motor, sorgu):
                    print(f"      [OLCUM/{taraf}] {kanit}")
            continue
        print(f"  {olcu.ad}:")
        for parca in olcu.aciklama.split(". "):
            if parca.strip():
                print(f"      {parca.strip().rstrip('.')}.")
        if olcu.dogrulama is None:
            print("      [HIPOTEZ] Bu aciklama sorguyla dogrulanmadi.")
            continue
        taraf, sorgu = olcu.dogrulama
        motor = eski if taraf == "ESKI" else yeni
        for kanit in _kanitlari_oku(motor, sorgu):
            print(f"      [OLCUM/{taraf}] {kanit}")

    print()
    print("=== KAYNAK KUME ORTUSMESI ===")
    ortusme = _kaynak_ortusmesi(eski, yeni)
    print(f"  legacy dosya            {ortusme.eski_toplam}")
    print(f"  V2 dosya                {ortusme.v2_toplam}")
    print(f"  ortak                   {ortusme.ortak}")
    print(f"  YALNIZ legacy'de        {ortusme.yalniz_eskide}")
    print(f"  yalniz V2'de            {ortusme.yalniz_v2de}")

    print()
    print("=== OLCULEN HAREKET KAYBI (asil risk) ===")
    toplam_kayip = 0
    for tablo, ad in (
        ("hesap_ekstresi_satiri", "hesap hareketi"),
        ("kart_ekstresi_satiri", "kart hareketi"),
    ):
        kayip = _hareket_kaybi(eski, yeni, tablo)
        toplam_kayip += kayip.karsiligi_yok
        print(
            f"  {ad:16} legacy={kayip.legacy_toplam:5} "
            f"V2 kanitinda karsiligi YOK={kayip.karsiligi_yok}"
        )
        if kayip.aylara_gore:
            print(f"      aylara gore: {kayip.aylara_gore}")

    eski.dispose()
    yeni.dispose()

    if toplam_kayip > kabul_edilen:
        aciklanmayan.append(
            f"Legacy'de gorulen {toplam_kayip} hareketin V2 kanitinda karsiligi YOK "
            f"(kabul edilen sinir: {kabul_edilen})"
        )
    elif toplam_kayip:
        print()
        print(f"  Bu kayip KULLANICI TARAFINDAN KABUL EDILDI (sinir: {kabul_edilen}).")
        print("  Gerekce ve kapsam: belgeler/V2_G8_KABUL_KARARI.md")

    print()
    if aciklanmayan:
        print("SONUC: G8 KAPALI. Aciklanamayan fark cutover'i durdurur (G8.4):")
        for ad in aciklanmayan:
            print(f"  - {ad}")
        print()
        print("  Karsiligi olmayan hareketler, kaynak kokunde BULUNMAYAN")
        print("  belgelerden gelir ve V2'de yeniden uretilemez. Ya o belgeler")
        print("  koke eklenecek ya da kayip acikca kabul edilecek. Dosya kumesi")
        print("  farki tek basina yaniltir: ayni belge yeniden indirildiginde")
        print("  farkli sha256 uretir ve kaybi oldugundan buyuk gosterir.")
        return 1

    print("SONUC: Butun farklar aciklandi (G8.4).")
    print()
    if kabul_edilen:
        print("  G8 ACIK: teknik yari bu raporla, diger yari KULLANICI KABULUYLE")
        print("  tamamlandi. Kabulun gerekcesi ve sinirlari:")
        print("      belgeler/V2_G8_KABUL_KARARI.md")
        print()
        print("  NOT: G11 (eski veritabaninin silinmesi) bu kabulle ACILMAZ;")
        print("       ayri, acik ve ozel bir onay gerektirir.")
    else:
        print("  G8 KAPISI HALA KAPALIDIR: bu rapor teknik yarisini tamamlar,")
        print("  diger yarisi KULLANICI KABULUDUR ve otomatiklestirilemez.")
    return 0


def main(argv: list[str] | None = None) -> int:
    ayristirici = argparse.ArgumentParser(description=__doc__)
    ayristirici.add_argument("--eski-url", default=None)
    ayristirici.add_argument("--v2-url", default=None)
    ayristirici.add_argument(
        "--kabul-edilen-hareket",
        type=int,
        default=0,
        dest="kabul_edilen",
        help=(
            "Kullanicinin ACIKCA kabul ettigi hareket kaybi siniri. Olculen kayip "
            "bu sayiyi ASARSA kapi yeniden kapanir; yeni bir kayip eski bir kararla "
            "sessizce gecemez."
        ),
    )
    secenekler = ayristirici.parse_args(argv)

    eski_url = secenekler.eski_url or os.environ.get(LEGACY_URL_ANAHTARI, "")
    if not eski_url:
        raise SystemExit(
            f"{LEGACY_URL_ANAHTARI} tanimli degil.\n"
            "Eski veritabanina SALT OKUNUR rolle baglanilmalidir (G8.1):\n"
            "    set -a; . ./.env.postgres.local; set +a"
        )
    v2_url = secenekler.v2_url or v2_ayarlarini_al().migration_baglantisi()
    return calistir(eski_url, v2_url, secenekler.kabul_edilen)


if __name__ == "__main__":
    sys.exit(main())
