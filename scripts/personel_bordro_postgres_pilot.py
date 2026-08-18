#!/usr/bin/env python3
"""Personel ve bordro dilimini yerel PostgreSQL pilotuna aktar."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import uuid as uuid_lib
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from akilli_kasa.db.session import engine_olustur
from akilli_kasa.gecis.personel_bordro import (
    PersonelBordroAktarimHatasi,
    PersonelBordroEslemesi,
    transfer_personnel_payroll,
    verify_personnel_payroll,
)
from akilli_kasa.kimlik.models import Kisi
from akilli_kasa.kurum.models import Kurum

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_HEAD = "5c7eb54a7b7c"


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


def _write_private_json(path: Path, payload: dict[str, object]) -> None:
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


def _mapping(path: Path) -> PersonelBordroEslemesi:
    if not path.is_file():
        raise SystemExit("Git disi personel/bordro esleme manifesti bulunamadi")
    payload = json.loads(path.read_text(encoding="utf-8"))
    try:
        return PersonelBordroEslemesi(
            kisi_uuid=uuid_lib.UUID(payload["kisi_uuid"]),
            isveren_kurum_uuid=uuid_lib.UUID(payload["isveren_kurum_uuid"]),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise SystemExit("Personel/bordro esleme manifesti gecersiz") from exc


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("dry-run", "apply", "verify"))
    parser.add_argument("--source-db", type=Path, default=ROOT / "veriler/akilli_kasa.db")
    parser.add_argument("--target-env-file", type=Path, default=ROOT / ".env.postgres.local")
    parser.add_argument(
        "--mapping",
        type=Path,
        default=ROOT / "veriler/gecis-manifestleri/personel-bordro-esleme.json",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=ROOT / "veriler/gecis-manifestleri/personel-bordro-pilot.json",
    )
    parser.add_argument("--evidence-root", type=Path, default=ROOT / "veriler/gelenler")
    parser.add_argument("--fail-after", choices=("istihdam",), help=argparse.SUPPRESS)
    args = parser.parse_args()

    source_path = args.source_db.resolve()
    if not source_path.is_file():
        raise SystemExit("Kaynak SQLite veritabani bulunamadi")
    target_url = _read_env(args.target_env_file.resolve())["AKILLI_KASA_DB_URL"]
    if not (make_url(target_url).database or "").endswith("_pilot"):
        raise SystemExit("Hedef veritabani yalniz _pilot son ekli olabilir")
    mapping = _mapping(args.mapping.resolve())

    source_engine = engine_olustur(f"sqlite:///{source_path}")
    target_engine = engine_olustur(target_url)
    try:
        with target_engine.connect() as connection:
            head = connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
        if head != EXPECTED_HEAD:
            raise SystemExit("Hedef Alembic revision pilot beklentisiyle uyusmuyor")
        with Session(target_engine) as target:
            if target.scalar(select(Kisi.id).where(Kisi.uuid == mapping.kisi_uuid)) is None:
                raise SystemExit("Eslenen kisi hedefte bulunamadi")
            if (
                target.scalar(select(Kurum.id).where(Kurum.uuid == mapping.isveren_kurum_uuid))
                is None
            ):
                raise SystemExit("Eslenen isveren hedefte bulunamadi")

        with Session(source_engine) as source, Session(target_engine) as target:
            if args.mode == "verify":
                result = verify_personnel_payroll(source, target, mapping)
            else:
                try:
                    result = transfer_personnel_payroll(
                        source,
                        target,
                        mapping,
                        args.evidence_root.resolve(),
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
            "dilim": "PERSONEL_BORDRO",
            "mod": args.mode,
            "olusturulma_zamani": datetime.now(UTC).isoformat(),
            "kaynak_db_sha256": _file_hash(source_path),
            "esleme_manifesti_sha256": _file_hash(args.mapping.resolve()),
            "hedef_revision": EXPECTED_HEAD,
            "eklenen": result.eklenen,
            "kaynak_sayilari": result.kaynak_sayilari,
            "hedef_sayilari": result.hedef_sayilari,
            "uuid_set_hashleri": result.uuid_set_hashleri,
            "yetim_fk_sayisi": result.yetim_fk_sayisi,
            "bilinmeyen_kalem_sayisi": result.bilinmeyen_kalem_sayisi,
            "eslesmeyen_kanit_sayisi": result.eslesmeyen_kanit_sayisi,
            "api_mutabakati": result.api_mutabakati,
            "canonical_islem_degismedi": result.canonical_islem_degismedi,
        }
        _write_private_json(args.manifest.resolve(), manifest)
        print(
            "Personel/bordro pilotu tamamlandi: "
            f"mod={args.mode}, eklenen_satir={sum(result.eklenen.values())}, "
            f"yetim_fk={result.yetim_fk_sayisi}, "
            f"bilinmeyen_kalem={result.bilinmeyen_kalem_sayisi}, "
            f"api_mutabakati={result.api_mutabakati}"
        )
        return 0
    finally:
        source_engine.dispose()
        target_engine.dispose()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except PersonelBordroAktarimHatasi:
        print("Personel/bordro pilotu mutabakat veya kapsam kontrolunde durduruldu.")
        raise SystemExit(1) from None
