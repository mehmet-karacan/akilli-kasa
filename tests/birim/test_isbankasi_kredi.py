from decimal import Decimal

from akilli_kasa.kredi.isbankasi import IsBankasiKrediPlaniServisi


def test_isbankasi_kredi_plani_sentetik_pdf_metnini_parse_eder(monkeypatch, tmp_path) -> None:
    metin = """Kredinizin ödeme planı aşağıdaki şekildedir.
Kredi Numarası: 0000 - 009999
Kredi Açılış Tarihi: 01.01.2026
Kredi Tutarı: 10.000,00 TL
Akdi Faiz Oranı: 3,40
Kalan Toplam Borç: 5.000,00 TL
Ödenen Taksit: 1
Toplam Taksit: 2
1 01.02.2026 6.000,00 4.000,00 1.500,00 250,00 250,00 6.000,00 01.02.2026 6.000,00 Ödendi
2 01.03.2026 6.000,00 6.000,00 0,00 0,00 0,00 0,00
"""

    class Sayfa:
        def extract_text(self) -> str:
            return metin

    class Okuyucu:
        pages = [Sayfa()]

    monkeypatch.setattr("akilli_kasa.kredi.isbankasi.PdfReader", lambda _: Okuyucu())
    plan = IsBankasiKrediPlaniServisi().parse(tmp_path / "sentetik.pdf")

    assert plan.referans_sonu == "9999"
    assert plan.kredi_tutari == Decimal("10000.00")
    assert plan.kalan_toplam_borc == Decimal("5000.00")
    assert len(plan.taksitler) == 2
    assert plan.taksitler[0]["durum"] == "ODENDI"
    assert plan.taksitler[1]["durum"] == "BEKLIYOR"
