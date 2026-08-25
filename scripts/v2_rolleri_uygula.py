#!/usr/bin/env python3
"""V2 tablo yetkilerini yasam dongusunden turetip uygula (G1.16-G1.19).

Migration'dan SONRA calistirilir: tablolar var olmadan yetki verilemez.
Yikici degildir; yalniz GRANT/REVOKE calistirir.
"""

from __future__ import annotations

import argparse
import sys

from sqlalchemy import create_engine, text

from akilli_kasa.v2 import metadata  # noqa: F401
from akilli_kasa.v2.roller import yetki_ifadeleri
from akilli_kasa.v2.yapilandirma import v2_ayarlarini_al


def calistir(db_url: str) -> int:
    engine = create_engine(db_url, isolation_level="AUTOCOMMIT")
    ifadeler = yetki_ifadeleri()
    with engine.connect() as baglanti:
        for ifade in ifadeler:
            baglanti.execute(text(ifade))
    engine.dispose()
    print(f"{len(ifadeler)} yetki ifadesi uygulandi.")
    return 0


def main(argv: list[str] | None = None) -> int:
    ayristirici = argparse.ArgumentParser(description=__doc__)
    ayristirici.add_argument("--db-url", default=None)
    secenekler = ayristirici.parse_args(argv)
    db_url = secenekler.db_url or v2_ayarlarini_al().migration_baglantisi()
    return calistir(db_url)


if __name__ == "__main__":
    sys.exit(main())
