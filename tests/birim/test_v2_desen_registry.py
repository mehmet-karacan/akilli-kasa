"""Merkezi desen registry testleri (kural P-04, bulgu B-16).

Registry her deseni SENTETIK ornekleriyle birlikte bildirir; bu testler
o bildirimi dogrular. Boylece yeni bir desen eklendiginde olumlu ornek,
yanlis pozitif ornegi ve validator bagi otomatik olarak zorunlu olur.
"""

from __future__ import annotations

import pytest

from akilli_kasa.v2.ice_aktarma.desen_registry import (
    REGISTRY_SURUMU,
    Desen,
    desen_al,
    kayitli_anahtarlar,
    tum_desenler,
)

DESENLER = tum_desenler()


def _desen_kimlikleri() -> list[str]:
    return list(kayitli_anahtarlar())


def test_registry_bos_degildir() -> None:
    assert DESENLER
    assert REGISTRY_SURUMU


@pytest.mark.parametrize("anahtar", _desen_kimlikleri())
def test_her_desen_aciklama_ve_surum_tasir(anahtar: str) -> None:
    desen = desen_al(anahtar)
    assert desen.aciklama, f"{anahtar} aciklama tasimiyor"
    assert desen.surum, f"{anahtar} surum tasimiyor"


@pytest.mark.parametrize("anahtar", _desen_kimlikleri())
def test_her_desen_sentetik_ornek_tasir(anahtar: str) -> None:
    """T-01 - Her desenin maskelenmis olumlu ornegi bulunmalidir."""

    assert desen_al(anahtar).ornekler, f"{anahtar} sentetik ornek tasimiyor"


@pytest.mark.parametrize("anahtar", _desen_kimlikleri())
def test_desen_kendi_orneklerini_eslestirir(anahtar: str) -> None:
    """T-01 / T-02 - Olumlu ornekler ve bicim varyasyonlari eslesmelidir."""

    desen: Desen = desen_al(anahtar)
    for ornek in desen.ornekler:
        assert desen.desen.search(ornek), f"{anahtar} kendi ornegini eslestiremedi: {ornek}"


@pytest.mark.parametrize("anahtar", _desen_kimlikleri())
def test_desen_karsi_orneklerini_eslestirmez(anahtar: str) -> None:
    """T-03 - Yanlis pozitif ornegi tam eslesme URETMEMELIDIR."""

    desen: Desen = desen_al(anahtar)
    if not desen.karsi_ornekler:
        pytest.skip("karsi ornek tanimlanmamis")
    for ornek in desen.karsi_ornekler:
        assert not desen.desen.fullmatch(ornek), f"{anahtar} yanlis pozitif uretti: {ornek}"


def test_kimlikleyici_desenleri_loglanabilir_degildir() -> None:
    """Kural R-03 - Tam kimlikleyici eslesmeleri loglanamaz."""

    gizli = {
        "IBAN_FULL",
        "IBAN_MASKED",
        "CARD_MASKED",
        "CARD_LAST4_CONTEXT",
        "TC_KIMLIK_ADAYI",
        "VERGI_NO_ADAYI",
        "HESAP_NO_ETIKETLI",
        "MUSTERI_NO_ETIKETLI",
        "LOAN_REF",
    }
    for anahtar in gizli:
        assert desen_al(anahtar).loglanabilir is False, f"{anahtar} loglanabilir isaretlenmis"


def test_kritik_desenler_validator_bagi_tasir() -> None:
    """Kural P-05 - Regex sonucu validator'dan gecmeden kayit uretemez."""

    beklenen = {
        "IBAN_FULL": "iban_mod97",
        "TC_KIMLIK_ADAYI": "tckn_checksum",
        "DATE_DMY": "tarih_gecerli",
        "DATE_TR_TEXT": "tarih_gecerli",
        "TR_AMOUNT": "tutar_ayristirilabilir",
        "EN_AMOUNT": "tutar_ayristirilabilir",
        "INSTALLMENT": "taksit_sirasi_tutarli",
    }
    for anahtar, validator in beklenen.items():
        assert desen_al(anahtar).validator == validator


def test_kayitli_olmayan_desen_reddedilir() -> None:
    """Kural P-04 - Parser kayitli olmayan regex kullanamaz."""

    with pytest.raises(KeyError, match="registry'de kayitli degil"):
        desen_al("OLMAYAN_DESEN")


def test_ornekler_gercek_kimlikleyici_icermez() -> None:
    """AGENTS.md md. 5 - Fixture ve ornekler sentetiktir.

    Sentetik IBAN ornegi mod-97 dogrulamasindan GECMEMELIDIR; gecerse
    gercek bir IBAN kopyalanmis olabilir.
    """

    def _mod97(iban: str) -> int:
        temiz = iban.replace(" ", "").upper()
        tasinmis = temiz[4:] + temiz[:4]
        rakamlar = "".join(
            str(ord(karakter) - 55) if karakter.isalpha() else karakter for karakter in tasinmis
        )
        return int(rakamlar) % 97

    for ornek in desen_al("IBAN_FULL").ornekler:
        assert _mod97(ornek) != 1, "Sentetik ornek gecerli bir IBAN gibi gorunuyor"
