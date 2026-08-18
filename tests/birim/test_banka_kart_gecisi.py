import uuid
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.banka_kart.models import (
    BankaHesabi,
    EkHesap,
    EkHesapDurumGoruntusu,
    Kart,
    KartDurumGoruntusu,
    KartHesabi,
)
from akilli_kasa.db import hedef_modeller  # noqa: F401
from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.domain.models import BorcKalemi, Hesap, KaynakDosya
from akilli_kasa.gecis.banka_kart import (
    BankaHesabiReferansi,
    BankaKartAktarimHatasi,
    BankaKartEslemesi,
    transfer_bank_cards,
    verify_bank_cards,
)
from akilli_kasa.gecis.finansal_urun import FinansalUrunEslemesi, transfer_financial_products
from akilli_kasa.kimlik.models import Kisi, Kullanici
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
        kisa_ad="Test Bankasi",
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


def test_banka_kart_aktarimi_atomic_idempotent_ve_placeholder_haric(tmp_path: Path) -> None:
    source_engine = engine_olustur(f"sqlite:///{tmp_path / 'source.db'}")
    target_engine = engine_olustur(f"sqlite:///{tmp_path / 'target.db'}")
    Base.metadata.create_all(source_engine)
    Base.metadata.create_all(target_engine)
    try:
        with Session(source_engine) as source:
            evidence = KaynakDosya(
                sha256="a" * 64,
                orijinal_ad="ornek.pdf",
                saklanan_yol="yerel/ornek.pdf",
                kaynak_turu="GORSEL",
                mime_turu="application/pdf",
                boyut_bayt=1,
                durum="ISLENDI",
            )
            bank_account = Hesap(ad="Test vadesiz 1234", tur="banka", para_birimi="TRY")
            card_account = Hesap(
                ad="Test kart 5678",
                tur="kredi_karti",
                para_birimi="TRY",
                limit_tutari=Decimal("10000.00"),
            )
            source.add_all(
                [
                    evidence,
                    bank_account,
                    card_account,
                    Hesap(ad="Diğer banka hesabı", tur="banka", para_birimi="TRY"),
                ]
            )
            source.flush()
            source.add(
                BorcKalemi(
                    kaynak_dosya_id=evidence.id,
                    banka="Test Bankasi",
                    tur="EK_HESAP",
                    tutar=Decimal("250.00"),
                    para_birimi="TRY",
                    durum_tarihi=datetime(2026, 8, 1, tzinfo=UTC),
                    aktif=True,
                )
            )
            source.commit()
            bank_id, card_id = bank_account.id, card_account.id

        with Session(target_engine) as target:
            person, bank = _target_scope(target)
            finance_mapping = FinansalUrunEslemesi(
                person.uuid, {bank_id: bank.uuid, card_id: bank.uuid}
            )
        with Session(source_engine) as source, Session(target_engine) as target:
            transfer_financial_products(source, target, finance_mapping)
            target.commit()

        mapping = BankaKartEslemesi(
            kisi_uuid=person.uuid,
            banka_hesap_referanslari={
                bank_id: BankaHesabiReferansi(hesap_numarasi_sonu="1234", iban_sonu=None)
            },
            kart_sonlari={card_id: "5678"},
            ek_hesap_bagli_hesap_id=bank_id,
        )
        with Session(source_engine) as source, Session(target_engine) as target:
            with pytest.raises(BankaKartAktarimHatasi):
                transfer_bank_cards(source, target, mapping, fail_after=1)
            target.rollback()
        with Session(target_engine) as target:
            assert target.scalar(select(func.count()).select_from(BankaHesabi)) == 0

        with Session(source_engine) as source, Session(target_engine) as target:
            first = transfer_bank_cards(source, target, mapping)
            target.commit()
            assert first.banka_hesabi_sayisi == 1
            assert first.kart_hesabi_sayisi == 1
            assert first.kart_sayisi == 1
            assert first.kart_durum_sayisi == 1
            assert first.ek_hesap_sayisi == 1
            assert first.ek_hesap_durum_sayisi == 1
            assert first.dislanan_placeholder_sayisi == 1
            assert first.api_mutabakati is True
            assert first.canonical_islem_degismedi is True

        with Session(source_engine) as source, Session(target_engine) as target:
            second = transfer_bank_cards(source, target, mapping)
            target.commit()
            assert sum(second.eklenen.values()) == 0
            assert verify_bank_cards(source, target, mapping).yetim_fk_sayisi == 0
            assert target.scalar(select(func.count()).select_from(KartHesabi)) == 1
            assert target.scalar(select(func.count()).select_from(Kart)) == 1
            assert target.scalar(select(func.count()).select_from(KartDurumGoruntusu)) == 1
            assert target.scalar(select(func.count()).select_from(EkHesap)) == 1
            assert target.scalar(select(func.count()).select_from(EkHesapDurumGoruntusu)) == 1
    finally:
        source_engine.dispose()
        target_engine.dispose()
