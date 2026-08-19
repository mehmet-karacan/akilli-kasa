from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.domain.models import IslemKaynagi, KaynakDosya, KaynakKayit
from akilli_kasa.finansal_urun.models import FinansalUrun
from akilli_kasa.kimlik.models import Kullanici
from akilli_kasa.kurum.models import Kurum
from akilli_kasa.mutabakat_hedef.models import KayitMutabakatAdayi, MutabakatKarari
from akilli_kasa.mutasyon.islem import islem_olustur
from akilli_kasa.mutasyon.mutabakat import (
    mutabakat_adaylarini_listele,
    mutabakat_onayla,
    mutabakat_reddet,
)


def _veri_hazirla(session: Session):
    creator = Kullanici(
        id=100,
        kullanici_adi="local-owner",
        gorunen_ad="Yerel Sahip",
        kullanici_turu="SISTEM",
        durum="AKTIF",
        olusturan_kullanici_id=100,
    )
    session.add(creator)
    session.flush()
    bank = Kurum(
        kurum_kodu="MUTABAKAT_TEST_BANKA",
        kurum_turu="BANKA",
        durum="AKTIF",
        kisa_ad="Mutabakat Test",
        olusturan_kullanici_id=creator.id,
    )
    session.add(bank)
    session.flush()
    product = FinansalUrun(
        kurum_id=bank.id,
        urun_kodu="MUTABAKAT_TEST_HESAP",
        urun_turu="BANKA_HESABI",
        durum="AKTIF",
        detay_durumu="BEKLIYOR",
        para_birimi="TRY",
        ad="Mutabakat Test Hesabi",
        olusturan_kullanici_id=creator.id,
        versiyon_no=1,
    )
    files = [
        KaynakDosya(
            sha256=karakter * 64,
            orijinal_ad=f"{karakter}.txt",
            saklanan_yol=f"{karakter}.txt",
            kaynak_turu="TEST",
            boyut_bayt=1,
        )
        for karakter in ("c", "d", "e", "f")
    ]
    session.add_all([product, *files])
    session.flush()
    records = [
        KaynakKayit(
            kaynak_dosya_id=source_file.id,
            sira_no=1,
            ham_metin="Ayni hareket 25 TL",
            ham_veri={},
            islem_zamani=datetime(2026, 8, 19, tzinfo=UTC),
            tutar=Decimal("25.00"),
            para_birimi="TRY",
            aciklama="Ayni hareket",
            kayit_turu="TEST",
        )
        for source_file in files
    ]
    session.add_all(records)
    session.flush()
    return creator, product, records


def _aday(session: Session, sol: KaynakKayit, sag: KaynakKayit, creator_id: int):
    candidate = KayitMutabakatAdayi(
        sol_kaynak_kayit_id=min(sol.id, sag.id),
        sag_kaynak_kayit_id=max(sol.id, sag.id),
        tutar_skoru=Decimal("100"),
        tarih_skoru=Decimal("100"),
        metin_skoru=Decimal("90"),
        baglam_skoru=Decimal("80"),
        toplam_skor=Decimal("95"),
        gerekceler={"test": True},
        durum="ADAY",
        olusturan_kullanici_id=creator_id,
    )
    session.add(candidate)
    session.flush()
    return candidate


def test_mutabakat_onayi_ikinci_kaniti_ayni_harekete_baglar(tmp_path: Path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'mutabakat.db'}")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as session:
            creator, product, records = _veri_hazirla(session)
            transaction = islem_olustur(
                session,
                tur="GIDER",
                islem_zamani=records[0].islem_zamani,
                tutar=records[0].tutar,
                para_birimi="TRY",
                aciklama="Ayni hareket",
                kaynak_finansal_urun_id=product.id,
                hedef_finansal_urun_id=None,
                olusturan_kullanici_id=creator.id,
                kaynak_kayit_id=records[0].id,
            )
            candidate = _aday(session, records[0], records[1], creator.id)

            result = mutabakat_onayla(
                session,
                aday_id=candidate.id,
                kullanici_id=creator.id,
            )
            assert result["durum"] == "ONAYLANDI"
            assert (
                session.scalar(
                    select(func.count())
                    .select_from(IslemKaynagi)
                    .where(IslemKaynagi.islem_id == transaction["id"])
                )
                == 2
            )
            decision = session.scalar(
                select(MutabakatKarari).where(
                    MutabakatKarari.kayit_mutabakat_adayi_id == candidate.id
                )
            )
            assert decision is not None
            assert decision.karar_kullanici_id == creator.id
            assert mutabakat_adaylarini_listele(session)[0]["durum"] == "ONAYLANDI"

            with pytest.raises(ValueError, match="karar beklemiyor|daha once"):
                mutabakat_onayla(session, aday_id=candidate.id, kullanici_id=creator.id)
    finally:
        engine.dispose()


def test_mutabakat_karari_kanitsiz_hareket_uretmez_ve_reddi_ekler(tmp_path: Path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'mutabakat-red.db'}")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as session:
            creator, _, records = _veri_hazirla(session)
            approval_candidate = _aday(session, records[0], records[1], creator.id)
            with pytest.raises(ValueError, match="Once kaynaklardan biri"):
                mutabakat_onayla(
                    session,
                    aday_id=approval_candidate.id,
                    kullanici_id=creator.id,
                )

            rejection_candidate = _aday(session, records[2], records[3], creator.id)
            result = mutabakat_reddet(
                session,
                aday_id=rejection_candidate.id,
                kullanici_id=creator.id,
                karar_notu="Sentetik ret",
            )
            assert result["durum"] == "REDDEDILDI"
            assert result["karar_notu"] == "Sentetik ret"

            with pytest.raises(LookupError, match="bulunamadi"):
                mutabakat_reddet(session, aday_id=999, kullanici_id=creator.id)
            with pytest.raises(LookupError, match="bulunamadi"):
                mutabakat_onayla(session, aday_id=999, kullanici_id=creator.id)
    finally:
        engine.dispose()
