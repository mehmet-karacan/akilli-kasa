from datetime import date
from decimal import Decimal

from akilli_kasa.ice_aktarma.isbankasi_donem_ici import IsBankasiDonemIciParser


def test_donem_ici_harcama_odeme_ve_tarih_filtresi() -> None:
    metin = """
KREDİ KARTI DÖNEM İÇİ HAREKETLERİ
Kart Numarası: 1111 **** **** 9999
İŞLEM TARİHİ AÇIKLAMA TUTAR
31.12.2025 ESKI SENTETIK HARCAMA 10.00-
2.01.2026 SENTETIK MARKET KAZANILAN MAXİMİL:1,25 1,234.50-
3.01.2026 1234-567890 HESAPTAN AKTARIM 500.00+
4.01.2026 SENTETIK IADE 25.00+
"""

    sonuc = IsBankasiDonemIciParser(date(2026, 1, 1)).metni_parse_et(metin, "9999")

    assert [x.kayit_turu for x in sonuc.kayitlar] == [
        "KART_HARCAMASI",
        "KART_ODEMESI",
        "KART_IADESI",
    ]
    assert [x.tutar for x in sonuc.kayitlar] == [
        Decimal("1234.50"),
        Decimal("500.00"),
        Decimal("25.00"),
    ]
    assert all(x.ham_veri["kart_sonu"] == "9999" for x in sonuc.kayitlar)
