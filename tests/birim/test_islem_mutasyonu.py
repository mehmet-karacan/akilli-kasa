from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.domain.models import IslemKaynagi, KaynakDosya, KaynakKayit
from akilli_kasa.finansal_urun.models import FinansalUrun
from akilli_kasa.hareket_hedef.models import IslemAyagi
from akilli_kasa.kimlik.models import Kullanici
from akilli_kasa.kurum.models import Kurum
from akilli_kasa.mutabakat_hedef.models import (
    IslemKarsiTarafi,
    IslemKategoriAtamasi,
    KarsiTaraf,
    KategoriTanimi,
)
from akilli_kasa.mutasyon.islem import islem_olustur, islemleri_listele


def _urunleri_hazirla(session: Session) -> tuple[Kullanici, FinansalUrun, FinansalUrun]:
    creator = Kullanici(
        id=100,
        kullanici_adi="migration",
        gorunen_ad="Migration",
        kullanici_turu="SISTEM",
        durum="AKTIF",
        olusturan_kullanici_id=100,
    )
    session.add(creator)
    session.flush()
    bank = Kurum(
        kurum_kodu="TEST_BANKA",
        kurum_turu="BANKA",
        durum="AKTIF",
        kisa_ad="Test",
        olusturan_kullanici_id=creator.id,
    )
    session.add(bank)
    session.flush()
    products = [
        FinansalUrun(
            kurum_id=bank.id,
            urun_kodu=f"TEST_{index}",
            urun_turu="BANKA_HESABI",
            durum="AKTIF",
            detay_durumu="BEKLIYOR",
            para_birimi="TRY",
            ad=f"Hesap {index}",
            olusturan_kullanici_id=creator.id,
            versiyon_no=1,
        )
        for index in (1, 2)
    ]
    session.add_all(products)
    session.flush()
    return creator, products[0], products[1]


def test_islem_mutasyonu_baslik_ve_cift_ayagi_atomik_yazar(tmp_path: Path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'islem-mutasyonu.db'}")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as session:
            creator, source, target = _urunleri_hazirla(session)
            result = islem_olustur(
                session,
                tur="transfer",
                islem_zamani=datetime(2026, 8, 19, tzinfo=UTC),
                tutar=Decimal("100.00"),
                para_birimi="try",
                aciklama="  Hesaplar arasi aktarim  ",
                kaynak_finansal_urun_id=source.id,
                hedef_finansal_urun_id=target.id,
                olusturan_kullanici_id=creator.id,
            )
            session.commit()

            assert result["kaynak_hesap_id"] == source.id
            assert result["hedef_hesap_id"] == target.id
            legs = list(
                session.scalars(
                    select(IslemAyagi)
                    .where(IslemAyagi.islem_id == result["id"])
                    .order_by(IslemAyagi.sira_no)
                )
            )
            assert [(leg.ayak_turu, leg.yon) for leg in legs] == [
                ("VARLIK", "AZALIS"),
                ("VARLIK", "ARTIS"),
            ]
            listed = islemleri_listele(session, limit=10, offset=0)
            assert len(listed) == 1
            assert listed[0]["id"] == result["id"]
            assert listed[0]["kaynak_hesap_id"] == source.id
            assert listed[0]["hedef_hesap_id"] == target.id
    finally:
        engine.dispose()


def test_islem_mutasyonu_gider_etkisini_ayri_ayakta_tutar(tmp_path: Path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'gider-mutasyonu.db'}")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as session:
            creator, source, _ = _urunleri_hazirla(session)
            result = islem_olustur(
                session,
                tur="GIDER",
                islem_zamani=datetime(2026, 8, 19, tzinfo=UTC),
                tutar=Decimal("25.00"),
                para_birimi="TRY",
                aciklama="Market",
                kaynak_finansal_urun_id=source.id,
                hedef_finansal_urun_id=None,
                olusturan_kullanici_id=creator.id,
            )
            legs = list(
                session.scalars(
                    select(IslemAyagi)
                    .where(IslemAyagi.islem_id == result["id"])
                    .order_by(IslemAyagi.sira_no)
                )
            )
            assert [(leg.finansal_urun_id, leg.ayak_turu, leg.yon) for leg in legs] == [
                (source.id, "VARLIK", "AZALIS"),
                (None, "GIDER_ETKISI", "ARTIS"),
            ]
    finally:
        engine.dispose()


