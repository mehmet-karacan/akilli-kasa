#!/usr/bin/env python3
"""Mutabakat aday uretimi ve skor dagilimi (gecis plani G5, risk R-05).

**Hicbir aday ONAYLANMAZ.** Otomatik onay ilk importta kapalidir; esik
ancak gercek eslesme dagilimi olculdukten sonra secilebilir. Bu betigin
cikti raporu o olcumun kendisidir.

Rapor MASKELIDIR.
"""

from __future__ import annotations

import argparse
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from akilli_kasa.v2.ice_aktarma.mutabakat import MutabakatMotoru, mutabakat_sayaclari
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
        onceki = mutabakat_sayaclari(session)

    with fabrika() as session:
        rapor = MutabakatMotoru(sistem_kullanici_id=sistem_id).adaylari_uret(session)
        session.commit()

    with fabrika() as session:
        sonraki = mutabakat_sayaclari(session)
    engine.dispose()

    print("=== MUTABAKAT ADAYLARI ===")
    for tur, adet in sorted(rapor.uretilen.items()):
        print(f"  {tur:22} {adet}")
    print(f"  zaten var              {rapor.zaten_var}")
    print(f"  eskimis aday KAPATILDI {rapor.kapatilan_eskimis}")

    print()
    print("=== KAPSAM (sifir aday neden sifir?) ===")
    for tur, (sol, sag, gun) in sorted(rapor.kapsam.items()):
        olcu = "ortusen donem" if tur == "BORDRO_BANKA" else "ortusen gun"
        print(f"  {tur:22} sol={sol:4} sag={sag:4} {olcu}={gun}")
    print("       Ortusen gun sifirsa eslesecek bir sey ZATEN YOKTUR;")
    print("       bu bir eksiklik degil, verinin kendisidir.")

    print()
    print("=== SKOR DAGILIMI (risk R-05 olcumu) ===")
    for skor, adet in sorted(rapor.skor_dagilimi.items(), reverse=True):
        print(f"  skor {skor:8} {adet}")
    if not rapor.skor_dagilimi:
        print("  (bu kosuda yeni aday uretilmedi)")

    print()
    print(f"  toplam aday            {sonraki['mutabakat_adayi']}")
    print(f"  bu kosuda yeni         {sonraki['mutabakat_adayi'] - onceki['mutabakat_adayi']}")
    print()
    print("  NOT: Adaylarin tamami ACIK durumdadir. Otomatik onay KAPALI;")
    print("       esik bu dagilim degerlendirilmeden secilmez (risk R-05).")
    return 0


def main(argv: list[str] | None = None) -> int:
    ayristirici = argparse.ArgumentParser(description=__doc__)
    ayristirici.add_argument("--db-url", default=None)
    secenekler = ayristirici.parse_args(argv)
    db_url = secenekler.db_url or v2_ayarlarini_al().migration_baglantisi()
    return calistir(db_url)


if __name__ == "__main__":
    sys.exit(main())
