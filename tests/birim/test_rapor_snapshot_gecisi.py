import uuid
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.db import hedef_modeller  # noqa: F401
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.domain.models import BorcKalemi, Islem, Kategori, KaynakDosya
from akilli_kasa.gecis.rapor_snapshot import (
    RaporSnapshotAktarimHatasi,
    transfer_report_snapshot,
    verify_report_snapshot,
)
from akilli_kasa.kimlik.models import Kullanici
from akilli_kasa.kurum.models import Kurum
from akilli_kasa.mutabakat_hedef.models import IslemKategoriAtamasi, KategoriTanimi
from akilli_kasa.rapor_hedef.models import BorcGoruntusu, BorcGoruntusuKalemi


def _migrate(path: Path, monkeypatch) -> None:
    monkeypatch.setenv("AKILLI_KASA_DB_URL", f"sqlite:///{path}")
    from akilli_kasa.config import ayarlari_al

    ayarlari_al.cache_clear()
    command.upgrade(Config("alembic.ini"), "head")
    ayarlari_al.cache_clear()


def _seed_source(session: Session) -> tuple[uuid.UUID, uuid.UUID]:
    source_file_uuid = uuid.uuid4()
    source_file = KaynakDosya(
        sha256="b2" * 32,
        orijinal_ad="sentetik-borc.pdf",
        saklanan_yol="sentetik-borc.pdf",
        kaynak_turu="TEST",
        mime_turu="application/pdf",
        boyut_bayt=1,
        durum="ISLENDI",
        uuid=source_file_uuid,
    )
    category = Kategori(ad="Sentetik gider", ust_kategori_id=None, tur="GIDER", sira=1)
    session.add_all([source_file, category])
    session.flush()
    transaction_uuid = uuid.uuid4()
    session.add(
        Islem(
            tur="GIDER",
            durum="ONAYLANDI",
            islem_zamani=datetime(2026, 2, 1, tzinfo=UTC),
            tutar=Decimal("10.00"),
            para_birimi="TRY",
            aciklama="Sentetik gider",
            kategori_id=category.id,
            raporlama_disi=False,
            uuid=transaction_uuid,
        )
    )
    session.add(
        BorcKalemi(
            kaynak_dosya_id=source_file.id,
            banka="Test Bank",
            tur="KREDI_KARTI",
            tutar=Decimal("100.00"),
            para_birimi="TRY",
            durum_tarihi=datetime(2026, 2, 2, tzinfo=UTC),
            aciklama="Sentetik kart borcu",
            aktif=True,
        )
    )
    session.commit()
    return source_file_uuid, transaction_uuid


def _seed_target(
    session: Session, source_file_uuid: uuid.UUID, transaction_uuid: uuid.UUID
) -> None:
    migration = Kullanici(
        id=100,
        kullanici_adi="migration",
        gorunen_ad="Migration",
        kullanici_turu="SISTEM",
        durum="AKTIF",
        uuid=uuid.uuid4(),
        olusturan_kullanici_id=100,
    )
    session.add(migration)
    session.flush()
    institution = Kurum(
        kurum_kodu="TEST_BANK",
        kurum_turu="BANKA",
        durum="AKTIF",
        hukuki_unvan=None,
        kisa_ad="Test Bank",
        ulke_kodu="TR",
        swift_bic=None,
        aciklama=None,
        uuid=uuid.uuid4(),
        olusturan_kullanici_id=migration.id,
        versiyon_no=1,
    )
    source_file = KaynakDosya(
        sha256="b2" * 32,
        orijinal_ad="sentetik-borc.pdf",
        saklanan_yol="sentetik-borc.pdf",
        kaynak_turu="TEST",
        mime_turu="application/pdf",
        boyut_bayt=1,
        durum="ISLENDI",
        uuid=source_file_uuid,
    )
    category = KategoriTanimi(
        ust_kategori_id=None,
        kategori_kodu="TEST_GIDER",
        tur="GIDER",
        ad="Sentetik gider",
        sira_no=1,
        aktif_mi=True,
        uuid=uuid.uuid4(),
        olusturan_kullanici_id=migration.id,
        versiyon_no=1,
    )
    session.add_all([institution, source_file, category])
    session.flush()
    transaction = Islem(
        tur="GIDER",
        durum="ONAYLANDI",
        islem_zamani=datetime(2026, 2, 1, tzinfo=UTC),
        tutar=Decimal("10.00"),
        para_birimi="TRY",
        aciklama="Sentetik gider",
        raporlama_disi=False,
        uuid=transaction_uuid,
    )
    session.add(transaction)
    session.flush()
    session.add(
        IslemKategoriAtamasi(
            islem_id=transaction.id,
            kategori_tanimi_id=category.id,
            onceki_atama_id=None,
            kaynak_kayit_id=None,
            atama_turu="LEGACY_GECIS",
            guven_skoru=Decimal("100.00"),
            gerekce="Sentetik test atamasi",
            durum="GECERLI",
            uuid=uuid.uuid4(),
            olusturan_kullanici_id=migration.id,
        )
    )
    session.commit()


def test_rapor_snapshot_atomic_idempotent_ve_golge_okuma(tmp_path: Path, monkeypatch) -> None:
    source_path = tmp_path / "source.db"
    target_path = tmp_path / "target.db"
    _migrate(source_path, monkeypatch)
    _migrate(target_path, monkeypatch)
    source_engine = engine_olustur(f"sqlite:///{source_path}")
    target_engine = engine_olustur(f"sqlite:///{target_path}")
    try:
        with Session(source_engine) as source:
            source_file_uuid, transaction_uuid = _seed_source(source)
        with Session(target_engine) as target:
            _seed_target(target, source_file_uuid, transaction_uuid)

        with Session(source_engine) as source, Session(target_engine) as target:
            with pytest.raises(RaporSnapshotAktarimHatasi):
                transfer_report_snapshot(source, target, fail_after=1)
            target.rollback()
        with Session(target_engine) as target:
            assert target.scalar(select(func.count()).select_from(BorcGoruntusu)) == 0

        with Session(source_engine) as source, Session(target_engine) as target:
            first = transfer_report_snapshot(source, target)
            target.commit()
            assert first.borc_goruntusu_sayisi == 1
            assert first.borc_kalemi_sayisi == 1
            assert first.finans_mutabakati is True
            assert first.kategori_mutabakati is True
            assert first.aylik_mutabakat is True
            assert first.borc_mutabakati is True
        with Session(target_engine) as target:
            assert target.scalar(select(func.count()).select_from(BorcGoruntusuKalemi)) == 1

        with Session(source_engine) as source, Session(target_engine) as target:
            second = transfer_report_snapshot(source, target)
            target.commit()
            assert sum(second.eklenen.values()) == 0
            assert verify_report_snapshot(source, target).view_sayisi == 5
    finally:
        source_engine.dispose()
        target_engine.dispose()
