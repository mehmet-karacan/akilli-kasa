import uuid
from datetime import UTC, datetime, timedelta

from alembic import command
from alembic.config import Config
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.db.session import engine_olustur
from akilli_kasa.guvenlik.access import AccessKimligi
from akilli_kasa.guvenlik.bootstrap import SahipKimligiGirdisi, sahip_kimligini_bagla
from akilli_kasa.guvenlik.yetkilendirme import kullanici_baglamini_bul
from akilli_kasa.kimlik.models import DenetimOlayi, Kisi, Kullanici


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