def test_kaynak_onayi_kanit_kategori_ve_karsi_tarafi_atomik_baglar(tmp_path: Path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'kaynak-onayi.db'}")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as session:
            creator, source, _ = _urunleri_hazirla(session)
            source_file = KaynakDosya(
                sha256="a" * 64,
                orijinal_ad="sentetik.txt",
                saklanan_yol="sentetik.txt",
                kaynak_turu="TEST",
                boyut_bayt=1,
            )
            category = KategoriTanimi(
                kategori_kodu="TEST_GIDER",
                tur="GIDER",
                ad="Test Gider",
                sira_no=1,
                aktif_mi=True,
                olusturan_kullanici_id=creator.id,
            )
            counterparty = KarsiTaraf(
                karsi_taraf_turu="ISYERI",
                ad="Test Isyeri",
                normalize_ad="test isyeri",
                aktif_mi=True,
                olusturan_kullanici_id=creator.id,
            )
            session.add_all([source_file, category, counterparty])
            session.flush()
            source_record = KaynakKayit(
                kaynak_dosya_id=source_file.id,
                sira_no=1,
                ham_metin="Test Isyeri 25 TRY",
                ham_veri={},
                islem_zamani=datetime(2026, 8, 19, tzinfo=UTC),
                tutar=Decimal("25.00"),
                para_birimi="TRY",
                aciklama="Test Isyeri",
                kayit_turu="TEST",
            )
            session.add(source_record)
            session.flush()

            result = islem_olustur(
                session,
                tur="GIDER",
                islem_zamani=source_record.islem_zamani,
                tutar=source_record.tutar,
                para_birimi=source_record.para_birimi,
                aciklama=source_record.aciklama or "Test",
                kaynak_finansal_urun_id=source.id,
                hedef_finansal_urun_id=None,
                olusturan_kullanici_id=creator.id,
                kaynak_kayit_id=source_record.id,
                kategori_tanimi_id=category.id,
                karsi_taraf_id=counterparty.id,
            )
            session.flush()

            link = session.scalar(select(IslemKaynagi).where(IslemKaynagi.islem_id == result["id"]))
            assignment = session.scalar(
                select(IslemKategoriAtamasi).where(IslemKategoriAtamasi.islem_id == result["id"])
            )
            party = session.scalar(
                select(IslemKarsiTarafi).where(IslemKarsiTarafi.islem_id == result["id"])
            )
            assert link is not None
            assert link.kaynak_kayit_id == source_record.id
            assert link.karar_kullanici_id == creator.id
            assert assignment is not None
            assert assignment.kategori_tanimi_id == category.id
            assert party is not None
            assert party.karsi_taraf_id == counterparty.id

            with pytest.raises(ValueError, match="zaten canonical"):
                islem_olustur(
                    session,
                    tur="GIDER",
                    islem_zamani=source_record.islem_zamani,
                    tutar=source_record.tutar,
                    para_birimi=source_record.para_birimi,
                    aciklama="Tekrar",
                    kaynak_finansal_urun_id=source.id,
                    hedef_finansal_urun_id=None,
                    olusturan_kullanici_id=creator.id,
                    kaynak_kayit_id=source_record.id,
                )
    finally:
        engine.dispose()


def test_islem_mutasyonu_eksik_hesabi_reddeder(tmp_path: Path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'gecersiz-islem.db'}")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as session, pytest.raises(ValueError, match="kaynak"):
            assert islemleri_listele(session, limit=10, offset=0) == []
            islem_olustur(
                session,
                tur="GIDER",
                islem_zamani=datetime(2026, 8, 19, tzinfo=UTC),
                tutar=Decimal("1"),
                para_birimi="TRY",
                aciklama="Test",
                kaynak_finansal_urun_id=None,
                hedef_finansal_urun_id=None,
                olusturan_kullanici_id=1,
            )
    finally:
        engine.dispose()


