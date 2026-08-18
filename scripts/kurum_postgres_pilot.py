#!/usr/bin/env python3
"""Kurum katalogunu SQLite'tan yerel PostgreSQL pilotuna aktar."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from akilli_kasa.db.session import engine_olustur
from akilli_kasa.gecis.kurum import (
    KurumAktarimHatasi,
    transfer_institutions,
    verify_institutions,
)

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_HEAD = "c4d7e2a9b610"


def _read_env(path: Path) -> dict[str, str]:
    if not path.is_file():
        raise SystemExit(f"PostgreSQL env dosyasi bulunamadi: {path}")
    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if line and not line.startswith("#"):
            key, separator, value = line.partition("=")
            if separator:
                values[key] = value
    if "AKILLI_KASA_DB_URL" not in values:
        raise SystemExit("AKILLI_KASA_DB_URL env dosyasinda bulunamadi")
    return values


def _file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_manifest(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(f"{path.suffix}.tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(payload, stream, ensure_ascii=True, indent=2, sort_keys=True)
            stream.write("\n")
        os.replace(temporary, path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("dry-run", "apply", "verify"))
    parser.add_argument("--source-db", type=Path, default=ROOT / "veriler/akilli_kasa.db")
    parser.add_argument("--target-env-file", type=Path, default=ROOT / ".env.postgres.local")
    parser.add_argument(
        "--manifest",
        type=Path,
        default=ROOT / "veriler/gecis-manifestleri/kurum-pilot.json",
    )
    parser.add_argument("--fail-after", type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()

    source_path = args.source_db.resolve()
    if not source_path.is_file():
        raise SystemExit("Kaynak SQLite veritabani bulunamadi")
    target_url = _read_env(args.target_env_file.resolve())["AKILLI_KASA_DB_URL"]
    if not (make_url(target_url).database or "").endswith("_pilot"):
        raise SystemExit("Hedef veritabani yalniz _pilot son ekli olabilir")

    source_engine = engine_olustur(f"sqlite:///{source_path}")
    target_engine = engine_olustur(target_url)
    try:
        with target_engine.connect() as connection:
            head = connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
        if head != EXPECTED_HEAD:
            raise SystemExit("Hedef Alembic revision pilot beklentisiyle uyusmuyor")

        with Session(source_engine) as source, Session(target_engine) as target:
            if args.mode == "verify":
                result = verify_institutions(source, target)
            else:
                try:
                    result = transfer_institutions(
                        source,
                        target,
                        verify=True,
                        fail_after=args.fail_after,
                    )
                    if args.mode == "dry-run":
                        target.rollback()
                    else:
                        target.commit()
                except BaseException:
                    target.rollback()
                    raise

        manifest = {
            "surum": 1,
            "dilim": "KURUM",
            "mod": args.mode,
            "olusturulma_zamani": datetime.now(UTC).isoformat(),
            "kaynak_db_sha256": _file_hash(source_path),
            "hedef_revision": EXPECTED_HEAD,
            "eklenen": result.eklenen,
            "kaynak_kurum_sayisi": result.kaynak_kurum_sayisi,
            "hedef_eslesen_kurum_sayisi": result.hedef_eslesen_kurum_sayisi,
            "kaynak_tur_sayilari": result.kaynak_tur_sayilari,
            "uuid_set_hashi": result.uuid_set_hashi,
            "yetim_birim_fk_sayisi": result.yetim_birim_fk_sayisi,
            "cakisan_kod_sayisi": result.cakisan_kod_sayisi,
        }
        _write_manifest(args.manifest.resolve(), manifest)
        print(
            "Kurum pilotu tamamlandi: "
            f"mod={args.mode}, eklenen_satir={result.eklenen}, "
            f"kaynak_kurum={result.kaynak_kurum_sayisi}, "
            f"yetim_fk={result.yetim_birim_fk_sayisi}, "
            f"cakisan_kod={result.cakisan_kod_sayisi}"
        )
        return 0
    finally:
        source_engine.dispose()
        target_engine.dispose()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KurumAktarimHatasi:
        print("Kurum pilotu mutabakat veya kapsam kontrolunde durduruldu.")
        raise SystemExit(1) from None
