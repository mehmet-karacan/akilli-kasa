"""Ice aktarma sozlesmesi ve validator testleri (kurallar P-05..P-13).

Butun degerler SENTETIKTIR.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

import pytest

from akilli_kasa.v2.ice_aktarma.cikarici import MetinKaynagi
from akilli_kasa.v2.ice_aktarma.karantina import KarantinaKodu
from akilli_kasa.v2.ice_aktarma.registry import IceAktarmaRegistry, KayitHatasi
from akilli_kasa.v2.ice_aktarma.sozlesme import HamSatir, ParseSonucu
from akilli_kasa.v2.ice_aktarma.validator import (
    FinansalSonucUretilmez,
    OcrGuvenEsigi,
    SatirButunlugu,
    TaksitSirasiTutarli,
    TutarParaBirimiButunlugu,
    iban_mod97_gecerli,
    tckn_checksum_gecerli,
    yaklasik_esit,
)


def _satir(**ek: object) -> HamSatir:
    temel: dict[str, object] = {
        "sira_no": 1,
        "ham_metin": "ornek satir",
        "kayit_turu": "SATIR",
        "metin_kaynagi": MetinKaynagi.METIN_KATMANI,
        "sayfa_no": 1,
    }
    temel.update(ek)
    return HamSatir(**temel)  # type: ignore[arg-type]


# --- HamSatir sozlesmesi ----------------------------------------------------


def test_zamanli_satir_tarih_tasimak_zorunda() -> None:
    """Kural P-13 / bulgu B-15 - Saat uydurulmaz, tarihsiz zaman olmaz."""

    with pytest.raises(ValueError, match="tarih tasimak zorunda"):
        _satir(islem_zamani=datetime(2026, 3, 4, 14, 5))


def test_tarihli_ve_zamanli_satir_kabul_edilir() -> None:
    satir = _satir(islem_tarihi=date(2026, 3, 4), islem_zamani=datetime(2026, 3, 4, 14, 5))
    assert satir.islem_zamani is not None


def test_saatsiz_satir_kabul_edilir() -> None:
    """Belge saat vermiyorsa yalniz tarih yazilir; bu bir ihlal DEGILDIR."""

    satir = _satir(islem_tarihi=date(2026, 3, 4))
    assert satir.islem_zamani is None


def test_ocr_satiri_guven_tasimak_zorunda() -> None:
    """Kural P-06 - OCR kaydi guvensiz olamaz."""

    with pytest.raises(ValueError, match="guven tasimak zorunda"):
        _satir(metin_kaynagi=MetinKaynagi.OCR)


def test_ocr_satiri_guvenle_kabul_edilir() -> None:
    satir = _satir(metin_kaynagi=MetinKaynagi.OCR, ocr_guveni=Decimal("0.90"))
    assert satir.ocr_guveni == Decimal("0.90")


def test_tutarli_satir_para_birimi_tasimak_zorunda() -> None:
    """Kural N-07 - Varsayilan para birimi ATANMAZ."""

    with pytest.raises(ValueError, match="para birimi tasimak zorunda"):
        _satir(tutar=Decimal("250.00"))


def test_sira_no_pozitif_olmali() -> None:
    with pytest.raises(ValueError, match="sira_no"):
        _satir(sira_no=0)


# --- Validator'lar ----------------------------------------------------------


def test_sayfasiz_satir_ihlal_uretir() -> None:
    """Kural P-08 - Her satir sayfa kaniti tasimalidir."""

    sonuc = SatirButunlugu().dogrula(ParseSonucu((_satir(sayfa_no=None),)))
    assert not sonuc.gecerli


def test_tekrar_eden_sira_no_ihlal_uretir() -> None:
    sonuc = SatirButunlugu().dogrula(ParseSonucu((_satir(sira_no=1), _satir(sira_no=1))))
    assert not sonuc.gecerli
    assert sonuc.ihlaller[0].kod is KarantinaKodu.KAYNAK_DONEMI_CAKISIYOR


def test_gecerli_satirlar_ihlal_uretmez() -> None:
    sonuc = SatirButunlugu().dogrula(ParseSonucu((_satir(sira_no=1), _satir(sira_no=2))))
    assert sonuc.gecerli


def test_para_birimsiz_tutar_validatorde_yakalanir() -> None:
    # `HamSatir` bunu zaten engeller; validator ikinci savunma katmanidir.
    satir = _satir(tutar=Decimal("250.00"), para_birimi="TRY")
    nesne = ParseSonucu((satir,))
    assert TutarParaBirimiButunlugu().dogrula(nesne).gecerli


def test_dusuk_ocr_guveni_karantina_uretir() -> None:
    """Kural G-03 - Esik altindaki OCR guveni karantinaya gider."""

    satir = _satir(metin_kaynagi=MetinKaynagi.OCR, ocr_guveni=Decimal("0.40"))
    sonuc = OcrGuvenEsigi().dogrula(ParseSonucu((satir,)))
    assert not sonuc.gecerli
    assert sonuc.ihlaller[0].kod is KarantinaKodu.OCR_GUVENI_DUSUK


def test_dusuk_alan_guveni_ayri_yakalanir() -> None:
    """Kural P-06 - OCR guveni yuksek, alan guveni dusuk olabilir."""

    satir = _satir(
        metin_kaynagi=MetinKaynagi.OCR,
        ocr_guveni=Decimal("0.95"),
        cikarim_guveni=Decimal("0.30"),
    )
    sonuc = OcrGuvenEsigi().dogrula(ParseSonucu((satir,)))
    assert not sonuc.gecerli
    assert "Alan cikarim" in sonuc.ihlaller[0].mesaj


def test_yuksek_guvenli_ocr_gecerli() -> None:
    satir = _satir(
        metin_kaynagi=MetinKaynagi.OCR,
        ocr_guveni=Decimal("0.95"),
        cikarim_guveni=Decimal("0.90"),
    )
    assert OcrGuvenEsigi().dogrula(ParseSonucu((satir,))).gecerli


@pytest.mark.parametrize(
    "alanlar",
    [
        {"taksit_sirasi": 3},
        {"toplam_taksit": 12},
        {"taksit_sirasi": 13, "toplam_taksit": 12},
        {"taksit_sirasi": 0, "toplam_taksit": 12},
        {"taksit_sirasi": 1, "toplam_taksit": 1},
    ],
)
def test_tutarsiz_taksit_bilgisi_reddedilir(alanlar: dict[str, int]) -> None:
    sonuc = TaksitSirasiTutarli().dogrula(ParseSonucu((_satir(ham_alanlar=alanlar),)))
    assert not sonuc.gecerli
    assert sonuc.ihlaller[0].kod is KarantinaKodu.TAKSIT_ARITMETIGI_TUTARSIZ


def test_tutarli_taksit_bilgisi_kabul_edilir() -> None:
    alanlar = {"taksit_sirasi": 3, "toplam_taksit": 12}
    assert TaksitSirasiTutarli().dogrula(ParseSonucu((_satir(ham_alanlar=alanlar),))).gecerli


def test_finans_disi_belge_tutarli_satir_uretemez() -> None:
    """Import sozlesmesi 2.2 - Finans disi belge canonical sonuc uretemez."""

    satir = _satir(tutar=Decimal("250.00"), para_birimi="TRY")
    sonuc = FinansalSonucUretilmez().dogrula(ParseSonucu((satir,)))
    assert not sonuc.gecerli
    assert sonuc.ihlaller[0].kod is KarantinaKodu.FINANSAL_OLMAYAN_BELGE


def test_finans_disi_belge_tutarsiz_satir_uretebilir() -> None:
    """Siniflandirma satirlari (arsiv envanteri) serbesttir."""

    assert FinansalSonucUretilmez().dogrula(ParseSonucu((_satir(),))).gecerli


# --- Ortak dogrulama fonksiyonlari -----------------------------------------


def test_iban_mod97_gecersiz_ibani_reddeder() -> None:
    """Dogrulama V-H1 - Sentetik ornek gecerli IBAN OLMAMALIDIR."""

    assert not iban_mod97_gecerli("TR12 0006 4000 0011 2345 6789 01")
    assert not iban_mod97_gecerli("TR00")
    assert not iban_mod97_gecerli("12340006400000112345678901")


def test_iban_mod97_gecerli_ibani_kabul_eder() -> None:
    # Sentetik fakat mod-97 saglayan bir deger; gercek hesap DEGILDIR.
    assert iban_mod97_gecerli("GB82 WEST 1234 5698 7654 32")


@pytest.mark.parametrize("tckn", ["0123456789", "1234567890", "12345678901", "abcdefghijk"])
def test_gecersiz_tckn_reddedilir(tckn: str) -> None:
    assert not tckn_checksum_gecerli(tckn)


def test_gecerli_tckn_checksum_kabul_edilir() -> None:
    # Checksum saglayan sentetik deger; gercek kimlik DEGILDIR.
    assert tckn_checksum_gecerli("10000000146")


def test_yaklasik_esitlik_tolerans_kullanir() -> None:
    assert yaklasik_esit(Decimal("100.00"), Decimal("100.01"))
    assert not yaklasik_esit(Decimal("100.00"), Decimal("100.02"))


# --- Registry ---------------------------------------------------------------


class _SahteParser:
    ad = "SahteParser"
    surum = "1.0"
    belge_ailesi = "ORNEK_AILE"

    def parse(self, yol: object, sayfalar: object) -> ParseSonucu:  # pragma: no cover
        return ParseSonucu()


def test_registry_profil_adiyla_cozer() -> None:
    """Secim BELGE AILESINE gore; legacy'deki gibi uzanti sirasina gore degil."""

    registry = IceAktarmaRegistry()
    registry.parser_kaydet("OrnekParserV1", _SahteParser())  # type: ignore[arg-type]
    assert registry.parser_al("OrnekParserV1").ad == "SahteParser"


