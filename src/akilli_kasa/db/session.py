from collections.abc import Generator

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from akilli_kasa.config import ayarlari_al


def engine_olustur(
    db_url: str,
    *,
    pool_boyutu: int = 5,
    pool_tasma_siniri: int = 5,
    pool_bekleme_saniyesi: int = 10,
    baglanti_zaman_asimi_saniyesi: int = 10,
    sorgu_zaman_asimi_ms: int = 15_000,
) -> Engine:
    """SQLite veya PostgreSQL icin sinirli ve guvenli senkron engine olustur."""

    backend = make_url(db_url).get_backend_name()
    if backend == "sqlite":
        engine = create_engine(db_url, connect_args={"check_same_thread": False})

        @event.listens_for(engine, "connect")
        def sqlite_fk_ac(dbapi_connection: object, _connection_record: object) -> None:
            cursor = dbapi_connection.cursor()  # type: ignore[attr-defined]
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        return engine

    if backend != "postgresql":
        raise ValueError("Yalniz SQLite veya PostgreSQL veritabani desteklenir")

    return create_engine(
        db_url,
        connect_args={
            "connect_timeout": baglanti_zaman_asimi_saniyesi,
            "options": f"-c statement_timeout={sorgu_zaman_asimi_ms}",
            "application_name": "akilli-kasa",
        },
        pool_pre_ping=True,
        pool_size=pool_boyutu,
        max_overflow=pool_tasma_siniri,
        pool_timeout=pool_bekleme_saniyesi,
    )


ayarlar = ayarlari_al()
engine = engine_olustur(
    ayarlar.db_url,
    pool_boyutu=ayarlar.db_pool_boyutu,
    pool_tasma_siniri=ayarlar.db_pool_tasma_siniri,
    pool_bekleme_saniyesi=ayarlar.db_pool_bekleme_saniyesi,
    baglanti_zaman_asimi_saniyesi=ayarlar.db_baglanti_zaman_asimi_saniyesi,
    sorgu_zaman_asimi_ms=ayarlar.db_sorgu_zaman_asimi_ms,
)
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
