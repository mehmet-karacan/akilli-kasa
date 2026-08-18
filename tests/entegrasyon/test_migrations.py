import os
import uuid

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError

from akilli_kasa.db.session import engine_olustur


def _postgresql_kurum_kisitlarini_dogrula(db_url: str) -> None:
    engine = engine_olustur(db_url)
    try:
        with engine.begin() as connection:
            bootstrap_id = connection.execute(
                text("SELECT id FROM kullanici WHERE kullanici_adi = 'system-bootstrap'")
            ).scalar_one()
            kurum_idleri: list[int] = []
            for sira in (1, 2):
                kurum_idleri.append(
                    connection.execute(
                        text(
                            "INSERT INTO kurum "
                            "(kurum_kodu, kurum_turu, durum, kisa_ad, uuid, "
                            "olusturan_kullanici_id, versiyon_no) VALUES "
                            "(:kod, 'BANKA', 'AKTIF', :ad, :uuid, :kullanici_id, 1) "
                            "RETURNING id"
                        ),
                        {
                            "kod": f"PG_ORNEK_{sira}",
                            "ad": f"PG Ornek {sira}",
                            "uuid": uuid.uuid4(),
                            "kullanici_id": bootstrap_id,
                        },
                    ).scalar_one()
                )
            birim_uuid = uuid.uuid4()
            ust_birim_id = connection.execute(
                text(
                    "INSERT INTO kurum_birimi "
                    "(kurum_id, birim_kodu, birim_turu, durum, ad, uuid, "
                    "olusturan_kullanici_id, versiyon_no) VALUES "
                    "(:kurum_id, '001', 'SUBE', 'AKTIF', 'PG Ornek Sube', :uuid, "
                    ":kullanici_id, 1) RETURNING id"
                ),
                {
                    "kurum_id": kurum_idleri[0],
                    "uuid": birim_uuid,
                    "kullanici_id": bootstrap_id,
                },
            ).scalar_one()

        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text("UPDATE kurum_birimi SET uuid = :yeni WHERE uuid = :eski"),
                {"yeni": uuid.uuid4(), "eski": birim_uuid},
            )

        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO kurum_birimi "
                    "(kurum_id, ust_kurum_birimi_id, birim_turu, durum, ad, uuid, "
                    "olusturan_kullanici_id, versiyon_no) VALUES "
                    "(:kurum_id, :ust_birim_id, 'SUBE', 'AKTIF', 'Gecersiz Alt Birim', "
                    ":uuid, :kullanici_id, 1)"
                ),
                {
                    "kurum_id": kurum_idleri[1],
                    "ust_birim_id": ust_birim_id,
                    "uuid": uuid.uuid4(),
                    "kullanici_id": bootstrap_id,
                },
            )
    finally:
        engine.dispose()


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
        _postgresql_kurum_kisitlarini_dogrula(db_url)
    finally:
        command.downgrade(config, "base")
        ayarlari_al.cache_clear()
