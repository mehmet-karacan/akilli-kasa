#!/usr/bin/env python3
"""Yerel verinin butunluk, hacim ve finans invariant baseline'ini olusturur."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import subprocess
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from time import perf_counter

TABLO_ADI = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def sha256(path: Path) -> str:
    ozet = hashlib.sha256()
    with path.open("rb") as stream:
        for parca in iter(lambda: stream.read(1024 * 1024), b""):
            ozet.update(parca)
    return ozet.hexdigest()


def sorgu_suresi(connection: sqlite3.Connection, sql: str) -> float:
    baslangic = perf_counter()
    connection.execute(sql).fetchall()
    return round((perf_counter() - baslangic) * 1000, 3)


def decimal_metin(deger: object) -> str:
    return str(Decimal(str(deger or 0)).quantize(Decimal("0.01")))


def baseline_olustur(db_path: Path, data_dir: Path) -> dict[str, object]:
    if not db_path.is_file():
        raise FileNotFoundError("Veritabani bulunamadi")

    uri = f"file:{db_path.resolve()}?mode=ro"
    with sqlite3.connect(uri, uri=True) as connection:
        connection.row_factory = sqlite3.Row
        butunluk = connection.execute("PRAGMA integrity_check").fetchone()[0]
        if butunluk != "ok":
            raise RuntimeError("SQLite butunluk kontrolu basarisiz")

        tablolar = [
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            )
            if TABLO_ADI.fullmatch(row[0])
        ]
        satir_sayilari = {
            tablo: connection.execute(f'SELECT COUNT(*) FROM "{tablo}"').fetchone()[0]
            for tablo in tablolar
        }
        migration = (
            connection.execute("SELECT version_num FROM alembic_version").fetchone()[0]
            if "alembic_version" in tablolar
            else None
        )
        finans_invariantlari = []
        if "islem" in tablolar:
            finans_invariantlari = [
                {
                    "tur": row[0],
                    "para_birimi": row[1],
                    "toplam": decimal_metin(row[2]),
                    "adet": row[3],
                }
                for row in connection.execute(
                    "SELECT tur, para_birimi, COALESCE(SUM(tutar), 0), COUNT(*) "
                    "FROM islem WHERE raporlama_disi = 0 "
                    "GROUP BY tur, para_birimi ORDER BY tur, para_birimi"
                )
            ]
        performans = {
            "tablo_sayimlari_ms": sorgu_suresi(
                connection,
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name",
            ),
        }
        if "islem" in tablolar:
            performans["finans_ozeti_ms"] = sorgu_suresi(
                connection,
                "SELECT tur, para_birimi, SUM(tutar), COUNT(*) FROM islem "
                "WHERE raporlama_disi = 0 GROUP BY tur, para_birimi",
            )
            performans["son_hareketler_ms"] = sorgu_suresi(
                connection,
                "SELECT id, tur, islem_zamani, tutar FROM islem "
                "ORDER BY islem_zamani DESC, id DESC LIMIT 50",
            )

    dosyalar: list[dict[str, str | int]] = []
    toplam_boyut_bayt = 0
    if data_dir.is_dir():
        for path in sorted(x for x in data_dir.rglob("*") if x.is_file()):
            boyut_bayt = path.stat().st_size
            dosyalar.append(
                {
                    "yol": str(path.relative_to(data_dir)),
                    "boyut_bayt": boyut_bayt,
                    "sha256": sha256(path),
                }
            )
            toplam_boyut_bayt += boyut_bayt

    try:
        git_sha = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        git_sha = None

    return {
        "surum": 1,
        "olusturulma_zamani": datetime.now(UTC).isoformat(),
        "git_sha": git_sha,
        "sqlite": {
            "sha256": sha256(db_path),
            "boyut_bayt": db_path.stat().st_size,
            "integrity_check": "ok",
            "migration_head": migration,
            "satir_sayilari": satir_sayilari,
        },
        "kaynak_dosyalar": {
            "adet": len(dosyalar),
            "toplam_boyut_bayt": toplam_boyut_bayt,
            "manifest": dosyalar,
        },
        "finans_invariantlari": finans_invariantlari,
        "performans": performans,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", type=Path, default=Path("veriler/akilli_kasa.db"))
    parser.add_argument("--data-dir", type=Path, default=Path("veriler/gelenler"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(baseline_olustur(args.db, args.data_dir), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    args.output.chmod(0o600)
    print("Yerel baseline olusturuldu; hassas degerler terminale yazilmadi.")


if __name__ == "__main__":
    main()
