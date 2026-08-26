#!/usr/bin/env python3
"""Kaynak kanitindan domain projeksiyonu (gecis plani G5 ikinci asama).

Kanit zinciri once yazilir, domain sonra turetilir. Projeksiyon
idempotenttir: ikinci kosu SIFIR yeni domain satiri uretmelidir.

Rapor MASKELIDIR.
"""

from __future__ import annotations

import argparse
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from akilli_kasa.v2.ice_aktarma.projeksiyon import (
    BordroProjeksiyonu,
    domain_sayaclari,
)
from akilli_kasa.v2.kimlik import Kullanici
from akilli_kasa.v2.oturum import v2_engine_olustur, v2_oturum_fabrikasi
from akilli_kasa.v2.seed import SISTEM_KULLANICI_ADI
from akilli_kasa.v2.yapilandirma import v2_ayarlarini_al


def _sistem_kullanicisi(session: Session) -> int:
    kullanici = session.scalar(
        select(Kullanici).where(Kullanici.kullanici_adi == SISTEM_KULLANICI_ADI)
    )
    if kullanici is None:
        raise SystemExit(
            "Sistem kullanicisi bulunamadi. Once seed calistirin:\n"
            "    uv run python scripts/v2_seed_uygula.py"
        )
    return kullanici.id


def calistir(db_url: str) -> int:
    engine = v2_engine_olustur(db_url)
    fabrika = v2_oturum_fabrikasi(engine)

    with fabrika() as session:
        sistem_id = _sistem_kullanicisi(session)
        onceki = domain_sayaclari(session)

    with fabrika() as session:
        rapor = BordroProjeksiyonu(sistem_kullanici_id=sistem_id).projele(session)
        session.commit()

    with fabrika() as session:
        sonraki = domain_sayaclari(session)
    engine.dispose()

    print("=== BORDRO PROJEKSIYONU ===")
    for anahtar, adet in sorted(rapor.uretilen.items()):
        print(f"  uretilen {anahtar:20} {adet}")
    print(f"  zaten var donem            {rapor.zaten_var_donem}")
    print(f"  toplam okunamayan donem    {rapor.toplam_okunamayan_donem}")
    print(f"  atlanan kaynak kayit       {rapor.atlanan_kayit}")
    if rapor.toplam_okunamayan_donem:
        print()
        print("  NOT: Belgenin toplam satiri guvenilir okunamadigi icin bu")
        print("       donemler projelenmedi. Net maas UYDURULMADI; kalemler")
        print("       kaynak kaniti olarak yazilmis durumda ve kaybolmadi.")

    print()
    print("=== DOMAIN SAYACLARI ===")
    yeni_toplam = 0
    for anahtar in sorted(sonraki):
        artis = sonraki[anahtar] - onceki[anahtar]
        yeni_toplam += artis
        print(f"  {anahtar:16} {sonraki[anahtar]:6}  (+{artis})")

    print()
    print(f"Idempotency kontrolu: bu kosuda yeni domain satiri = {yeni_toplam}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ayristirici = argparse.ArgumentParser(description=__doc__)
    ayristirici.add_argument("--db-url", default=None)
    secenekler = ayristirici.parse_args(argv)
    db_url = secenekler.db_url or v2_ayarlarini_al().migration_baglantisi()
    return calistir(db_url)


if __name__ == "__main__":
    sys.exit(main())
