import os
import socket
import subprocess
import sys
from pathlib import Path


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
