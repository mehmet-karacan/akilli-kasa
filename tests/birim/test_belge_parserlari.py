from decimal import Decimal
from unittest.mock import patch

from docx import Document
from PIL import Image
from reportlab.pdfgen.canvas import Canvas

from akilli_kasa.ice_aktarma.belgeler import GorselParser, MetinParser, PdfParser, WordParser
from akilli_kasa.ice_aktarma.isbankasi_kart_gorsel import parse_sonucu
from akilli_kasa.ice_aktarma.registry import ParserRegistry


def test_metin_parser(tmp_path) -> None:
    yol = tmp_path / "ornek.txt"
    yol.write_text("Ornek gider 125,50 TL", encoding="utf-8")
    sonuc = MetinParser().parse(yol)
    assert sonuc.kayitlar[0].ham_veri["tutar_adaylari"]
    assert ParserRegistry().sec(yol).ad == "metin"


def test_word_paragraf_ve_tablo(tmp_path) -> None:
    yol = tmp_path / "ornek.docx"
    belge = Document()
    belge.add_paragraph("Ornek 42 TL")
    tablo = belge.add_table(rows=1, cols=2)
    tablo.cell(0, 0).text = "Kalem"
    tablo.cell(0, 1).text = "80 TL"
    belge.save(yol)
    assert len(WordParser().parse(yol).kayitlar) == 2


def test_metinli_pdf(tmp_path) -> None:
    yol = tmp_path / "ornek.pdf"
    c = Canvas(str(yol))
    c.drawString(72, 720, "Ornek belge 75 TL")
    c.save()
    sonuc = PdfParser().parse(yol)
    assert sonuc.kayitlar and sonuc.kayitlar[0].ham_veri["ocr"] is False


def test_gorsel_ocr_sonucu(tmp_path) -> None:
    yol = tmp_path / "ornek.png"
    Image.new("RGB", (100, 50), "white").save(yol)
    with patch(
        "akilli_kasa.ice_aktarma.belgeler.pytesseract.image_to_string", return_value="Ornek 90 TL"
    ):
        sonuc = GorselParser().parse(yol)
    assert sonuc.kayitlar[0].ham_veri["ocr"] is True


def test_isbankasi_kart_gorsel_tarih_tutar_ve_durum_eslesir() -> None:
    tarih_metni = """
    16
    Ağu
    12:28
    GERÇEKLEŞEN
    15
    Ağu
    09:05
    """
    hareket_metni = """
    BEKLEMEDE
    Ornek Isyeri Ankara TR - 12:28
    -240.00 TL
    Temassiz Odeme
    GERCEKLESEN
    Ornek Iade Istanbul TR - 09:05
    +1.250,75 TL
    Iptal Edilen MaxiMil:2,50
    """

    sonuc = parse_sonucu(tarih_metni, hareket_metni, 2026)

    assert len(sonuc.kayitlar) == 2
    assert sonuc.kayitlar[0].islem_zamani.isoformat() == "2026-08-16T12:28:00"
    assert sonuc.kayitlar[0].tutar == 240
    assert sonuc.kayitlar[0].kayit_turu == "KART_HARCAMASI"
    assert sonuc.kayitlar[0].ham_veri["islem_durumu"] == "BEKLEMEDE"
    assert sonuc.kayitlar[1].tutar == Decimal("1250.75")
    assert sonuc.kayitlar[1].kayit_turu == "KART_IADESI"
    assert sonuc.kayitlar[1].ham_veri["islem_durumu"] == "GERCEKLESEN"
