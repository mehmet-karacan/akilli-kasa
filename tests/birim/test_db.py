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
