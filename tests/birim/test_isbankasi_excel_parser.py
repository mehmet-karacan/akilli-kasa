from datetime import date
from decimal import Decimal

from akilli_kasa.ice_aktarma.isbankasi_excel import IsBankasiHesapExcelParser


class SentetikSayfa:
    def __init__(self) -> None:
        self.ncols = 15
        self._satirlar = [[""] * self.ncols for _ in range(18)]
        self._satirlar[10][4] = "TR00 0000 0000 0000 0000 1234"
        self._satirlar[15] = [
            "Tarih/Saat",
            "Valör",
            "Kanal/Şube",
            "İşlem Tutarı*",
            "Bakiye",
            "Ek Hesap Bakiyesi",
            "İşlem",
            "İşlem Tipi",
            "Açıklama",
            "",
            "",
            "",
            "",
            "",
            "Referans",
        ]
        self._satirlar[16] = [
            "31/12/2025-09:00:00",
            "",
            "Diğer",
            -10,
            90,
            0,
            "AN",
            "Diğer",
            "Eski sentetik",
            "",
            "",
            "",
            "",
            "",
            "REF-1",
        ]
        self._satirlar[17] = [
            "02/01/2026-10:30:00",
            "",
            "İşCep",
            -25.5,
            64.5,
            0,
            "PU",
            "Fatura",
            "Sentetik ödeme",
            "",
            "",
            "",
            "",
            "",
            "REF-2",
        ]
        self.nrows = len(self._satirlar)

    def cell_value(self, satir: int, sutun: int):
        return self._satirlar[satir][sutun]


def test_isbankasi_xls_hesap_referansi_ve_tarih_filtresi() -> None:
    sonuc = IsBankasiHesapExcelParser(date(2026, 1, 1)).sayfayi_parse_et(SentetikSayfa())

    assert len(sonuc.kayitlar) == 1
    kayit = sonuc.kayitlar[0]
    assert kayit.tutar == Decimal("25.5")
    assert kayit.ham_veri["yon"] == "GIDER"
    assert kayit.ham_veri["hesap_sonu"] == "1234"
    assert kayit.kaynak_hesap_referansi == "isbankasi-vadesiz-1234"
