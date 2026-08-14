from datetime import datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.domain.models import Hesap, Islem, Kategori
from akilli_kasa.kategorilendirme.service import (
    diger_giderleri_yeniden_siniflandir,
    kategori_karari,
    kategorisiz_islemleri_siniflandir,
)


def test_turkce_buyuk_i_ile_baslayan_ilac_saglik_kategorisine_girer() -> None:
    assert kategori_karari("İlaçlar", "GIDER").alt == "Eczane ve ilaç"


def test_sigorta_hareketi_sigorta_kategorisine_girer() -> None:
    assert kategori_karari("Anadolu Sigorta taksiti", "GIDER").alt == "Diğer sigorta"


def test_gelen_para_yalniz_maas_ve_primse_gelir_sayilir() -> None:
    assert kategori_karari("Ağustos maaş ödemesi", "GELIR").alt == "Maaş"
    assert kategori_karari("Performans primi", "GELIR").alt == "Prim"
    assert kategori_karari("Başka hesaptan gelen", "GELIR").tur == "TRANSFER"


def test_iade_gelir_degil_harcama_duzeltmesidir() -> None:
    karar = kategori_karari("Sentetik mağaza iadesi", "GELIR")
    assert karar.tur == "IADE"
    assert karar.alt == "Harcama iadesi"


def test_kiralama_ifadesi_kira_kategorisine_girmez() -> None:
    assert kategori_karari("Sentetik araç kiralama", "GIDER").alt == "Araç kiralama"
    assert kategori_karari("Ağustos kira", "GIDER").alt == "Kira"


def test_kart_ve_banka_bilinmeyenleri_farkli_guvenli_gruplara_girer() -> None:
    assert kategori_karari("Sentetik kart harcaması", "GIDER", "kredi_karti").alt == (
        "Diğer alışveriş"
    )
    assert kategori_karari("Sentetik banka çıkışı", "GIDER", "banka").alt == (
        "Kişisel transfer ve destek"
    )


def test_banka_kaliplari_gider_olmayan_hareketleri_ayirir() -> None:
    assert kategori_karari("QR PARA ÇEKME S2110829", "GIDER").alt == "Nakit çekim"
    assert kategori_karari("KREDİ NO: 1 - ANAPARA TAHSİLAT", "GIDER").alt == "Borç ödemesi"
    assert kategori_karari("Altın alımı", "GIDER").alt == "Yatırım ve birikim"
    assert kategori_karari("HEDİYE BANKAM BENİMLE MAXIPUAN", "GIDER").raporlama_disi
    assert kategori_karari("Elektrik güvence bedeli", "TRANSFER").alt == ("Hesaplar arası transfer")
    assert (
        kategori_karari("GIDEN FAST - GÖNDERILEN,Mehmet Karac an,İş Bankası", "GIDER", "banka").tur
        == "TRANSFER"
    )
    assert kategori_karari("HESAPLAR ARASI TRANSFER", "GIDER", "banka").tur == "TRANSFER"


def test_diger_giderler_kaynak_hesabina_gore_dagitilir(tmp_path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'diger-gider.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        kart = Hesap(ad="Sentetik kart", tur="kredi_karti")
        banka = Hesap(ad="Sentetik banka", tur="banka")
        diger = Kategori(ad="Diğer gider", tur="GIDER")
        session.add_all([kart, banka, diger])
        session.flush()
        session.add_all(
            [
                Islem(
                    tur="GIDER",
                    islem_zamani=datetime(2026, 1, 2),
                    tutar=Decimal("10"),
                    aciklama="Bilinmeyen kart harcaması",
                    kaynak_hesap_id=kart.id,
                    kategori_id=diger.id,
                ),
                Islem(
                    tur="GIDER",
                    islem_zamani=datetime(2026, 1, 3),
                    tutar=Decimal("20"),
                    aciklama="Bilinmeyen banka çıkışı",
                    kaynak_hesap_id=banka.id,
                    kategori_id=diger.id,
                ),
            ]
        )
        session.commit()

        sonuc = diger_giderleri_yeniden_siniflandir(session)
        adlar = [
            session.get(Kategori, x.kategori_id).ad for x in session.query(Islem).order_by(Islem.id)
        ]

        assert sonuc == {"incelenen": 2, "gider": 2, "transfer": 0, "rapor_disi": 0, "kalan": 0}
        assert adlar == ["Diğer alışveriş", "Kişisel transfer ve destek"]


def test_kategoriler_ve_ozel_finansal_hareketler(tmp_path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'kategori.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add_all(
            [
                Islem(
                    tur="GIDER",
                    islem_zamani=datetime(2026, 1, 2),
                    tutar=Decimal("10"),
                    aciklama="Örnek ilaç ödemesi",
                ),
                Islem(
                    tur="GIDER",
                    islem_zamani=datetime(2026, 1, 3),
                    tutar=Decimal("20"),
                    aciklama="Kredi kartı ödeme",
                ),
                Islem(
                    tur="GIDER",
                    islem_zamani=datetime(2026, 1, 4),
                    tutar=Decimal("30"),
                    aciklama="Güncel bakiye",
                ),
                Islem(
                    tur="GIDER",
                    islem_zamani=datetime(2026, 1, 5),
                    tutar=Decimal("40"),
                    aciklama="Bilinmeyen harcama",
                ),
                Islem(
                    tur="GIDER",
                    islem_zamani=datetime(2026, 1, 6),
                    tutar=Decimal("50"),
                    aciklama="Örnek Bank’tan Diğer Bankasına EFT",
                ),
            ]
        )
        session.commit()
        sonuc = kategorisiz_islemleri_siniflandir(session)
        assert sonuc == {"kategorilendirilen": 5, "transfer": 2, "rapor_disi": 1}
        islemler = list(session.query(Islem).order_by(Islem.id))
        kategori_adlari = [session.get(Kategori, x.kategori_id).ad for x in islemler]
        assert kategori_adlari == [
            "Eczane ve ilaç",
            "Kart ödemesi",
            "Bakiye bildirimi",
            "Diğer gider",
            "Hesaplar arası transfer",
        ]
        assert islemler[1].tur == "TRANSFER"
        assert islemler[1].kaynak_hesap_id != islemler[1].hedef_hesap_id
        assert islemler[2].raporlama_disi
        assert islemler[4].tur == "TRANSFER"
        assert all(x.kategori_id is not None for x in islemler)
