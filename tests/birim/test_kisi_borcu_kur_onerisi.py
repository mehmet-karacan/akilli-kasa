from datetime import date
from decimal import Decimal

import httpx

from akilli_kasa.kisi_borcu.kur_onerisi import tcmb_kur_al

ORNEK_XML = """<?xml version="1.0" encoding="UTF-8"?>
<Tarih_Date Tarih="25.08.2026" Date="08/25/2026" Bulten_No="2026/158">
  <Currency CrossOrder="0" Kod="USD" CurrencyCode="USD">
    <Unit>1</Unit>
    <Isim>ABD DOLARI</Isim>
    <ForexBuying>48.0117</ForexBuying>
    <ForexSelling>48.0982</ForexSelling>
  </Currency>
</Tarih_Date>
"""


def test_tcmb_kur_al_forex_buying_degerini_dondurur() -> None:
    sonuc = tcmb_kur_al("usd", tarih=date(2026, 8, 25), http_get=lambda url: ORNEK_XML)

    assert sonuc == {
        "birim": "USD",
        "kur": Decimal("48.0117"),
        "tarih": "2026-08-25",
        "kaynak": "TCMB",
    }


def test_tcmb_kur_al_desteklenmeyen_birim_none_doner() -> None:
    assert tcmb_kur_al("XAU_GRAM", http_get=lambda url: ORNEK_XML) is None


def test_tcmb_kur_al_agi_hatasinda_none_doner() -> None:
    def patlayan(url: str) -> str:
        raise httpx.ConnectError("baglanti yok")

    assert tcmb_kur_al("USD", http_get=patlayan) is None


def test_tcmb_kur_al_bozuk_xml_de_none_doner() -> None:
    assert tcmb_kur_al("USD", http_get=lambda url: "<gecersiz") is None


def test_tcmb_kur_al_currency_bulunamazsa_none_doner() -> None:
    assert tcmb_kur_al("EUR", tarih=date(2026, 8, 25), http_get=lambda url: ORNEK_XML) is None
