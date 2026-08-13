from collections.abc import Generator

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from akilli_kasa.config import ayarlari_al


def engine_olustur(db_url: str) -> Engine:
    """DB URL icin senkron engine olustur ve SQLite FK zorlamasini etkinlestir."""

    connect_args = {"check_same_thread": False} if db_url.startswith("sqlite") else {}
    engine = create_engine(db_url, connect_args=connect_args)
    if db_url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def sqlite_fk_ac(dbapi_connection: object, _connection_record: object) -> None:
            cursor = dbapi_connection.cursor()  # type: ignore[attr-defined]
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


engine = engine_olustur(ayarlari_al().db_url)
SessionFactory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def db_oturumu() -> Generator[Session, None, None]:
    """API istekleri icin commit/rollback sinirli session sagla."""

    session = SessionFactory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
