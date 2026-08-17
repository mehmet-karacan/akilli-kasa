import os

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.engine import make_url


def test_migration_upgrade_downgrade(tmp_path, monkeypatch) -> None:
    db_url = f"sqlite:///{tmp_path / 'migration.db'}"
    monkeypatch.setenv("AKILLI_KASA_DB_URL", db_url)
    from akilli_kasa.config import ayarlari_al

    ayarlari_al.cache_clear()
    config = Config("alembic.ini")
    command.upgrade(config, "head")
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    ayarlari_al.cache_clear()


def test_postgresql_migration_upgrade_downgrade(monkeypatch) -> None:
    db_url = os.getenv("AKILLI_KASA_TEST_POSTGRES_URL")
    if not db_url:
        pytest.skip("Gecici PostgreSQL migration testi etkinlestirilmedi")
    if not (make_url(db_url).database or "").endswith("_test"):
        pytest.fail("PostgreSQL migration testi yalniz _test son ekli DB'de calisir")

    monkeypatch.setenv("AKILLI_KASA_CALISMA_PROFILI", "cloud")
    monkeypatch.setenv("AKILLI_KASA_DB_URL", db_url)
    from akilli_kasa.config import ayarlari_al

    ayarlari_al.cache_clear()
    config = Config("alembic.ini")
    try:
        command.upgrade(config, "head")
        command.downgrade(config, "base")
        command.upgrade(config, "head")
    finally:
        command.downgrade(config, "base")
        ayarlari_al.cache_clear()
