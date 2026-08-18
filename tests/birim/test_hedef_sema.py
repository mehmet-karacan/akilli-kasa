import os
import subprocess
import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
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
from akilli_kasa.domain import models  # noqa: F401
from akilli_kasa.finansal_urun.models import (
    FinansalUrun,
    FinansalUrunReferansi,
    FinansalUrunSahibi,
)
from akilli_kasa.hareket_hedef.models import IslemAyagi, KartHesabiOdemesi
from akilli_kasa.kimlik.models import Kisi, Kullanici, KullaniciKimlikSaglayici
from akilli_kasa.kisi_borcu.models import (
    DegerBirimi,
    KisiBorcIliskisi,
    KisiBorcKullandirimi,
)
from akilli_kasa.kredi_hedef.models import (
    KrediDurumGoruntusu,
    KrediOdemePlani,
    KrediPlanTaksiti,
    KrediSozlesmesi,
    KrediTaksitiBileseni,
)
from akilli_kasa.kurum.models import Kurum, KurumBirimi
from akilli_kasa.personel.models import (
    BordroKalemi,
    BordroKaydi,
    BordroYanHak,
    Istihdam,
    Personel,
    UcretBildirimiEslesmesi,
    UcretBildirimiKaniti,
    UcretSozlesmesi,
    YanHakTanimi,
)


def test_d1_tablo_ve_kolon_sirasi_sozlesmesi() -> None:
    beklenen_tablolar = {
        "kisi",
        "kullanici",
        "kullanici_kimlik_saglayici",
        "rol",
        "yetki",
        "rol_yetki",
        "kullanici_rol",
        "denetim_olayi",
    }
    assert beklenen_tablolar <= set(Base.metadata.tables)
    assert "aktor" not in Base.metadata.tables

    for tablo_adi in beklenen_tablolar:
        kolonlar = list(Base.metadata.tables[tablo_adi].columns.keys())
        assert kolonlar[0] == "id"
        assert "uuid" in kolonlar
        if "olusturulma_zamani" in kolonlar:
            assert kolonlar.index("uuid") < kolonlar.index("olusturulma_zamani")

    assert list(Base.metadata.tables["kullanici"].columns.keys()) == [
        "id",
        "kisi_id",
        "kullanici_adi",
        "gorunen_ad",
        "e_posta",
        "telefon",
        "kullanici_turu",
        "durum",
        "son_giris_zamani",
        "kapatilma_zamani",
        "kapatilma_nedeni",
        "uuid",
        "olusturulma_zamani",
        "olusturan_kullanici_id",
        "guncellenme_zamani",
        "guncelleyen_kullanici_id",
        "versiyon_no",
    ]
    assert list(Base.metadata.tables["kurum_birimi"].columns.keys()) == [
        "id",
        "kurum_id",
        "ust_kurum_birimi_id",
        "birim_kodu",
        "birim_turu",
        "durum",
        "ad",
        "sehir",
        "ulke_kodu",
        "aciklama",
        "uuid",
        "olusturulma_zamani",
        "olusturan_kullanici_id",
        "guncellenme_zamani",
        "guncelleyen_kullanici_id",
        "versiyon_no",
    ]


def test_kurum_tablo_ve_kolon_sirasi_sozlesmesi() -> None:
    assert list(Base.metadata.tables["kurum"].columns.keys()) == [
        "id",
        "kurum_kodu",
        "kurum_turu",
        "durum",
        "hukuki_unvan",
        "kisa_ad",
        "ulke_kodu",
        "swift_bic",
        "aciklama",
        "uuid",
        "olusturulma_zamani",
        "olusturan_kullanici_id",
        "guncellenme_zamani",
        "guncelleyen_kullanici_id",
        "versiyon_no",
    ]


