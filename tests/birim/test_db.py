from unittest.mock import patch

import pytest
from sqlalchemy import Column, ForeignKey, Integer, Table, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur


def test_sqlite_foreign_key_zorlanir(tmp_path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'fk.db'}")
    parent = Table("test_parent", Base.metadata, Column("id", Integer, primary_key=True))
    child = Table(
        "test_child",
        Base.metadata,
        Column("id", Integer, primary_key=True),
        Column("parent_id", ForeignKey("test_parent.id"), nullable=False),
    )
    Base.metadata.create_all(engine, tables=[parent, child])
    with Session(engine) as session, pytest.raises(IntegrityError):
        session.execute(child.insert().values(id=1, parent_id=999))
        session.commit()
    Base.metadata.remove(child)
    Base.metadata.remove(parent)


def test_session_rollback(tmp_path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'rollback.db'}")
    with Session(engine) as session:
        session.execute(text("create table ornek (id integer primary key)"))
        session.commit()
        session.execute(text("insert into ornek values (1)"))
        session.rollback()
        assert session.scalar(text("select count(*) from ornek")) == 0


def test_postgresql_engine_sinirli_pool_ve_timeout_kullanir() -> None:
    with patch("akilli_kasa.db.session.create_engine") as create_engine:
        engine_olustur(
            "postgresql+psycopg://user:example_password@localhost/akilli_kasa",
            pool_boyutu=4,
            pool_tasma_siniri=2,
            pool_bekleme_saniyesi=7,
            baglanti_zaman_asimi_saniyesi=8,
            sorgu_zaman_asimi_ms=9_000,
        )

    create_engine.assert_called_once_with(
        "postgresql+psycopg://user:example_password@localhost/akilli_kasa",
        connect_args={
            "connect_timeout": 8,
            "options": "-c statement_timeout=9000",
            "application_name": "akilli-kasa",
        },
        pool_pre_ping=True,
        pool_size=4,
        max_overflow=2,
        pool_timeout=7,
    )


def test_desteklenmeyen_veritabani_reddedilir() -> None:
    with pytest.raises(ValueError, match="Yalniz SQLite veya PostgreSQL"):
        engine_olustur("mysql://localhost/akilli_kasa")
