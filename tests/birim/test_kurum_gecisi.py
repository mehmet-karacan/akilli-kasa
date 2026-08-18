import uuid
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.db import hedef_modeller  # noqa: F401
from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.domain.models import (
    BorcKalemi,
    Bordro,
    Hesap,
    KaynakDosya,
    Kredi,
    YanHakCuzdani,
)
from akilli_kasa.gecis.kurum import (
    KurumAktarimHatasi,
    transfer_institutions,
    verify_institutions,
)
from akilli_kasa.kimlik.models import Kullanici
from akilli_kasa.kurum.models import Kurum


def _kaynak_verisi(session: Session) -> None:
    hesap = Hesap(ad="Ornek kredi", tur="kredi", para_birimi="TRY")
    kaynak = KaynakDosya(
        sha256="a" * 64,
        orijinal_ad="sentetik.pdf",
        saklanan_yol="sentetik.pdf",
        kaynak_turu="test",
        boyut_bayt=1,
        durum="ISLENDI",
    )
    session.add_all([hesap, kaynak])
    session.flush()
    session.add_all(
        [
            Bordro(
                donem="2026-01",
                isveren="Ornek Isveren",
                aylik_net_ucret=Decimal("1.00"),
                aylik_brut_ucret=Decimal("2.00"),
                kazanc_toplami=Decimal("2.00"),
                yasal_kesintiler=Decimal("1.00"),
                ek_kesintiler=Decimal("0.00"),
                toplam_odenen=Decimal("1.00"),
                kalemler={},
                kaynak_sha256="b" * 64,
            ),
            Kredi(
                hesap_id=hesap.id,
                banka="Ornek Banka",
                referans_sonu="0001",
                acilis_tarihi=datetime(2026, 1, 1, tzinfo=UTC),
                kredi_tutari=Decimal("10.00"),
                kalan_toplam_borc=Decimal("9.00"),
                faiz_orani=Decimal("1.0000"),
                toplam_taksit=2,
                odenen_taksit=1,
                kaynak_sha256="c" * 64,
            ),
            BorcKalemi(
                kaynak_dosya_id=kaynak.id,
                banka="ORNEK BANKA",
                tur="KREDI",
                tutar=Decimal("9.00"),
                durum_tarihi=datetime(2026, 1, 2, tzinfo=UTC),
            ),
            YanHakCuzdani(
                ad="Ornek Yan Hak",
                saglayici="Ornek Saglayici",
                referans_sonu="0002",
                aktif=True,
            ),
        ]
    )
    session.commit()


def _migration_kullanicisi(session: Session) -> None:
    session.add(
        Kullanici(
            id=100,
            kullanici_adi="migration",
            gorunen_ad="Migration",
            kullanici_turu="SISTEM",
            durum="AKTIF",
            uuid=uuid.uuid4(),
            olusturan_kullanici_id=100,
        )
    )
    session.commit()


def test_kurum_aktarimi_atomic_idempotent_ve_mutabakatli(tmp_path: Path) -> None:
    source_engine = engine_olustur(f"sqlite:///{tmp_path / 'source.db'}")
    target_engine = engine_olustur(f"sqlite:///{tmp_path / 'target.db'}")
    Base.metadata.create_all(source_engine)
    Base.metadata.create_all(target_engine)
    try:
        with Session(source_engine) as source:
            _kaynak_verisi(source)
        with Session(target_engine) as target:
            _migration_kullanicisi(target)

        with Session(source_engine) as source, Session(target_engine) as target:
            with pytest.raises(KurumAktarimHatasi):
                transfer_institutions(source, target, fail_after=1)
            target.rollback()
        with Session(target_engine) as target:
            assert target.scalar(select(func.count()).select_from(Kurum)) == 0

        with Session(source_engine) as source, Session(target_engine) as target:
            first = transfer_institutions(source, target)
            target.commit()
            assert first.eklenen == 3
            assert first.kaynak_kurum_sayisi == 3
            assert first.hedef_eslesen_kurum_sayisi == 3
            assert first.yetim_birim_fk_sayisi == 0
            assert first.cakisan_kod_sayisi == 0
            assert first.kaynak_tur_sayilari == {
                "BANKA": 1,
                "ISVEREN": 1,
                "YAN_HAK_SAGLAYICI": 1,
            }

        with Session(source_engine) as source, Session(target_engine) as target:
            second = transfer_institutions(source, target)
            target.commit()
            assert second.eklenen == 0
            verified = verify_institutions(source, target)
            assert verified.uuid_set_hashi == first.uuid_set_hashi
    finally:
        source_engine.dispose()
        target_engine.dispose()