def test_kaynak_islem_ve_hareket_hedef_kolon_sirasi_sozlesmesi() -> None:
    yeni_tablolar = {
        "kaynak_isleme",
        "belge_karantina_nedeni",
        "islem_ayagi",
        "islem_bileseni",
        "hesap_ekstresi",
        "hesap_ekstresi_satiri",
        "kart_ekstresi",
        "kart_ekstresi_satiri",
        "kart_taksit_plani",
        "kart_taksiti",
        "kart_taksit_yansimasi",
        "kart_hesabi_odemesi",
        "kart_ekstresi_odeme_dagitimi",
        "kredi_odeme_olayi",
        "kredi_odeme_dagitimi",
        "kredi_odeme_dagitimi_bileseni",
        "bordro_odeme_eslesmesi",
    }
    assert yeni_tablolar <= set(Base.metadata.tables)
    for tablo_adi in yeni_tablolar:
        kolonlar = list(Base.metadata.tables[tablo_adi].columns.keys())
        assert kolonlar[0] == "id"
        assert kolonlar.index("uuid") < kolonlar.index("olusturulma_zamani")

    assert list(IslemAyagi.__table__.columns.keys()) == [
        "id",
        "islem_id",
        "finansal_urun_id",
        "kisi_borc_iliskisi_id",
        "sira_no",
        "ayak_turu",
        "yon",
        "tutar",
        "para_birimi",
        "aciklama",
        "uuid",
        "olusturulma_zamani",
        "olusturan_kullanici_id",
    ]
    assert list(KartHesabiOdemesi.__table__.columns.keys()) == [
        "id",
        "kart_hesabi_id",
        "islem_id",
        "kaynak_kayit_id",
        "odeme_tarihi",
        "odeme_tutari",
        "para_birimi",
        "mutabakat_durumu",
        "uuid",
        "olusturulma_zamani",
        "olusturan_kullanici_id",
    ]


def test_finansal_urun_kolon_sirasi_sozlesmesi() -> None:
    assert list(Base.metadata.tables["finansal_urun"].columns) == list(
        FinansalUrun.__table__.columns
    )
    assert list(Base.metadata.tables["finansal_urun"].columns.keys()) == [
        "id",
        "kurum_id",
        "kurum_birimi_id",
        "ust_finansal_urun_id",
        "urun_kodu",
        "urun_turu",
        "durum",
        "detay_durumu",
        "acilis_tarihi",
        "kapanis_tarihi",
        "para_birimi",
        "ad",
        "aciklama",
        "uuid",
        "olusturulma_zamani",
        "olusturan_kullanici_id",
        "guncellenme_zamani",
        "guncelleyen_kullanici_id",
        "versiyon_no",
    ]
    assert FinansalUrunSahibi.__tablename__ == "finansal_urun_sahibi"
    assert FinansalUrunReferansi.__tablename__ == "finansal_urun_referansi"


def test_banka_kart_kolon_sirasi_sozlesmesi() -> None:
    beklenen = {
        "banka_hesabi": [
            "id",
            "finansal_urun_id",
            "hesap_turu",
            "hesap_numarasi_sonu",
            "iban_sonu",
            "sube_kodu",
            "acilis_amaci",
            "uuid",
            "olusturulma_zamani",
            "olusturan_kullanici_id",
        ],
        "ek_hesap": [
            "id",
            "finansal_urun_id",
            "bagli_banka_hesabi_id",
            "sozlesme_referansi",
            "kullandirim_faiz_orani",
            "baslangic_tarihi",
            "bitis_tarihi",
            "durum",
            "uuid",
            "olusturulma_zamani",
            "olusturan_kullanici_id",
        ],
        "ek_hesap_durum_goruntusu": [
            "id",
            "ek_hesap_id",
            "durum_zamani",
            "limit_tutari",
            "kullanilan_borc",
            "kalan_limit",
            "para_birimi",
            "kaynak_sistemi",
            "aciklama",
            "uuid",
            "olusturulma_zamani",
            "olusturan_kullanici_id",
        ],
        "kart_hesabi": [
            "id",
            "finansal_urun_id",
            "bagli_odeme_banka_hesabi_id",
            "kart_programi",
            "kart_segmenti",
            "hesap_kesim_gunu",
            "son_odeme_gunu",
            "otomatik_odeme_talimati_turu",
            "uuid",
            "olusturulma_zamani",
            "olusturan_kullanici_id",
        ],
        "kart": [
            "id",
            "kart_hesabi_id",
            "bagli_banka_hesabi_id",
            "kart_hamili_kisi_id",
            "yeniledigi_kart_id",
            "kart_sonu",
            "kart_turu",
            "kart_formu",
            "hamil_turu",
            "marka",
            "durum",
            "verilis_tarihi",
            "son_kullanma_ayi",
            "son_kullanma_yili",
            "kapama_tarihi",
            "kapama_nedeni",
            "ad",
            "uuid",
            "olusturulma_zamani",
            "olusturan_kullanici_id",
        ],
        "kart_durum_goruntusu": [
            "id",
            "kart_hesabi_id",
            "durum_zamani",
            "kart_limiti",
            "kullanilabilir_limit",
            "guncel_borc",
            "ekstre_borcu",
            "asgari_odeme",
            "gelecek_taksit_toplami",
            "para_birimi",
            "kaynak_sistemi",
            "aciklama",
            "uuid",
            "olusturulma_zamani",
            "olusturan_kullanici_id",
        ],
    }
    for tablo, kolonlar in beklenen.items():
        assert list(Base.metadata.tables[tablo].columns.keys()) == kolonlar

    assert BankaHesabi.__tablename__ == "banka_hesabi"
    assert EkHesap.__tablename__ == "ek_hesap"
    assert EkHesapDurumGoruntusu.__tablename__ == "ek_hesap_durum_goruntusu"
    assert KartHesabi.__tablename__ == "kart_hesabi"
    assert Kart.__tablename__ == "kart"
    assert KartDurumGoruntusu.__tablename__ == "kart_durum_goruntusu"


