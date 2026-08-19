import uuid
from datetime import UTC, datetime, timedelta

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.db.session import engine_olustur
from akilli_kasa.guvenlik.access import AccessKimligi
from akilli_kasa.guvenlik.bootstrap import (
    SahipKimligiGirdisi,
    sahip_kimligini_bagla,
    yerel_sahip_kullanicisini_olustur,
)
from akilli_kasa.guvenlik.yetkilendirme import (
    kullanici_baglamini_bul,
    yerel_kullanici_baglamini_bul,
)
from akilli_kasa.kimlik.models import DenetimOlayi, Kisi, Kullanici
from akilli_kasa.personel.models import Personel


def test_sahip_kimligi_idempotent_baglanir_ve_tum_yetkileri_alir(tmp_path, monkeypatch) -> None:
    db_url = f"sqlite:///{tmp_path / 'kimlik-bootstrap.db'}"
    monkeypatch.setenv("AKILLI_KASA_DB_URL", db_url)
    from akilli_kasa.config import ayarlari_al

    ayarlari_al.cache_clear()
    config = Config("alembic.ini")
    command.upgrade(config, "head")
    engine = engine_olustur(db_url)
    try:
        zaman = datetime(2026, 8, 19, 12, 0, tzinfo=UTC)
        with Session(engine) as session, session.begin():
            migration = session.scalar(
                select(Kullanici).where(Kullanici.kullanici_adi == "migration")
            )
            assert migration is not None
            kisi = Kisi(
                ad="Ornek",
                soyad="Kullanici",
                uuid=uuid.uuid4(),
                olusturan_kullanici_id=migration.id,
                versiyon_no=1,
            )
            session.add(kisi)
            session.flush()
            kisi_uuid = kisi.uuid

        girdi = SahipKimligiGirdisi(
            kisi_uuid=kisi_uuid,
            kullanici_adi="ornek-sahip",
            gorunen_ad="Ornek Sahip",
            issuer="https://example.cloudflareaccess.com/",
            subject="subject-ornek",
            audience="audience",
            e_posta="ornek@example.test",
            baglanma_zamani=zaman,
        )
        with Session(engine) as session, session.begin():
            assert sahip_kimligini_bagla(session, girdi) == {
                "kullanici": 1,
                "kimlik_bagi": 1,
                "rol": 1,
                "denetim": 1,
            }
        with Session(engine) as session, session.begin():
            assert sahip_kimligini_bagla(session, girdi) == {
                "kullanici": 0,
                "kimlik_bagi": 0,
                "rol": 0,
                "denetim": 0,
            }
            baglam = kullanici_baglamini_bul(
                session,
                AccessKimligi(
                    issuer="https://example.cloudflareaccess.com",
                    subject="subject-ornek",
                    audience="audience",
                    e_posta=None,
                ),
                simdi=zaman + timedelta(seconds=1),
            )
            assert len(baglam.yetkiler) == 15
            assert session.scalar(select(func.count()).select_from(DenetimOlayi)) == 1
    finally:
        engine.dispose()
        command.downgrade(config, "base")
        ayarlari_al.cache_clear()


def test_yerel_sahip_personel_kisisine_idempotent_baglanir(tmp_path, monkeypatch) -> None:
    db_url = f"sqlite:///{tmp_path / 'yerel-kimlik.db'}"
    monkeypatch.setenv("AKILLI_KASA_DB_URL", db_url)
    from akilli_kasa.config import ayarlari_al

    ayarlari_al.cache_clear()
    config = Config("alembic.ini")
    command.upgrade(config, "head")
    engine = engine_olustur(db_url)
    try:
        zaman = datetime(2026, 8, 19, 13, 0, tzinfo=UTC)
        with Session(engine) as session:
            with pytest.raises(ValueError, match="tam olarak bir personel"):
                yerel_sahip_kullanicisini_olustur(
                    session,
                    kullanici_adi="local-owner",
                    gorunen_ad="Yerel Kasa Sahibi",
                    olay_zamani=zaman,
                )
            with pytest.raises(ValueError, match="bulunamadi"):
                yerel_kullanici_baglamini_bul(session, "local-owner")
        with Session(engine) as session, session.begin():
            migration = session.scalar(
                select(Kullanici).where(Kullanici.kullanici_adi == "migration")
            )
            assert migration is not None
            kisi = Kisi(
                ad="Yerel",
                soyad="Sahip",
                uuid=uuid.uuid4(),
                olusturan_kullanici_id=migration.id,
                versiyon_no=1,
            )
            session.add(kisi)
            session.flush()
            session.add(
                Personel(
                    kisi_id=kisi.id,
                    personel_kodu=None,
                    durum="AKTIF",
                    ilk_ise_giris_tarihi=None,
                    son_isten_ayrilis_tarihi=None,
                    aciklama=None,
                    olusturan_kullanici_id=migration.id,
                    versiyon_no=1,
                )
            )

        with Session(engine) as session, session.begin():
            first = yerel_sahip_kullanicisini_olustur(
                session,
                kullanici_adi="local-owner",
                gorunen_ad="Yerel Kasa Sahibi",
                olay_zamani=zaman,
            )
            first_id = first.id
        with Session(engine) as session, session.begin():
            second = yerel_sahip_kullanicisini_olustur(
                session,
                kullanici_adi="local-owner",
                gorunen_ad="Yerel Kasa Sahibi",
                olay_zamani=zaman,
            )
            assert second.id == first_id
            assert yerel_kullanici_baglamini_bul(session, "local-owner").kullanici_id == first_id
            assert session.scalar(select(func.count()).select_from(DenetimOlayi)) == 1
    finally:
        engine.dispose()
        command.downgrade(config, "base")
        ayarlari_al.cache_clear()