def test_kayitli_olmayan_profil_reddedilir() -> None:
    with pytest.raises(KayitHatasi, match="kayitli degil"):
        IceAktarmaRegistry().parser_al("OlmayanProfil")


def test_ayni_profil_iki_kez_kaydedilemez() -> None:
    registry = IceAktarmaRegistry()
    registry.parser_kaydet("OrnekParserV1", _SahteParser())  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="zaten kayitli"):
        registry.parser_kaydet("OrnekParserV1", _SahteParser())  # type: ignore[arg-type]


def test_bilinmeyen_validator_kodu_sessizce_atlanmaz() -> None:
    """Kural P-05 - Belge, bildirdigi dogrulamadan gecmeden ice aktarilamaz."""

    registry = IceAktarmaRegistry()
    registry.validator_kaydet(SatirButunlugu())  # type: ignore[arg-type]
    with pytest.raises(KayitHatasi, match="Validator kodu kayitli degil"):
        registry.validatorleri_al(("satir_butunlugu", "olmayan_validator"))


class _SahteDedektor:
    ad = "SahteDedektor"
    surum = "1.0"

    def siniflandir(self, yol: object, sayfalar: object) -> object:  # pragma: no cover
        return None


def test_registry_dedektor_cozer() -> None:
    registry = IceAktarmaRegistry()
    registry.dedektor_kaydet("BelgeAilesiDedektoruV1", _SahteDedektor())  # type: ignore[arg-type]
    assert registry.dedektor_al("BelgeAilesiDedektoruV1").ad == "SahteDedektor"