def test_kredi_kolon_sirasi_sozlesmesi() -> None:
    modeller = (
        KrediSozlesmesi,
        KrediOdemePlani,
        KrediPlanTaksiti,
        KrediTaksitiBileseni,
        KrediDurumGoruntusu,
    )
    for model in modeller:
        kolonlar = list(Base.metadata.tables[model.__tablename__].columns.keys())
        assert kolonlar[0] == "id"
        assert kolonlar.index("uuid") < kolonlar.index("olusturulma_zamani")

    assert list(Base.metadata.tables["kredi_sozlesmesi"].columns.keys()) == [
        "id",
        "finansal_urun_id",
        "bagli_odeme_banka_hesabi_id",
        "kredi_turu",
        "sozlesme_referansi",
        "durum",
        "kullandirim_tarihi",
        "planlanan_bitis_tarihi",
        "gercek_kapanis_tarihi",
        "kapanis_turu",
        "kapanis_nedeni",
        "kredi_tutari",
        "sozlesme_faiz_orani",
        "toplam_taksit_sayisi",
        "para_birimi",
        "uuid",
        "olusturulma_zamani",
        "olusturan_kullanici_id",
        "guncellenme_zamani",
        "guncelleyen_kullanici_id",
        "versiyon_no",
    ]


def test_personel_cekirdek_kolon_sirasi_sozlesmesi() -> None:
    beklenen = {
        "personel": [
            "id",
            "kisi_id",
            "personel_kodu",
            "durum",
            "ilk_ise_giris_tarihi",
            "son_isten_ayrilis_tarihi",
            "aciklama",
            "uuid",
            "olusturulma_zamani",
            "olusturan_kullanici_id",
            "guncellenme_zamani",
            "guncelleyen_kullanici_id",
            "versiyon_no",
        ],
        "istihdam": [
            "id",
            "personel_id",
            "isveren_kurum_id",
            "kurum_birimi_id",
            "istihdam_referansi",
            "durum",
            "baslangic_tarihi",
            "bitis_tarihi",
            "unvan",
            "aciklama",
            "uuid",
            "olusturulma_zamani",
            "olusturan_kullanici_id",
            "guncellenme_zamani",
            "guncelleyen_kullanici_id",
            "versiyon_no",
        ],
        "ucret_sozlesmesi": [
            "id",
            "istihdam_id",
            "kaynak_dosya_id",
            "yerine_gectigi_ucret_sozlesmesi_id",
            "revizyon_no",
            "ucret_turu",
            "durum",
            "gecerlilik_baslangic_tarihi",
            "gecerlilik_bitis_tarihi",
            "brut_ucret_tutari",
            "net_ucret_tutari",
            "para_birimi",
            "aciklama",
            "uuid",
            "olusturulma_zamani",
            "olusturan_kullanici_id",
            "guncellenme_zamani",
            "guncelleyen_kullanici_id",
            "versiyon_no",
        ],
        "yan_hak_tanimi": [
            "id",
            "istihdam_id",
            "saglayici_kurum_id",
            "yan_hak_kodu",
            "yan_hak_turu",
            "saglama_bicimi",
            "durum",
            "gecerlilik_baslangic_tarihi",
            "gecerlilik_bitis_tarihi",
            "ad",
            "aciklama",
            "uuid",
            "olusturulma_zamani",
            "olusturan_kullanici_id",
            "guncellenme_zamani",
            "guncelleyen_kullanici_id",
            "versiyon_no",
        ],
    }
    for tablo, kolonlar in beklenen.items():
        assert list(Base.metadata.tables[tablo].columns.keys()) == kolonlar

    assert Personel.__tablename__ == "personel"
    assert Istihdam.__tablename__ == "istihdam"
    assert UcretSozlesmesi.__tablename__ == "ucret_sozlesmesi"
    assert YanHakTanimi.__tablename__ == "yan_hak_tanimi"


