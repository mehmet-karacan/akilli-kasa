from datetime import datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from akilli_kasa.analiz.service import (
    aylik_ozet,
    banka_dosyalari,
    borc_ozeti,
    dashboard_ozeti,
    finans_ozeti,
    son_hareketler,
)
from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.domain.models import BorcKalemi, Hesap, Islem, Kategori, KaynakDosya


def test_transfer_ozeti_bozmaz(tmp_path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'a.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        s.add_all(
            [
                Islem(
                    tur="GELIR",
                    islem_zamani=datetime(2026, 1, 1),
                    tutar=Decimal("100"),
                    aciklama="Sentetik",
                ),
                Islem(
                    tur="GIDER",
                    islem_zamani=datetime(2026, 1, 2),
                    tutar=Decimal("30"),
                    aciklama="Sentetik",
                ),
                Islem(
                    tur="TRANSFER",
                    islem_zamani=datetime(2026, 1, 3),
                    tutar=Decimal("50"),
                    aciklama="Sentetik",
                ),
                Islem(
                    tur="IADE",
                    islem_zamani=datetime(2026, 1, 4),
                    tutar=Decimal("5"),
                    aciklama="Sentetik iade",
                ),
            ]
        )
        s.commit()
        assert finans_ozeti(s) == {
            "gelir": Decimal("100.00"),
            "gider": Decimal("25.00"),
            "iade": Decimal("5.00"),
            "net": Decimal("75.00"),
        }
        assert aylik_ozet(s)[0] == {
            "donem": "2026-01",
            "gelir": Decimal("100.00"),
            "gider": Decimal("25.00"),
            "net": Decimal("75.00"),
        }
        dashboard = dashboard_ozeti(s)
        assert dashboard["ozet"]["islem_sayisi"] == 3
        assert dashboard["ozet"]["bekleyen_aday_sayisi"] == 0
        assert dashboard["gider_kategorileri"] == [
            {"kategori": "Kategorisiz", "tutar": Decimal("30.00"), "islem_sayisi": 1},
            {"kategori": "İade düşümü", "tutar": Decimal("-5.00"), "islem_sayisi": 1},
        ]
        assert dashboard["gelir_kategorileri"][0]["tutar"] == Decimal("100.00")
        assert [x["islem_turu"] for x in dashboard["son_hareketler"]] == [
            "IADE",
            "TRANSFER",
            "TRANSFER",
            "GIDER",
            "GELIR",
        ]
        assert [x["yon"] for x in dashboard["son_hareketler"]][1:3] == ["CIKIS", "GIRIS"]


def test_aylik_ozet_donemleri_ay_bazinda_gruplar_ve_sirali_dondurur(tmp_path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'aylik-ozet.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        s.add_all(
            [
                Islem(
                    tur="GELIR",
                    islem_zamani=datetime(2026, 3, 5),
                    tutar=Decimal("10"),
                    aciklama="Mart ilk",
                ),
                Islem(
                    tur="GELIR",
                    islem_zamani=datetime(2026, 3, 20),
                    tutar=Decimal("15"),
                    aciklama="Mart ikinci",
                ),
                Islem(
                    tur="GELIR",
                    islem_zamani=datetime(2026, 11, 1),
                    tutar=Decimal("40"),
                    aciklama="Kasim",
                ),
            ]
        )
        s.commit()
        ozet = aylik_ozet(s, yil=2026)

        assert [satir["donem"] for satir in ozet] == ["2026-11", "2026-03"]
        donemler = {satir["donem"]: satir["gelir"] for satir in ozet}
        assert donemler["2026-03"] == Decimal("25.00")
        assert donemler["2026-11"] == Decimal("40.00")


