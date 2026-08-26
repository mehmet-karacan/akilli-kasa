"""Hesap ekstresi parser testleri (import sozlesmesi 5.1).

Butun fixture'lar SENTETIKTIR.
"""

from __future__ import annotations

import sys
from datetime import date, time
from decimal import Decimal
from pathlib import Path

import pytest

from akilli_kasa.v2.ice_aktarma.cikarici import MetinKaynagi, SayfaMetni
from akilli_kasa.v2.ice_aktarma.karantina import KarantinaKodu
from akilli_kasa.v2.parserlar.hesap_ekstresi import (
    HalkbankHesapEkstresiPdfParserV2,
    HareketSatiri,
    IsbankHesapEkstresiPdfParserV2,
    ZincirYonu,
    basligi_coz,
    yerlesimi_kanitla,
    zinciri_dogrula,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

HALKBANK_BASLIK = (
    "HALKBANK\nHesap No :****1234\nIBAN :TR12 0006 4000 0011 2345 6789 01\nPara Birimi :TRY\n"
)

#: Artan sirali, bakiye zinciri tutan sentetik hareketler.
HALKBANK_HAREKETLER = (
    "01-01-2026 100,00 1.100,00 ORNEK MARKET\n"
    "02-01-2026 -50,00 1.050,00 ORNEK ECZANE\n"
    "03-01-2026 200,00 1.250,00 ORNEK HAVALE\n"
    "04-01-2026 -25,00 1.225,00 ORNEK UCRET\n"
    "05-01-2026 -75,00 1.150,00 ORNEK POS\n"
    "06-01-2026 300,00 1.450,00 ORNEK GELIR\n"
)

ISBANK_BASLIK = "TÜRKİYE İŞ BANKASI\nIBAN : TR12 0006 4000 0011 2345 6789 01\n"

#: Azalan sirali (yeniden eskiye), bakiye zinciri tutan hareketler.
ISBANK_HAREKETLER = (
    "06/01/2026-10:00:00 AN 300,00 1.450,00 ORNEK GELIR\n"
    "05/01/2026-09:00:00 AN -75,00 1.150,00 ORNEK POS\n"
    "04/01/2026-08:00:00 AN -25,00 1.225,00 ORNEK UCRET\n"
    "03/01/2026-07:00:00 AN 200,00 1.250,00 ORNEK HAVALE\n"
    "02/01/2026-06:00:00 AN -50,00 1.050,00 ORNEK ECZANE\n"
    "01/01/2026-05:00:00 AN 100,00 1.100,00 ORNEK MARKET\n"
)


def _sayfa(metin: str, sayfa_no: int = 1) -> SayfaMetni:
    return SayfaMetni(sayfa_no=sayfa_no, metin=metin, kaynak=MetinKaynagi.METIN_KATMANI)


def _hareket(sira: int, tutar: str, bakiye: str) -> HareketSatiri:
    return HareketSatiri(
        sira_no=sira,
        sayfa_no=1,
        islem_tarihi=date(2026, 1, sira),
        islem_saati=None,
        tutar=Decimal(tutar),
        satir_sonrasi_bakiye=None,
        aciklama="ornek",
        ham_metin="ornek",
        tutar_adaylari=(Decimal(tutar), Decimal(bakiye)),
    )


# --- Baslik cozumleme -------------------------------------------------------


def test_etiketli_baslik_alanlari_cozulur() -> None:
    baslik = basligi_coz(HALKBANK_BASLIK)
    assert baslik.deger("Hesap No") == "****1234"
    assert baslik.deger("Para Birimi") == "TRY"


def test_baslik_bulunmayan_etiket_none_doner() -> None:
    assert basligi_coz(HALKBANK_BASLIK).deger("Olmayan Etiket") is None


def test_baslik_bosluklu_iki_nokta_bicimini_de_cozer() -> None:
    """Halkbank 'Etiket :Deger', Is Bankasi 'Etiket : Deger' yazar."""

    assert basligi_coz("IBAN : TR12\n").deger("IBAN") == "TR12"


# --- Yerlesim kanitlama -----------------------------------------------------


def test_artan_zincir_kanitlanir() -> None:
    hareketler = [
        _hareket(1, "100.00", "1100.00"),
        _hareket(2, "-50.00", "1050.00"),
        _hareket(3, "200.00", "1250.00"),
        _hareket(4, "-25.00", "1225.00"),
        _hareket(5, "-75.00", "1150.00"),
        _hareket(6, "300.00", "1450.00"),
    ]
    yerlesim = yerlesimi_kanitla(hareketler)
    assert yerlesim is not None
    assert yerlesim.yon is ZincirYonu.ARTAN
    assert (yerlesim.tutar_indeksi, yerlesim.bakiye_indeksi) == (0, 1)
    assert yerlesim.oran == 1.0


def test_azalan_zincir_kanitlanir() -> None:
    """Ekstreler her iki yonde de gelebilir; yon VARSAYILMAZ."""

    artan = [
        _hareket(1, "100.00", "1100.00"),
        _hareket(2, "-50.00", "1050.00"),
        _hareket(3, "200.00", "1250.00"),
        _hareket(4, "-25.00", "1225.00"),
        _hareket(5, "-75.00", "1150.00"),
        _hareket(6, "300.00", "1450.00"),
    ]
    yerlesim = yerlesimi_kanitla(list(reversed(artan)))
    assert yerlesim is not None
    assert yerlesim.yon is ZincirYonu.AZALAN


def test_zincir_kanitlanamazsa_none_doner() -> None:
    """Kanitlanamayan yerlesimde bakiye HESAPLANMAZ."""

    rastgele = [_hareket(sira, "100.00", str(sira * 7)) for sira in range(1, 8)]
    assert yerlesimi_kanitla(rastgele) is None


def test_tek_satirda_zincir_kanitlanmaz() -> None:
    assert yerlesimi_kanitla([_hareket(1, "100.00", "1100.00")]) is None


def test_eksik_aday_zinciri_curutmez() -> None:
    """Eksik veri ihlal DEGILDIR; yalniz kanit saglamaz."""

    hareketler = [
        _hareket(1, "100.00", "1100.00"),
        _hareket(2, "-50.00", "1050.00"),
        _hareket(3, "200.00", "1250.00"),
        _hareket(4, "-25.00", "1225.00"),
        _hareket(5, "-75.00", "1150.00"),
        _hareket(6, "300.00", "1450.00"),
    ]
    # Ortadaki satir tek aday tasisin.
    eksik = HareketSatiri(
        sira_no=7,
        sayfa_no=1,
        islem_tarihi=date(2026, 1, 7),
        islem_saati=None,
        tutar=Decimal("10.00"),
        satir_sonrasi_bakiye=None,
        aciklama="ornek",
        ham_metin="ornek",
        tutar_adaylari=(Decimal("10.00"),),
    )
    yerlesim = yerlesimi_kanitla([*hareketler, eksik])
    assert yerlesim is not None
    assert not zinciri_dogrula([*hareketler, eksik], yerlesim)


def test_celisen_bakiye_ihlal_uretir() -> None:
    """Dogrulama V-H4 - Celisen veri BAKIYE_ZINCIRI_TUTARSIZ uretir."""

    hareketler = [
        _hareket(1, "100.00", "1100.00"),
        _hareket(2, "-50.00", "1050.00"),
        _hareket(3, "200.00", "1250.00"),
        _hareket(4, "-25.00", "1225.00"),
        _hareket(5, "-75.00", "1150.00"),
        _hareket(6, "300.00", "1450.00"),
        _hareket(7, "100.00", "9999.00"),
    ]
    yerlesim = yerlesimi_kanitla(hareketler)
    assert yerlesim is not None
    ihlaller = zinciri_dogrula(hareketler, yerlesim)
    assert len(ihlaller) == 1
    assert ihlaller[0].kod is KarantinaKodu.BAKIYE_ZINCIRI_TUTARSIZ
    assert ihlaller[0].satir_no == 7


# --- Uctan uca parse --------------------------------------------------------


def test_halkbank_ekstresi_cozulur() -> None:
    sayfalar = [_sayfa(HALKBANK_BASLIK + HALKBANK_HAREKETLER)]
    sonuc = HalkbankHesapEkstresiPdfParserV2().parse(Path("ornek.pdf"), sayfalar)

    assert sonuc.gecerli, [i.mesaj for i in sonuc.ihlaller]
    assert len(sonuc.satirlar) == 6
    assert sonuc.ozet_alanlari["bakiye_zinciri_kanitlandi"] is True
    assert sonuc.ozet_alanlari["zincir_yonu"] == "ARTAN"


def test_isbank_ekstresi_saat_bilgisini_korur() -> None:
    sayfalar = [_sayfa(ISBANK_BASLIK + ISBANK_HAREKETLER)]
    sonuc = IsbankHesapEkstresiPdfParserV2().parse(Path("ornek.pdf"), sayfalar)

    assert sonuc.gecerli, [i.mesaj for i in sonuc.ihlaller]
    assert len(sonuc.satirlar) == 6
    ilk = sonuc.satirlar[0]
    assert ilk.islem_zamani is not None
    assert ilk.islem_zamani.time() == time(10, 0)
    assert sonuc.ozet_alanlari["zincir_yonu"] == "AZALAN"


def test_saatsiz_isbank_satiri_zaman_uretmez() -> None:
    """Kural N-06 - Belge saat vermiyorsa saat UYDURULMAZ."""

    metin = ISBANK_BASLIK + "01/01/2026 100,00 1.100,00 ORNEK\n"
    sonuc = IsbankHesapEkstresiPdfParserV2().parse(Path("o.pdf"), [_sayfa(metin)])
    assert sonuc.satirlar[0].islem_zamani is None
    assert sonuc.satirlar[0].islem_tarihi == date(2026, 1, 1)


def test_kurum_capasi_yoksa_karantina() -> None:
    """Dosya adi degil BELGE ICERIGI otoritedir."""

    metin = "BASKA BANKA\n01-01-2026 100,00 1.100,00 ORNEK\n"
    sonuc = HalkbankHesapEkstresiPdfParserV2().parse(Path("halkbank.pdf"), [_sayfa(metin)])
    assert not sonuc.gecerli
    assert sonuc.ihlaller[0].kod is KarantinaKodu.BELGE_AILESI_BELIRSIZ


def test_hareket_yoksa_karantina() -> None:
    sonuc = HalkbankHesapEkstresiPdfParserV2().parse(Path("o.pdf"), [_sayfa(HALKBANK_BASLIK)])
    assert not sonuc.gecerli
    assert sonuc.ihlaller[0].kod is KarantinaKodu.BELGE_AILESI_BELIRSIZ


def test_bos_sayfa_listesi_karantina_uretir() -> None:
    sonuc = HalkbankHesapEkstresiPdfParserV2().parse(Path("o.pdf"), [])
    assert not sonuc.gecerli
    assert sonuc.ihlaller[0].kod is KarantinaKodu.KAYNAK_DOSYA_BOZUK


def test_gecersiz_tarihli_satir_uretilmez() -> None:
    """Kural P-13 - Gecersiz tarih TAHMIN EDILMEZ."""

    metin = HALKBANK_BASLIK + "32-13-2026 100,00 1.100,00 ORNEK\n" + HALKBANK_HAREKETLER
    sonuc = HalkbankHesapEkstresiPdfParserV2().parse(Path("o.pdf"), [_sayfa(metin)])
    tarihler = [satir.islem_tarihi for satir in sonuc.satirlar]
    assert date(2026, 1, 1) in tarihler
    assert len(sonuc.satirlar) == 6


def test_cok_satirli_aciklama_birlestirilir() -> None:
    metin = (
        HALKBANK_BASLIK
        + "01-01-2026 100,00 1.100,00 ORNEK MARKET\n"
        + "ACIKLAMA DEVAMI\n"
        + "02-01-2026 -50,00 1.050,00 ORNEK ECZANE\n"
    )
    sonuc = HalkbankHesapEkstresiPdfParserV2().parse(Path("o.pdf"), [_sayfa(metin)])
    assert "ACIKLAMA DEVAMI" in (sonuc.satirlar[0].aciklama or "")


def test_uretilen_tutar_her_zaman_pozitif() -> None:
    """Karar K-05 - Tutar pozitif; ekonomik yon ayri tutulur."""

    sayfalar = [_sayfa(HALKBANK_BASLIK + HALKBANK_HAREKETLER)]
    sonuc = HalkbankHesapEkstresiPdfParserV2().parse(Path("o.pdf"), sayfalar)
    assert all(satir.tutar is not None and satir.tutar > 0 for satir in sonuc.satirlar)


def test_ham_isaret_kanit_olarak_korunur() -> None:
    """Ham belgedeki isaret `ham_alanlar` icinde KORUNUR."""

    sayfalar = [_sayfa(HALKBANK_BASLIK + HALKBANK_HAREKETLER)]
    sonuc = HalkbankHesapEkstresiPdfParserV2().parse(Path("o.pdf"), sayfalar)
    adaylar = sonuc.satirlar[1].ham_alanlar["tutar_adaylari"]
    assert any(deger.startswith("-") for deger in adaylar)


def test_sayfa_kaniti_tasinir() -> None:
    sayfalar = [
        _sayfa(HALKBANK_BASLIK + "01-01-2026 100,00 1.100,00 A\n", 1),
        _sayfa("02-01-2026 -50,00 1.050,00 B\n", 2),
    ]
    sonuc = HalkbankHesapEkstresiPdfParserV2().parse(Path("o.pdf"), sayfalar)
    assert [satir.sayfa_no for satir in sonuc.satirlar] == [1, 2]


def test_parser_veritabanina_dokunmaz() -> None:
    """Kurallar P-11, P-12."""

    import inspect

    from akilli_kasa.v2.parserlar import hesap_ekstresi

    kaynak = inspect.getsource(hesap_ekstresi)
    for yasak in (".commit(", ".delete(", "session", "engine"):
        assert yasak not in kaynak


@pytest.mark.parametrize(
    "parser",
    [HalkbankHesapEkstresiPdfParserV2, IsbankHesapEkstresiPdfParserV2],
)
def test_parser_kimlik_alanlarini_tasir(parser: type) -> None:
    assert parser.ad and parser.surum and parser.belge_ailesi
