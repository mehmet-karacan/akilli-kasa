from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.kimlik.models import Kisi, Kullanici
from akilli_kasa.kurum.models import Kurum
from akilli_kasa.mutasyon.hesap import hesap_olustur, hesaplari_listele


def _baglam_hazirla(session: Session) -> tuple[Kullanici, Kurum]:
    migration = Kullanici(
        id=100,
        kullanici_adi="migration",
        gorunen_ad="Migration",
        kullanici_turu="SISTEM",
        durum="AKTIF",
        olusturan_kullanici_id=100,
    )
    session.add(migration)
    session.flush()
    person = Kisi(ad="Sentetik", soyad="Sahip", olusturan_kullanici_id=migration.id)
    session.add(person)
    session.flush()
    owner = Kullanici(
        kisi_id=person.id,
        kullanici_adi="local-owner",
        gorunen_ad="Yerel Sahip",
        kullanici_turu="INSAN",
        durum="AKTIF",
        olusturan_kullanici_id=migration.id,
    )
    bank = Kurum(
        kurum_kodu="TEST_BANKA",
        kurum_turu="BANKA",
        durum="AKTIF",
        kisa_ad="Test Bankasi",
        olusturan_kullanici_id=migration.id,
    )
    session.add_all([owner, bank])
    session.flush()
    return owner, bank


def test_hesap_mutasyonu_urun_alt_tur_ve_sahipligi_atomik_yazar(tmp_path: Path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'hesap-mutasyonu.db'}")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as session:
            owner, bank = _baglam_hazirla(session)
            result = hesap_olustur(
                session,
                ad="  Maas Hesabi  ",
                para_birimi="try",
                kurum_id=bank.id,
                hesap_turu="maas",
                hesap_numarasi_sonu="0964",
                iban_sonu="1645",
                olusturan_kullanici_id=owner.id,
            )
            session.commit()

            assert result["ad"] == "Maas Hesabi"
            assert result["urun_turu"] == "BANKA_HESABI"
            assert result["hesap_turu"] == "MAAS"
            assert result["para_birimi"] == "TRY"
            assert result["aktif"] is True
            assert hesaplari_listele(session) == [result]
    finally:
        engine.dispose()


@pytest.mark.parametrize(
    ("degisiklik", "hata"),
    [
        ({"ad": " "}, "bos olamaz"),
        ({"para_birimi": "TL"}, "uc harfli"),
        ({"hesap_turu": "YANLIS"}, "gecersiz"),
        ({"kurum_id": None}, "zorunludur"),
        ({"hesap_numarasi_sonu": "12A4"}, "dort rakam"),
    ],
)
def test_hesap_mutasyonu_gecersiz_sozlesmeyi_reddeder(
    tmp_path: Path, degisiklik: dict, hata: str
) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'gecersiz-hesap.db'}")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as session:
            owner, bank = _baglam_hazirla(session)
            veri = {
                "ad": "Test",
                "para_birimi": "TRY",
                "kurum_id": bank.id,
                "hesap_turu": "VADESIZ",
                "hesap_numarasi_sonu": None,
                "iban_sonu": None,
                "olusturan_kullanici_id": owner.id,
            }
            veri.update(degisiklik)
            with pytest.raises(ValueError, match=hata):
                hesap_olustur(session, **veri)
    finally:
        engine.dispose()


def test_hesap_mutasyonu_banka_ve_insan_sahibi_zorunlulugunu_dogrular(tmp_path: Path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'hesap-baglari.db'}")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as session:
            owner, bank = _baglam_hazirla(session)
            ortak = {
                "ad": "Test",
                "para_birimi": "TRY",
                "hesap_turu": "VADESIZ",
                "hesap_numarasi_sonu": None,
                "iban_sonu": None,
            }
            with pytest.raises(ValueError, match="banka kurumu"):
                hesap_olustur(
                    session,
                    kurum_id=999,
                    olusturan_kullanici_id=owner.id,
                    **ortak,
                )
            with pytest.raises(ValueError, match="insan kullanici"):
                hesap_olustur(
                    session,
                    kurum_id=bank.id,
                    olusturan_kullanici_id=999,
                    **ortak,
                )
    finally:
        engine.dispose()
