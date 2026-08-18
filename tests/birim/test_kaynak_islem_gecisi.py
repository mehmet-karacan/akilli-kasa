import uuid
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.banka_kart.models import BankaHesabi, KartHesabi
from akilli_kasa.db import hedef_modeller  # noqa: F401
from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.domain.models import (
    Hesap,
    Islem,
    IslemKaynagi,
    KaynakDosya,
    KaynakIsleme,
    KaynakKayit,
)
from akilli_kasa.finansal_urun.models import FinansalUrun, FinansalUrunReferansi
from akilli_kasa.gecis.kaynak_islem import (
    KaynakIslemAktarimHatasi,
    transfer_source_transactions,
    verify_source_transactions,
)
from akilli_kasa.hareket_hedef.models import (
    HesapEkstresi,
    HesapEkstresiSatiri,
    IslemAyagi,
    KartEkstresi,
    KartEkstresiSatiri,
    KartHesabiOdemesi,
    KartTaksiti,
    KartTaksitPlani,
    KartTaksitYansimasi,
)
from akilli_kasa.kimlik.models import Kullanici
from akilli_kasa.kurum.models import Kurum


def _source_seed(session: Session) -> None:
    bank = Hesap(id=1, ad="Test banka 0964", tur="vadesiz", para_birimi="TRY")
    card = Hesap(id=2, ad="Test kart 7141", tur="kredi_karti", para_birimi="TRY")
    bank_file = KaynakDosya(
        sha256="a" * 64,
        orijinal_ad="banka.xlsx",
        saklanan_yol="banka.xlsx",
        kaynak_turu="halkbank_hesap_excel",
        mime_turu="application/vnd.ms-excel",
        boyut_bayt=10,
        durum="ISLENDI",
    )
    card_file = KaynakDosya(
        sha256="b" * 64,
        orijinal_ad="kart.pdf",
        saklanan_yol="kart.pdf",
        kaynak_turu="halkbank_kredi_karti_ozeti",
        mime_turu="application/pdf",
        boyut_bayt=20,
        durum="ISLENDI",
    )
    session.add_all([bank, card, bank_file, card_file])
    session.flush()
    now = datetime(2026, 2, 10, 12, tzinfo=UTC)
    bank_run = KaynakIsleme(
        kaynak_dosya_id=bank_file.id,
        onceki_isleme_id=None,
        isleyici_adi="test-bank",
        isleyici_surumu="1",
        deneme_no=1,
        calistirici_turu="TEST",
        durum="TAMAMLANDI",
        baslama_zamani=now,
        bitis_zamani=now,
        hata_kodu=None,
        hata_ozeti=None,
    )
    card_run = KaynakIsleme(
        kaynak_dosya_id=card_file.id,
        onceki_isleme_id=None,
        isleyici_adi="test-card",
        isleyici_surumu="1",
        deneme_no=1,
        calistirici_turu="TEST",
        durum="TAMAMLANDI",
        baslama_zamani=now,
        bitis_zamani=now,
        hata_kodu=None,
        hata_ozeti=None,
    )
    session.add_all([bank_run, card_run])
    session.flush()
    bank_record = KaynakKayit(
        kaynak_dosya_id=bank_file.id,
        kaynak_isleme_id=bank_run.id,
        sira_no=1,
        ham_metin="Test market",
        ham_veri={"hesap_sonu": "0964", "yon": "CIKIS", "bakiye": "900.00"},
        islem_zamani=now,
        tutar=Decimal("100.00"),
        para_birimi="TRY",
        aciklama="Test market",
        gonderen=None,
        kaynak_hesap_referansi="0964",
        kayit_turu="BANKA_HAREKETI",
    )
    installment_record = KaynakKayit(
        kaynak_dosya_id=card_file.id,
        kaynak_isleme_id=card_run.id,
        sira_no=1,
        ham_metin="Test elektronik 1/3",
        ham_veri={"kart_sonu": "7141", "taksit_sirasi": 1, "taksit_sayisi": 3},
        islem_zamani=now,
        tutar=Decimal("50.00"),
        para_birimi="TRY",
        aciklama="Test elektronik",
        gonderen=None,
        kaynak_hesap_referansi="7141",
        kayit_turu="KART_HARCAMASI",
    )
    payment_record = KaynakKayit(
        kaynak_dosya_id=card_file.id,
        kaynak_isleme_id=card_run.id,
        sira_no=2,
        ham_metin="Kart odemesi",
        ham_veri={"kart_sonu": "7141"},
        islem_zamani=now,
        tutar=Decimal("40.00"),
        para_birimi="TRY",
        aciklama="Kart odemesi",
        gonderen=None,
        kaynak_hesap_referansi="7141",
        kayit_turu="KART_ODEMESI",
    )
    session.add_all([bank_record, installment_record, payment_record])
    session.flush()
    transactions = [
        Islem(
            tur="GIDER",
            islem_zamani=now,
            tutar=Decimal("100.00"),
            aciklama="Test market",
            kaynak_hesap_id=bank.id,
        ),
        Islem(
            tur="GIDER",
            islem_zamani=now,
            tutar=Decimal("50.00"),
            aciklama="Test elektronik",
            kaynak_hesap_id=card.id,
        ),
        Islem(
            tur="TRANSFER",
            islem_zamani=now,
            tutar=Decimal("40.00"),
            aciklama="Kart odemesi",
            kaynak_hesap_id=bank.id,
            hedef_hesap_id=card.id,
            raporlama_disi=True,
        ),
    ]
    session.add_all(transactions)
    session.flush()
    for transaction, record in zip(
        transactions, [bank_record, installment_record, payment_record], strict=True
    ):
        session.add(
            IslemKaynagi(
                islem_id=transaction.id,
                kaynak_kayit_id=record.id,
                bag_turu="DOĞRUDAN",
                eslesen_tutar=transaction.tutar,
                guven_skoru=Decimal("100.00"),
                birincil_mi=True,
                algoritma_surumu="test-1",
            )
        )
    session.commit()


