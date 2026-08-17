from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pytesseract
from docx import Document
from pdf2image import convert_from_path
from PIL import Image, ImageOps
from pypdf import PdfReader

from akilli_kasa.ice_aktarma.isbankasi_kart_gorsel import (
    dosya_yili,
    isbankasi_kart_hareket_gorseli_mi,
    parse_sonucu,
)
from akilli_kasa.ice_aktarma.whatsapp import HamKayitDTO, ParseSonucu, tutar_adaylari


def _kayitlar(metinler: list[str], tur: str, ocr: bool = False) -> ParseSonucu:
    kayitlar = []
    for metin in (x.strip() for x in metinler):
        if not metin:
            continue
        adaylar = tutar_adaylari(metin)
        secilen = adaylar[0] if len(adaylar) == 1 else None
        kayitlar.append(
            HamKayitDTO(
                sira_no=len(kayitlar) + 1,
                ham_metin=metin,
                islem_zamani=None,
                aciklama=metin,
                gonderen=None,
                kayit_turu=tur,
                tutar=None if secilen is None else Decimal(secilen["deger"]),
                para_birimi="TRY" if secilen is None else secilen["para_birimi"],
                ham_veri={"tutar_adaylari": adaylar, "ocr": ocr},
            )
        )
    return ParseSonucu(kayitlar, 0)


class MetinParser:
    ad, surum = "metin", "1.0"

    def destekler_mi(self, yol: Path) -> bool:
        return yol.suffix.lower() in {".txt", ".md"}

    def parse(self, yol: Path) -> ParseSonucu:
        for kodlama in ("utf-8-sig", "utf-8", "iso-8859-9"):
            try:
                return _kayitlar(yol.read_text(encoding=kodlama).splitlines(), "METIN")
            except UnicodeDecodeError:
                continue
        raise ValueError("Metin kodlamasi desteklenmiyor")


class WordParser:
    ad, surum = "word_docx", "1.0"

    def destekler_mi(self, yol: Path) -> bool:
        return yol.suffix.lower() == ".docx"

    def parse(self, yol: Path) -> ParseSonucu:
        belge = Document(yol)
        metinler = [p.text for p in belge.paragraphs]
        metinler.extend(
            " | ".join(h.text for h in satir.cells)
            for tablo in belge.tables
            for satir in tablo.rows
        )
        return _kayitlar(metinler, "WORD")


class GorselParser:
    ad, surum = "gorsel_ocr", "1.1"

    def destekler_mi(self, yol: Path) -> bool:
        return yol.suffix.lower() in {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp"}

    def parse(self, yol: Path) -> ParseSonucu:
        with Image.open(yol) as gorsel:
            metin = pytesseract.image_to_string(gorsel, lang="tur+eng")
            if isbankasi_kart_hareket_gorseli_mi(metin):
                genislik, yukseklik = gorsel.size
                tarih_kirpi = ImageOps.grayscale(
                    gorsel.crop(
                        (
                            int(genislik * 0.015),
                            int(yukseklik * 0.226),
                            int(genislik * 0.125),
                            int(yukseklik * 0.889),
                        )
                    )
                )
                tarih_metni = pytesseract.image_to_string(
                    tarih_kirpi.resize((tarih_kirpi.width * 2, tarih_kirpi.height * 2)),
                    lang="tur+eng",
                    config="--psm 6",
                )
                hareket_metni = pytesseract.image_to_string(
                    gorsel.crop(
                        (
                            int(genislik * 0.12),
                            int(yukseklik * 0.20),
                            int(genislik * 0.99),
                            int(yukseklik * 0.90),
                        )
                    ),
                    lang="tur+eng",
                    config="--psm 6",
                )
                return parse_sonucu(
                    tarih_metni,
                    hareket_metni,
                    dosya_yili(yol.name, datetime.fromtimestamp(yol.stat().st_mtime).year),
                    metin,
                )
        return _kayitlar(metin.splitlines(), "GORSEL_OCR", True)


class PdfParser:
    ad, surum = "pdf", "1.0"

    def destekler_mi(self, yol: Path) -> bool:
        return yol.suffix.lower() == ".pdf"

    def parse(self, yol: Path) -> ParseSonucu:
        sayfalar = [(sayfa.extract_text() or "").strip() for sayfa in PdfReader(yol).pages]
        ocr = not any(sayfalar)
        if ocr:
            sayfalar = [
                pytesseract.image_to_string(g, lang="tur+eng")
                for g in convert_from_path(yol, dpi=200)
            ]
        return _kayitlar(
            [satir for sayfa in sayfalar for satir in sayfa.splitlines()],
            "PDF_OCR" if ocr else "PDF",
            ocr,
        )
