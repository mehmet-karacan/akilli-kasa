import uuid
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

import pytest
from sqlalchemy.orm import Session

from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.kimlik.models import Kisi, Kullanici
from akilli_kasa.kisi_borcu.models import DegerBirimi
from akilli_kasa.mutasyon.kisi_borcu import (
    kisi_borcu_degerleme_ekle,
    kisi_borcu_durumunu_guncelle,
    kisi_borcu_iliskisi_olustur,
    kisi_borcu_kullandirim_ekle,
    kisi_borcu_odeme_ekle,
    kisiler_listele,
)


@dataclass(frozen=True)
class Ortam:
    session: Session
    sistem_id: int
    alacakli_id: int
    borclu_id: int


@pytest.fixture
def ortam(tmp_path) -> Ortam:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'kisi-borcu-mutasyon.db'}")
    Base.metadata.create_all(engine)
    session = Session(engine)
    sistem = Kullanici(
        id=100,
        kullanici_adi="test-system",
        gorunen_ad="Test System",
        kullanici_turu="SISTEM",
        durum="AKTIF",
        uuid=uuid.uuid4(),
        olusturan_kullanici_id=100,
    )
    session.add(sistem)
    session.flush()
    alacakli = Kisi(
        ad="Ornek", soyad="Alacakli", uuid=uuid.uuid4(), olusturan_kullanici_id=sistem.id
    )
    borclu = Kisi(ad="Ornek", soyad="Borclu", uuid=uuid.uuid4(), olusturan_kullanici_id=sistem.id)
    dolar = DegerBirimi(
        kod="USD",
        tur="PARA",
        ad="ABD Dolari",
        olcu_birimi="para",
        ondalik_hassasiyeti=2,
        uuid=uuid.uuid4(),
        olusturan_kullanici_id=sistem.id,
    )
    lira = DegerBirimi(
        kod="TRY",
        tur="PARA",
        ad="Turk Lirasi",
        olcu_birimi="para",
        ondalik_hassasiyeti=2,
        uuid=uuid.uuid4(),
        olusturan_kullanici_id=sistem.id,
    )
    session.add_all([alacakli, borclu, dolar, lira])
    session.flush()
    session.commit()
    yield Ortam(session=session, sistem_id=sistem.id, alacakli_id=alacakli.id, borclu_id=borclu.id)
    session.close()
    engine.dispose()


def test_iliski_olustur_ilk_kullandirim_ile_birlikte_yazar(ortam: Ortam) -> None:
    detay = kisi_borcu_iliskisi_olustur(
        ortam.session,
        alacakli_kisi_id=ortam.alacakli_id,
        borclu_kisi_id=ortam.borclu_id,
        deger_birimi_kod="usd",
        baslangic_tarihi=date(2026, 1, 1),
        ilk_miktar=Decimal("100"),
        aciklama="Test borcu",
        olusturan_kullanici_id=ortam.sistem_id,
    )

    assert detay["kalan_miktar"] == Decimal("100")
    assert detay["deger_birimi"] == "USD"
    assert len(detay["kullandirimlar"]) == 1
    assert detay["kullandirimlar"][0]["tur"] == "ILK"


def test_iliski_olustur_ayni_kisi_hata_verir(ortam: Ortam) -> None:
    with pytest.raises(ValueError, match="farkli kisiler"):
        kisi_borcu_iliskisi_olustur(
            ortam.session,
            alacakli_kisi_id=ortam.alacakli_id,
            borclu_kisi_id=ortam.alacakli_id,
            deger_birimi_kod="USD",
            baslangic_tarihi=date(2026, 1, 1),
            ilk_miktar=Decimal("100"),
            aciklama="Test",
            olusturan_kullanici_id=ortam.sistem_id,
        )


def test_iliski_olustur_kismi_kur_alani_hata_verir(ortam: Ortam) -> None:
    with pytest.raises(ValueError, match="birlikte verilmelidir"):
        kisi_borcu_iliskisi_olustur(
            ortam.session,
            alacakli_kisi_id=ortam.alacakli_id,
            borclu_kisi_id=ortam.borclu_id,
            deger_birimi_kod="USD",
            baslangic_tarihi=date(2026, 1, 1),
            ilk_miktar=Decimal("100"),
            aciklama="Test",
            olusturan_kullanici_id=ortam.sistem_id,
            tl_birim_kuru_fiyati=Decimal("10"),
        )


