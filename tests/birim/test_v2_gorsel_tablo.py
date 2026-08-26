"""Taksit ekrani ve kisi borcu zaman cizgisi parser testleri.

Butun fixture'lar SENTETIKTIR.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from akilli_kasa.v2.ice_aktarma.cikarici import MetinKaynagi, SayfaMetni
from akilli_kasa.v2.ice_aktarma.karantina import KarantinaKodu
from akilli_kasa.v2.ice_aktarma.normalizer import TutarBicimi
from akilli_kasa.v2.parserlar.gorsel_tablo import (
    IsbankKartTaksitGorselParserV1,
    KisiBorcuGorselParserV1,
    TaksitDonemi,
    _ay_numarasi,
    _kur_satirini_bul,
    bicimi_kanitla,
    kur_coz,
    taksit_donemlerini_dogrula,
)


def _sayfa(metin: str, guven: str = "0.95") -> SayfaMetni:
    return SayfaMetni(sayfa_no=1, metin=metin, kaynak=MetinKaynagi.OCR, ocr_guveni=Decimal(guven))


TAKSIT_EKRANI = (
    "Taksitlerim\n"
    "Sadece taksitli işlem bulunan kartlarınız listelenmektedir\n"
    "Dönem Hesap Kesim Tarihi Son Ödeme Tarihi Tutar\n"
    "Eylül 2026 05/09/2026 25/09/2026 12,345.67 TL\n"
    "Ekim 2026 05/10/2026 25/10/2026 12,345.67 TL\n"
    "Kasim 2026 05/11/2026 25/11/2026 12,345.67 TL\n"
    "Aralik 2026 05/12/2026 25/12/2026 1,234.56 TL\n"
)

BORC_EKRANI = (
    "12 Şubat 2026 -1.234,56 -5.000,00\n"
    "başlık satırı\n"
    "Kur: 34,1234 — 250,00 USD\n"
    "15 Haziran 2026 2.000,00 -3.000,00\n"
    "Kur: 35,5000 — 56,34 USD, Kalan: 193,66 USD\n"
)


# --- Yardimcilar ------------------------------------------------------------


def test_ocr_diakritik_dusurmesi_tolere_edilir() -> None:
    """OCR Turkce diakritikleri dusurur: 'Kasım' -> 'Kasim'.

    Diakritik toleransi olmadan yilin dort ayi HIC taninmaz.
    """

    assert _ay_numarasi("Kasım") == 11
    assert _ay_numarasi("Kasim") == 11
    assert _ay_numarasi("Aralık") == 12
    assert _ay_numarasi("Aralik") == 12
    assert _ay_numarasi("Eylul") == 9


def test_bilinmeyen_ay_none_doner() -> None:
    assert _ay_numarasi("Olmayanay") is None


def test_kur_dort_ondalikli_cozulur() -> None:
    """Kur bir PARA degeri DEGIL, bir ORANDIR.

    Para normalizasyonu ondaligi ikiyle sinirladigi icin kuru reddeder.
    """

    assert kur_coz("34,1234") == Decimal("34.1234")
    assert kur_coz("13,7849") == Decimal("13.7849")


def test_gecersiz_kur_none_doner() -> None:
    assert kur_coz("abc") is None
    assert kur_coz("0") is None


def test_bicim_kanitlanir() -> None:
    assert bicimi_kanitla("12,345.67 TL 1,234.56 TL") is TutarBicimi.INGILIZCE
    assert bicimi_kanitla("-1.234,56 -5.000,00") is TutarBicimi.TURKCE


def test_kur_satiri_pencerede_aranir() -> None:
    """Kur satiri HER ZAMAN hemen sonraki satirda DEGILDIR."""

    satirlar = ["12 Şubat 2026 -1,00", "araya giren satir", "Kur: 34,1234"]
    assert "34,1234" in _kur_satirini_bul(satirlar, 0)


def test_kur_aramasi_sonraki_olayda_durur() -> None:
    """Bir olayin kuru baska bir olaya ATANAMAZ."""

    satirlar = ["12 Şubat 2026 -1,00", "15 Haziran 2026 -2,00", "Kur: 34,1234"]
    assert _kur_satirini_bul(satirlar, 0) == ""


# --- Taksit ekrani ----------------------------------------------------------


def test_taksit_ekrani_cozumlenir() -> None:
    sonuc = IsbankKartTaksitGorselParserV1().parse(Path("o.png"), [_sayfa(TAKSIT_EKRANI)])
    assert sonuc.gecerli, [i.mesaj for i in sonuc.ihlaller]
    assert sonuc.ozet_alanlari["donem_sayisi"] == 4
    assert sonuc.ozet_alanlari["tutarli_donem_sayisi"] == 4


def test_taksit_vade_tarihleri_cozulur() -> None:
    sonuc = IsbankKartTaksitGorselParserV1().parse(Path("o.png"), [_sayfa(TAKSIT_EKRANI)])
    ilk = sonuc.satirlar[0].ham_alanlar
    assert ilk["kesim_tarihi"] == "2026-09-05"
    assert ilk["vade_tarihi"] == "2026-09-25"


def test_tutarsiz_donem_uydurma_tutar_uretmez() -> None:
    """Bazi ekranlarda donem tutarlari AYRI BLOKTA gosterilir.

    Tutar yoksa donem yine KANITTIR: vade tarihi yukumluluk uretir.
    Tutar UYDURULMAZ.
    """

    metin = (
        "Taksitlerim\n"
        "Dönem Hesap Kesim Tarihi Son Ödeme Tarihi\n"
        "Eylül 2026 05/09/2026 25/09/2026\n"
        "Ekim 2026 05/10/2026 25/10/2026\n"
        "Taksitler Toplamı\n"
        "12,345.67 TL\n"
    )
    sonuc = IsbankKartTaksitGorselParserV1().parse(Path("o.png"), [_sayfa(metin)])
    assert sonuc.gecerli
    assert sonuc.ozet_alanlari["donem_sayisi"] == 2
    assert sonuc.ozet_alanlari["tutarli_donem_sayisi"] == 0
    assert all(satir.tutar is None for satir in sonuc.satirlar)
    assert all(satir.para_birimi is None for satir in sonuc.satirlar)


def test_sirali_olmayan_donem_reddedilir() -> None:
    donemler = [
        TaksitDonemi(1, date(2026, 10, 1), Decimal("100")),
        TaksitDonemi(2, date(2026, 9, 1), Decimal("100")),
    ]
    ihlaller = taksit_donemlerini_dogrula(donemler)
    assert ihlaller
    assert ihlaller[0].kod is KarantinaKodu.TAKSIT_ARITMETIGI_TUTARSIZ


def test_geriye_giden_vade_reddedilir() -> None:
    donemler = [
        TaksitDonemi(1, date(2026, 9, 1), Decimal("100"), vade_tarihi=date(2026, 9, 25)),
        TaksitDonemi(2, date(2026, 10, 1), Decimal("100"), vade_tarihi=date(2026, 8, 25)),
    ]
    ihlaller = taksit_donemlerini_dogrula(donemler)
    assert any("geriye" in ihlal.mesaj for ihlal in ihlaller)


def test_sirali_donemler_gecer() -> None:
    donemler = [
        TaksitDonemi(1, date(2026, 9, 1), Decimal("100"), vade_tarihi=date(2026, 9, 25)),
        TaksitDonemi(2, date(2026, 10, 1), Decimal("100"), vade_tarihi=date(2026, 10, 25)),
    ]
    assert not taksit_donemlerini_dogrula(donemler)


def test_taksit_capasi_yoksa_karantina() -> None:
    sonuc = IsbankKartTaksitGorselParserV1().parse(Path("o.png"), [_sayfa("Alakasiz Ekran\n")])
    assert not sonuc.gecerli
    assert sonuc.ihlaller[0].kod is KarantinaKodu.BELGE_AILESI_BELIRSIZ


def test_dusuk_guven_taksit_uretmez() -> None:
    sonuc = IsbankKartTaksitGorselParserV1().parse(
        Path("o.png"), [_sayfa(TAKSIT_EKRANI, guven="0.30")]
    )
    assert sonuc.ihlaller[0].kod is KarantinaKodu.OCR_GUVENI_DUSUK


# --- Kisi borcu -------------------------------------------------------------


def test_kisi_borcu_olaylari_cozumlenir() -> None:
    sonuc = KisiBorcuGorselParserV1().parse(Path("o.png"), [_sayfa(BORC_EKRANI)])
    assert sonuc.gecerli, [i.mesaj for i in sonuc.ihlaller]
    assert sonuc.ozet_alanlari["olay_sayisi"] == 2


def test_kur_ve_doviz_cozulur() -> None:
    sonuc = KisiBorcuGorselParserV1().parse(Path("o.png"), [_sayfa(BORC_EKRANI)])
    assert sonuc.ozet_alanlari["kur_tasiyan_olay"] == 2
    ilk = sonuc.satirlar[0].ham_alanlar
    assert ilk["kur"] == "34.1234"
    assert ilk["doviz_birimi"] == "USD"


def test_kalan_bilgisi_cozulur() -> None:
    sonuc = KisiBorcuGorselParserV1().parse(Path("o.png"), [_sayfa(BORC_EKRANI)])
    assert sonuc.satirlar[1].ham_alanlar["kalan"] is not None


def test_kisi_eslestirmesi_onay_bekler() -> None:
    """Dogrulama V-B2 - Kisi cozumlemesi MANUEL ONAY KAPILIDIR."""

    sonuc = KisiBorcuGorselParserV1().parse(Path("o.png"), [_sayfa(BORC_EKRANI)])
    assert all(
        satir.ham_alanlar["kisi_eslestirmesi_onay_bekliyor"] is True for satir in sonuc.satirlar
    )


def test_olay_yoksa_karantina() -> None:
    sonuc = KisiBorcuGorselParserV1().parse(Path("o.png"), [_sayfa("Bos ekran\n")])
    assert not sonuc.gecerli
    assert sonuc.ihlaller[0].kod is KarantinaKodu.BELGE_AILESI_BELIRSIZ


def test_bos_sayfa_karantina_uretir() -> None:
    sonuc = KisiBorcuGorselParserV1().parse(Path("o.png"), [])
    assert sonuc.ihlaller[0].kod is KarantinaKodu.KAYNAK_DOSYA_BOZUK


def test_parserlar_veritabanina_dokunmaz() -> None:
    import inspect

    from akilli_kasa.v2.parserlar import gorsel_tablo

    kaynak = inspect.getsource(gorsel_tablo)
    for yasak in (".commit(", ".delete(", "session", "engine"):
        assert yasak not in kaynak


@pytest.mark.parametrize("parser", [IsbankKartTaksitGorselParserV1, KisiBorcuGorselParserV1])
def test_parser_kimlik_alanlarini_tasir(parser: type) -> None:
    assert parser.ad and parser.surum and parser.belge_ailesi
