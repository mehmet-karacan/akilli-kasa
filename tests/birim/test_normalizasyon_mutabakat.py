from datetime import datetime
from decimal import Decimal

import pytest

from akilli_kasa.mutabakat.skor import AdayKayit, skorla
from akilli_kasa.normalizasyon import Alias, alias_eslestir, metin_normalize


def test_normalizasyon_ve_alias_onceligi() -> None:
    assert metin_normalize("  Ornek, MARKET! ") == "ornek market"
    assert metin_normalize("İADE İLAÇ") == "iade ilaç"
    aliaslar = [Alias(1, "market", "contains"), Alias(2, "ornek market", "exact")]
    assert alias_eslestir("ORNEK MARKET", aliaslar) == 2


def test_alias_belirsizligi() -> None:
    with pytest.raises(ValueError):
        alias_eslestir("ornek", [Alias(1, "ornek", "exact"), Alias(2, "ornek", "exact")])


def test_mutabakat_skoru_aciklanabilir() -> None:
    sol = AdayKayit(1, Decimal("1170"), datetime(2026, 8, 14), "ORNEK ECZANESI", "banka")
    sag = AdayKayit(2, Decimal("1170"), datetime(2026, 8, 14), "Ilaclar 1170", "whatsapp")
    sonuc = skorla(sol, sag)
    assert sonuc["toplam_skor"] >= 65
    assert sonuc["nedenler"]["gun_farki"] == 0


def test_ayni_kaynak_turu_reddedilir() -> None:
    kayit = AdayKayit(1, Decimal("10"), datetime(2026, 8, 14), "a", "banka")
    with pytest.raises(ValueError):
        skorla(kayit, AdayKayit(2, Decimal("10"), datetime(2026, 8, 14), "b", "banka"))
