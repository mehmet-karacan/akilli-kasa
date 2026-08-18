import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.kimlik.models import Kisi, Kullanici
from akilli_kasa.kisi_borcu.models import (
    DegerBirimi,
    KisiBorcDegerlemeGoruntusu,
    KisiBorcIliskisi,
    KisiBorcKullandirimi,
    KisiBorcOdemeOlayi,
)
from akilli_kasa.kisi_borcu.service import kisi_borcu_ozetleri


def test_kisi_borcu_asil_birim_odeme_ve_degerlemeyi_ayirir(tmp_path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'kisi-borcu-ozeti.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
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
            ad="Ornek",
            soyad="Alacakli",
            uuid=uuid.uuid4(),
            olusturan_kullanici_id=sistem.id,
        )
        borclu = Kisi(
            ad="Ornek",
            soyad="Borclu",
            uuid=uuid.uuid4(),
            olusturan_kullanici_id=sistem.id,
        )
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
        borc = KisiBorcIliskisi(
            alacakli_kisi_id=alacakli.id,
            borclu_kisi_id=borclu.id,
            deger_birimi_id=dolar.id,
            sozlesme_turu="DIJITAL_KAYIT",
            durum="ACIK",
            baslangic_tarihi=date(2026, 1, 1),
            faiz_turu="FAIZSIZ",
            uuid=uuid.uuid4(),
            olusturan_kullanici_id=sistem.id,
        )
        session.add(borc)
        session.flush()
        session.add_all(
            [
                KisiBorcKullandirimi(
                    kisi_borc_iliskisi_id=borc.id,
                    kullandirim_turu="ILK",
                    kullandirim_tarihi=date(2026, 1, 1),
                    miktar=Decimal("100"),
                    deger_birimi_id=dolar.id,
                    tl_birim_kuru_fiyati=Decimal("10"),
                    tl_karsiligi=Decimal("1000"),
                    kur_fiyat_zamani=datetime(2026, 1, 1, 12),
                    kur_fiyat_kaynagi="SENTETIK",
                    uuid=uuid.uuid4(),
                    olusturan_kullanici_id=sistem.id,
                ),
                KisiBorcOdemeOlayi(
                    kisi_borc_iliskisi_id=borc.id,
                    odeme_tarihi=date(2026, 2, 1),
                    odenen_miktar=Decimal("250"),
                    odeme_deger_birimi_id=lira.id,
                    anapara_karsiligi_miktar=Decimal("25"),
                    anapara_deger_birimi_id=dolar.id,
                    tl_birim_kuru_fiyati=Decimal("10"),
                    tl_karsiligi=Decimal("250"),
                    kur_fiyat_zamani=datetime(2026, 2, 1, 12),
                    kur_fiyat_kaynagi="SENTETIK",
                    odeme_turu="KISMI",
                    mutabakat_durumu="ONAYLANDI",
                    uuid=uuid.uuid4(),
                    olusturan_kullanici_id=sistem.id,
                ),
                KisiBorcDegerlemeGoruntusu(
                    kisi_borc_iliskisi_id=borc.id,
                    degerleme_zamani=datetime(2026, 2, 1, 12),
                    kalan_miktar=Decimal("75"),
                    deger_birimi_id=dolar.id,
                    tl_birim_kuru_fiyati=Decimal("12"),
                    tl_karsiligi=Decimal("900"),
                    kur_fiyat_kaynagi="SENTETIK",
                    uuid=uuid.uuid4(),
                    olusturan_kullanici_id=sistem.id,
                ),
            ]
        )
        session.commit()

        ozet = kisi_borcu_ozetleri(session)[0]

        assert ozet["deger_birimi"] == "USD"
        assert ozet["kalan_miktar"] == Decimal("75")
        assert ozet["degerleme_gerekli"] is False
        assert ozet["son_degerleme"]["tl_karsiligi"] == Decimal("900")

    engine.dispose()
