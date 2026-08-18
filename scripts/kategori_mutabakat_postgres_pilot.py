#!/usr/bin/env python3
"""Kategori ve mutabakat dilimini yerel PostgreSQL pilotuna aktar."""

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

from akilli_kasa.db import hedef_modeller  # noqa: F401
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.gecis.kategori_mutabakat import (
    KategoriMutabakatAktarimHatasi,
    transfer_category_reconciliation,
    verify_category_reconciliation,
)

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_HEAD = "d8a4f6c2b913"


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


def _hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_private(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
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
        default=ROOT / "veriler/gecis-manifestleri/kategori-mutabakat-pilot.json",
    )
    parser.add_argument("--fail-after", type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()
    source_path = args.source_db.resolve()
    target_url = _read_env(args.target_env_file.resolve())["AKILLI_KASA_DB_URL"]
    if not source_path.is_file() or not (make_url(target_url).database or "").endswith("_pilot"):
        raise SystemExit("Kaynak veya yalniz-pilot hedef kosulu saglanmadi")
    source_engine = engine_olustur(f"sqlite:///{source_path}")
    target_engine = engine_olustur(target_url)
    try:
        with source_engine.connect() as connection:
            source_revision = connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one()
        with target_engine.connect() as connection:
            target_revision = connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one()
        if source_revision != EXPECTED_HEAD or target_revision != EXPECTED_HEAD:
            raise SystemExit("Kaynak/hedef Alembic revision pilot beklentisiyle uyusmuyor")
        with Session(source_engine) as source, Session(target_engine) as target:
            try:
                result = (
                    verify_category_reconciliation(source, target)
                    if args.mode == "verify"
                    else transfer_category_reconciliation(
                        source, target, fail_after=args.fail_after
                    )
                )
                target.rollback() if args.mode == "dry-run" else target.commit()
            except BaseException:
                target.rollback()
                raise
        _write_private(
            args.manifest.resolve(),
            {
                "surum": 1,
                "dilim": "KATEGORI_MUTABAKAT",
                "mod": args.mode,
                "olusturulma_zamani": datetime.now(UTC).isoformat(),
                "kaynak_db_sha256": _hash(source_path),
                "hedef_revision": EXPECTED_HEAD,
                "eklenen": result.eklenen,
                "kategori_sayisi": result.kategori_sayisi,
                "atama_sayisi": result.atama_sayisi,
                "karsi_taraf_sayisi": result.karsi_taraf_sayisi,
                "alias_sayisi": result.alias_sayisi,
                "kural_sayisi": result.kural_sayisi,
                "mutabakat_adayi_sayisi": result.mutabakat_adayi_sayisi,
                "kredi_esleme_sayisi": result.kredi_esleme_sayisi,
                "kredi_onayli_esleme_sayisi": result.kredi_onayli_esleme_sayisi,
                "kredi_kanit_bekleyen_sayisi": result.kredi_kanit_bekleyen_sayisi,
                "kredi_odeme_sayisi": result.kredi_odeme_sayisi,
                "yetim_fk_sayisi": result.yetim_fk_sayisi,
                "uuid_set_hashleri": result.uuid_set_hashleri,
                "api_mutabakati": result.api_mutabakati,
                "canonical_islem_degismedi": result.canonical_islem_degismedi,
            },
        )
        print(
            "Kategori/mutabakat pilotu tamamlandi: "
            f"mod={args.mode}, kategori={result.kategori_sayisi}, "
            f"atama={result.atama_sayisi}, kredi_esleme={result.kredi_esleme_sayisi}, "
            f"onayli={result.kredi_onayli_esleme_sayisi}, "
            f"kanit_bekleyen={result.kredi_kanit_bekleyen_sayisi}, "
            f"yetim_fk={result.yetim_fk_sayisi}"
        )
        return 0
    finally:
        source_engine.dispose()
        target_engine.dispose()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KategoriMutabakatAktarimHatasi:
        print("Kategori/mutabakat pilotu kapsam veya kanit kontrolunde durduruldu.")
        raise SystemExit(1) from None
