import hashlib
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
from akilli_kasa.domain.models import Bordro, KaynakDosya, UcretBildirimi
from akilli_kasa.gecis.personel_bordro import (
    PersonelBordroAktarimHatasi,
    PersonelBordroEslemesi,
    transfer_personnel_payroll,
    verify_personnel_payroll,
)
from akilli_kasa.kimlik.models import Kisi, Kullanici
from akilli_kasa.kurum.models import Kurum
from akilli_kasa.personel.models import BordroKalemi, BordroKaydi, Personel


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _target_scope(session: Session) -> PersonelBordroEslemesi:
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
    employer = Kurum(
        kurum_kodu="ORNEK_ISVEREN",
        kurum_turu="ISVEREN",
        durum="AKTIF",
        hukuki_unvan=None,
        kisa_ad="Ornek Isveren",
        ulke_kodu=None,
        swift_bic=None,
        aciklama=None,
        uuid=uuid.uuid4(),
        olusturan_kullanici_id=migration.id,
        versiyon_no=1,
    )
    session.add_all([person, employer])
    session.commit()
    return PersonelBordroEslemesi(person.uuid, employer.uuid)


def _source_data(session: Session, evidence_root: Path, *, unknown: bool = False) -> None:
    payroll_file = evidence_root / "sentetik-bordro.pdf"
    notice_file = evidence_root / "sentetik-bildirim.pdf"
    raise_file = evidence_root / "sentetik-ucret-artisi.pdf"
    payroll_file.write_bytes(b"sentetik bordro")
    notice_file.write_bytes(b"sentetik bildirim")
    raise_file.write_bytes(b"sentetik ucret artisi")
    lines = {
        "kazanclar": {
            "Aylık Net Ücret": "10.00",
            "Aylık Brüt Ücret": "15.00",
            "Özel Ödül": "2.00",
        },
        "calisma": {"Normal Gün": "20.00"},
        "yan_haklar": {"Yemek Kartı": "3.00"},
        "matrah_ve_kesintiler": {"SGK İşçi Primi": "2.00"},
        "ek_kesintiler": {"Yemek Kartı Ayni": "1.00"},
        "ozel_odul_net": "2.00",
        "yemek_yardimi_net": "0.00",
    }
    if unknown:
        lines["bilinmeyen"] = {"Yeni Kalem": "1.00"}
    session.add_all(
        [
            KaynakDosya(
                sha256=_hash(payroll_file),
                orijinal_ad=payroll_file.name,
                saklanan_yol=payroll_file.name,
                kaynak_turu="BORDRO",
                mime_turu="application/pdf",
                boyut_bayt=payroll_file.stat().st_size,
                durum="ISLENDI",
            ),
            Bordro(
                donem="2026-01",
                isveren="Ornek Isveren",
                aylik_net_ucret=Decimal("10.00"),
                aylik_brut_ucret=Decimal("15.00"),
                kazanc_toplami=Decimal("15.00"),
                yasal_kesintiler=Decimal("4.00"),
                ek_kesintiler=Decimal("1.00"),
                toplam_odenen=Decimal("10.00"),
                kalemler=lines,
                kaynak_sha256=_hash(payroll_file),
                olusturulma_zamani=datetime(2026, 2, 1, tzinfo=UTC),
            ),
            UcretBildirimi(
                tur="PRIM_OZEL_ODUL",
                belge_tarihi=datetime(2026, 1, 15, tzinfo=UTC),
                gecerlilik_tarihi=None,
                oran=None,
                net_tutar=Decimal("2.00"),
                para_birimi="TRY",
                kaynak_sha256=_hash(notice_file),
                aciklama="Sentetik",
                olusturulma_zamani=datetime(2026, 1, 15, tzinfo=UTC),
            ),
            UcretBildirimi(
                tur="UCRET_ARTISI",
                belge_tarihi=datetime(2026, 1, 20, tzinfo=UTC),
                gecerlilik_tarihi=datetime(2026, 2, 1, tzinfo=UTC),
                oran=Decimal("10.0000"),
                net_tutar=Decimal("11.00"),
                para_birimi="TRY",
                kaynak_sha256=_hash(raise_file),
                aciklama="Sentetik",
                olusturulma_zamani=datetime(2026, 1, 20, tzinfo=UTC),
            ),
        ]
    )
    session.commit()


def test_personel_bordro_aktarimi_atomic_idempotent_ve_mutabakatli(tmp_path: Path) -> None:
    evidence_root = tmp_path / "evidence"
    evidence_root.mkdir()
    source_engine = engine_olustur(f"sqlite:///{tmp_path / 'source.db'}")
    target_engine = engine_olustur(f"sqlite:///{tmp_path / 'target.db'}")
    Base.metadata.create_all(source_engine)
    Base.metadata.create_all(target_engine)
    try:
        with Session(source_engine) as source:
            _source_data(source, evidence_root)
        with Session(target_engine) as target:
            mapping = _target_scope(target)

        with Session(source_engine) as source, Session(target_engine) as target:
            with pytest.raises(PersonelBordroAktarimHatasi):
                transfer_personnel_payroll(
                    source,
                    target,
                    mapping,
                    evidence_root,
                    fail_after="istihdam",
                )
            target.rollback()
        with Session(target_engine) as target:
            assert target.scalar(select(func.count()).select_from(Personel)) == 0

        with Session(source_engine) as source, Session(target_engine) as target:
            first = transfer_personnel_payroll(source, target, mapping, evidence_root)
            target.commit()
            assert first.eklenen["bordro_kaydi"] == 1
            assert first.eklenen["bordro_kalemi"] == 7
            assert first.api_mutabakati is True
            assert first.canonical_islem_degismedi is True
            assert first.yetim_fk_sayisi == 0
            source_file = source.scalar(select(KaynakDosya))
            target_file = target.scalar(
                select(KaynakDosya).where(KaynakDosya.sha256 == source_file.sha256)
            )
            assert target_file.uuid == source_file.uuid

        with Session(source_engine) as source, Session(target_engine) as target:
            second = transfer_personnel_payroll(source, target, mapping, evidence_root)
            target.commit()
            assert sum(second.eklenen.values()) == 0
            verified = verify_personnel_payroll(source, target, mapping)
            assert verified.api_mutabakati is True
            assert verified.hedef_sayilari["bordro_kaydi"] == 1
        with Session(target_engine) as target:
            payroll = target.scalar(select(BordroKaydi))
            assert payroll is not None and payroll.donem_tarihi == date(2026, 1, 1)
            assert target.scalar(select(func.count()).select_from(BordroKalemi)) == 7
    finally:
        source_engine.dispose()
        target_engine.dispose()


def test_bilinmeyen_bordro_kalemi_sessizce_atlanmaz(tmp_path: Path) -> None:
    evidence_root = tmp_path / "evidence"
    evidence_root.mkdir()
    source_engine = engine_olustur(f"sqlite:///{tmp_path / 'source.db'}")
    target_engine = engine_olustur(f"sqlite:///{tmp_path / 'target.db'}")
    Base.metadata.create_all(source_engine)
    Base.metadata.create_all(target_engine)
    try:
        with Session(source_engine) as source:
            _source_data(source, evidence_root, unknown=True)
        with Session(target_engine) as target:
            mapping = _target_scope(target)
        with Session(source_engine) as source, Session(target_engine) as target:
            with pytest.raises(PersonelBordroAktarimHatasi):
                transfer_personnel_payroll(source, target, mapping, evidence_root)
            target.rollback()
    finally:
        source_engine.dispose()
        target_engine.dispose()