def _target_seed(session: Session) -> None:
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
    bank = Kurum(
        kurum_kodu="LEGACY_HALKBANK",
        kurum_turu="BANKA",
        durum="AKTIF",
        hukuki_unvan=None,
        kisa_ad="Test Banka",
        ulke_kodu="TR",
        swift_bic=None,
        aciklama=None,
        uuid=uuid.uuid4(),
        olusturan_kullanici_id=migration.id,
        versiyon_no=1,
    )
    session.add(bank)
    session.flush()
    account_product = FinansalUrun(
        kurum_id=bank.id,
        kurum_birimi_id=None,
        ust_finansal_urun_id=None,
        urun_kodu="LEGACY_HESAP_0001",
        urun_turu="BANKA_HESABI",
        durum="AKTIF",
        detay_durumu="BEKLIYOR",
        acilis_tarihi=None,
        kapanis_tarihi=None,
        para_birimi="TRY",
        ad="Test hesap",
        aciklama=None,
        uuid=uuid.uuid4(),
        olusturan_kullanici_id=migration.id,
        guncellenme_zamani=None,
        guncelleyen_kullanici_id=None,
        versiyon_no=1,
    )
    card_product = FinansalUrun(
        kurum_id=bank.id,
        kurum_birimi_id=None,
        ust_finansal_urun_id=None,
        urun_kodu="LEGACY_HESAP_0002",
        urun_turu="KART_HESABI",
        durum="AKTIF",
        detay_durumu="BEKLIYOR",
        acilis_tarihi=None,
        kapanis_tarihi=None,
        para_birimi="TRY",
        ad="Test kart",
        aciklama=None,
        uuid=uuid.uuid4(),
        olusturan_kullanici_id=migration.id,
        guncellenme_zamani=None,
        guncelleyen_kullanici_id=None,
        versiyon_no=1,
    )
    session.add_all([account_product, card_product])
    session.flush()
    bank_account = BankaHesabi(
        finansal_urun_id=account_product.id,
        hesap_turu="VADESIZ",
        hesap_numarasi_sonu="0964",
        iban_sonu=None,
        sube_kodu=None,
        acilis_amaci=None,
        uuid=uuid.uuid4(),
        olusturan_kullanici_id=migration.id,
    )
    card_account = KartHesabi(
        finansal_urun_id=card_product.id,
        bagli_odeme_banka_hesabi_id=None,
        kart_programi="Test",
        kart_segmenti=None,
        hesap_kesim_gunu=None,
        son_odeme_gunu=None,
        otomatik_odeme_talimati_turu=None,
        uuid=uuid.uuid4(),
        olusturan_kullanici_id=migration.id,
    )
    session.add_all([bank_account, card_account])
    session.flush()
    session.add_all(
        [
            FinansalUrunReferansi(
                finansal_urun_id=account_product.id,
                referans_turu="HESAP_SONU",
                referans_sonu="0964",
                kaynak_sistemi="TEST",
                gecerlilik_baslangic_tarihi=None,
                gecerlilik_bitis_tarihi=None,
                uuid=uuid.uuid4(),
                olusturan_kullanici_id=migration.id,
            ),
            FinansalUrunReferansi(
                finansal_urun_id=card_product.id,
                referans_turu="KART_SONU",
                referans_sonu="7141",
                kaynak_sistemi="TEST",
                gecerlilik_baslangic_tarihi=None,
                gecerlilik_bitis_tarihi=None,
                uuid=uuid.uuid4(),
                olusturan_kullanici_id=migration.id,
            ),
        ]
    )
    session.commit()


