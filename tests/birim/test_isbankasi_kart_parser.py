from datetime import date
from decimal import Decimal

from akilli_kasa.ice_aktarma.isbankasi_kart import IsBankasiKrediKartiParser


def test_kart_ozeti_harcama_iade_odeme_ve_taksitleri_ayirir() -> None:
    metin = """
KREDİ KARTI HESAP ÖZETİ
İŞLEM TARİHİ AÇIKLAMA TUTAR TAKSİT BİLGİSİ MAXİPUAN
31/12/2025 ESKİ SENTETİK HARCAMA 10,00
02/01/2026 SENTETİK MARKET ANKARA TR 125,50 0,01
03/01/2026 İADE/SENTETİK MAĞAZA -20,00 -0,01
04/01/2026 HESAPTAN AKTARIM 4370 İNTERAKTİF -100,00
05/01/2026 SENTETİK SİGORTA 50,00 4/7 A (350,00)
Müşteri Limiti: 1,00 TL
"""
    sonuc = IsBankasiKrediKartiParser(date(2026, 1, 1)).metinleri_parse_et([metin], "9999")

    assert len(sonuc.kayitlar) == 4
    harcama, iade, odeme, taksit = sonuc.kayitlar
    assert harcama.tutar == Decimal("125.50")
    assert harcama.kayit_turu == "KART_HARCAMASI"
    assert iade.kayit_turu == "KART_IADESI"
    assert odeme.kayit_turu == "KART_ODEMESI"
    assert taksit.ham_veri["taksit_sirasi"] == 4
    assert taksit.ham_veri["taksit_sayisi"] == 7
    assert taksit.kaynak_hesap_referansi == "isbankasi-kredi-karti-9999"
    assert len({x.ham_veri["parmak_izi"] for x in sonuc.kayitlar}) == 4
