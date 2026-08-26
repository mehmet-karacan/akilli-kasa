"""Parser ve validator kaydi sozlesme testleri (kural P-05).

Manifest ile kod arasindaki bag `parser_profile` ADIYLA kurulur; bu
testler o bagin eksiksiz oldugunu dogrular.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from akilli_kasa.v2.ice_aktarma.manifest import manifest_yukle
from akilli_kasa.v2.ice_aktarma.registry import IceAktarmaRegistry
from akilli_kasa.v2.ice_aktarma.sozlesme import ParseSonucu
from akilli_kasa.v2.parserlar.kayit import parserlari_kaydet
from akilli_kasa.v2.parserlar.validator_kaydi import (
    FAZ_E_BEKLEYEN_KODLAR,
    ORKESTRATOR_ICINDE_KODLAR,
    PARSER_ICINDE_KODLAR,
    KanitliValidator,
    UygulamaNoktasi,
    ertelenen_kodlar,
    validatorleri_kaydet,
)

MANIFEST = Path("AKILLI_KASA_KAYNAK_KATALOGU.json")


def _registry() -> IceAktarmaRegistry:
    registry = IceAktarmaRegistry()
    parserlari_kaydet(registry)
    return registry


def test_kayit_idempotenttir() -> None:
    """Ayni registry'ye iki kez kayit hata vermemelidir."""

    registry = IceAktarmaRegistry()
    parserlari_kaydet(registry)
    parserlari_kaydet(registry)
    assert len(registry.parserlar) == 16


def test_finans_disi_aileler_kaydedilmez() -> None:
    """Import sozlesmesi 2.2 - Finans disi arsiv canonical akista yer almaz.

    Onlar politika uzerinden atlanir; parser KAYDEDILMEZ.
    """

    profiller = _registry().kayitli_parser_profilleri()
    assert "CalismaArsiviDedektoruV1" not in profiller
    assert "RarCalismaArsiviEnvanterleyiciV1" not in profiller


def test_2022_09_bordro_parseri_kaydedilmez() -> None:
    """Kullanici karari: fotografli bordro kapsam disidir."""

    assert "SisoftBordroOcrParserV1" not in _registry().kayitli_parser_profilleri()


def test_validator_kodlari_uc_kategoriye_ayrilir() -> None:
    """Hicbir kod SESSIZCE gecmez; her biri bir uygulama noktasi bildirir."""

    hepsi = set(PARSER_ICINDE_KODLAR) | set(ORKESTRATOR_ICINDE_KODLAR) | set(FAZ_E_BEKLEYEN_KODLAR)
    assert len(hepsi) == len(PARSER_ICINDE_KODLAR) + len(ORKESTRATOR_ICINDE_KODLAR) + len(
        FAZ_E_BEKLEYEN_KODLAR
    ), "Bir kod birden fazla kategoride"


def test_ertelenen_kodlar_gorunurdur() -> None:
    """Faz E'ye ertelenen dogrulamalar SAYILIR, gizlenmez."""

    ertelenen = ertelenen_kodlar()
    assert "cross_document_overlap_reconciliation" in ertelenen
    assert "payroll_reconciliation_candidate" in ertelenen


def test_kanit_isareti_eksikse_karantina_uretilir() -> None:
    """Parser bildirdigi isi yapmadiysa dogrulama BASARISIZ olur."""

    from decimal import Decimal

    from akilli_kasa.v2.ice_aktarma.cikarici import MetinKaynagi
    from akilli_kasa.v2.ice_aktarma.sozlesme import HamSatir

    validator = KanitliValidator(
        kod="ornek_kod",
        uygulama_noktasi=UygulamaNoktasi.PARSER_ICINDE,
        aciklama="ornek",
        beklenen_alan="beklenen_kanit",
    )
    satir = HamSatir(
        sira_no=1,
        ham_metin="ornek",
        kayit_turu="SATIR",
        metin_kaynagi=MetinKaynagi.METIN_KATMANI,
        sayfa_no=1,
        tutar=Decimal("1.00"),
        para_birimi="TRY",
    )
    sonuc = validator.dogrula(ParseSonucu((satir,)))
    assert not sonuc.gecerli
    assert "beklenen_kanit" in sonuc.ihlaller[0].mesaj


def test_kanit_isareti_varsa_gecer() -> None:
    from akilli_kasa.v2.ice_aktarma.cikarici import MetinKaynagi
    from akilli_kasa.v2.ice_aktarma.sozlesme import HamSatir

    validator = KanitliValidator(
        kod="ornek_kod",
        uygulama_noktasi=UygulamaNoktasi.PARSER_ICINDE,
        aciklama="ornek",
        beklenen_alan="beklenen_kanit",
    )
    satir = HamSatir(
        sira_no=1,
        ham_metin="ornek",
        kayit_turu="SATIR",
        metin_kaynagi=MetinKaynagi.METIN_KATMANI,
        sayfa_no=1,
        ham_alanlar={"beklenen_kanit": True},
    )
    assert validator.dogrula(ParseSonucu((satir,))).gecerli


def test_alan_beklemeyen_validator_her_zaman_gecer() -> None:
    validator = KanitliValidator(
        kod="ornek_kod",
        uygulama_noktasi=UygulamaNoktasi.ORKESTRATOR_ICINDE,
        aciklama="ornek",
    )
    assert validator.dogrula(ParseSonucu()).gecerli


@pytest.mark.skipif(not MANIFEST.is_file(), reason="Ozel manifest yerelde yok")
def test_manifestin_bildirdigi_butun_parser_profilleri_kayitli() -> None:
    """Kayitli olmayan profil belgeyi PARSER_YOK durumuna dusurur."""

    registry = _registry()
    kayitli = set(registry.kayitli_parser_profilleri())
    finans_disi = {"CalismaArsiviDedektoruV1", "RarCalismaArsiviEnvanterleyiciV1"}
    kapsam_disi = {"SisoftBordroOcrParserV1"}

    eksik = {
        kayit.parser_profili
        for kayit in manifest_yukle(MANIFEST)
        if kayit.finansal_mi and kayit.parser_profili not in kayitli
    }
    assert not eksik - finans_disi - kapsam_disi, f"Kayitsiz profil: {eksik}"


@pytest.mark.skipif(not MANIFEST.is_file(), reason="Ozel manifest yerelde yok")
def test_manifestin_bildirdigi_butun_validator_kodlari_kayitli() -> None:
    """Kural P-05 - Belge, bildirdigi dogrulamadan gecmeden ice aktarilamaz."""

    registry = IceAktarmaRegistry()
    validatorleri_kaydet(registry)
    kayitli = set(registry.kayitli_validator_kodlari())

    bildirilen = {kod for kayit in manifest_yukle(MANIFEST) for kod in kayit.validatorler}
    assert not bildirilen - kayitli, f"Kayitsiz validator kodu: {bildirilen - kayitli}"
