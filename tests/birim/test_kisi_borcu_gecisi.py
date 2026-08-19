import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.db import hedef_modeller  # noqa: F401
from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.domain.models import KaynakDosya
from akilli_kasa.gecis.kisi_borcu import (
    PilotAktarimHatasi,
    transfer_person_debts,
    verify_person_debts,
)
from akilli_kasa.kimlik.models import Kisi, Kullanici
from akilli_kasa.kisi_borcu.models import (
    DegerBirimi,
    KisiBorcIliskisi,
    KisiBorcKullandirimi,
    KisiBorcOdemeOlayi,
)

SYSTEM_UUID = uuid.UUID("00000000-0000-4000-8000-000000000003")
UNIT_UUID_NAMESPACE = uuid.UUID("a489b0cc-f266-4f78-9073-97a2bd6d693e")


def _seed_database(session: Session, system_id: int) -> tuple[Kullanici, DegerBirimi, DegerBirimi]:
    system = Kullanici(
        id=system_id,
        kullanici_adi="migration",
        gorunen_ad="Migration",
        kullanici_turu="SISTEM",
        durum="AKTIF",
        uuid=SYSTEM_UUID,
        olusturan_kullanici_id=system_id,
    )
    session.add(system)
    session.flush()
    units = []
    for code, name in (("TRY", "Turk Lirasi"), ("USD", "ABD Dolari")):
        units.append(
            DegerBirimi(
                kod=code,
                tur="PARA",
                ad=name,
                olcu_birimi="para",
                ondalik_hassasiyeti=2,
                aktif_mi=True,
                uuid=uuid.uuid5(UNIT_UUID_NAMESPACE, f"deger-birimi:{code}"),
                olusturan_kullanici_id=system.id,
                versiyon_no=1,
            )
        )
    session.add_all(units)
    session.flush()
    return system, units[0], units[1]


def _seed_source(
    session: Session, system: Kullanici, try_unit: DegerBirimi, usd: DegerBirimi
) -> None:
    creditor = Kisi(
        ad="Ornek",
        soyad="Alacakli",
        uuid=uuid.uuid4(),
        olusturan_kullanici_id=system.id,
    )
    debtor = Kisi(
        ad="Ornek",
        soyad="Borclu",
        uuid=uuid.uuid4(),
        olusturan_kullanici_id=system.id,
    )
    source_file = KaynakDosya(
        sha256="a" * 64,
        orijinal_ad="sentetik.png",
        saklanan_yol="sentetik/sentetik.png",
        kaynak_turu="GORSEL",
        mime_turu="image/png",
        boyut_bayt=100,
        durum="TAMAMLANDI",
    )
    session.add_all([creditor, debtor, source_file])
    session.flush()
    relationship = KisiBorcIliskisi(
        alacakli_kisi_id=creditor.id,
        borclu_kisi_id=debtor.id,
        deger_birimi_id=usd.id,
        sozlesme_turu="DIJITAL_KAYIT",
        durum="ACIK",
        baslangic_tarihi=date(2024, 1, 1),
        faiz_turu="FAIZSIZ",
        uuid=uuid.uuid4(),
        olusturan_kullanici_id=system.id,
    )
    session.add(relationship)
    session.flush()
    session.add_all(
        [
            KisiBorcKullandirimi(
                kisi_borc_iliskisi_id=relationship.id,
                kaynak_dosya_id=source_file.id,
                kullandirim_turu="ILK",
                kullandirim_tarihi=date(2024, 1, 1),
                miktar=Decimal("100.00"),
                deger_birimi_id=usd.id,
                tl_birim_kuru_fiyati=Decimal("10.0000000000"),
                tl_karsiligi=Decimal("1000.00"),
                kur_fiyat_zamani=datetime(2024, 1, 1, tzinfo=UTC),
                kur_fiyat_kaynagi="sentetik",
                uuid=uuid.uuid4(),
                olusturan_kullanici_id=system.id,
            ),
            KisiBorcOdemeOlayi(
                kisi_borc_iliskisi_id=relationship.id,
                kaynak_dosya_id=source_file.id,
                odeme_tarihi=date(2024, 2, 1),
                odenen_miktar=Decimal("250.00"),
                odeme_deger_birimi_id=try_unit.id,
                anapara_karsiligi_miktar=Decimal("20.00"),
                anapara_deger_birimi_id=usd.id,
                tl_birim_kuru_fiyati=Decimal("12.5000000000"),
                tl_karsiligi=Decimal("250.00"),
                kur_fiyat_zamani=datetime(2024, 2, 1, tzinfo=UTC),
                kur_fiyat_kaynagi="sentetik",
                odeme_turu="KISMI",
                mutabakat_durumu="ONAYLANDI",
                uuid=uuid.uuid4(),
                olusturan_kullanici_id=system.id,
            ),
        ]
    )
    session.commit()


def test_kisi_borcu_gecisi_atomic_idempotent_ve_mutabik(tmp_path: Path) -> None:
    source_engine = engine_olustur(f"sqlite:///{tmp_path / 'source.db'}")
    target_engine = engine_olustur(f"sqlite:///{tmp_path / 'target.db'}")
    Base.metadata.create_all(source_engine)
    Base.metadata.create_all(target_engine)
    try:
        with Session(source_engine) as source:
            system, try_unit, usd = _seed_database(source, 100)
            _seed_source(source, system, try_unit, usd)
        with Session(target_engine) as target:
            _seed_database(target, 200)
            target.commit()

        with Session(source_engine) as source, Session(target_engine) as target:
            with pytest.raises(PilotAktarimHatasi, match="hata enjeksiyonu"):
                transfer_person_debts(source, target, fail_after="iliski")
            target.rollback()
        with Session(target_engine) as target:
            assert target.scalar(select(func.count()).select_from(Kisi)) == 0
            assert target.scalar(select(func.count()).select_from(KisiBorcIliskisi)) == 0

        with Session(source_engine) as source, Session(target_engine) as target:
            first = transfer_person_debts(source, target)
            target.commit()
            assert sum(first.eklenen.values()) == 5
            source_file = source.scalar(select(KaynakDosya))
            target_file = target.scalar(select(KaynakDosya))
            assert target_file.uuid == source_file.uuid

        with Session(source_engine) as source, Session(target_engine) as target:
            second = transfer_person_debts(source, target)
            target.commit()
            assert sum(second.eklenen.values()) == 0
            verified = verify_person_debts(source, target)
            assert verified.api_mutabakati is True
            assert verified.yetim_fk_sayisi == 0
    finally:
        source_engine.dispose()
        target_engine.dispose()
