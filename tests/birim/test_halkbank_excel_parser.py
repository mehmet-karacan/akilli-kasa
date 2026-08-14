import zipfile
from decimal import Decimal

from akilli_kasa.ice_aktarma.halkbank_excel import HalkbankHesapExcelParser


def _xlsx_yaz(yol) -> None:
    strings = [
        "Hesap Numarası",
        "00009999",
        "İşlem Tarihi",
        "Açıklama",
        "İşlem Tutarı",
        "Yeni Bakiye",
        "02.01.2026",
        "Sentetik ödeme",
        "31.12.2025",
        "Rapor öncesi sentetik",
    ]
    shared = "".join(f"<si><t>{x}</t></si>" for x in strings)
    sheet = (
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        "<sheetData>"
        '<row><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c></row>'
        '<row><c r="A2" t="s"><v>2</v></c><c r="B2" t="s"><v>3</v></c>'
        '<c r="C2" t="s"><v>4</v></c><c r="D2" t="s"><v>5</v></c></row>'
        '<row><c r="A3" t="s"><v>6</v></c><c r="B3" t="s"><v>7</v></c>'
        '<c r="C3"><v>-25.50</v></c><c r="D3"><v>100</v></c></row>'
        '<row><c r="A4" t="s"><v>8</v></c><c r="B4" t="s"><v>9</v></c>'
        '<c r="C4"><v>900</v></c><c r="D4"><v>1000</v></c></row>'
        "</sheetData></worksheet>"
    )
    with zipfile.ZipFile(yol, "w") as arsiv:
        arsiv.writestr(
            "xl/sharedStrings.xml",
            f'<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">{shared}</sst>',
        )
        arsiv.writestr("xl/worksheets/sheet.xml", sheet)


def test_halkbank_excel_hesap_ve_2026_sinirini_korur(tmp_path) -> None:
    yol = tmp_path / "sentetik.xlsx"
    _xlsx_yaz(yol)
    parser = HalkbankHesapExcelParser()

    assert parser.destekler_mi(yol)
    sonuc = parser.parse(yol)

    assert len(sonuc.kayitlar) == 1
    kayit = sonuc.kayitlar[0]
    assert kayit.tutar == Decimal("25.50")
    assert kayit.ham_veri["yon"] == "GIDER"
    assert kayit.ham_veri["hesap_sonu"] == "9999"
    assert kayit.kaynak_hesap_referansi == "halkbank-vadesiz-9999"