def test_bordro_kanit_kolon_sirasi_sozlesmesi() -> None:
    beklenen = {
        "bordro_kaydi": [
            "id",
            "istihdam_id",
            "kaynak_dosya_id",
            "onceki_bordro_kaydi_id",
            "donem_tarihi",
            "revizyon_no",
            "durum",
            "aylik_net_ucret_tutari",
            "aylik_brut_ucret_tutari",
            "kazanc_toplam_tutari",
            "yasal_kesinti_toplam_tutari",
            "ek_kesinti_toplam_tutari",
            "toplam_odenen_tutari",
            "para_birimi",
            "aciklama",
            "uuid",
            "olusturulma_zamani",
            "olusturan_kullanici_id",
            "guncellenme_zamani",
            "guncelleyen_kullanici_id",
            "versiyon_no",
        ],
        "bordro_kalemi": [
            "id",
            "bordro_kaydi_id",
            "kaynak_kayit_id",
            "kalem_kodu",
            "kalem_turu",
            "deger_turu",
            "bordro_etkisi",
            "sira_no",
            "tutar",
            "sayisal_deger",
            "metin_degeri",
            "para_birimi",
            "ad",
            "aciklama",
            "uuid",
            "olusturulma_zamani",
            "olusturan_kullanici_id",
        ],
        "bordro_yan_hak": [
            "id",
            "bordro_kaydi_id",
            "yan_hak_tanimi_id",
            "bordro_kalemi_id",
            "tahakkuk_tutari",
            "para_birimi",
            "aciklama",
            "uuid",
            "olusturulma_zamani",
            "olusturan_kullanici_id",
        ],
        "ucret_bildirimi_kaniti": [
            "id",
            "istihdam_id",
            "kaynak_dosya_id",
            "bildirim_turu",
            "belge_tarihi",
            "gecerlilik_tarihi",
            "oran",
            "net_tutari",
            "para_birimi",
            "aciklama",
            "uuid",
            "olusturulma_zamani",
            "olusturan_kullanici_id",
        ],
        "ucret_bildirimi_eslesmesi": [
            "id",
            "ucret_bildirimi_kaniti_id",
            "ucret_sozlesmesi_id",
            "bordro_kalemi_id",
            "karar_kullanici_id",
            "karar_zamani",
            "eslesme_nedeni",
            "uuid",
            "olusturulma_zamani",
            "olusturan_kullanici_id",
        ],
    }
    for tablo, kolonlar in beklenen.items():
        assert list(Base.metadata.tables[tablo].columns.keys()) == kolonlar

    assert BordroKaydi.__tablename__ == "bordro_kaydi"
    assert BordroKalemi.__tablename__ == "bordro_kalemi"
    assert BordroYanHak.__tablename__ == "bordro_yan_hak"
    assert UcretBildirimiKaniti.__tablename__ == "ucret_bildirimi_kaniti"
    assert UcretBildirimiEslesmesi.__tablename__ == "ucret_bildirimi_eslesmesi"


def test_kurum_katalogu_temel_kisitlari(tmp_path: Path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'kurum.db'}")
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
        kurum = Kurum(
            kurum_kodu="ORNEK_BANKA",
            kurum_turu="BANKA",
            durum="AKTIF",
            kisa_ad="Ornek Banka",
            ulke_kodu="TR",
            uuid=uuid.uuid4(),
            olusturan_kullanici_id=sistem.id,
        )
        session.add(kurum)
        session.flush()
        session.add(
            KurumBirimi(
                kurum_id=kurum.id,
                birim_kodu="001",
                birim_turu="SUBE",
                durum="AKTIF",
                ad="Ornek Sube",
                ulke_kodu="TR",
                uuid=uuid.uuid4(),
                olusturan_kullanici_id=sistem.id,
            )
        )
        session.commit()

        session.add(
            Kurum(
                kurum_kodu="kucuk-harf",
                kurum_turu="BANKA",
                durum="AKTIF",
                kisa_ad="Gecersiz",
                uuid=uuid.uuid4(),
                olusturan_kullanici_id=sistem.id,
            )
        )
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()

    engine.dispose()


