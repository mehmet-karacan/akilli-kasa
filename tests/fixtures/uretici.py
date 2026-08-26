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


def _hucre_xml(sutun: str, satir: int, deger: str, metin_mi: bool) -> str:
    if metin_mi:
        return f'<c r="{sutun}{satir}" t="inlineStr"><is><t>{deger}</t></is></c>'
    return f'<c r="{sutun}{satir}"><v>{deger}</v></c>'


def sentetik_xlsx(
    yol: Path,
    satirlar: list[list[str]],
    *,
    sayfa_adi: str = "sheet1.xml",
    iliski_yaz: bool = True,
    sayisal_sutunlar: set[str] | None = None,
) -> Path:
    """Sentetik XLSX uret.

    `sayfa_adi` ve `iliski_yaz` ile legacy'nin sabit yol varsayimi
    (bulgu B-17) test edilebilir.
    """

    import zipfile

    sayisal = sayisal_sutunlar or set()
    harfler = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

    satir_xml = []
    for satir_no, hucreler in enumerate(satirlar, start=1):
        parcalar = [
            _hucre_xml(harfler[i], satir_no, deger, harfler[i] not in sayisal)
            for i, deger in enumerate(hucreler)
            if deger != ""
        ]
        satir_xml.append(f'<row r="{satir_no}">{"".join(parcalar)}</row>')

    sayfa = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"<sheetData>{''.join(satir_xml)}</sheetData></worksheet>"
    )
    kitap = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets><sheet name="Plan" sheetId="1" r:id="rId1"/></sheets></workbook>'
    )
    iliski = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/'
        f'2006/relationships/worksheet" Target="worksheets/{sayfa_adi}"/></Relationships>'
    )

    with zipfile.ZipFile(yol, "w") as arsiv:
        arsiv.writestr("xl/workbook.xml", kitap)
        if iliski_yaz:
            arsiv.writestr("xl/_rels/workbook.xml.rels", iliski)
        arsiv.writestr(f"xl/worksheets/{sayfa_adi}", sayfa)
    return yol
