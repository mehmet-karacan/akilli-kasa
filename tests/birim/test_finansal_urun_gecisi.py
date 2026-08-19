import uuid
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.db import hedef_modeller  # noqa: F401
from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.domain.models import Hesap
from akilli_kasa.finansal_urun.models import (
    FinansalUrun,
    FinansalUrunReferansi,
    FinansalUrunSahibi,
)
from akilli_kasa.gecis.finansal_urun import (
    FinansalUrunAktarimHatasi,
    FinansalUrunEslemesi,
    transfer_financial_products,
    verify_financial_products,
)
from akilli_kasa.kimlik.models import Kisi, Kullanici
from akilli_kasa.kurum.models import Kurum


def _target_scope(session: Session) -> tuple[Kisi, list[Kurum]]:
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
    person = Kisi(
        ad="Ornek",
        ikinci_ad=None,
        soyad="Kisi",
        tercih_edilen_ad=None,
        dogum_tarihi=None,
        aciklama=None,
        uuid=uuid.uuid4(),
        olusturan_kullanici_id=migration.id,
        versiyon_no=1,
    )
    banks = [
        Kurum(
            kurum_kodu=f"BANKA_{index}",
            kurum_turu="BANKA",
            durum="AKTIF",
            hukuki_unvan=None,
            kisa_ad=f"Banka {index}",
            ulke_kodu="TR",
            swift_bic=None,
            aciklama=None,
            uuid=uuid.uuid4(),
            olusturan_kullanici_id=migration.id,
            versiyon_no=1,
        )
        for index in (1, 2)
    ]
    session.add_all([person, *banks])
    session.commit()
    return person, banks


def test_finansal_urun_aktarimi_atomic_idempotent_ve_maskeli(tmp_path: Path) -> None:
    source_engine = engine_olustur(f"sqlite:///{tmp_path / 'source.db'}")
    target_engine = engine_olustur(f"sqlite:///{tmp_path / 'target.db'}")
    Base.metadata.create_all(source_engine)
    Base.metadata.create_all(target_engine)
    try:
        with Session(source_engine) as source:
            source.add_all(
                [
                    Hesap(ad="Vadesiz hesap 1234", tur="banka", para_birimi="TRY"),
                    Hesap(
                        ad="Kredi karti 5678",
                        tur="kredi_karti",
                        para_birimi="TRY",
                        aciklama="Kapanis sonrasi arsivlenecek.",
                    ),
                    Hesap(ad="Gecis hesabi", tur="gecis", para_birimi="TRY"),
                ]
            )
            source.commit()
            account_ids = list(
                source.scalars(select(Hesap.id).where(Hesap.tur != "gecis").order_by(Hesap.id))
            )
        with Session(target_engine) as target:
            person, banks = _target_scope(target)
            mapping = FinansalUrunEslemesi(
                person.uuid,
                {account_ids[0]: banks[0].uuid, account_ids[1]: banks[1].uuid},
            )

        with Session(source_engine) as source, Session(target_engine) as target:
            with pytest.raises(FinansalUrunAktarimHatasi):
                transfer_financial_products(source, target, mapping, fail_after=1)
            target.rollback()
        with Session(target_engine) as target:
            assert target.scalar(select(func.count()).select_from(FinansalUrun)) == 0

        with Session(source_engine) as source, Session(target_engine) as target:
            first = transfer_financial_products(source, target, mapping)
            target.commit()
            assert first.hedef_sayisi == 2
            assert first.gecis_hesabi_sayisi == 1
            assert first.api_mutabakati is True
            assert first.canonical_islem_degismedi is True
            assert first.tam_referans_sayisi == 0
        with Session(target_engine) as target:
            assert target.scalar(select(func.count()).select_from(FinansalUrunSahibi)) == 2
            refs = list(target.scalars(select(FinansalUrunReferansi.referans_sonu)))
            assert refs == ["1234", "5678"]
            kart = target.scalar(select(FinansalUrun).where(FinansalUrun.ad == "Kredi karti 5678"))
            assert kart is not None
            assert kart.aciklama == "Kapanis sonrasi arsivlenecek."

        with Session(source_engine) as source, Session(target_engine) as target:
            second = transfer_financial_products(source, target, mapping)
            target.commit()
            assert sum(second.eklenen.values()) == 0
            assert verify_financial_products(source, target, mapping).hedef_sayisi == 2
    finally:
        source_engine.dispose()
        target_engine.dispose()
