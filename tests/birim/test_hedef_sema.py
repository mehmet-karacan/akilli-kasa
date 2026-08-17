from datetime import date

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from akilli_kasa.db import hedef_modeller  # noqa: F401
from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.domain import models  # noqa: F401
from akilli_kasa.finans.models import FinansalUrun, FinansalUrunReferansi, Kurum
from akilli_kasa.kimlik.models import Aktor, Kullanici
from akilli_kasa.personel.models import Kisi


def test_pg2_tablo_ve_kolon_sirasi_sozlesmesi() -> None:
    beklenen_tablolar = {
        "aktor",
        "denetim_olayi",
        "finansal_urun",
        "finansal_urun_referansi",
        "finansal_urun_sahibi",
        "istihdam",
        "kaynak_isleme",
        "kisi",
        "kullanici",
        "kurum",
        "kurum_birimi",
        "personel",
    }
    assert beklenen_tablolar <= set(Base.metadata.tables)

    finansal_urun_kolonlari = list(Base.metadata.tables["finansal_urun"].columns.keys())
    assert finansal_urun_kolonlari[:4] == [
        "id",
        "kurum_id",
        "kurum_birimi_id",
        "ust_finansal_urun_id",
    ]
    assert finansal_urun_kolonlari[-5:] == [
        "olusturulma_zamani",
        "olusturan_aktor_id",
        "guncellenme_zamani",
        "guncelleyen_aktor_id",
        "satir_surumu",
    ]


def test_pg2_maskeli_referans_aktifken_tekildir(tmp_path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'hedef.db'}")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        aktor = Aktor(kod="test-sistem", tur="SISTEM", ad="Test Sistem", durum="AKTIF")
        session.add(aktor)
        session.flush()
        kisi = Kisi(ad="Ornek", soyad="Kisi", durum="AKTIF", olusturan_aktor_id=aktor.id)
        session.add(kisi)
        session.flush()
        kullanici = Kullanici(
            kisi_id=kisi.id,
            kimlik_saglayici="TEST",
            kimlik_saglayici_subject="ornek-subject",
            gorunen_ad="Ornek Kisi",
            durum="AKTIF",
            olusturan_aktor_id=aktor.id,
        )
        session.add(kullanici)
        session.flush()
        aktor.kullanici_id = kullanici.id

        kurum = Kurum(
            kod="ORNEK_BANKA",
            unvan="Ornek Banka A.S.",
            kisa_ad="Ornek Banka",
            normalize_ad="ornek banka",
            kurum_turu="BANKA",
            ulke_kodu="TR",
            durum="AKTIF",
            olusturan_aktor_id=aktor.id,
        )
        session.add(kurum)
        session.flush()
        urun = FinansalUrun(
            kurum_id=kurum.id,
            urun_turu="VADESIZ_HESAP",
            durum="AKTIF",
            acilis_tarihi=date(2026, 1, 1),
            para_birimi="TRY",
            ad="Test hesabi",
            olusturan_aktor_id=aktor.id,
        )
        session.add(urun)
        session.flush()
        referans = FinansalUrunReferansi(
            finansal_urun_id=urun.id,
            kurum_id=kurum.id,
            referans_turu="HESAP_NO",
            kaynak_sistem="TEST",
            maskeli_deger="**** 1234",
            son_dort="1234",
            normalize_hash="a" * 64,
            durum="AKTIF",
            olusturan_aktor_id=aktor.id,
        )
        session.add(referans)
        session.commit()

        session.add(
            FinansalUrunReferansi(
                finansal_urun_id=urun.id,
                kurum_id=kurum.id,
                referans_turu="HESAP_NO",
                kaynak_sistem="IKINCI_TEST",
                maskeli_deger="**** 1234",
                son_dort="1234",
                normalize_hash="a" * 64,
                durum="AKTIF",
                olusturan_aktor_id=aktor.id,
            )
        )
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()

    engine.dispose()


def test_pg2_gecersiz_urun_turu_reddedilir(tmp_path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'constraint.db'}")
    Base.metadata.create_all(engine)
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO kurum "
            "(public_id, kod, unvan, kisa_ad, normalize_ad, kurum_turu, ulke_kodu, durum, "
            "satir_surumu) VALUES "
            "('00000000000000000000000000000000', 'TEST', 'Test Kurum', 'Test', "
            "'test', 'BANKA', 'TR', 'AKTIF', 1)"
        )
        kurum_id = connection.exec_driver_sql(
            "SELECT id FROM kurum WHERE kod = 'TEST'"
        ).scalar_one()
        with pytest.raises(IntegrityError):
            connection.exec_driver_sql(
                "INSERT INTO finansal_urun "
                "(kurum_id, public_id, urun_turu, durum, para_birimi, ad, satir_surumu) "
                "VALUES (?, '11111111111111111111111111111111', 'BILINMEYEN', "
                "'AKTIF', 'TRY', 'Gecersiz', 1)",
                (kurum_id,),
            )
    engine.dispose()
