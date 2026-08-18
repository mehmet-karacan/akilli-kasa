#!/usr/bin/env python3
"""Yerel PostgreSQL pilot ortamini secret sizdirmadan yonet."""

from __future__ import annotations

import argparse
import os
import secrets
import socket
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote_plus

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ENV = ROOT / ".env.postgres.local"
COMPOSE_FILE = ROOT / "compose.postgres.local.yml"
REQUIRED_KEYS = {
    "POSTGRES_USER",
    "POSTGRES_PASSWORD",
    "POSTGRES_DB",
    "POSTGRES_TEST_DB",
    "AKILLI_KASA_POSTGRES_PORT",
    "AKILLI_KASA_DB_URL",
    "AKILLI_KASA_TEST_POSTGRES_URL",
}


def _read_env(path: Path) -> dict[str, str]:
    if not path.is_file():
        raise SystemExit(f"Yerel env dosyasi bulunamadi: {path}")
    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, value = line.partition("=")
        if not separator or not key:
            raise SystemExit(f"Gecersiz env satiri: {key or '<bos>'}")
        values[key] = value
    missing = sorted(REQUIRED_KEYS - values.keys())
    if missing:
        raise SystemExit(f"Eksik env anahtarlari: {', '.join(missing)}")
    return values


def _init_env(path: Path) -> None:
    if path.exists():
        print(f"Mevcut env korundu: {path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    password = secrets.token_hex(32)
    user = "akilli_kasa"
    pilot_db = "akilli_kasa_pilot"
    test_db = "akilli_kasa_contract_test"
    port = "55432"
    encoded_password = quote_plus(password)
    base_url = f"postgresql+psycopg://{user}:{encoded_password}@127.0.0.1:{port}"
    content = "\n".join(
        (
            f"POSTGRES_USER={user}",
            f"POSTGRES_PASSWORD={password}",
            f"POSTGRES_DB={pilot_db}",
            f"POSTGRES_TEST_DB={test_db}",
            f"AKILLI_KASA_POSTGRES_PORT={port}",
            "",
            "AKILLI_KASA_CALISMA_PROFILI=cloud",
            f"AKILLI_KASA_DB_URL={base_url}/{pilot_db}",
            f"AKILLI_KASA_TEST_POSTGRES_URL={base_url}/{test_db}",
            "",
        )
    )
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as env_file:
        env_file.write(content)
    print(f"Git disi env olusturuldu: {path}")


def _port_available(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def _set_port(path: Path, values: dict[str, str], port: int) -> None:
    if not 1024 <= port <= 65535:
        raise SystemExit("Yerel PostgreSQL portu 1024-65535 araliginda olmalidir")
    if not _port_available(port):
        raise SystemExit(f"127.0.0.1:{port} baska bir surec tarafindan kullaniliyor")

    old_port = values["AKILLI_KASA_POSTGRES_PORT"]
    old_host = f"@127.0.0.1:{old_port}/"
    new_host = f"@127.0.0.1:{port}/"
    lines: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("AKILLI_KASA_POSTGRES_PORT="):
            line = f"AKILLI_KASA_POSTGRES_PORT={port}"
        elif line.startswith(("AKILLI_KASA_DB_URL=", "AKILLI_KASA_TEST_POSTGRES_URL=")):
            if old_host not in line:
                raise SystemExit("Env veritabani URL'si beklenen yerel host biciminde degil")
            line = line.replace(old_host, new_host, 1)
        lines.append(line)

    temporary_path = path.with_suffix(f"{path.suffix}.tmp")
    descriptor = os.open(
        temporary_path,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL,
        0o600,
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as env_file:
            env_file.write("\n".join(lines) + "\n")
        os.replace(temporary_path, path)
    except BaseException:
        temporary_path.unlink(missing_ok=True)
        raise
    print(f"Yerel PostgreSQL portu guncellendi: {port}")


def _compose_command(env_path: Path, *args: str) -> None:
    subprocess.run(
        [
            "docker",
            "compose",
            "--env-file",
            str(env_path),
            "--file",
            str(COMPOSE_FILE),
            *args,
        ],
        cwd=ROOT,
        check=True,
    )


def _process_env(values: dict[str, str], *, test_db: bool = False) -> dict[str, str]:
    env = os.environ.copy()
    env["AKILLI_KASA_CALISMA_PROFILI"] = "cloud"
    env["AKILLI_KASA_DB_URL"] = (
        values["AKILLI_KASA_TEST_POSTGRES_URL"] if test_db else values["AKILLI_KASA_DB_URL"]
    )
    env["AKILLI_KASA_TEST_POSTGRES_URL"] = values["AKILLI_KASA_TEST_POSTGRES_URL"]
    return env


def _migrate(values: dict[str, str], *, test_db: bool = False) -> None:
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=ROOT,
        env=_process_env(values, test_db=test_db),
        check=True,
    )


def _contract_tests(values: dict[str, str]) -> None:
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "tests/entegrasyon/test_postgresql_uyumlulugu.py",
            "tests/entegrasyon/test_migrations.py::test_postgresql_migration_upgrade_downgrade",
        ],
        cwd=ROOT,
        env=_process_env(values, test_db=True),
        check=True,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path, default=DEFAULT_ENV)
    parser.add_argument("--port", type=int)
    parser.add_argument(
        "command",
        choices=(
            "init-env",
            "set-port",
            "up",
            "down",
            "status",
            "migrate",
            "test",
            "setup",
        ),
    )
    args = parser.parse_args()
    env_path = args.env_file.resolve()

    if args.command in {"init-env", "setup"}:
        _init_env(env_path)
    values = _read_env(env_path)

    if args.command == "set-port":
        if args.port is None:
            raise SystemExit("set-port komutu --port degeri gerektirir")
        _set_port(env_path, values, args.port)
        return 0

    if args.command in {"up", "setup"}:
        _compose_command(env_path, "up", "--detach", "--wait")
    if args.command == "down":
        _compose_command(env_path, "down")
    elif args.command == "status":
        _compose_command(env_path, "ps")
    elif args.command == "migrate":
        _migrate(values)
    elif args.command == "test":
        _contract_tests(values)
    elif args.command == "setup":
        _migrate(values)
        _contract_tests(values)
        print("Yerel PostgreSQL pilot ortami hazir ve kontrat testleri basarili.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except subprocess.CalledProcessError as error:
        print(f"Alt komut basarisiz oldu (cikis kodu: {error.returncode}).", file=sys.stderr)
        raise SystemExit(error.returncode) from None