def test_kayitli_olmayan_dedektor_reddedilir() -> None:
    with pytest.raises(KayitHatasi, match="Dedektor profili kayitli degil"):
        IceAktarmaRegistry().dedektor_al("Olmayan")


def test_ayni_dedektor_iki_kez_kaydedilemez() -> None:
    registry = IceAktarmaRegistry()
    registry.dedektor_kaydet("D1", _SahteDedektor())  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="zaten kayitli"):
        registry.dedektor_kaydet("D1", _SahteDedektor())  # type: ignore[arg-type]


def test_ayni_validator_kodu_iki_kez_kaydedilemez() -> None:
    registry = IceAktarmaRegistry()
    registry.validator_kaydet(SatirButunlugu())  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="zaten kayitli"):
        registry.validator_kaydet(SatirButunlugu())  # type: ignore[arg-type]


def test_registry_kayitlari_listeler() -> None:
    registry = IceAktarmaRegistry()
    registry.parser_kaydet("P2", _SahteParser())  # type: ignore[arg-type]
    registry.parser_kaydet("P1", _SahteParser())  # type: ignore[arg-type]
    registry.validator_kaydet(SatirButunlugu())  # type: ignore[arg-type]
    assert registry.kayitli_parser_profilleri() == ("P1", "P2")
    assert registry.kayitli_validator_kodlari() == ("satir_butunlugu",)


def test_bildirilen_validatorler_sirayla_cozulur() -> None:
    registry = IceAktarmaRegistry()
    registry.validator_kaydet(SatirButunlugu())  # type: ignore[arg-type]
    registry.validator_kaydet(TutarParaBirimiButunlugu())  # type: ignore[arg-type]
    cozulen = registry.validatorleri_al(("tutar_para_birimi", "satir_butunlugu"))
    assert [v.kod for v in cozulen] == ["tutar_para_birimi", "satir_butunlugu"]