def _borc_ac(ortam: Ortam) -> str:
    detay = kisi_borcu_iliskisi_olustur(
        ortam.session,
        alacakli_kisi_id=ortam.alacakli_id,
        borclu_kisi_id=ortam.borclu_id,
        deger_birimi_kod="USD",
        baslangic_tarihi=date(2026, 1, 1),
        ilk_miktar=Decimal("100"),
        aciklama="Test borcu",
        olusturan_kullanici_id=ortam.sistem_id,
    )
    return str(detay["uuid"])


def test_kullandirim_ek_ekler_ve_kalani_artirir(ortam: Ortam) -> None:
    iliski_uuid = _borc_ac(ortam)

    detay = kisi_borcu_kullandirim_ekle(
        ortam.session,
        iliski_uuid=iliski_uuid,
        tarih=date(2026, 1, 15),
        miktar=Decimal("50"),
        olusturan_kullanici_id=ortam.sistem_id,
    )

    assert detay["kalan_miktar"] == Decimal("150")
    assert len(detay["kullandirimlar"]) == 2
    assert detay["kullandirimlar"][1]["tur"] == "EK"


def test_odeme_ekler_ve_kalani_azaltir(ortam: Ortam) -> None:
    iliski_uuid = _borc_ac(ortam)

    detay = kisi_borcu_odeme_ekle(
        ortam.session,
        iliski_uuid=iliski_uuid,
        tarih=date(2026, 2, 1),
        odenen_miktar=Decimal("250"),
        odeme_deger_birimi_kod="TRY",
        anapara_karsiligi_miktar=Decimal("25"),
        olusturan_kullanici_id=ortam.sistem_id,
    )

    assert detay["kalan_miktar"] == Decimal("75")
    assert detay["odemeler"][0]["mutabakat_durumu"] == "ONAYLANDI"


def test_degerleme_ekle_kalan_miktar_ve_tl_karsiligini_hesaplar(ortam: Ortam) -> None:
    iliski_uuid = _borc_ac(ortam)

    detay = kisi_borcu_degerleme_ekle(
        ortam.session,
        iliski_uuid=iliski_uuid,
        tl_birim_kuru_fiyati=Decimal("40"),
        kur_fiyat_kaynagi="TCMB",
        olusturan_kullanici_id=ortam.sistem_id,
        degerleme_zamani=datetime(2026, 8, 25, 12),
    )

    assert detay["son_degerleme"]["kalan_miktar"] == Decimal("100")
    assert detay["son_degerleme"]["tl_karsiligi"] == Decimal("4000.00")
    assert detay["degerleme_gerekli"] is False


def test_durum_guncelle_kapanis_tarihi_olmadan_kapanamaz(ortam: Ortam) -> None:
    iliski_uuid = _borc_ac(ortam)

    with pytest.raises(ValueError, match="kapanis tarihi"):
        kisi_borcu_durumunu_guncelle(
            ortam.session,
            iliski_uuid=iliski_uuid,
            durum="KAPANDI",
            olusturan_kullanici_id=ortam.sistem_id,
        )


def test_durum_guncelle_iptal_eder(ortam: Ortam) -> None:
    iliski_uuid = _borc_ac(ortam)

    detay = kisi_borcu_durumunu_guncelle(
        ortam.session,
        iliski_uuid=iliski_uuid,
        durum="iptal",
        olusturan_kullanici_id=ortam.sistem_id,
        aciklama="Yanlislikla eklendi",
    )

    assert detay["durum"] == "IPTAL"

    with pytest.raises(ValueError, match="Sadece acik"):
        kisi_borcu_kullandirim_ekle(
            ortam.session,
            iliski_uuid=iliski_uuid,
            tarih=date(2026, 1, 20),
            miktar=Decimal("10"),
            olusturan_kullanici_id=ortam.sistem_id,
        )


def test_kisiler_listele_ad_soyad_dondurur(ortam: Ortam) -> None:
    kisiler = kisiler_listele(ortam.session)

    ad_soyadlar = {kisi["ad_soyad"] for kisi in kisiler}
    assert "Ornek Alacakli" in ad_soyadlar
    assert "Ornek Borclu" in ad_soyadlar
