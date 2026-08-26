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

from akilli_kasa.v2.oturum import v2_engine_olustur
from akilli_kasa.v2.yapilandirma import v2_ayarlarini_al

#: Silinecek turetilmis tablolar; bagimlilik sirasina gore.
#:
#: Liste SABITTIR ve `kaynak_` ile baslayan hicbir tablo iceremez;
#: bu, asagida ayrica dogrulanir.
TURETILMIS_TABLOLAR: tuple[str, ...] = (
    "islem_kaynagi",
    "islem_ayagi_bileseni",
    "islem_ayagi",
    "islem_etiketi",
    "islem",
    "hesap_ekstresi_satiri",
    "hesap_ekstresi",
    "kart_ekstresi_satiri",
    "kart_ekstresi",
    "bordro_kalemi",
    "bordro_kaydi",
    "finansal_urun_referansi",
    "banka_hesabi",
    "kart_hesabi",
    "kredi",
    "finansal_urun",
)

#: Kanit zinciri; bu betik bunlara ASLA dokunmaz.
KORUNAN_ONEK = "kaynak_"


def _listeyi_dogrula() -> None:
    """Kanit tablosunun listeye sizmadigini dogrula."""

    sizan = [ad for ad in TURETILMIS_TABLOLAR if ad.startswith(KORUNAN_ONEK)]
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
        hedefler = [ad for ad in TURETILMIS_TABLOLAR if ad in mevcut]

        onceki = {ad: baglanti.scalar(text(f"SELECT count(*) FROM {ad}")) or 0 for ad in hedefler}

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
