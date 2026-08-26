"""Alan normalizasyonu testleri (kurallar N-01..N-10).

Butun degerler SENTETIKTIR; gercek belgelerden kopyalanmamistir.
"""

from __future__ import annotations

from datetime import date, time
from decimal import Decimal

import pytest

from akilli_kasa.v2.ice_aktarma.karantina import KarantinaKodu
from akilli_kasa.v2.ice_aktarma.normalizer import (
    TutarBicimi,
    metin_normalize,
    para_birimi_normalize,
    saat_normalize,
    tarih_normalize,
    tekil_tutar_sec,
    tutar_adaylari,
    tutar_normalize,
    yol_normalize,
    zaman_birlestir,
)


@pytest.mark.parametrize(
    ("ham", "bicim", "beklenen"),
    [
        ("1.234,56", TutarBicimi.TURKCE, Decimal("1234.56")),
        ("-250,00", TutarBicimi.TURKCE, Decimal("-250.00")),
        ("45.000,00 TL", TutarBicimi.TURKCE, Decimal("45000.00")),
        ("12", TutarBicimi.TURKCE, Decimal("12")),
        ("1,234.56", TutarBicimi.INGILIZCE, Decimal("1234.56")),
        ("-250.00", TutarBicimi.INGILIZCE, Decimal("-250.00")),
    ],
)
def test_tutar_bicime_gore_cozumlenir(ham: str, bicim: TutarBicimi, beklenen: Decimal) -> None:
    """N-01 / N-02 - Turkce ve Ingilizce bicimler ayri cozumlenir."""

    sonuc = tutar_normalize(ham, bicim)
    assert sonuc.gecerli
    assert sonuc.deger == beklenen
    assert sonuc.ham == ham, "Ham deger kanit olarak korunmali"


def test_tutar_bicimi_satirdan_tahmin_edilmez() -> None:
    """N-03 - Locale otomatik tahmin EDILMEZ.

    Ingilizce yazilmis bir tutar Turkce bicim beklenen bir belgede
    sessizce kabul edilmemelidir.
    """

    sonuc = tutar_normalize("1,234.56", TutarBicimi.TURKCE)
    assert not sonuc.gecerli
    assert sonuc.ihlal is not None


def test_tutar_decimal_dondurur() -> None:
    """N-04 - Para icin `float` KULLANILMAZ."""

    sonuc = tutar_normalize("0,10", TutarBicimi.TURKCE)
    assert isinstance(sonuc.deger, Decimal)
    # Decimal aritmetigi kayipsizdir; float olsaydi bu esitlik bozulurdu.
    assert sonuc.deger * 3 == Decimal("0.30")


@pytest.mark.parametrize(
    ("ham", "beklenen"),
    [
        ("04.03.2026", date(2026, 3, 4)),
        ("4/3/2026", date(2026, 3, 4)),
        ("31-12-2025", date(2025, 12, 31)),
        ("4 Mart 2026", date(2026, 3, 4)),
        ("31 Aralık 2025", date(2025, 12, 31)),
    ],
)
def test_gecerli_tarih_cozumlenir(ham: str, beklenen: date) -> None:
    sonuc = tarih_normalize(ham)
    assert sonuc.gecerli
    assert sonuc.deger == beklenen


@pytest.mark.parametrize(
    "ham",
    [
        "32.03.2026",  # takvimde yok
        "29.02.2025",  # arti yil degil
        "04.13.2026",  # ay yok
        "04.03.26",  # iki haneli yil GENISLETILMEZ
        "32 Mart 2026",  # bicim uyar, takvim uymaz
        "yakinda",
    ],
)
def test_gecersiz_tarih_tahmin_edilmez(ham: str) -> None:
    """N-05 - Gecersiz tarih DUZELTILMEZ; karantinaya gider."""

    sonuc = tarih_normalize(ham)
    assert not sonuc.gecerli
    assert sonuc.ihlal is not None
    assert sonuc.ihlal.kod is KarantinaKodu.TARIH_GECERSIZ


def test_saat_yoksa_uydurulmaz() -> None:
    """N-06 / bulgu B-15 - Belge saat vermiyorsa saat URETILMEZ."""

    assert saat_normalize(None) is None
    assert saat_normalize("   ") is None
    assert zaman_birlestir(date(2026, 3, 4), None) is None


def test_saat_varsa_birlestirilir() -> None:
    sonuc = saat_normalize("14:05")
    assert sonuc is not None
    assert sonuc.deger == time(14, 5)
    birlesik = zaman_birlestir(date(2026, 3, 4), sonuc.deger)
    assert birlesik is not None
    assert birlesik.hour == 14


def test_okunamayan_saat_ihlal_uretir() -> None:
    sonuc = saat_normalize("24:99")
    assert sonuc is not None
    assert not sonuc.gecerli


