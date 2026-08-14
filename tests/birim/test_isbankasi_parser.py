from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from akilli_kasa.ice_aktarma.isbankasi import IsBankasiHesapOzetiParser


def test_isbankasi_satirlari_ve_baslangic_tarihi() -> None:
    metin = """
Tarih/Saat Kanal/Şube İşlem Tutarı* Bakiye
31/12/2025-10:00:00 Sistem 1.000,00 1.000,00 0,00 FA FAST
2025 KAYDI
02/01/2026-11:30:00 İşCep -125,50 874,50 0,00 PU Fatura
SENTETIK FATURA ODEMESI
03/01/2026-12:15:00 Sistem 200,00 1.074,50 0,00 FA FAST SENTETIK GELIR
Sayfa 1 / 1
"""
    sonuc = IsBankasiHesapOzetiParser(date(2026, 1, 1)).metinleri_parse_et([metin])
    assert len(sonuc.kayitlar) == 2
    gider, gelir = sonuc.kayitlar
    assert gider.tutar == Decimal("125.50")
    assert gider.ham_veri["yon"] == "GIDER"
    assert gelir.tutar == Decimal("200.00")
    assert gelir.ham_veri["yon"] == "GELIR"
    assert gider.ham_veri["parmak_izi"] != gelir.ham_veri["parmak_izi"]


def test_isbankasi_pdf_basligindaki_ayrik_islem_harfini_tanir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pdf = tmp_path / "hesap-ozeti.pdf"
    pdf.write_bytes(b"%PDF-sentetik")

    class Sayfa:
        def extract_text(self) -> str:
            return "Hesap Özeti Tarih/Saat İ şlem Tutarı Bakiye"

    class Okuyucu:
        pages = [Sayfa()]

    monkeypatch.setattr("akilli_kasa.ice_aktarma.isbankasi.PdfReader", lambda _: Okuyucu())

    assert IsBankasiHesapOzetiParser().destekler_mi(pdf)