def test_insan_ve_teknik_kullanici_kisi_kurali(tmp_path: Path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'kimlik.db'}")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        sistem = Kullanici(
            id=100,
            kisi_id=None,
            kullanici_adi="test-system",
            gorunen_ad="Test System",
            kullanici_turu="SISTEM",
            durum="AKTIF",
            uuid=uuid.uuid4(),
            olusturan_kullanici_id=100,
        )
        session.add(sistem)
        session.commit()

        kisi = Kisi(
            ad="Ornek",
            soyad="Kisi",
            uuid=uuid.uuid4(),
            olusturan_kullanici_id=sistem.id,
        )
        session.add(kisi)
        session.flush()
        insan = Kullanici(
            kisi_id=kisi.id,
            kullanici_adi="ornek-kisi",
            gorunen_ad="Ornek Kisi",
            kullanici_turu="INSAN",
            durum="AKTIF",
            uuid=uuid.uuid4(),
            olusturan_kullanici_id=sistem.id,
        )
        session.add(insan)
        session.commit()

        session.add(
            Kullanici(
                kisi_id=kisi.id,
                kullanici_adi="gecersiz-system",
                gorunen_ad="Gecersiz",
                kullanici_turu="SISTEM",
                durum="AKTIF",
                uuid=uuid.uuid4(),
                olusturan_kullanici_id=sistem.id,
            )
        )
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()

    engine.dispose()


def test_kimlik_saglayici_issuer_subject_tekildir(tmp_path: Path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'idp.db'}")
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
        kisi = Kisi(
            ad="Ornek",
            soyad="Kisi",
            uuid=uuid.uuid4(),
            olusturan_kullanici_id=sistem.id,
        )
        session.add(kisi)
        session.flush()
        insan = Kullanici(
            kisi_id=kisi.id,
            kullanici_adi="ornek-kisi",
            gorunen_ad="Ornek Kisi",
            kullanici_turu="INSAN",
            durum="AKTIF",
            uuid=uuid.uuid4(),
            olusturan_kullanici_id=sistem.id,
        )
        session.add(insan)
        session.flush()
        session.add(
            KullaniciKimlikSaglayici(
                kullanici_id=insan.id,
                issuer="https://example.cloudflareaccess.com",
                subject="subject-1",
                audience="audience-1",
                baglanma_zamani=datetime(2026, 8, 17, tzinfo=UTC),
                uuid=uuid.uuid4(),
                olusturan_kullanici_id=sistem.id,
            )
        )
        session.commit()

        session.add(
            KullaniciKimlikSaglayici(
                kullanici_id=insan.id,
                issuer="https://example.cloudflareaccess.com",
                subject="subject-1",
                audience="audience-2",
                baglanma_zamani=datetime(2026, 8, 17, tzinfo=UTC),
                uuid=uuid.uuid4(),
                olusturan_kullanici_id=sistem.id,
            )
        )
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()

    engine.dispose()


def test_kisi_borcu_ana_birim_ve_degerleme_sozlesmesi(tmp_path: Path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'kisi-borcu.db'}")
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
        session.add_all([alacakli, borclu, dolar])
        session.flush()
        borc = KisiBorcIliskisi(
            alacakli_kisi_id=alacakli.id,
            borclu_kisi_id=borclu.id,
            deger_birimi_id=dolar.id,
            sozlesme_turu="SOZLU",
            durum="ACIK",
            baslangic_tarihi=date(2026, 1, 1),
            faiz_turu="FAIZSIZ",
            uuid=uuid.uuid4(),
            olusturan_kullanici_id=sistem.id,
        )
        session.add(borc)
        session.commit()
        session.add(
            KisiBorcKullandirimi(
                kisi_borc_iliskisi_id=borc.id,
                kullandirim_turu="ILK",
                kullandirim_tarihi=date(2026, 1, 1),
                miktar=Decimal("100.00"),
                deger_birimi_id=dolar.id,
                tl_birim_kuru_fiyati=Decimal("1.00"),
                uuid=uuid.uuid4(),
                olusturan_kullanici_id=sistem.id,
            )
        )
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()

        session.add(
            KisiBorcIliskisi(
                alacakli_kisi_id=alacakli.id,
                borclu_kisi_id=alacakli.id,
                deger_birimi_id=dolar.id,
                sozlesme_turu="SOZLU",
                durum="ACIK",
                baslangic_tarihi=date(2026, 1, 1),
                uuid=uuid.uuid4(),
                olusturan_kullanici_id=sistem.id,
            )
        )
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()

    engine.dispose()


