#!/usr/bin/env python3
"""Yan hak cuzdan dilimini yerel PostgreSQL pilotuna aktar ve dogrula."""

from __future__ import annotations

import argparse
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from akilli_kasa.db.session import engine_olustur
from akilli_kasa.gecis.yan_hak import (
    YanHakAktarimHatasi,
    transfer_benefits,
    verify_benefits,
)

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_HEAD = "e2f4a6b8c901"


def _read_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        raise SystemExit("PostgreSQL env dosyasi bulunamadi")
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line and not line.startswith("#"):
            key, separator, value = line.partition("=")
            if separator:
                values[key] = value
    if "AKILLI_KASA_DB_URL" not in values:
        raise SystemExit("PostgreSQL URL env dosyasinda bulunamadi")
    return values


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("dry-run", "apply", "verify"))
    parser.add_argument("--source-db", type=Path, default=ROOT / "veriler/akilli_kasa.db")
    parser.add_argument("--target-env-file", type=Path, default=ROOT / ".env.postgres.local")
    parser.add_argument("--fail-after", type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()
    source_path = args.source_db.resolve()
    target_url = _read_env(args.target_env_file.resolve())["AKILLI_KASA_DB_URL"]
    if not source_path.is_file() or not (make_url(target_url).database or "").endswith("_pilot"):
        raise SystemExit("Kaynak veya yalniz-pilot hedef kosulu saglanmadi")
    source_engine = engine_olustur(f"sqlite:///{source_path}")
    target_engine = engine_olustur(target_url)
    try:
        with target_engine.connect() as connection:
            revision = connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one()
            if revision != EXPECTED_HEAD:
                raise SystemExit("Hedef Alembic revision pilot beklentisiyle uyusmuyor")
        with Session(source_engine) as source, Session(target_engine) as target:
            result = (
                verify_benefits(source, target)
                if args.mode == "verify"
                else transfer_benefits(source, target, fail_after=args.fail_after)
            )
            target.rollback() if args.mode == "dry-run" else target.commit()
        print(
            "Yan hak pilotu tamamlandi: "
            f"mod={args.mode}, cuzdan={result.cuzdan_sayisi}, "
            f"hareket={result.hareket_sayisi}, golge_okuma={result.api_mutabakati}"
        )
        return 0
    finally:
        source_engine.dispose()
        target_engine.dispose()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except YanHakAktarimHatasi:
        print("Yan hak pilotu kapsam veya golge okuma kontrolunde durduruldu.")
        raise SystemExit(1) from None
