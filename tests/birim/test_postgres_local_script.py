import importlib.util
import os
import socket
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parents[2]
_SPEC = importlib.util.spec_from_file_location(
    "postgres_local_script", ROOT / "scripts" / "postgres_local.py"
)
assert _SPEC is not None and _SPEC.loader is not None
postgres_local = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(postgres_local)


def test_postgres_env_guvenli_uretilir_ve_uzerine_yazilmaz(tmp_path: Path) -> None:
    env_path = tmp_path / ".env.postgres.local"
    command = [
        sys.executable,
        "scripts/postgres_local.py",
        "--env-file",
        str(env_path),
        "init-env",
    ]

    first = subprocess.run(command, check=True, capture_output=True, text=True)
    first_content = env_path.read_text(encoding="utf-8")
    password_line = next(
        line for line in first_content.splitlines() if line.startswith("POSTGRES_PASSWORD=")
    )
    password = password_line.partition("=")[2]

    assert len(password) == 64
    assert password not in first.stdout
    assert os.stat(env_path).st_mode & 0o777 == 0o600
    assert "akilli_kasa_pilot" in first_content
    assert "akilli_kasa_contract_test" in first_content

    second = subprocess.run(command, check=True, capture_output=True, text=True)
    assert env_path.read_text(encoding="utf-8") == first_content
    assert "Mevcut env korundu" in second.stdout


def test_postgres_env_portu_secret_aciga_cikmadan_degistirilir(tmp_path: Path) -> None:
    env_path = tmp_path / ".env.postgres.local"
    base_command = [sys.executable, "scripts/postgres_local.py", "--env-file", str(env_path)]
    subprocess.run([*base_command, "init-env"], check=True, capture_output=True, text=True)
    before = env_path.read_text(encoding="utf-8")
    password = next(
        line.partition("=")[2]
        for line in before.splitlines()
        if line.startswith("POSTGRES_PASSWORD=")
    )

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        free_port = sock.getsockname()[1]

    changed = subprocess.run(
        [*base_command, "--port", str(free_port), "set-port"],
        check=True,
        capture_output=True,
        text=True,
    )
    after = env_path.read_text(encoding="utf-8")

    assert password not in changed.stdout
    assert f"AKILLI_KASA_POSTGRES_PORT={free_port}" in after
    assert f"@127.0.0.1:{free_port}/" in after
    assert "@127.0.0.1:55432/" not in after
    assert os.stat(env_path).st_mode & 0o777 == 0o600


def test_serve_calistirma_ortaminda_yalniz_app_url_kullanir(monkeypatch, capsys) -> None:
    values = {
        "AKILLI_KASA_DB_URL": (
            "postgresql+psycopg://akilli_kasa:pilot-parola@127.0.0.1:55432/akilli_kasa_pilot"
        ),
        "AKILLI_KASA_APP_DB_URL": (
            "postgresql+psycopg://akilli_kasa_app:app-parola@127.0.0.1:55432/akilli_kasa_pilot"
        ),
        "AKILLI_KASA_MIGRATION_DB_URL": (
            "postgresql+psycopg://akilli_kasa_migration:migration-parola"
            "@127.0.0.1:55432/akilli_kasa_pilot"
        ),
    }
    captured: dict[str, object] = {}
    monkeypatch.setenv("POSTGRES_PASSWORD", "yonetici-parolasi")
    monkeypatch.setenv("AKILLI_KASA_TEST_POSTGRES_URL", "test-url")
    monkeypatch.setenv("AKILLI_KASA_MIGRATION_DB_URL", "migration-url")
    monkeypatch.setenv("AKILLI_KASA_APP_DB_URL", "miras-app-url")
    monkeypatch.setenv("AKILLI_KASA_READONLY_DB_URL", "readonly-url")

    def sahte_exec(executable, command, env):
        captured["executable"] = executable
        captured["command"] = command
        captured["env"] = env

    monkeypatch.setattr(postgres_local.os, "execvpe", sahte_exec)
    monkeypatch.setattr(postgres_local.os, "chdir", lambda path: captured.update(cwd=path))

    postgres_local._serve(values, 8123)

    assert captured["command"] == [
        sys.executable,
        "-m",
        "uvicorn",
        "akilli_kasa.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        "8123",
        "--no-access-log",
    ]
    assert captured["executable"] == sys.executable
    assert captured["cwd"] == postgres_local.ROOT

    env = captured["env"]
    assert env["AKILLI_KASA_CALISMA_PROFILI"] == "postgres_pilot"
    assert env["AKILLI_KASA_DB_URL"] == values["AKILLI_KASA_APP_DB_URL"]
    assert env["AKILLI_KASA_DB_URL"] != values["AKILLI_KASA_MIGRATION_DB_URL"]
    assert "migration-parola" not in env["AKILLI_KASA_DB_URL"]
    for anahtar in (
        "POSTGRES_PASSWORD",
        "AKILLI_KASA_TEST_POSTGRES_URL",
        "AKILLI_KASA_MIGRATION_DB_URL",
        "AKILLI_KASA_APP_DB_URL",
        "AKILLI_KASA_READONLY_DB_URL",
    ):
        assert anahtar not in env

    stdout = capsys.readouterr().out
    assert "app-parola" not in stdout
    assert "migration-parola" not in stdout


def test_serve_app_port_pozitif_olmali(tmp_path: Path) -> None:
    env_path = tmp_path / ".env.postgres.local"
    base_command = [sys.executable, "scripts/postgres_local.py", "--env-file", str(env_path)]
    subprocess.run([*base_command, "init-env"], check=True, capture_output=True, text=True)

    result = subprocess.run(
        [*base_command, "--app-port", "0", "serve"],
        capture_output=True,
        text=True,
    )

    assert result.returncode != 0
    assert "pozitif" in result.stderr
