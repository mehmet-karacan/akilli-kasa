"""Sentetik belge ureticileri (import sozlesmesi bolum 10).

Gercek belgeler repository'ye EKLENMEZ. Bu modul, parser ve cikarici
testleri icin gercek belge duzenini taklit eden fakat butun degerleri
UYDURMA olan dosyalar uretir.
"""

from __future__ import annotations

from pathlib import Path

#: Sentetik belgelerde kullanilan sahte kurum adi.
ORNEK_KURUM = "ORNEK BANKA"


def metin_katmanli_pdf(yol: Path, sayfa_metinleri: list[str]) -> Path:
    """Her sayfasi metin katmani tasiyan PDF uret."""

    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    tuval = canvas.Canvas(str(yol), pagesize=A4)
    _, yukseklik = A4
    for metin in sayfa_metinleri:
        y = yukseklik - 60
        for satir in metin.splitlines():
            tuval.drawString(50, y, satir)
            y -= 16
        tuval.showPage()
    tuval.save()
    return yol


def karma_pdf(yol: Path, metinli_sayfalar: list[str], taranmis_sayfalar: list[str]) -> Path:
    """Bazi sayfalari metin katmanli, bazilari GORUNTU olan PDF uret.

    Bulgu B-13'un regresyon fixture'i: legacy all-or-nothing mantik bu
    belgede taranmis sayfalari sessizce bos gecerdi.
    """

    from PIL import Image, ImageDraw
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas

    tuval = canvas.Canvas(str(yol), pagesize=A4)
    genislik, yukseklik = A4

    for metin in metinli_sayfalar:
        y = yukseklik - 60
        for satir in metin.splitlines():
            tuval.drawString(50, y, satir)
            y -= 16
        tuval.showPage()

    for metin in taranmis_sayfalar:
        goruntu = Image.new("RGB", (1240, 1754), "white")
        cizici = ImageDraw.Draw(goruntu)
        y = 80
        for satir in metin.splitlines():
            # Varsayilan bitmap font kucuk kalir; OCR icin buyutulmus
            # olcekte cizip sayfaya sigdiriyoruz.
            cizici.text((60, y), satir, fill="black")
            y += 40
        buyutulmus = goruntu.resize((genislik_px(genislik), genislik_px(yukseklik)))
        tuval.drawImage(ImageReader(buyutulmus), 0, 0, width=genislik, height=yukseklik)
        tuval.showPage()

    tuval.save()
    return yol


def genislik_px(punto: float, dpi: int = 150) -> int:
    """Punto olcusunu piksele cevir."""

    return int(punto / 72 * dpi)


def ocr_dostu_gorsel(yol: Path, satirlar: list[str]) -> Path:
    """OCR testleri icin buyuk puntolu, yuksek kontrastli gorsel uret."""

    from PIL import Image, ImageDraw, ImageFont

    yukseklik = 120 + len(satirlar) * 90
    goruntu = Image.new("RGB", (1400, yukseklik), "white")
    cizici = ImageDraw.Draw(goruntu)
    try:
        yazi_tipi = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 48)
    except OSError:  # pragma: no cover - font yoksa varsayilana dus
        yazi_tipi = ImageFont.load_default()

    y = 60
    for satir in satirlar:
        cizici.text((60, y), satir, fill="black", font=yazi_tipi)
        y += 90
    goruntu.save(yol)
    return yol
