import re
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

SATIRLAR = [
    re.compile(
        r"^\[(\d{1,2}[./]\d{1,2}[./]\d{2,4})\s+"
        r"(\d{1,2}:\d{2})(?::\d{2})?\]\s*(.*)$"
    ),
    re.compile(
        r"^\[?(\d{1,2}[./]\d{1,2}[./]\d{2,4}),?\s+(\d{1,2}:\d{2})(?::\d{2})?\]?\s*[-–]\s*(.*)$"
    ),
]
TUTAR = re.compile(
    r"(?<!\d)(\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?|\d+(?:,\d{1,2})?)(?!\d)"
    r"\s*(TL|TRY|₺|USD|EUR)?",
    re.I,
)


@dataclass
class HamKayitDTO:
    sira_no: int
    ham_metin: str
    islem_zamani: datetime | None
    aciklama: str
    gonderen: str | None
    kayit_turu: str
    tutar: Decimal | None = None
    para_birimi: str = "TRY"
    ham_veri: dict = field(default_factory=dict)
    kaynak_hesap_referansi: str | None = None


@dataclass
class ParseSonucu:
    kayitlar: list[HamKayitDTO]
    parse_edilemeyen_satir: int


def tutar_adaylari(metin: str) -> list[dict[str, str]]:
    adaylar = []
    for sayi, birim in TUTAR.findall(metin):
        try:
            deger = Decimal(sayi.replace(".", "").replace(",", "."))
        except InvalidOperation:
            continue
        if deger <= 0:
            continue
        para = "TRY" if birim.upper() in {"", "TL", "TRY", "₺"} else birim.upper()
        adaylar.append({"deger": str(deger), "para_birimi": para})
    return adaylar


class WhatsAppZipParser:
    ad = "whatsapp_zip"
    surum = "1.1"

    def destekler_mi(self, yol: Path) -> bool:
        return yol.suffix.lower() == ".zip" and zipfile.is_zipfile(yol)

    def parse(self, yol: Path) -> ParseSonucu:
        with zipfile.ZipFile(yol) as arsiv:
            metinler = [
                ad
                for ad in arsiv.namelist()
                if ad.lower().endswith(".txt") and not ad.startswith("__MACOSX/")
            ]
            if len(metinler) != 1:
                raise ValueError("ZIP tam olarak bir sohbet metni icermeli")
            ham = arsiv.read(metinler[0])
        metin = self._decode(ham)
        return self._satirlari_parse_et(metin.splitlines())

    @staticmethod
    def _decode(ham: bytes) -> str:
        for encoding in ("utf-8-sig", "utf-8", "utf-16"):
            try:
                return ham.decode(encoding)
            except UnicodeDecodeError:
                continue
        raise ValueError("Sohbet metni desteklenen encoding ile okunamadi")

    def _satirlari_parse_et(self, satirlar: list[str]) -> ParseSonucu:
        kayitlar: list[HamKayitDTO] = []
        kayip = 0
        for satir in satirlar:
            eslesme = next((desen.match(satir) for desen in SATIRLAR if desen.match(satir)), None)
            if not eslesme:
                if kayitlar:
                    kayitlar[-1].ham_metin += "\n" + satir
                    kayitlar[-1].aciklama += "\n" + satir
                elif satir.strip():
                    kayip += 1
                continue
            tarih, saat, govde = eslesme.groups()
            parcalar = govde.split(": ", 1)
            gonderen, mesaj = (parcalar[0], parcalar[1]) if len(parcalar) == 2 else (None, govde)
            adaylar = tutar_adaylari(mesaj)
            secilen = adaylar[0] if len(adaylar) == 1 else None
            kayitlar.append(
                HamKayitDTO(
                    sira_no=len(kayitlar) + 1,
                    ham_metin=satir,
                    islem_zamani=self._tarih(tarih, saat),
                    aciklama=mesaj,
                    gonderen=gonderen,
                    kayit_turu="MESAJ" if gonderen else "SISTEM",
                    tutar=Decimal(secilen["deger"]) if secilen else None,
                    para_birimi=secilen["para_birimi"] if secilen else "TRY",
                    ham_veri={"tutar_adaylari": adaylar},
                )
            )
        return ParseSonucu(kayitlar, kayip)

    @staticmethod
    def _tarih(tarih: str, saat: str) -> datetime:
        for bicim in ("%d.%m.%Y %H:%M", "%d/%m/%Y %H:%M", "%m/%d/%y %H:%M", "%d.%m.%y %H:%M"):
            try:
                return datetime.strptime(f"{tarih} {saat}", bicim)
            except ValueError:
                continue
        raise ValueError("Desteklenmeyen tarih bicimi")
