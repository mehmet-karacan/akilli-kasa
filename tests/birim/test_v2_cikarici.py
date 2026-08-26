"""Sayfa bazli metin cikarma ve OCR fallback testleri (kural P-01).

Bulgu B-13 regresyonu: legacy kod `ocr = not any(sayfalar)` yaziyordu;
tek bir sayfada metin katmani varsa BUTUN BELGE OCR'siz kabul ediliyor
ve taranmis sayfalar SESSIZCE BOS geciliyordu.

Butun fixture'lar SENTETIKTIR.
"""

from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

import pytest

from akilli_kasa.v2.ice_aktarma.cikarici import (
    KelimeKutusu,
    MetinKaynagi,
    PdfSayfaCikarici,
    SayfaMetni,
    _metin_dolu_mu,
    _ocr_guveni_hesapla,
    _satirlara_ayir,
    capa_bul,
    capaya_gore_deger,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fixtures import uretici  # noqa: E402

METINLI_SAYFA = (
    "ORNEK BANKA HESAP EKSTRESI\n"
    "Donem: 01.03.2026 - 31.03.2026\n"
    "04.03.2026  ORNEK MARKET  -250,00\n"
    "06.03.2026  ORNEK ECZANE  -120,00\n"
)

TARANMIS_SAYFA = "TARANMIS SAYFA ICERIGI\nDEVAM EDEN HAREKETLER"


def test_metin_dolulugu_esige_gore_belirlenir() -> None:
    assert _metin_dolu_mu(METINLI_SAYFA)
    assert not _metin_dolu_mu("")
    assert not _metin_dolu_mu("   \n  ")
    # Birkac karakterlik "metin katmani" dolu SAYILMAZ.
    assert not _metin_dolu_mu("1 / 3")


def test_metin_katmanli_pdf_ocr_calistirmaz(tmp_path: Path) -> None:
    """Metin katmani dolu olan sayfalar OCR'a DUSMEZ."""

    yol = uretici.metin_katmanli_pdf(tmp_path / "ekstre.pdf", [METINLI_SAYFA, METINLI_SAYFA])
    sayfalar = PdfSayfaCikarici(ocr_etkin=False).sayfalari_cikar(yol)

    assert len(sayfalar) == 2
    assert all(sayfa.kaynak is MetinKaynagi.METIN_KATMANI for sayfa in sayfalar)
    assert all(sayfa.ocr_guveni is None for sayfa in sayfalar)
    assert "ORNEK MARKET" in sayfalar[0].metin


def test_sayfa_numaralari_birden_baslar(tmp_path: Path) -> None:
    yol = uretici.metin_katmanli_pdf(
        tmp_path / "ekstre.pdf", [METINLI_SAYFA, METINLI_SAYFA, METINLI_SAYFA]
    )
    sayfalar = PdfSayfaCikarici(ocr_etkin=False).sayfalari_cikar(yol)
    assert [sayfa.sayfa_no for sayfa in sayfalar] == [1, 2, 3]


def test_karma_belgede_taranmis_sayfa_ocr_isaretlenir(tmp_path: Path) -> None:
    """Bulgu B-13 - Karma belgede sayfa bazli karar verilmelidir.

    OCR motoru olmadan da dogrulanabilir: taranmis sayfa `OCR` kaynakli
    isaretlenmeli, metin katmanli sayfa `METIN_KATMANI` kalmalidir.
    Legacy mantik butun belgeyi tek bir kaynakla isaretliyordu.
    """

    yol = uretici.karma_pdf(
        tmp_path / "karma.pdf",
        metinli_sayfalar=[METINLI_SAYFA],
        taranmis_sayfalar=[TARANMIS_SAYFA],
    )
    sayfalar = PdfSayfaCikarici(ocr_etkin=False).sayfalari_cikar(yol)

    assert len(sayfalar) == 2
    assert sayfalar[0].kaynak is MetinKaynagi.METIN_KATMANI
    assert sayfalar[1].kaynak is MetinKaynagi.OCR, (
        "Taranmis sayfa metin katmanli sayilmis; B-13 geri gelmis"
    )


def test_karma_belgede_metinli_sayfa_kaybolmaz(tmp_path: Path) -> None:
    """Taranmis sayfa varligi metin katmanli sayfayi bozmamalidir."""

    yol = uretici.karma_pdf(
        tmp_path / "karma.pdf",
        metinli_sayfalar=[METINLI_SAYFA],
        taranmis_sayfalar=[TARANMIS_SAYFA],
    )
    sayfalar = PdfSayfaCikarici(ocr_etkin=False).sayfalari_cikar(yol)
    assert "ORNEK MARKET" in sayfalar[0].metin


def test_ocr_guveni_ortalamadir() -> None:
    """Kural P-06 - OCR motor guveni alan guveninden AYRI olculur."""

    kutular = [
        KelimeKutusu("A", 0, 0, 10, 10, Decimal("90")),
        KelimeKutusu("B", 0, 0, 10, 10, Decimal("70")),
    ]
    assert _ocr_guveni_hesapla(kutular) == Decimal("0.8000")


def test_ocr_guveni_gecersiz_degerleri_atlar() -> None:
    kutular = [
        KelimeKutusu("A", 0, 0, 10, 10, Decimal("-1")),
        KelimeKutusu("B", 0, 0, 10, 10, Decimal("80")),
    ]
    assert _ocr_guveni_hesapla(kutular) == Decimal("0.8000")


def test_ocr_guveni_bos_kutuda_none_doner() -> None:
    assert _ocr_guveni_hesapla([]) is None


def _kutu(metin: str, x0: int, y0: int) -> KelimeKutusu:
    return KelimeKutusu(metin, x0, y0, x0 + 60, y0 + 20, Decimal("95"))


def test_capa_etiketi_bulunur() -> None:
    """Kural G-01 - Bolge secimi capa etiketine gore yapilir."""

    kutular = (_kutu("Kalan", 10, 100), _kutu("Borc", 80, 100), _kutu("1.234,56", 200, 100))
    assert capa_bul(kutular, "Kalan") is not None
    assert capa_bul(kutular, "Bulunmayan") is None


def test_capa_turkce_buyuk_kucuk_harften_etkilenmez() -> None:
    kutular = (_kutu("SON ÖDEME", 10, 100),)
    assert capa_bul(kutular, "son ödeme") is not None


def test_capaya_gore_ayni_satirdaki_deger_okunur() -> None:
    """Kural G-01 - Deger, capanin SAGINDAKI ayni satirdan okunur."""

    kutular = (
        _kutu("Kalan", 10, 100),
        _kutu("1.234,56", 200, 102),
        _kutu("BaskaSatir", 200, 400),
    )
    assert capaya_gore_deger(kutular, "Kalan") == "1.234,56"


def test_capa_bulunamazsa_deger_uretilmez() -> None:
    """Kural G-03 - Capa yoksa kritik alan icin deger URETILMEZ."""

    kutular = (_kutu("Baska", 10, 100), _kutu("1.234,56", 200, 100))
    assert capaya_gore_deger(kutular, "Kalan Borc") is None


def test_capanin_solundaki_deger_okunmaz() -> None:
    kutular = (_kutu("1.234,56", 10, 100), _kutu("Kalan", 200, 100))
    assert capaya_gore_deger(kutular, "Kalan") is None


def test_sayfa_metni_satirlari_bos_satirlari_atar() -> None:
    sayfa = SayfaMetni(1, "a\n\n  \nb", MetinKaynagi.METIN_KATMANI)
    assert sayfa.satirlar == ["a", "b"]
    assert not sayfa.bos_mu


@pytest.mark.parametrize("uzanti", [".pdf", ".PDF"])
def test_pdf_cikarici_uzantiyi_tanir(uzanti: str, tmp_path: Path) -> None:
    assert PdfSayfaCikarici().destekler_mi(tmp_path / f"belge{uzanti}")


def test_pdf_cikarici_baska_uzantiyi_reddeder(tmp_path: Path) -> None:
    assert not PdfSayfaCikarici().destekler_mi(tmp_path / "belge.xlsx")


def test_satir_gruplamasi_soldan_saga_siralar() -> None:
    """Ayni satirdaki kelimeler YATAY konuma gore siralanmalidir.

    Gruplama dikey, siralama yatay olmalidir. Karistirilirsa
    "Toplam Limit: 20.000,00 TL" -> "Limit: TL 20.000,00 Toplam" olur ve
    cok kelimeli capa etiketi eslesmez.
    """

    # OCR ayni gorsel satirdaki kelimelere birkac piksel farkli y verir.
    kutular = (
        KelimeKutusu("TL", 400, 176, 440, 196, Decimal("95")),
        KelimeKutusu("20.000,00", 250, 180, 380, 200, Decimal("95")),
        KelimeKutusu("Toplam", 10, 181, 90, 201, Decimal("95")),
        KelimeKutusu("Limit:", 100, 176, 180, 196, Decimal("95")),
    )
    satirlar = _satirlara_ayir(kutular, 12)
    assert len(satirlar) == 1
    assert [kutu.metin for kutu in satirlar[0]] == [
        "Toplam",
        "Limit:",
        "20.000,00",
        "TL",
    ]


def test_cok_kelimeli_capa_eslesir() -> None:
    """OCR kelimeleri ayri kutulara boler; capa ardisik kutularda aranir."""

    kutular = (
        KelimeKutusu("Kalan", 10, 100, 80, 120, Decimal("95")),
        KelimeKutusu("Borc:", 90, 100, 160, 120, Decimal("95")),
        KelimeKutusu("4.310,00", 200, 100, 320, 120, Decimal("95")),
    )
    capa = capa_bul(kutular, "Kalan Borc")
    assert capa is not None
    assert [kutu.metin for kutu in capa.kutular] == ["Kalan", "Borc:"]
    assert capaya_gore_deger(kutular, "Kalan Borc") == "4.310,00"


def test_capa_dusuk_guvenli_kutulari_atlar() -> None:
    """Kural G-03 - Dusuk guvenli capa kabul edilmez."""

    kutular = (
        KelimeKutusu("Kalan", 10, 100, 80, 120, Decimal("30")),
        KelimeKutusu("Borc:", 90, 100, 160, 120, Decimal("30")),
        KelimeKutusu("4.310,00", 200, 100, 320, 120, Decimal("95")),
    )
    assert capa_bul(kutular, "Kalan Borc", en_az_guven=Decimal("60")) is None


def test_ocr_araci_eksikse_belge_bozuk_sayilmaz(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """OCR araci eksikligi ORTAM HATASIDIR, belge hatasi degil.

    66 PDF'i "bozuk belge" diye karantinaya almak gercek sorunu gizler:
    eksik olan kurulumdur. Import DURMALI ve kurulum eksigi acikca
    bildirilmelidir.
    """

    from akilli_kasa.v2.ice_aktarma.cikarici import OcrAraciEksik

    yol = uretici.karma_pdf(
        tmp_path / "karma.pdf",
        metinli_sayfalar=[METINLI_SAYFA],
        taranmis_sayfalar=[TARANMIS_SAYFA],
    )

    def _patlat(*_args: object, **_kwargs: object) -> None:
        from pdf2image.exceptions import PDFInfoNotInstalledError

        raise PDFInfoNotInstalledError("poppler yok")

    monkeypatch.setattr("pdf2image.convert_from_path", _patlat)

    with pytest.raises(OcrAraciEksik, match="poppler"):
        PdfSayfaCikarici(ocr_etkin=True).sayfalari_cikar(yol)


def test_gorsel_cikarici_ocr_ile_okur(tmp_path: Path) -> None:
    """Gorsel yolu poppler GEREKTIRMEZ; OCR dogrudan PIL uzerinden calisir."""

    from akilli_kasa.v2.ice_aktarma.cikarici import GorselCikarici

    yol = uretici.ocr_dostu_gorsel(
        tmp_path / "durum.png",
        ["ORNEK BANKA KART DURUMU", "Kalan Borc: 4.310,00 TL"],
    )
    sayfalar = GorselCikarici().sayfalari_cikar(yol)

    assert len(sayfalar) == 1
    sayfa = sayfalar[0]
    assert sayfa.kaynak is MetinKaynagi.OCR
    assert sayfa.ocr_guveni is not None
    assert sayfa.kelime_kutulari
    assert "ORNEK" in sayfa.metin.upper()


def test_gorsel_cikaricidan_capa_okunur(tmp_path: Path) -> None:
    """Uctan uca: gercek OCR ciktisindan capa tabanli deger okuma."""

    from akilli_kasa.v2.ice_aktarma.cikarici import GorselCikarici

    yol = uretici.ocr_dostu_gorsel(
        tmp_path / "durum.png",
        ["ORNEK BANKA KART DURUMU", "Kalan Borc: 4.310,00 TL"],
    )
    sayfa = GorselCikarici().sayfalari_cikar(yol)[0]
    assert capaya_gore_deger(sayfa.kelime_kutulari, "Kalan Borc") == "4.310,00 TL"


@pytest.mark.parametrize("uzanti", [".png", ".JPG", ".tiff", ".webp"])
def test_gorsel_cikarici_uzantilari_tanir(uzanti: str, tmp_path: Path) -> None:
    from akilli_kasa.v2.ice_aktarma.cikarici import GorselCikarici

    assert GorselCikarici().destekler_mi(tmp_path / f"g{uzanti}")


def test_gorsel_cikarici_pdf_reddeder(tmp_path: Path) -> None:
    from akilli_kasa.v2.ice_aktarma.cikarici import GorselCikarici

    assert not GorselCikarici().destekler_mi(tmp_path / "belge.pdf")