def test_d1_migration_bootstrap_uuid_ve_append_only(tmp_path: Path) -> None:
    db_path = tmp_path / "migration.db"
    env = os.environ.copy()
    env["AKILLI_KASA_DB_URL"] = f"sqlite:///{db_path}"
    subprocess.run(["uv", "run", "alembic", "upgrade", "head"], check=True, env=env)
    engine = engine_olustur(f"sqlite:///{db_path}")

    with engine.begin() as connection:
        assert (
            connection.execute(
                text("SELECT count(*) FROM kullanici WHERE kullanici_turu = 'SISTEM'")
            ).scalar_one()
            == 3
        )
        assert (
            connection.execute(
                text("SELECT count(*) FROM kullanici WHERE olusturan_kullanici_id IS NULL")
            ).scalar_one()
            == 0
        )
        assert "aktor" not in inspect(connection).get_table_names()
        assert connection.execute(text("SELECT count(*) FROM deger_birimi")).scalar_one() == 7
        assert {
            satir[0]
            for satir in connection.execute(text("SELECT kod FROM deger_birimi ORDER BY kod")).all()
        } == {"TRY", "USD", "EUR", "XAU_GRAM", "XAU_CEYREK", "XAU_YARIM", "XAU_TAM"}

        bootstrap_id = connection.execute(
            text("SELECT id FROM kullanici WHERE kullanici_adi = 'system-bootstrap'")
        ).scalar_one()
        olay_uuid = uuid.uuid4().hex
        hedef_uuid = uuid.uuid4().hex
        connection.execute(
            text(
                "INSERT INTO denetim_olayi "
                "(yuruten_kullanici_id, hedef_turu, hedef_uuid, olay_turu, "
                "islem_kaynagi, uuid) VALUES "
                "(:kullanici_id, 'TEST', :hedef_uuid, 'TEST_OLAYI', 'SISTEM', :uuid)"
            ),
            {"kullanici_id": bootstrap_id, "hedef_uuid": hedef_uuid, "uuid": olay_uuid},
        )
        with pytest.raises(IntegrityError):
            connection.execute(
                text("UPDATE denetim_olayi SET aciklama = 'degisti' WHERE uuid = :uuid"),
                {"uuid": olay_uuid},
            )

    with engine.begin() as connection:
        bootstrap_id = connection.execute(
            text("SELECT id FROM kullanici WHERE kullanici_adi = 'system-bootstrap'")
        ).scalar_one()
        dolar_id = connection.execute(
            text("SELECT id FROM deger_birimi WHERE kod = 'USD'")
        ).scalar_one()
        taraf_idleri: list[int] = []
        for sira in (1, 2):
            taraf_idleri.append(
                connection.execute(
                    text(
                        "INSERT INTO kisi "
                        "(ad, soyad, uuid, olusturan_kullanici_id, versiyon_no) "
                        "VALUES (:ad, :soyad, :uuid, :kullanici_id, 1) RETURNING id"
                    ),
                    {
                        "ad": "Ornek",
                        "soyad": f"Taraf {sira}",
                        "uuid": uuid.uuid4().hex,
                        "kullanici_id": bootstrap_id,
                    },
                ).scalar_one()
            )
        borc_id = connection.execute(
            text(
                "INSERT INTO kisi_borc_iliskisi "
                "(alacakli_kisi_id, borclu_kisi_id, deger_birimi_id, "
                "sozlesme_turu, durum, baslangic_tarihi, faiz_turu, uuid, "
                "olusturan_kullanici_id, versiyon_no) VALUES "
                "(:alacakli, :borclu, :birim, 'SOZLU', 'ACIK', '2026-01-01', "
                "'FAIZSIZ', :uuid, :kullanici_id, 1) RETURNING id"
            ),
            {
                "alacakli": taraf_idleri[0],
                "borclu": taraf_idleri[1],
                "birim": dolar_id,
                "uuid": uuid.uuid4().hex,
                "kullanici_id": bootstrap_id,
            },
        ).scalar_one()
        kullandirim_uuid = uuid.uuid4().hex
        connection.execute(
            text(
                "INSERT INTO kisi_borc_kullandirimi "
                "(kisi_borc_iliskisi_id, kullandirim_turu, kullandirim_tarihi, "
                "miktar, deger_birimi_id, uuid, olusturan_kullanici_id) VALUES "
                "(:borc_id, 'ILK', '2026-01-01', 100, :birim, :uuid, :kullanici_id)"
            ),
            {
                "borc_id": borc_id,
                "birim": dolar_id,
                "uuid": kullandirim_uuid,
                "kullanici_id": bootstrap_id,
            },
        )
        with pytest.raises(IntegrityError):
            connection.execute(
                text("UPDATE kisi_borc_kullandirimi SET miktar = 99 WHERE uuid = :uuid"),
                {"uuid": kullandirim_uuid},
            )

    with engine.begin() as connection:
        lira_id = connection.execute(
            text("SELECT id FROM deger_birimi WHERE kod = 'TRY'")
        ).scalar_one()
        with pytest.raises(IntegrityError):
            connection.execute(
                text(
                    "INSERT INTO kisi_borc_kullandirimi "
                    "(kisi_borc_iliskisi_id, kullandirim_turu, kullandirim_tarihi, "
                    "miktar, deger_birimi_id, uuid, olusturan_kullanici_id) VALUES "
                    "(:borc_id, 'EK', '2026-01-02', 1, :birim, :uuid, :kullanici_id)"
                ),
                {
                    "borc_id": borc_id,
                    "birim": lira_id,
                    "uuid": uuid.uuid4().hex,
                    "kullanici_id": bootstrap_id,
                },
            )

    with engine.begin() as connection:
        bootstrap_id = connection.execute(
            text("SELECT id FROM kullanici WHERE kullanici_adi = 'system-bootstrap'")
        ).scalar_one()
        kurum_idleri: list[int] = []
        for sira in (1, 2):
            kurum_idleri.append(
                connection.execute(
                    text(
                        "INSERT INTO kurum "
                        "(kurum_kodu, kurum_turu, durum, kisa_ad, ulke_kodu, uuid, "
                        "olusturan_kullanici_id, versiyon_no) VALUES "
                        "(:kod, 'BANKA', 'AKTIF', :ad, 'TR', :uuid, :kullanici_id, 1) "
                        "RETURNING id"
                    ),
                    {
                        "kod": f"ORNEK_{sira}",
                        "ad": f"Ornek Kurum {sira}",
                        "uuid": uuid.uuid4().hex,
                        "kullanici_id": bootstrap_id,
                    },
                ).scalar_one()
            )
        birim_uuid = uuid.uuid4().hex
        ust_birim_id = connection.execute(
            text(
                "INSERT INTO kurum_birimi "
                "(kurum_id, birim_kodu, birim_turu, durum, ad, uuid, "
                "olusturan_kullanici_id, versiyon_no) VALUES "
                "(:kurum_id, '001', 'SUBE', 'AKTIF', 'Ornek Sube', :uuid, "
                ":kullanici_id, 1) RETURNING id"
            ),
            {
                "kurum_id": kurum_idleri[0],
                "uuid": birim_uuid,
                "kullanici_id": bootstrap_id,
            },
        ).scalar_one()

    with engine.begin() as connection:
        with pytest.raises(IntegrityError):
            connection.execute(
                text("UPDATE kurum_birimi SET uuid = :yeni WHERE uuid = :eski"),
                {"yeni": uuid.uuid4().hex, "eski": birim_uuid},
            )

    with engine.begin() as connection:
        with pytest.raises(IntegrityError):
            connection.execute(
                text(
                    "INSERT INTO kurum_birimi "
                    "(kurum_id, ust_kurum_birimi_id, birim_turu, durum, ad, uuid, "
                    "olusturan_kullanici_id, versiyon_no) VALUES "
                    "(:kurum_id, :ust_birim_id, 'SUBE', 'AKTIF', 'Gecersiz Alt Birim', "
                    ":uuid, :kullanici_id, 1)"
                ),
                {
                    "kurum_id": kurum_idleri[1],
                    "ust_birim_id": ust_birim_id,
                    "uuid": uuid.uuid4().hex,
                    "kullanici_id": bootstrap_id,
                },
            )

    engine.dispose()
