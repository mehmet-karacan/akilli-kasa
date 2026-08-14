from datetime import date
from decimal import Decimal

from akilli_kasa.ice_aktarma.halkbank import HalkbankHesapOzetiParser


def test_halkbank_hareketleri_yon_tarih_ve_hesap_referansini_korur() -> None:
    metin = """
HESAP ÖZETİ
İşlem Tarihi İşlem Tutarı Bakiye Açıklama
31-12-2025 -10,00 90,00 ESKİ SENTETİK KAYIT
02-01-2026 -25,50 64,50 SENTETİK FATURA
DEVAM EDEN AÇIKLAMA
03-01-2026 100,00 164,50 SENTETİK GELİR
Sayfa No: 1 / 1
"""
    sonuc = HalkbankHesapOzetiParser(date(2026, 1, 1)).metinleri_parse_et([metin], "9999")

    assert len(sonuc.kayitlar) == 2
    gider, gelir = sonuc.kayitlar
    assert gider.tutar == Decimal("25.50")
    assert gider.ham_veri["yon"] == "GIDER"
    assert "DEVAM EDEN" in gider.aciklama
    assert gelir.tutar == Decimal("100.00")
    assert gelir.ham_veri["yon"] == "GELIR"
    assert gelir.kaynak_hesap_referansi == "halkbank-vadesiz-9999"
