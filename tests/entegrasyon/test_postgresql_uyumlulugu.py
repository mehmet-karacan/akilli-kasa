import os
import uuid

import pytest
from sqlalchemy import inspect, text

from akilli_kasa.db import hedef_modeller  # noqa: F401
from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.domain import models  # noqa: F401

POSTGRESQL_TEST_URL = os.getenv("AKILLI_KASA_TEST_POSTGRES_URL")
pytestmark = pytest.mark.skipif(
    not POSTGRESQL_TEST_URL,
    reason="AKILLI_KASA_TEST_POSTGRES_URL ile gecici PostgreSQL testi etkinlestirilmedi",
)


def test_postgresql_bos_sema_model_sozlesmesini_kurabilir() -> None:
    assert POSTGRESQL_TEST_URL is not None
    engine = engine_olustur(POSTGRESQL_TEST_URL)
    sema = f"akilli_kasa_test_{uuid.uuid4().hex}"
    try:
        with engine.begin() as connection:
            connection.execute(text(f'CREATE SCHEMA "{sema}"'))
            try:
                connection.execute(text(f'SET LOCAL search_path TO "{sema}"'))
                Base.metadata.create_all(connection)
                inspector = inspect(connection)
                assert set(inspector.get_table_names()) == set(Base.metadata.tables)

                islem = {x["name"]: x for x in inspector.get_columns("islem")}
                assert islem["tutar"]["type"].precision == 18
                assert islem["tutar"]["type"].scale == 2
                assert islem["islem_zamani"]["type"].timezone is True
            finally:
                connection.execute(text(f'DROP SCHEMA "{sema}" CASCADE'))
    finally:
        engine.dispose()
