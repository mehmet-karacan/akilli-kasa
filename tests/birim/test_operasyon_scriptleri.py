import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parents[2]


def calistir(script: str, *args: str, env: dict[str, str] | None = None) -> None:
    subprocess.run(
        [sys.executable, str(ROOT / "scripts" / script), *args],
        cwd=ROOT,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )


def sentetik_db(path: Path) -> None:
    with sqlite3.connect(path) as connection:
        connection.executescript(
            """
            CREATE TABLE alembic_version (version_num TEXT NOT NULL);
            INSERT INTO alembic_version VALUES ('sentetik_head');
            CREATE TABLE islem (
                id INTEGER PRIMARY KEY,
                tur TEXT NOT NULL,
                para_birimi TEXT NOT NULL,
                tutar NUMERIC NOT NULL,
                raporlama_disi BOOLEAN NOT NULL,
                islem_zamani TEXT NOT NULL
            );
            INSERT INTO islem VALUES (1, 'GELIR', 'TRY', 100.00, 0, '2026-01-01');
            INSERT INTO islem VALUES (2, 'GIDER', 'TRY', 25.00, 0, '2026-01-02');
            """
        )


def test_baseline_hassas_veriyi_yalniz_hedef_dosyaya_yazar(tmp_path) -> None:
    db_path = tmp_path / "sentetik.db"
    gelenler = tmp_path / "gelenler"
    gelenler.mkdir()
    (gelenler / "ornek.txt").write_text("sentetik", encoding="utf-8")
    sentetik_db(db_path)
    output = tmp_path / "baseline.json"

    calistir(
        "verify_baseline.py",
        "--db",
        str(db_path),
        "--data-dir",
        str(gelenler),
        "--output",
        str(output),
    )

    baseline = json.loads(output.read_text(encoding="utf-8"))
    assert baseline["sqlite"]["integrity_check"] == "ok"
    assert baseline["sqlite"]["migration_head"] == "sentetik_head"
    assert baseline["kaynak_dosyalar"]["adet"] == 1
    assert len(baseline["finans_invariantlari"]) == 2


def test_sifreli_yedek_temiz_dizine_restore_edilir(tmp_path) -> None:
    data_root = tmp_path / "veriler"
    data_root.mkdir()
    db_path = data_root / "akilli_kasa.db"
    sentetik_db(db_path)
    gelenler = data_root / "gelenler"
    gelenler.mkdir()
    (gelenler / "ornek.txt").write_text("sentetik belge", encoding="utf-8")
    backup = tmp_path / "backup.tar.enc"
    restore = tmp_path / "restore"
    env = os.environ | {"AKILLI_KASA_BACKUP_PASSPHRASE": "yalniz-test-icin-parola"}

    calistir(
        "backup_local.py",
        "--db",
        str(db_path),
        "--data-root",
        str(data_root),
        "--output",
        str(backup),
        env=env,
    )
    calistir(
        "restore_local.py",
        "--backup",
        str(backup),
        "--destination",
        str(restore),
        env=env,
    )

    assert (restore / "veriler" / "akilli_kasa.db").is_file()
    assert (restore / "veriler" / "gelenler" / "ornek.txt").read_text() == "sentetik belge"


def test_yedek_parolasi_git_disi_env_dosyasina_guvenli_uretilir(tmp_path) -> None:
    data_root = tmp_path / "veriler"
    data_root.mkdir()
    db_path = data_root / "akilli_kasa.db"
    sentetik_db(db_path)
    backup = tmp_path / "backup.tar.enc"
    restore = tmp_path / "restore"
    env_file = tmp_path / ".env.backup.local"

    calistir(
        "backup_local.py",
        "--db",
        str(db_path),
        "--data-root",
        str(data_root),
        "--output",
        str(backup),
        "--env-file",
        str(env_file),
        "--init-env",
    )

    content = env_file.read_text(encoding="utf-8")
    assert content.startswith("AKILLI_KASA_BACKUP_PASSPHRASE=")
    assert len(content.partition("=")[2].strip()) == 64
    assert os.stat(env_file).st_mode & 0o777 == 0o600
    assert backup.is_file()
    calistir(
        "restore_local.py",
        "--backup",
        str(backup),
        "--destination",
        str(restore),
        "--env-file",
        str(env_file),
    )
    assert (restore / "veriler" / "akilli_kasa.db").is_file()
