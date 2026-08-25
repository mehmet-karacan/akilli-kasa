"""V2 Alembic ortami.

Yalniz PostgreSQL hedefler; `render_as_batch` (SQLite uyumu) KULLANILMAZ.
Baglanti dizesi `AKILLI_KASA_V2_MIGRATION_DB_URL` degiskeninden okunur;
runtime uygulama rolu migration calistirmaz (G1.17).
"""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from akilli_kasa.v2 import metadata  # noqa: F401
from akilli_kasa.v2.temel import Base
from akilli_kasa.v2.yapilandirma import v2_ayarlarini_al

config = context.config
if not config.get_main_option("sqlalchemy.url", ""):
    config.set_main_option("sqlalchemy.url", v2_ayarlarini_al().migration_baglantisi())
if config.config_file_name:
    fileConfig(config.config_file_name)
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        if connection.dialect.name != "postgresql":
            raise RuntimeError("V2 migration yalniz PostgreSQL uzerinde calisir")
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
