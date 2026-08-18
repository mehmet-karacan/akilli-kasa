#!/usr/bin/env python3
"""Sifreli yerel yedegi temiz hedefe acar ve manifesti dogrular."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import tarfile
import tempfile
from pathlib import Path

PAROLA_DEGISKENI = "AKILLI_KASA_BACKUP_PASSPHRASE"


def parola_yukle(env_file: Path | None) -> str:
    mevcut = os.environ.get(PAROLA_DEGISKENI)
    if mevcut:
        return mevcut
    if env_file is None or not env_file.is_file():
        raise SystemExit(f"{PAROLA_DEGISKENI} tanimli olmali")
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


def guvenli_ac(archive: tarfile.TarFile, hedef: Path) -> None:
    kok = hedef.resolve()
    for uye in archive.getmembers():
        if uye.issym() or uye.islnk():
            raise RuntimeError("Yedek sembolik bag iceremez")
        uye_hedefi = (hedef / uye.name).resolve()
        if kok != uye_hedefi and kok not in uye_hedefi.parents:
            raise RuntimeError("Guvenli olmayan arsiv yolu")
    archive.extractall(hedef, filter="data")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--backup", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--env-file", type=Path)
    args = parser.parse_args()

    passphrase = parola_yukle(args.env_file)
    if not args.backup.is_file():
        raise SystemExit("Yedek bulunamadi")
    if args.destination.exists():
        raise SystemExit("Restore hedefi mevcut olmamali")
    if shutil.which("openssl") is None:
        raise SystemExit("openssl bulunamadi")

    args.destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix="akilli-kasa-restore-", dir=args.destination.parent
    ) as temp_name:
        temp = Path(temp_name)
        tar_path = temp / "backup.tar"
        process_env = os.environ | {PAROLA_DEGISKENI: passphrase}
        subprocess.run(
            [
                "openssl",
                "enc",
                "-d",
                "-aes-256-cbc",
                "-pbkdf2",
                "-iter",
                "200000",
                "-in",
                str(args.backup),
                "-out",
                str(tar_path),
                "-pass",
                f"env:{PAROLA_DEGISKENI}",
            ],
            check=True,
            env=process_env,
        )
        acilan = temp / "acilan"
        acilan.mkdir()
        with tarfile.open(tar_path, "r") as archive:
            guvenli_ac(archive, acilan)
        paket = acilan / "akilli-kasa-backup"
        manifest = json.loads((paket / "MANIFEST.json").read_text(encoding="utf-8"))
        for kayit in manifest["dosyalar"]:
            path = paket / kayit["yol"]
            if not path.is_file() or path.stat().st_size != kayit["boyut_bayt"]:
                raise RuntimeError("Restore manifest boyut dogrulamasi basarisiz")
            if sha256(path) != kayit["sha256"]:
                raise RuntimeError("Restore manifest hash dogrulamasi basarisiz")
        db_path = paket / "veriler" / "akilli_kasa.db"
        with sqlite3.connect(f"file:{db_path.resolve()}?mode=ro", uri=True) as connection:
            if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise RuntimeError("Restore SQLite butunluk kontrolu basarisiz")
        paket.rename(args.destination)
    print("Restore ve manifest dogrulamasi tamamlandi.")


if __name__ == "__main__":
    main()
