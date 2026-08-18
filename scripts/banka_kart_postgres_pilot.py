#!/usr/bin/env python3
"""Banka ve kart dilimini yerel PostgreSQL pilotuna aktar."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import uuid as uuid_lib
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from akilli_kasa.db.session import engine_olustur
from akilli_kasa.gecis.banka_kart import (
    BankaHesabiReferansi,
    BankaKartAktarimHatasi,
    BankaKartEslemesi,
    transfer_bank_cards,
    verify_bank_cards,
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


def _mapping(path: Path) -> BankaKartEslemesi:
    if not path.is_file():
        raise SystemExit("Git disi banka kart esleme manifesti bulunamadi")
    payload = json.loads(path.read_text(encoding="utf-8"))
    try:
        bank_refs = {
            int(key): BankaHesabiReferansi(
                hesap_numarasi_sonu=value.get("hesap_numarasi_sonu"),
                iban_sonu=value.get("iban_sonu"),
            )
            for key, value in payload["banka_hesap_referanslari"].items()
        }
        return BankaKartEslemesi(
            kisi_uuid=uuid_lib.UUID(payload["kisi_uuid"]),
            banka_hesap_referanslari=bank_refs,
            kart_sonlari={int(key): value for key, value in payload["kart_sonlari"].items()},
            ek_hesap_bagli_hesap_id=int(payload["ek_hesap_bagli_hesap_id"]),
        )
    except (AttributeError, KeyError, TypeError, ValueError) as exc:
        raise SystemExit("Banka kart esleme manifesti gecersiz") from exc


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
        "--mapping",
        type=Path,
        default=ROOT / "veriler/gecis-manifestleri/banka-kart-esleme.json",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=ROOT / "veriler/gecis-manifestleri/banka-kart-pilot.json",
    )
    parser.add_argument("--fail-after", type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()
    source_path = args.source_db.resolve()
    target_url = _read_env(args.target_env_file.resolve())["AKILLI_KASA_DB_URL"]
    if not source_path.is_file() or not (make_url(target_url).database or "").endswith("_pilot"):
        raise SystemExit("Kaynak veya yalniz-pilot hedef kosulu saglanmadi")
    mapping = _mapping(args.mapping.resolve())
    source_engine = engine_olustur(f"sqlite:///{source_path}")
    target_engine = engine_olustur(target_url)
    try:
        with target_engine.connect() as connection:
            if (
                connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
                != EXPECTED_HEAD
            ):
                raise SystemExit("Hedef Alembic revision pilot beklentisiyle uyusmuyor")
        with Session(source_engine) as source, Session(target_engine) as target:
            try:
                result = (
                    verify_bank_cards(source, target, mapping)
                    if args.mode == "verify"
                    else transfer_bank_cards(source, target, mapping, fail_after=args.fail_after)
                )
                target.rollback() if args.mode == "dry-run" else target.commit()
            except BaseException:
                target.rollback()
                raise
        _write_private(
            args.manifest.resolve(),
            {
                "surum": 1,
                "dilim": "BANKA_KART",
                "mod": args.mode,
                "olusturulma_zamani": datetime.now(UTC).isoformat(),
                "kaynak_db_sha256": _hash(source_path),
                "esleme_manifesti_sha256": _hash(args.mapping.resolve()),
                "hedef_revision": EXPECTED_HEAD,
                "eklenen": result.eklenen,
                "banka_hesabi_sayisi": result.banka_hesabi_sayisi,
                "kart_hesabi_sayisi": result.kart_hesabi_sayisi,
                "kart_sayisi": result.kart_sayisi,
                "kart_durum_sayisi": result.kart_durum_sayisi,
                "ek_hesap_sayisi": result.ek_hesap_sayisi,
                "ek_hesap_durum_sayisi": result.ek_hesap_durum_sayisi,
                "dislanan_placeholder_sayisi": result.dislanan_placeholder_sayisi,
                "yetim_fk_sayisi": result.yetim_fk_sayisi,
                "uuid_set_hashleri": result.uuid_set_hashleri,
                "api_mutabakati": result.api_mutabakati,
                "canonical_islem_degismedi": result.canonical_islem_degismedi,
            },
        )
        print(
            "Banka kart pilotu tamamlandi: "
            f"mod={args.mode}, banka={result.banka_hesabi_sayisi}, "
            f"kart={result.kart_sayisi}, ek_hesap={result.ek_hesap_sayisi}, "
            f"yetim_fk={result.yetim_fk_sayisi}, golge_okuma={result.api_mutabakati}"
        )
        return 0
    finally:
        source_engine.dispose()
        target_engine.dispose()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except BankaKartAktarimHatasi:
        print("Banka kart pilotu mutabakat veya kapsam kontrolunde durduruldu.")
        raise SystemExit(1) from None