@pytest.mark.parametrize(
    ("tur", "tutar", "para_birimi", "aciklama", "hata"),
    [
        ("YANLIS", Decimal("1"), "TRY", "Test", "turu"),
        ("GIDER", Decimal("0"), "TRY", "Test", "pozitif"),
        ("GIDER", Decimal("1"), "TL", "Test", "uc harfli"),
        ("GIDER", Decimal("1"), "TRY", " ", "bos olamaz"),
        ("GELIR", Decimal("1"), "TRY", "Test", "hedef"),
    ],
)
def test_islem_mutasyonu_gecersiz_temel_sozlesmeyi_reddeder(
    tmp_path: Path,
    tur: str,
    tutar: Decimal,
    para_birimi: str,
    aciklama: str,
    hata: str,
) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'islem-sozlesme.db'}")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as session, pytest.raises(ValueError, match=hata):
            islem_olustur(
                session,
                tur=tur,
                islem_zamani=datetime(2026, 8, 19, tzinfo=UTC),
                tutar=tutar,
                para_birimi=para_birimi,
                aciklama=aciklama,
                kaynak_finansal_urun_id=None,
                hedef_finansal_urun_id=None,
                olusturan_kullanici_id=1,
            )
    finally:
        engine.dispose()


def test_islem_mutasyonu_gelir_iade_borc_ve_transfer_reddini_kapsar(tmp_path: Path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'islem-turleri.db'}")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as session:
            creator, source, target = _urunleri_hazirla(session)
            for tur, beklenen_tur, beklenen_yon in (
                ("GELIR", "GELIR_ETKISI", "ARTIS"),
                ("IADE", "GIDER_ETKISI", "AZALIS"),
            ):
                result = islem_olustur(
                    session,
                    tur=tur,
                    islem_zamani=datetime(2026, 8, 19, tzinfo=UTC),
                    tutar=Decimal("10"),
                    para_birimi="TRY",
                    aciklama=tur,
                    kaynak_finansal_urun_id=None,
                    hedef_finansal_urun_id=target.id,
                    olusturan_kullanici_id=creator.id,
                )
                first_leg = session.scalar(
                    select(IslemAyagi).where(
                        IslemAyagi.islem_id == result["id"], IslemAyagi.sira_no == 1
                    )
                )
                assert first_leg is not None
                assert (first_leg.ayak_turu, first_leg.yon) == (beklenen_tur, beklenen_yon)

            source.urun_turu = "KART_HESABI"
            debt = islem_olustur(
                session,
                tur="GIDER",
                islem_zamani=datetime(2026, 8, 19, tzinfo=UTC),
                tutar=Decimal("5"),
                para_birimi="TRY",
                aciklama="Kart harcamasi",
                kaynak_finansal_urun_id=source.id,
                hedef_finansal_urun_id=None,
                olusturan_kullanici_id=creator.id,
            )
            debt_leg = session.scalar(
                select(IslemAyagi).where(IslemAyagi.islem_id == debt["id"], IslemAyagi.sira_no == 1)
            )
            assert debt_leg is not None
            assert (debt_leg.ayak_turu, debt_leg.yon) == ("BORC", "ARTIS")

            with pytest.raises(ValueError, match="farkli"):
                islem_olustur(
                    session,
                    tur="TRANSFER",
                    islem_zamani=datetime(2026, 8, 19, tzinfo=UTC),
                    tutar=Decimal("1"),
                    para_birimi="TRY",
                    aciklama="Gecersiz",
                    kaynak_finansal_urun_id=target.id,
                    hedef_finansal_urun_id=target.id,
                    olusturan_kullanici_id=creator.id,
                )
            with pytest.raises(ValueError, match="bulunamadi"):
                islem_olustur(
                    session,
                    tur="GIDER",
                    islem_zamani=datetime(2026, 8, 19, tzinfo=UTC),
                    tutar=Decimal("1"),
                    para_birimi="TRY",
                    aciklama="Gecersiz urun",
                    kaynak_finansal_urun_id=999,
                    hedef_finansal_urun_id=None,
                    olusturan_kullanici_id=creator.id,
                )
    finally:
        engine.dispose()
