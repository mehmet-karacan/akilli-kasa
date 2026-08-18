#!/usr/bin/env python3
"""SQLite ve yerel kaynaklari manifestli, sifreli arsive alir."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import secrets
import shutil
import sqlite3
import subprocess
import tarfile
import tempfile
from datetime import UTC, datetime
from pathlib import Path

PAROLA_DEGISKENI = "AKILLI_KASA_BACKUP_PASSPHRASE"


def parola_yukle(env_file: Path | None, init_env: bool) -> str:
    mevcut = os.environ.get(PAROLA_DEGISKENI)
    if mevcut:
        return mevcut
    if env_file is None:
        raise SystemExit(f"{PAROLA_DEGISKENI} tanimli olmali")
    if not env_file.exists():
        if not init_env:
            raise SystemExit(f"Yedek parola dosyasi bulunamadi: {env_file}")
        env_file.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(env_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            stream.write(f"{PAROLA_DEGISKENI}={secrets.token_hex(32)}\n")
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        key, separator, value = raw_line.partition("=")
        if separator and key == PAROLA_DEGISKENI and value:
            return value
    raise SystemExit(f"{PAROLA_DEGISKENI} yedek parola dosyasinda bulunamadi")


def sha256(path: Path) -> str:
    ozet = hashlib.sha256()
    with path.open("rb") as stream:
        for parca in iter(lambda: stream.read(1024 * 1024), b""):
            ozet.update(parca)
    return ozet.hexdigest()


def sqlite_yedekle(kaynak: Path, hedef: Path) -> None:
    with sqlite3.connect(kaynak) as source, sqlite3.connect(hedef) as target:
        source.backup(target)
    with sqlite3.connect(f"file:{hedef.resolve()}?mode=ro", uri=True) as connection:
        if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("Yedek SQLite butunluk kontrolu basarisiz")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", type=Path, default=Path("veriler/akilli_kasa.db"))
    parser.add_argument("--data-root", type=Path, default=Path("veriler"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--env-file", type=Path)
    parser.add_argument("--init-env", action="store_true")
    args = parser.parse_args()

    passphrase = parola_yukle(args.env_file, args.init_env)
    if not args.db.is_file():
        raise SystemExit("Veritabani bulunamadi")
    if args.output.exists():
        raise SystemExit("Yedek hedefi zaten var")
    if shutil.which("openssl") is None:
        raise SystemExit("openssl bulunamadi")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="akilli-kasa-backup-") as temp_name:
        temp = Path(temp_name)
        paket = temp / "paket"
        veri_hedefi = paket / "veriler"
        veri_hedefi.mkdir(parents=True)
        sqlite_yedekle(args.db, veri_hedefi / "akilli_kasa.db")

        for klasor_adi in ("gelenler", "arsiv", "hatali"):
            kaynak = args.data_root / klasor_adi
            if kaynak.is_dir():
                shutil.copytree(kaynak, veri_hedefi / klasor_adi)

        manifest = []
        for path in sorted(x for x in paket.rglob("*") if x.is_file()):
            manifest.append(
                {
                    "yol": str(path.relative_to(paket)),
                    "boyut_bayt": path.stat().st_size,
                    "sha256": sha256(path),
                }
            )
        (paket / "MANIFEST.json").write_text(
            json.dumps(
                {
                    "surum": 1,
                    "olusturulma_zamani": datetime.now(UTC).isoformat(),
                    "dosyalar": manifest,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

        tar_path = temp / "backup.tar"
        with tarfile.open(tar_path, "w") as archive:
            archive.add(paket, arcname="akilli-kasa-backup")
        process_env = os.environ | {PAROLA_DEGISKENI: passphrase}
        subprocess.run(
            [
                "openssl",
                "enc",
                "-aes-256-cbc",
                "-pbkdf2",
                "-iter",
                "200000",
                "-salt",
                "-in",
                str(tar_path),
                "-out",
                str(args.output),
                "-pass",
                f"env:{PAROLA_DEGISKENI}",
            ],
            check=True,
            env=process_env,
        )
    args.output.chmod(0o600)
    print("Sifreli yerel yedek tamamlandi.")


if __name__ == "__main__":
    main()
