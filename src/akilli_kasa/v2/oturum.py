"""V2 engine ve session fabrikasi.

Legacy `akilli_kasa.db.session` modulunden bagimsizdir ve SQLite
dallanmasi ICERMEZ (karar K-01).
"""

from collections.abc import Generator

from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from akilli_kasa.v2.yapilandirma import V2Ayarlar, v2_ayarlarini_al


def v2_engine_olustur(db_url: str, ayarlar: V2Ayarlar | None = None) -> Engine:
    """Sinirli ve guvenli senkron PostgreSQL engine olustur."""

    if make_url(db_url).get_backend_name() != "postgresql":
        raise ValueError("V2 yalniz PostgreSQL veritabani kullanir")
    ayarlar = ayarlar or v2_ayarlarini_al()
    return create_engine(
        db_url,
        connect_args={
            "connect_timeout": ayarlar.db_baglanti_zaman_asimi_saniyesi,
            "options": f"-c statement_timeout={ayarlar.db_sorgu_zaman_asimi_ms}",
            "application_name": "akilli-kasa-v2",
        },
        pool_pre_ping=True,
        pool_size=ayarlar.db_pool_boyutu,
        max_overflow=ayarlar.db_pool_tasma_siniri,
        pool_timeout=ayarlar.db_pool_bekleme_saniyesi,
    )


def v2_oturum_fabrikasi(engine: Engine) -> sessionmaker[Session]:
    """Verilen engine icin session fabrikasi dondur."""

    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def v2_oturumu(engine: Engine) -> Generator[Session, None, None]:
    """Commit/rollback sinirli bir V2 oturumu sagla."""

    fabrika = v2_oturum_fabrikasi(engine)
    session = fabrika()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