@pytest.mark.parametrize(
    ("ham", "beklenen"),
    [("TL", "TRY"), ("try", "TRY"), ("₺", "TRY"), ("USD", "USD"), ("eur", "EUR")],
)
def test_para_birimi_cozumlenir(ham: str, beklenen: str) -> None:
    sonuc = para_birimi_normalize(ham)
    assert sonuc.gecerli
    assert sonuc.deger == beklenen


@pytest.mark.parametrize("ham", [None, "", "   ", "XYZ"])
def test_para_birimi_varsayilan_atanmaz(ham: str | None) -> None:
    """N-07 - Varsayilan `TRY` ATANMAZ; okunamayan birim karantinaya gider."""

    sonuc = para_birimi_normalize(ham)
    assert not sonuc.gecerli
    assert sonuc.ihlal is not None
    assert sonuc.ihlal.kod is KarantinaKodu.PARA_BIRIMI_BELIRSIZ


def test_turkce_buyuk_kucuk_harf_ayrimi() -> None:
    """N-08 - Turkce I/i ayrimina uyulur.

    'İ' kucugu 'i', 'I' kucugu 'ı'dir; bu iki kelime AYNI DEGILDIR.
    """

    assert metin_normalize("İŞBANK") == "işbank"
    assert metin_normalize("ISBANK") == "ısbank"
    assert metin_normalize("İŞBANK") != metin_normalize("ISBANK")


def test_metin_normalizasyonu_noktalama_temizler() -> None:
    assert metin_normalize("ÖRNEK  MARKET A.Ş.") == "örnek market a ş"


def test_yol_nfc_normalize_edilir() -> None:
    """N-09 / M-01 - Yol karsilastirmalari NFC uzerinden yapilir."""

    import unicodedata

    yol = "İŞBANK/Dönem içi hareketler.pdf"
    nfd = unicodedata.normalize("NFD", yol)
    assert nfd != yol
    assert yol_normalize(nfd) == yol_normalize(yol)


def test_tekil_tutar_beklenen_ailede_coklu_aday_reddedilir() -> None:
    """N-10 - Coklu aday varsa deger URETILMEZ."""

    sonuc = tekil_tutar_sec("1.234,56 TL indirim 100,00 TL", TutarBicimi.TURKCE)
    assert not sonuc.gecerli
    assert sonuc.ihlal is not None
    assert sonuc.ihlal.kod is KarantinaKodu.BIRDEN_FAZLA_TUTAR_BELIRSIZ


def test_tekil_tutar_tek_aday_kabul_eder() -> None:
    sonuc = tekil_tutar_sec("Toplam 1.234,56 TL", TutarBicimi.TURKCE)
    assert sonuc.gecerli
    assert sonuc.deger == Decimal("1234.56")


def test_tutarsiz_satir_reddedilir() -> None:
    sonuc = tekil_tutar_sec("aciklama metni", TutarBicimi.TURKCE)
    assert not sonuc.gecerli


def test_tutar_adaylari_konumu_korur() -> None:
    adaylar = tutar_adaylari("100,00 TL ve 250,50 TL", TutarBicimi.TURKCE)
    assert len(adaylar) == 2


def test_ihlal_ozeti_deger_sizdirmaz() -> None:
    """Kural R-04 - Hata mesaji belge icerigini yansitamaz."""

    sonuc = tarih_normalize("gizli-belge-icerigi")
    assert sonuc.ihlal is not None
    ozet = sonuc.ihlal.loglanabilir_ozet()
    assert "gizli" not in ozet
    assert ozet.startswith(KarantinaKodu.TARIH_GECERSIZ.value)


def test_baslik_normalizasyonu_yapisal_tokenler_icindir() -> None:
    """Yapisal etiket eslestirmesi metin normalizasyonundan AYRIDIR.

    Belgeler ayni basligi farkli yazimlarla verir; hepsi AYNI kolonu
    gosterir. Dogal metin normalizasyonu kullanilsaydi 'TAKSIT NO'
    -> 'taksıt no' olur ve 'Taksit No' ile eslesmezdi.
    """

    from akilli_kasa.v2.ice_aktarma.normalizer import baslik_normalize

    varyantlar = ["Taksit Tutari", "TAKSIT TUTARI", "Taksit Tutarı", "taksit tutari"]
    assert len({baslik_normalize(v) for v in varyantlar}) == 1


def test_baslik_ve_metin_normalizasyonu_ayri_amaclidir() -> None:
    """Dogal metinde Turkce I/i ayrimi KORUNUR, yapisal etikette katlanir."""

    from akilli_kasa.v2.ice_aktarma.normalizer import baslik_normalize

    # Dogal metin: iki farkli kelime.
    assert metin_normalize("İŞBANK") != metin_normalize("ISBANK")
    # Yapisal etiket: ayni token.
    assert baslik_normalize("İŞBANK") == baslik_normalize("ISBANK")