def test_kaynak_islem_aktarimi_atomic_idempotent_ve_mutabik(tmp_path: Path) -> None:
    source_engine = engine_olustur(f"sqlite:///{tmp_path / 'source.db'}")
    target_engine = engine_olustur(f"sqlite:///{tmp_path / 'target.db'}")
    Base.metadata.create_all(source_engine)
    Base.metadata.create_all(target_engine)
    try:
        with Session(source_engine) as source:
            _source_seed(source)
        with Session(target_engine) as target:
            _target_seed(target)

        with Session(source_engine) as source, Session(target_engine) as target:
            with pytest.raises(KaynakIslemAktarimHatasi):
                transfer_source_transactions(source, target, fail_after=1)
            target.rollback()
        with Session(target_engine) as target:
            assert target.scalar(select(func.count()).select_from(Islem)) == 0

        with Session(source_engine) as source, Session(target_engine) as target:
            first = transfer_source_transactions(source, target)
            target.commit()
            assert first.kaynak_dosya_sayisi == 2
            assert first.kaynak_kayit_sayisi == 3
            assert first.islem_sayisi == 3
            assert first.islem_ayagi_sayisi == 6
            assert first.hesap_ekstresi_sayisi == 1
            assert first.kart_ekstresi_sayisi == 1
            assert first.kart_taksit_plani_sayisi == 1
            assert first.kart_taksiti_sayisi == 1
            assert first.kart_taksit_yansimasi_sayisi == 1
            assert first.kart_odeme_sayisi == 1
            assert first.yetim_fk_sayisi == 0
            assert first.api_mutabakati is True

        with Session(source_engine) as source, Session(target_engine) as target:
            second = transfer_source_transactions(source, target)
            target.commit()
            assert sum(second.eklenen.values()) == 0
            assert verify_source_transactions(source, target).yetim_fk_sayisi == 0
            assert target.scalar(select(func.count()).select_from(HesapEkstresi)) == 1
            assert target.scalar(select(func.count()).select_from(HesapEkstresiSatiri)) == 1
            assert target.scalar(select(func.count()).select_from(KartEkstresi)) == 1
            assert target.scalar(select(func.count()).select_from(KartEkstresiSatiri)) == 2
            assert target.scalar(select(func.count()).select_from(KartTaksitPlani)) == 1
            assert target.scalar(select(func.count()).select_from(KartTaksiti)) == 1
            assert target.scalar(select(func.count()).select_from(KartTaksitYansimasi)) == 1
            assert target.scalar(select(func.count()).select_from(KartHesabiOdemesi)) == 1
            assert target.scalar(select(func.count()).select_from(IslemAyagi)) == 6
    finally:
        source_engine.dispose()
        target_engine.dispose()