def test_dashboard_hesap_ve_kart_hareketlerini_ayri_ozetler(tmp_path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'hesap-ozeti.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        banka = Hesap(ad="Sentetik banka", tur="banka")
        kart = Hesap(
            ad="Sentetik kart 9999",
            tur="kredi_karti",
            limit_tutari=Decimal("1000"),
            aktif=False,
        )
        s.add_all([banka, kart])
        s.flush()
        s.add_all(
            [
                Islem(
                    tur="GIDER",
                    islem_zamani=datetime(2026, 1, 2),
                    tutar=Decimal("125"),
                    aciklama="Sentetik harcama",
                    kaynak_hesap_id=kart.id,
                ),
                Islem(
                    tur="TRANSFER",
                    islem_zamani=datetime(2026, 1, 3),
                    tutar=Decimal("100"),
                    aciklama="Sentetik ödeme",
                    kaynak_hesap_id=banka.id,
                    hedef_hesap_id=kart.id,
                ),
            ]
        )
        s.commit()

        hesaplar = dashboard_ozeti(s)["hesaplar"]
        kart_ozeti = next(x for x in hesaplar if x["tur"] == "kredi_karti")
        assert kart_ozeti["aktif"] is False
        assert kart_ozeti["limit_tutari"] == Decimal("1000.00")
        assert kart_ozeti["giris"] == Decimal("100.00")
        assert kart_ozeti["cikis"] == Decimal("125.00")
        assert kart_ozeti["net_hareket"] == Decimal("-25.00")
        hareketler = dashboard_ozeti(s)["son_hareketler"]
        assert [x["hesap"] for x in hareketler[:2]] == ["Sentetik banka", "Sentetik kart 9999"]
        assert [x["yon"] for x in hareketler[:2]] == ["CIKIS", "GIRIS"]


def test_dis_transfer_banka_adi_aciklamadan_gosterilir(tmp_path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'dis-transfer.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        halkbank = Hesap(ad="Halkbank sentetik hesap", tur="banka")
        dis_hesap = Hesap(ad="Dış transfer karşı hesabı", tur="gecis", aktif=False)
        s.add_all([halkbank, dis_hesap])
        s.flush()
        s.add(
            Islem(
                tur="TRANSFER",
                islem_zamani=datetime(2026, 2, 13),
                tutar=Decimal("250"),
                aciklama="Sentetik transfer, Yapi ve Kredi Bankasi A.S.",
                kaynak_hesap_id=halkbank.id,
                hedef_hesap_id=dis_hesap.id,
            )
        )
        s.commit()

        hareketler = son_hareketler(s, yil=2026, tur="TRANSFER", limit=20)

        assert hareketler[0]["hesap"] == "Halkbank sentetik hesap"
        assert hareketler[0]["karsi_hesap"] == "Yapı Kredi"
        assert hareketler[1]["hesap"] == "Yapı Kredi"
        assert hareketler[1]["karsi_hesap"] == "Halkbank sentetik hesap"


def test_hareket_detayi_tur_ve_kategoriyle_filtrelenir(tmp_path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'hareket-detayi.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        market = Kategori(ad="Sentetik Market", tur="GIDER")
        diger = Kategori(ad="Sentetik Diger", tur="GIDER")
        s.add_all([market, diger])
        s.flush()
        s.add_all(
            [
                Islem(
                    tur="GIDER",
                    islem_zamani=datetime(2026, 2, 1),
                    tutar=Decimal("25"),
                    aciklama="Sentetik market",
                    kategori_id=market.id,
                ),
                Islem(
                    tur="GIDER",
                    islem_zamani=datetime(2026, 2, 2),
                    tutar=Decimal("40"),
                    aciklama="Sentetik diger",
                    kategori_id=diger.id,
                ),
                Islem(
                    tur="GELIR",
                    islem_zamani=datetime(2026, 2, 3),
                    tutar=Decimal("100"),
                    aciklama="Sentetik gelir",
                ),
            ]
        )
        s.commit()

        market_hareketleri = son_hareketler(
            s, yil=2026, tur="GIDER", kategori="Sentetik Market", limit=20
        )
        gelir_hareketleri = son_hareketler(s, yil=2026, tur="GELIR", limit=20)

        assert [x["aciklama"] for x in market_hareketleri] == ["Sentetik market"]
        assert [x["aciklama"] for x in gelir_hareketleri] == ["Sentetik gelir"]


def test_raporlar_2026_oncesini_dislar_ve_banka_bazinda_gruplar(tmp_path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'banka-dosyasi.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        hesap = Hesap(ad="İş Bankası sentetik kart", tur="kredi_karti")
        s.add(hesap)
        s.flush()
        s.add_all(
            [
                Islem(
                    tur="GIDER",
                    islem_zamani=datetime(2025, 12, 31),
                    tutar=Decimal("900"),
                    aciklama="Rapor oncesi sentetik",
                    kaynak_hesap_id=hesap.id,
                ),
                Islem(
                    tur="GIDER",
                    islem_zamani=datetime(2026, 1, 2),
                    tutar=Decimal("100"),
                    aciklama="Sentetik harcama",
                    kaynak_hesap_id=hesap.id,
                ),
                Islem(
                    tur="TRANSFER",
                    islem_zamani=datetime(2026, 1, 3),
                    tutar=Decimal("80"),
                    aciklama="Sentetik kart odemesi",
                    hedef_hesap_id=hesap.id,
                ),
            ]
        )
        s.commit()

        assert finans_ozeti(s)["gider"] == Decimal("100.00")
        dosya = banka_dosyalari(s, 2026)
        assert dosya["en_erken_tarih"] == "2026-01-01"
        assert dosya["kurumlar"][0]["banka"] == "İş Bankası"
        kart = dosya["kurumlar"][0]["kartlar"][0]
        assert kart["harcama"] == Decimal("100.00")
        assert kart["odeme"] == Decimal("80.00")
        assert kart["donem_farki"] == Decimal("-20.00")


def test_dashboard_secilen_yili_tum_ozetlere_uygular(tmp_path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'yillik-dashboard.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        hesap = Hesap(ad="Sentetik yıllık hesap", tur="banka")
        s.add(hesap)
        s.flush()
        s.add_all(
            [
                Islem(
                    tur="GELIR",
                    islem_zamani=datetime(2026, 6, 1),
                    tutar=Decimal("100"),
                    aciklama="2026 sentetik gelir",
                    hedef_hesap_id=hesap.id,
                ),
                Islem(
                    tur="GIDER",
                    islem_zamani=datetime(2027, 2, 1),
                    tutar=Decimal("40"),
                    aciklama="2027 sentetik gider",
                    kaynak_hesap_id=hesap.id,
                ),
            ]
        )
        s.commit()

        rapor_2026 = dashboard_ozeti(s, yil=2026)
        rapor_haziran_2026 = dashboard_ozeti(s, yil=2026, ay=6)
        rapor_mayis_2026 = dashboard_ozeti(s, yil=2026, ay=5)
        rapor_2027 = dashboard_ozeti(s, yil=2027)

        assert rapor_2026["yil"] == 2026
        assert rapor_2026["ozet"]["gelir"] == Decimal("100.00")
        assert rapor_2026["ozet"]["gider"] == Decimal("0")
        assert rapor_2026["aylar"][0]["donem"] == "2026-06"
        assert rapor_2026["hesaplar"][0]["giris"] == Decimal("100.00")
        assert [x["aciklama"] for x in rapor_2026["son_hareketler"]] == ["2026 sentetik gelir"]
        assert rapor_haziran_2026["ay"] == 6
        assert rapor_haziran_2026["ozet"]["gelir"] == Decimal("100.00")
        assert rapor_mayis_2026["ozet"]["gelir"] == Decimal("0")
        assert rapor_mayis_2026["son_hareketler"] == []

        assert rapor_2027["yil"] == 2027
        assert rapor_2027["ozet"]["gelir"] == Decimal("0")
        assert rapor_2027["ozet"]["gider"] == Decimal("40.00")
        assert rapor_2027["aylar"][0]["donem"] == "2027-02"
        assert rapor_2027["hesaplar"][0]["cikis"] == Decimal("40.00")
        assert [x["aciklama"] for x in rapor_2027["son_hareketler"]] == ["2027 sentetik gider"]


def test_borc_ozeti_yalniz_aktif_ve_kaynakli_kalemleri_toplar(tmp_path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'borc-ozeti.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        kaynak = KaynakDosya(
            sha256="a" * 64,
            orijinal_ad="sentetik.png",
            saklanan_yol="sentetik.png",
            kaynak_turu="borc_ozeti_gorsel",
            mime_turu="image/png",
            boyut_bayt=1,
            durum="TAMAMLANDI",
        )
        s.add(kaynak)
        s.flush()
        s.add_all(
            [
                BorcKalemi(
                    kaynak_dosya_id=kaynak.id,
                    banka="Sentetik Banka",
                    tur="KREDI_KARTI",
                    tutar=Decimal("300"),
                    durum_tarihi=datetime(2026, 8, 14),
                ),
                BorcKalemi(
                    kaynak_dosya_id=kaynak.id,
                    banka="Sentetik Banka",
                    tur="KREDI",
                    tutar=Decimal("500"),
                    durum_tarihi=datetime(2026, 8, 14),
                ),
                BorcKalemi(
                    kaynak_dosya_id=kaynak.id,
                    banka="Sentetik Banka",
                    tur="ESKI_OZET",
                    tutar=Decimal("9999"),
                    durum_tarihi=datetime(2026, 1, 1),
                    aktif=False,
                ),
            ]
        )
        s.commit()

        ozet = borc_ozeti(s)
        assert ozet["toplam"] == Decimal("800.00")
        assert ozet["kurumlar"] == [{"banka": "Sentetik Banka", "tutar": Decimal("800.00")}]
        assert len(ozet["kalemler"]) == 2
