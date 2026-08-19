import hashlib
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
from akilli_kasa.domain.models import BorcKalemi, Hesap, KaynakDosya, Kredi, KrediTaksiti
from akilli_kasa.gecis.finansal_urun import FinansalUrunEslemesi, transfer_financial_products
from akilli_kasa.gecis.kredi import (
    KrediAktarimHatasi,
    KrediAktarimKapsami,
    transfer_credits,
    verify_credits,
)
from akilli_kasa.kimlik.models import Kisi, Kullanici
from akilli_kasa.kredi_hedef.models import (
    KrediDurumGoruntusu,
    KrediOdemePlani,
    KrediPlanTaksiti,
    KrediSozlesmesi,
    KrediTaksitiBileseni,
)
from akilli_kasa.kurum.models import Kurum


def _target_scope(session: Session) -> tuple[Kisi, Kurum]:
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
    bank = Kurum(
        kurum_kodu="BANKA_TEST",
        kurum_turu="BANKA",
        durum="AKTIF",
        hukuki_unvan=None,
        kisa_ad="Is Bankasi",
        ulke_kodu="TR",
        swift_bic=None,
        aciklama=None,
        uuid=uuid.uuid4(),
        olusturan_kullanici_id=migration.id,
        versiyon_no=1,
    )
    session.add_all([person, bank])
    session.commit()
    return person, bank


def test_kredi_aktarimi_atomic_idempotent_ve_mutabik(tmp_path: Path) -> None:
    source_engine = engine_olustur(f"sqlite:///{tmp_path / 'source.db'}")
    target_engine = engine_olustur(f"sqlite:///{tmp_path / 'target.db'}")
    Base.metadata.create_all(source_engine)
    Base.metadata.create_all(target_engine)
    evidence_root = tmp_path / "evidence"
    evidence_root.mkdir()
    plan_path = evidence_root / "plan.pdf"
    plan_path.write_bytes(b"synthetic-credit-plan")
    plan_digest = hashlib.sha256(plan_path.read_bytes()).hexdigest()
    try:
        with Session(source_engine) as source:
            debt_file = KaynakDosya(
                sha256="d" * 64,
                orijinal_ad="durum.png",
                saklanan_yol="durum.png",
                kaynak_turu="GORSEL",
                mime_turu="image/png",
                boyut_bayt=1,
                durum="ISLENDI",
            )
            account = Hesap(ad="Test kredi 1234", tur="kredi", para_birimi="TRY")
            source.add_all([debt_file, account])
            source.flush()
            credit = Kredi(
                hesap_id=account.id,
                banka="isbankasi",
                referans_sonu="1234",
                acilis_tarihi=datetime(2026, 1, 1, tzinfo=UTC),
                kredi_tutari=Decimal("100.00"),
                kalan_toplam_borc=Decimal("115.00"),
                faiz_orani=Decimal("3.2500"),
                toplam_taksit=2,
                odenen_taksit=1,
                kaynak_sha256=plan_digest,
                taksit_tutari=Decimal("55.00"),
                sonraki_taksit_tarihi=datetime(2026, 2, 1, tzinfo=UTC),
                bitis_tarihi=datetime(2026, 2, 1, tzinfo=UTC),
                blokeli_tutar=None,
                bloke_cozulme_tarihi=None,
                kapama_tutari=Decimal("110.00"),
                aktif=True,
            )
            source.add(credit)
            source.flush()
            source.add_all(
                [
                    KrediTaksiti(
                        kredi_id=credit.id,
                        sira_no=1,
                        taksit_tarihi=datetime(2026, 1, 1, tzinfo=UTC),
                        taksit_tutari=Decimal("60.00"),
                        anapara=Decimal("50.00"),
                        faiz=Decimal("10.00"),
                        kkdf=Decimal("0.00"),
                        bsmv=Decimal("0.00"),
                        finansman_maliyeti=None,
                        kalan_anapara=Decimal("50.00"),
                        odeme_tarihi=datetime(2026, 1, 1, tzinfo=UTC),
                        odeme_tutari=Decimal("60.00"),
                        durum="ODENDI",
                    ),
                    KrediTaksiti(
                        kredi_id=credit.id,
                        sira_no=2,
                        taksit_tarihi=datetime(2026, 2, 1, tzinfo=UTC),
                        taksit_tutari=Decimal("55.00"),
                        anapara=Decimal("50.00"),
                        faiz=Decimal("5.00"),
                        kkdf=Decimal("0.00"),
                        bsmv=Decimal("0.00"),
                        finansman_maliyeti=None,
                        kalan_anapara=Decimal("0.00"),
                        odeme_tarihi=None,
                        odeme_tutari=None,
                        durum="BEKLIYOR",
                    ),
                    BorcKalemi(
                        kaynak_dosya_id=debt_file.id,
                        banka="İş Bankası",
                        tur="KREDI",
                        tutar=Decimal("115.00"),
                        para_birimi="TRY",
                        durum_tarihi=datetime(2026, 1, 15, tzinfo=UTC),
                        aktif=True,
                    ),
                ]
            )
            source.commit()
            account_id = account.id
            debt_file_digest = debt_file.sha256
            debt_file_uuid = debt_file.uuid

        with Session(target_engine) as target:
            person, bank = _target_scope(target)
            person_uuid, bank_uuid = person.uuid, bank.uuid
        mapping = FinansalUrunEslemesi(person_uuid, {account_id: bank_uuid})
        with Session(source_engine) as source, Session(target_engine) as target:
            transfer_financial_products(source, target, mapping)
            target.commit()

        scope = KrediAktarimKapsami(evidence_root)
        with Session(source_engine) as source, Session(target_engine) as target:
            with pytest.raises(KrediAktarimHatasi):
                transfer_credits(source, target, scope, fail_after=1)
            target.rollback()
        with Session(target_engine) as target:
            assert target.scalar(select(func.count()).select_from(KrediSozlesmesi)) == 0

        with Session(source_engine) as source, Session(target_engine) as target:
            first = transfer_credits(source, target, scope)
            target.commit()
            assert first.kredi_sayisi == 1
            assert first.plan_sayisi == 1
            assert first.taksit_sayisi == 2
            assert first.bilesen_sayisi == 4
            assert first.durum_sayisi == 2
            assert first.api_mutabakati is True
            assert first.canonical_islem_degismedi is True
            target_debt_file = target.scalar(
                select(KaynakDosya).where(KaynakDosya.sha256 == debt_file_digest)
            )
            assert target_debt_file.uuid == debt_file_uuid

        with Session(source_engine) as source, Session(target_engine) as target:
            second = transfer_credits(source, target, scope)
            target.commit()
            assert sum(second.eklenen.values()) == 0
            assert verify_credits(source, target, scope).yetim_fk_sayisi == 0
            assert target.scalar(select(func.count()).select_from(KrediOdemePlani)) == 1
            assert target.scalar(select(func.count()).select_from(KrediPlanTaksiti)) == 2
            assert target.scalar(select(func.count()).select_from(KrediTaksitiBileseni)) == 4
            assert target.scalar(select(func.count()).select_from(KrediDurumGoruntusu)) == 2
    finally:
        source_engine.dispose()
        target_engine.dispose()
