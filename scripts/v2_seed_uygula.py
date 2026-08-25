#!/usr/bin/env python3
"""V2 sistem kataloglarini uygula ve dogrula (gecis plani G2).

Idempotenttir: ikinci calistirma sifir degisiklik uretir (G2.1).
Hicbir finansal kayit uretmez (G2.2).
"""

from __future__ import annotations

import argparse
import sys

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.v2 import metadata  # noqa: F401
from akilli_kasa.v2.hareket import Islem, IslemAyagi
from akilli_kasa.v2.oturum import v2_engine_olustur, v2_oturum_fabrikasi
from akilli_kasa.v2.personel import BordroKaydi
from akilli_kasa.v2.seed import beklenen_satir_sayilari, seed_uygula
from akilli_kasa.v2.temel import Base
from akilli_kasa.v2.yapilandirma import v2_ayarlarini_al
from akilli_kasa.v2.yukumluluk import YukumlulukDonemi

#: G2.2 geregi seed sonrasi sifir olmasi gereken finansal tablolar.
FINANSAL_TABLOLAR = (Islem, IslemAyagi, YukumlulukDonemi, BordroKaydi)


def _satir_sayisi(session: Session, tablo_adi: str) -> int:
    tablo = Base.metadata.tables[tablo_adi]
    return session.scalar(select(func.count()).select_from(tablo)) or 0


def calistir(db_url: str) -> int:
    engine = v2_engine_olustur(db_url)
    fabrika = v2_oturum_fabrikasi(engine)

    with fabrika() as session:
        eklenen = seed_uygula(session)
        session.commit()

    with fabrika() as session:
        print("=== Eklenen satirlar ===")
        if eklenen:
            for ad, adet in sorted(eklenen.items()):
                print(f"  {ad}: +{adet}")
        else:
            print("  (degisiklik yok - seed zaten uygulanmis)")

        print()
        print("=== Katalog satir sayilari (G2.3) ===")
        hatali = False
        for ad, beklenen in sorted(beklenen_satir_sayilari().items()):
            gercek = _satir_sayisi(session, ad)
            durum = "OK" if gercek == beklenen else "FARK"
            if gercek != beklenen:
                hatali = True
            print(f"  {ad}: {gercek} (beklenen {beklenen}) {durum}")

        print()
        print("=== Finansal tablo kontrolu (G2.2) ===")
        for model in FINANSAL_TABLOLAR:
            adet = session.scalar(select(func.count()).select_from(model)) or 0
            if adet:
                hatali = True
            print(f"  {model.__tablename__}: {adet} (0 olmali)")

    engine.dispose()
    return 1 if hatali else 0


def main(argv: list[str] | None = None) -> int:
    ayristirici = argparse.ArgumentParser(description=__doc__)
    ayristirici.add_argument(
        "--db-url",
        default=None,
        help="Hedef V2 veritabani. Verilmezse migration baglantisi kullanilir.",
    )
    secenekler = ayristirici.parse_args(argv)
    db_url = secenekler.db_url or v2_ayarlarini_al().migration_baglantisi()
    return calistir(db_url)


if __name__ == "__main__":
    sys.exit(main())
