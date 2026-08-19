from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from akilli_kasa.db import hedef_modeller  # noqa: F401
from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.domain.models import Islem, YanHakCuzdani, YanHakHareketi
from akilli_kasa.gecis.yan_hak import YanHakAktarimHatasi, transfer_benefits, verify_benefits


def test_yan_hak_aktarimi_atomic_idempotent_ve_islem_uuid_bagli(tmp_path: Path) -> None:
    source_engine = engine_olustur(f"sqlite:///{tmp_path / 'source.db'}")
    target_engine = engine_olustur(f"sqlite:///{tmp_path / 'target.db'}")
    Base.metadata.create_all(source_engine)
    Base.metadata.create_all(target_engine)
    try:
        with Session(source_engine) as source:
            transaction = Islem(
                tur="GIDER",
                islem_zamani=datetime(2026, 3, 1),
                tutar=Decimal("50.00"),
                para_birimi="TRY",
                aciklama="Sentetik yemek",
                raporlama_disi=True,
            )
            wallet = YanHakCuzdani(
                ad="OrnekCard",
                saglayici="Ornek Saglayici",
                referans_sonu="1234",
                bakiye=Decimal("100.00"),
                bakiye_tarihi=datetime(2026, 3, 2),
            )
            source.add_all([transaction, wallet])
            source.flush()
            source.add(
                YanHakHareketi(
                    cuzdan_id=wallet.id,
                    islem_zamani=datetime(2026, 3, 1),
                    tur="SATIS",
                    tutar=Decimal("50.00"),
                    para_birimi="TRY",
                    isyeri="Ornek Isyeri",
                    aciklama="Sentetik satis",
                    parmak_izi="a" * 64,
                    kaynak_sha256="b" * 64,
                    eslesen_islem_id=transaction.id,
                )
            )
            source.commit()
            transaction_uuid = transaction.uuid
        with Session(target_engine) as target:
            target.add(
                Islem(
                    tur="GIDER",
                    islem_zamani=datetime(2026, 3, 1),
                    tutar=Decimal("50.00"),
                    para_birimi="TRY",
                    aciklama="Sentetik yemek",
                    raporlama_disi=True,
                    uuid=transaction_uuid,
                )
            )
            target.commit()

        with Session(source_engine) as source, Session(target_engine) as target:
            with pytest.raises(YanHakAktarimHatasi):
                transfer_benefits(source, target, fail_after=1)
            target.rollback()
        with Session(target_engine) as target:
            assert target.scalar(select(YanHakCuzdani.id)) is None

        with Session(source_engine) as source, Session(target_engine) as target:
            first = transfer_benefits(source, target)
            target.commit()
            assert first.cuzdan_sayisi == 1
            assert first.hareket_sayisi == 1
            assert first.eslesmis_hareket_sayisi == 1
            assert first.canonical_islem_degismedi is True
            assert first.api_mutabakati is True

        with Session(source_engine) as source, Session(target_engine) as target:
            second = transfer_benefits(source, target)
            target.commit()
            assert second.eklenen_cuzdan_sayisi == 0
            assert second.eklenen_hareket_sayisi == 0
            assert verify_benefits(source, target).api_mutabakati is True
    finally:
        source_engine.dispose()
        target_engine.dispose()
