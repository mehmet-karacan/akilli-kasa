from alembic import command
from alembic.config import Config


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
