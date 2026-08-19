#!/usr/bin/env python3
"""Yerel PostgreSQL pilotuna IdP'siz ve izlenebilir insan uygulama aktoru ekle."""

from __future__ import annotations

import argparse
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from akilli_kasa.db import hedef_modeller  # noqa: F401
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.guvenlik.bootstrap import yerel_sahip_kullanicisini_olustur

ROOT = Path(__file__).resolve().parents[1]


def _read_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        raise SystemExit("Yerel PostgreSQL env dosyasi bulunamadi")
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, value = line.partition("=")
        if separator:
            values[key] = value
    return values


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path, default=ROOT / ".env.postgres.local")
    parser.add_argument("--kullanici-adi", default="local-owner")
    parser.add_argument("--gorunen-ad", default="Yerel Kasa Sahibi")
    args = parser.parse_args()

    values = _read_env(args.env_file.resolve())
    target_url = values.get("AKILLI_KASA_DB_URL")
    if not target_url:
        raise SystemExit("Yerel PostgreSQL yonetim URL'si env dosyasinda bulunamadi")
    url = make_url(target_url)
    if not (url.database or "").endswith("_pilot"):
        raise SystemExit("Komut yalniz yerel pilot hedefinde calisir")

    engine = engine_olustur(target_url)
    try:
        with Session(engine) as session:
            kullanici = yerel_sahip_kullanicisini_olustur(
                session,
                kullanici_adi=args.kullanici_adi,
                gorunen_ad=args.gorunen_ad,
                olay_zamani=datetime.now(UTC),
            )
            session.commit()
            print(f"Yerel PostgreSQL aktoru hazir: {kullanici.kullanici_adi}")
    finally:
        engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
