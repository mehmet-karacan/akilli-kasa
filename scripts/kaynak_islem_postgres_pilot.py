#!/usr/bin/env python3
"""Kaynak, ekstre ve canonical hareket dilimini PostgreSQL pilotuna aktar."""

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
from akilli_kasa.gecis.kaynak_islem import (
    KaynakIslemAktarimHatasi,
    transfer_source_transactions,
    verify_source_transactions,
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
        default=ROOT / "veriler/gecis-manifestleri/kaynak-islem-pilot.json",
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
            if source_revision != EXPECTED_HEAD:
                raise SystemExit("Kaynak Alembic revision pilot beklentisiyle uyusmuyor")
        with target_engine.connect() as connection:
            target_revision = connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one()
            if target_revision != EXPECTED_HEAD:
                raise SystemExit("Hedef Alembic revision pilot beklentisiyle uyusmuyor")
        with Session(source_engine) as source, Session(target_engine) as target:
            try:
                result = (
                    verify_source_transactions(source, target)
                    if args.mode == "verify"
                    else transfer_source_transactions(source, target, fail_after=args.fail_after)
                )
                target.rollback() if args.mode == "dry-run" else target.commit()
            except BaseException:
                target.rollback()
                raise
        _write_private(
            args.manifest.resolve(),
            {
                "surum": 1,
                "dilim": "KAYNAK_ISLEM",
                "mod": args.mode,
                "olusturulma_zamani": datetime.now(UTC).isoformat(),
                "kaynak_db_sha256": _hash(source_path),
                "hedef_revision": EXPECTED_HEAD,
                "eklenen": result.eklenen,
                "kaynak_dosya_sayisi": result.kaynak_dosya_sayisi,
                "kaynak_isleme_sayisi": result.kaynak_isleme_sayisi,
                "kaynak_kayit_sayisi": result.kaynak_kayit_sayisi,
                "islem_sayisi": result.islem_sayisi,
                "islem_kaynagi_sayisi": result.islem_kaynagi_sayisi,
                "islem_ayagi_sayisi": result.islem_ayagi_sayisi,
                "hesap_ekstresi_sayisi": result.hesap_ekstresi_sayisi,
                "hesap_satiri_sayisi": result.hesap_satiri_sayisi,
                "kart_ekstresi_sayisi": result.kart_ekstresi_sayisi,
                "kart_satiri_sayisi": result.kart_satiri_sayisi,
                "kart_taksit_plani_sayisi": result.kart_taksit_plani_sayisi,
                "kart_taksiti_sayisi": result.kart_taksiti_sayisi,
                "kart_taksit_yansimasi_sayisi": result.kart_taksit_yansimasi_sayisi,
                "kart_odeme_sayisi": result.kart_odeme_sayisi,
                "bordro_eslesmesi_sayisi": result.bordro_eslesmesi_sayisi,
                "yetim_fk_sayisi": result.yetim_fk_sayisi,
                "uuid_set_hashleri": result.uuid_set_hashleri,
                "api_mutabakati": result.api_mutabakati,
            },
        )
        print(
            "Kaynak/islem pilotu tamamlandi: "
            f"mod={args.mode}, kaynak={result.kaynak_kayit_sayisi}, "
            f"islem={result.islem_sayisi}, ayak={result.islem_ayagi_sayisi}, "
            f"yetim_fk={result.yetim_fk_sayisi}, mutabakat={result.api_mutabakati}"
        )
        return 0
    finally:
        source_engine.dispose()
        target_engine.dispose()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KaynakIslemAktarimHatasi:
        print("Kaynak/islem pilotu mutabakat veya kapsam kontrolunde durduruldu.")
        raise SystemExit(1) from None
