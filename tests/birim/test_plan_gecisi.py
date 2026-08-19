from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from akilli_kasa.db import hedef_modeller  # noqa: F401
from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.domain.models import Kategori, PlanKalemi
from akilli_kasa.gecis.kategori_mutabakat import _category_uuid
from akilli_kasa.gecis.plan import PlanAktarimHatasi, transfer_plans, verify_plans
from akilli_kasa.kimlik.models import Kullanici
from akilli_kasa.mutabakat_hedef.models import KategoriTanimi


def _empty_report_view(session: Session) -> None:
    session.execute(
        text(
            "CREATE VIEW rapor_kategori_ozeti_v AS "
            "SELECT 0 AS yil, 0 AS ay, 'GIDER' AS tur, 0 AS kategori_tanimi_id, "
            "'' AS kategori_adi, 0 AS tutar, 0 AS islem_sayisi WHERE 0=1"
        )
    )


def test_plan_aktarimi_atomic_idempotent_ve_api_mutabik(tmp_path: Path) -> None:
    source_engine = engine_olustur(f"sqlite:///{tmp_path / 'source.db'}")
    target_engine = engine_olustur(f"sqlite:///{tmp_path / 'target.db'}")
    Base.metadata.create_all(source_engine)
    Base.metadata.create_all(target_engine)
    try:
        with Session(source_engine) as source:
            category = Kategori(ad="Sentetik Plan", tur="GIDER", sira=1, aktif=True)
            source.add(category)
            source.flush()
            source.add_all(
                [
                    PlanKalemi(
                        ad="Sentetik Plan",
                        donem="2026-08",
                        hedef_tutar=Decimal("100.00"),
                        para_birimi="TRY",
                        kategori_id=category.id,
                        olusturulma_zamani=datetime(2026, 1, 1),
                    ),
                    PlanKalemi(
                        ad="Kategorisiz Plan",
                        donem="2026-09",
                        hedef_tutar=Decimal("50.00"),
                        para_birimi="TRY",
                        kategori_id=None,
                        olusturulma_zamani=datetime(2026, 1, 2),
                    ),
                ]
            )
            _empty_report_view(source)
            source.commit()
            category_id = category.id
        with Session(target_engine) as target:
            migration = Kullanici(
                id=100,
                kullanici_adi="migration",
                gorunen_ad="Migration",
                kullanici_turu="SISTEM",
                durum="AKTIF",
                olusturan_kullanici_id=100,
            )
            target.add(migration)
            target.flush()
            target.add(
                KategoriTanimi(
                    kategori_kodu="GIDER_SENTETIK",
                    tur="GIDER",
                    ad="Sentetik Plan",
                    sira_no=1,
                    aktif_mi=True,
                    uuid=_category_uuid(category_id),
                    olusturan_kullanici_id=migration.id,
                    versiyon_no=1,
                )
            )
            _empty_report_view(target)
            target.commit()

        with Session(source_engine) as source, Session(target_engine) as target:
            with pytest.raises(PlanAktarimHatasi, match="hata enjeksiyonunda"):
                transfer_plans(source, target, fail_after=1)
            target.rollback()
        with Session(target_engine) as target:
            assert target.scalar(select(PlanKalemi.id)) is None

        with Session(source_engine) as source, Session(target_engine) as target:
            first = transfer_plans(source, target)
            target.commit()
            assert first.plan_sayisi == 2
            assert first.eklenen_plan_sayisi == 2
            assert first.api_mutabakati is True
        with Session(source_engine) as source, Session(target_engine) as target:
            second = transfer_plans(source, target)
            target.commit()
            assert second.eklenen_plan_sayisi == 0
            assert verify_plans(source, target).api_mutabakati is True
    finally:
        source_engine.dispose()
        target_engine.dispose()


def test_plan_aktarimi_eksik_kategori_ve_fazla_hedefi_reddeder(tmp_path: Path) -> None:
    source_engine = engine_olustur(f"sqlite:///{tmp_path / 'missing-source.db'}")
    target_engine = engine_olustur(f"sqlite:///{tmp_path / 'missing-target.db'}")
    Base.metadata.create_all(source_engine)
    Base.metadata.create_all(target_engine)
    try:
        with Session(source_engine) as source:
            category = Kategori(ad="Eksik", tur="GIDER", sira=1, aktif=True)
            source.add(category)
            source.flush()
            source.add(
                PlanKalemi(
                    ad="Eksik",
                    donem="2026-08",
                    hedef_tutar=Decimal("1.00"),
                    kategori_id=category.id,
                )
            )
            _empty_report_view(source)
            source.commit()
        with Session(target_engine) as target:
            target.add(
                Kullanici(
                    id=100,
                    kullanici_adi="migration",
                    gorunen_ad="Migration",
                    kullanici_turu="SISTEM",
                    durum="AKTIF",
                    olusturan_kullanici_id=100,
                )
            )
            _empty_report_view(target)
            target.commit()
        with Session(source_engine) as source, Session(target_engine) as target:
            with pytest.raises(PlanAktarimHatasi, match="kategorisi bulunamadi"):
                transfer_plans(source, target)
    finally:
        source_engine.dispose()
        target_engine.dispose()
