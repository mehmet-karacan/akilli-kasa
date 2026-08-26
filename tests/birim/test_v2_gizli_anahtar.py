"""V2 HMAC anahtar yonetimi testleri (karar K-09, risk R-02).

Testler gercek anahtar deposuna DOKUNMAZ; sabit bir test anahtari
kullanir. Boylece kullanicinin Keychain'i ve anahtar dosyasi
etkilenmez.
"""

from __future__ import annotations

import unicodedata
from pathlib import Path

import pytest

from akilli_kasa.v2.gizli_anahtar import (
    ANAHTAR_SURUMU_DEGISKENI,
    ANAHTAR_YOLU_DEGISKENI,
    AnahtarBulunamadi,
    Baglam,
    anahtar_al,
    hmac_uret,
    referans_normalize,
    son_dort,
    yol_hmac_uret,
)

TEST_ANAHTARI = bytes.fromhex("00" * 32)
BASKA_ANAHTAR = bytes.fromhex("ff" * 32)


def test_ayni_referansin_farkli_yazimlari_ayni_hmac_uretir() -> None:
    """Ayni urun iki kez cozumlenmemelidir."""

    varyantlar = [
        "TR12 0006 4000 0011 2345 6789 01",
        "TR1200064000001123456789 01",
        "tr12-0006-4000-0011-2345-6789-01",
        "TR120006400000112345678901",
    ]
    ozetler = {hmac_uret(Baglam.URUN_REFERANSI, v, TEST_ANAHTARI) for v in varyantlar}
    assert len(ozetler) == 1


def test_baglam_ayirici_farkli_hmac_uretir() -> None:
    """Bir baglamdaki eslesme digerine SIZMAMALIDIR."""

    urun = hmac_uret(Baglam.URUN_REFERANSI, "1234567890", TEST_ANAHTARI)
    karsi = hmac_uret(Baglam.KARSI_TARAF_HESABI, "1234567890", TEST_ANAHTARI)
    assert urun != karsi


def test_farkli_anahtar_farkli_hmac_uretir() -> None:
    """Anahtar rotasyonu cozumlemeyi degistirmelidir."""

    a = hmac_uret(Baglam.URUN_REFERANSI, "1234567890", TEST_ANAHTARI)
    b = hmac_uret(Baglam.URUN_REFERANSI, "1234567890", BASKA_ANAHTAR)
    assert a != b


def test_hmac_hex_uzunlugu_sema_ile_uyumludur() -> None:
    """`finansal_urun_referansi.referans_hmac` `CHAR(64)`'tur."""

    ozet = hmac_uret(Baglam.URUN_REFERANSI, "1234567890", TEST_ANAHTARI)
    assert len(ozet) == 64
    assert all(karakter in "0123456789abcdef" for karakter in ozet)


def test_hmac_ham_degeri_sizdirmaz() -> None:
    """Ozet, ham degerin hicbir parcasini icermemelidir."""

    ham = "TR120006400000112345678901"
    ozet = hmac_uret(Baglam.URUN_REFERANSI, ham, TEST_ANAHTARI)
    assert ham.lower() not in ozet
    assert "112345678901" not in ozet


def test_bos_girdi_reddedilir() -> None:
    with pytest.raises(ValueError, match="bos olamaz"):
        hmac_uret(Baglam.URUN_REFERANSI, "   ", TEST_ANAHTARI)
    with pytest.raises(ValueError, match="bos olamaz"):
        hmac_uret("", "1234", TEST_ANAHTARI)


def test_nfd_ve_nfc_yollari_ayni_hmac_uretir() -> None:
    """Bulgu B-31 / kural M-01 regresyonu.

    macOS APFS dosya adlarini NFD dondururken katalog NFC tutar.
    Normalizasyon olmadan ayni dosya "yeni dosya" gorunur.
    """

    yol = "İŞBANK/Dönem içi hareketler.pdf"
    nfc = unicodedata.normalize("NFC", yol)
    nfd = unicodedata.normalize("NFD", yol)
    assert nfc != nfd, "Test verisi NFC/NFD farki icermiyor"
    assert yol_hmac_uret(nfc, TEST_ANAHTARI) == yol_hmac_uret(nfd, TEST_ANAHTARI)


def test_yol_hmaci_ayiricilari_korur() -> None:
    """Yol ayiricilari ANLAMLIDIR; referans normalizasyonu uygulanmaz."""

    a = yol_hmac_uret("HALKBANK/ekstre.pdf", TEST_ANAHTARI)
    b = yol_hmac_uret("HALKBANKekstre.pdf", TEST_ANAHTARI)
    assert a != b


def test_farkli_yollar_farkli_hmac_uretir() -> None:
    a = yol_hmac_uret("A/dosya.pdf", TEST_ANAHTARI)
    b = yol_hmac_uret("B/dosya.pdf", TEST_ANAHTARI)
    assert a != b


def test_son_dort_yalniz_rakamlari_alir() -> None:
    assert son_dort("TR12 0006 4000 0011 2345 6789 01") == "8901"
    assert son_dort("**** **** **** 1234") == "1234"


def test_son_dort_kisa_referansi_reddeder() -> None:
    with pytest.raises(ValueError, match="dort rakam"):
        son_dort("12")


def test_referans_normalize_ayiricilari_temizler() -> None:
    assert referans_normalize("tr12 0006-4000/11") == "TR120006400011"


def test_gevsek_izinli_anahtar_dosyasi_kullanilmaz(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Anahtar dosyasi 0600 degilse SESSIZCE KABUL EDILMEZ."""

    anahtar_dosyasi = tmp_path / "v2-hmac.key"
    anahtar_dosyasi.write_text(TEST_ANAHTARI.hex(), encoding="utf-8")
    anahtar_dosyasi.chmod(0o644)

    monkeypatch.setattr("akilli_kasa.v2.gizli_anahtar._keychain_oku", lambda _surum: None)
    monkeypatch.setenv(ANAHTAR_YOLU_DEGISKENI, str(anahtar_dosyasi))
    monkeypatch.setenv(ANAHTAR_SURUMU_DEGISKENI, "1")

    with pytest.raises(AnahtarBulunamadi, match="izinleri gevsek"):
        anahtar_al()


def test_dosya_deposundan_anahtar_okunur(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Keychain yoksa `0600` dosya fallback devreye girer."""

    anahtar_dosyasi = tmp_path / "v2-hmac.key"
    anahtar_dosyasi.write_text(TEST_ANAHTARI.hex(), encoding="utf-8")
    anahtar_dosyasi.chmod(0o600)

    monkeypatch.setattr("akilli_kasa.v2.gizli_anahtar._keychain_oku", lambda _surum: None)
    monkeypatch.setenv(ANAHTAR_YOLU_DEGISKENI, str(anahtar_dosyasi))
    monkeypatch.setenv(ANAHTAR_SURUMU_DEGISKENI, "1")

    assert anahtar_al() == TEST_ANAHTARI


def test_anahtar_yoksa_acik_hata_verilir(monkeypatch: pytest.MonkeyPatch) -> None:
    """Hata mesaji anahtarin kendisini ICERMEZ; kurulum yolunu soyler."""

    monkeypatch.setattr("akilli_kasa.v2.gizli_anahtar._keychain_oku", lambda _surum: None)
    monkeypatch.delenv(ANAHTAR_YOLU_DEGISKENI, raising=False)

    with pytest.raises(AnahtarBulunamadi, match="v2_hmac_anahtari_olustur"):
        anahtar_al()
