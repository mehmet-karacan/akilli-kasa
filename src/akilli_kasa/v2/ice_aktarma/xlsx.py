"""XLSX tablo cikarimi (kural P-03, kurallar X-01..X-04).

Bulgu B-17 burada kapatilir. Legacy okuyucu iki varsayim yapiyordu:

1. Sayfa yolu her zaman `xl/worksheets/sheet.xml`'dir.
   Standart XLSX ureticileri `sheet1.xml` yazar ve `xl/workbook.xml`
   iliskisi hic cozulmez. Elde bulunan gercek banka dosyasinda bu yol
   RASTLANTIYLA mevcuttur; kod yine de kirilgandir.
2. Veri kolonlari sabit harflerle adreslenir (`satir["B"]`, `ozet["G"]`).
   Bankanin araya kolon eklemesi SESSIZ YANLIS ESLESME uretir.

V2 sozlesmesi:

    X-01  Sayfa yolu `xl/workbook.xml` iliskisinden cozulur.
    X-02  Kolonlar BASLIK METNINDEN indekslenir; harf/koordinat ile degil.
    X-03  Zorunlu baslik seti eksikse `BELGE_AILESI_BELIRSIZ`.
    X-04  Hucre turu dogrulanir; tarih serisi epoch'a gore cevrilir.
"""

from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Final
from xml.etree import ElementTree

from akilli_kasa.v2.ice_aktarma.karantina import Ihlal, KarantinaKodu
from akilli_kasa.v2.ice_aktarma.normalizer import baslik_normalize

ANA_AD_ALANI: Final[str] = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
ILISKI_ALANI: Final[str] = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PAKET_ILISKI_ALANI: Final[str] = "http://schemas.openxmlformats.org/package/2006/relationships"

AD_ALANLARI: Final[dict[str, str]] = {"m": ANA_AD_ALANI, "r": ILISKI_ALANI}

HUCRE_DESENI: Final[re.Pattern[str]] = re.compile(r"([A-Z]+)(\d+)")

#: Excel tarih serisi epoch'u. Excel 1900'u artik yil sayan tarihsel
#: hatayi tasidigi icin taban 1899-12-30'dur.
EXCEL_EPOCH: Final[date] = date(1899, 12, 30)

#: Arsiv bombasi korumasi: tek bir sayfa XML'inin acilim ust siniri.
AZAMI_SAYFA_BAYTI: Final[int] = 64 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class Hucre:
    """Tek bir hucrenin ham degeri ve turu."""

    sutun: str
    satir: int
    ham: str
    tur: str

    @property
    def bos_mu(self) -> bool:
        return not self.ham.strip()


@dataclass(frozen=True, slots=True)
class TabloSatiri:
    """Basliga gore indekslenmis tablo satiri (kural X-02)."""

    satir_no: int
    hucreler: dict[str, Hucre]
    #: Baslik metni -> hucre. Kolon HARFI degil, BASLIK anahtardir.
    basliga_gore: dict[str, Hucre]

    def deger(self, baslik: str) -> str | None:
        hucre = self.basliga_gore.get(baslik_normalize(baslik))
        return None if hucre is None or hucre.bos_mu else hucre.ham


@dataclass(frozen=True, slots=True)
class Tablo:
    """Baslik satiri cozulmus tablo."""

    basliklar: tuple[str, ...]
    satirlar: tuple[TabloSatiri, ...]
    baslik_satir_no: int


class XlsxOkumaHatasi(ValueError):
    """XLSX yapisi cozumlenemedi."""


def _sayfa_yollari(arsiv: zipfile.ZipFile) -> list[str]:
    """Sayfa XML yollarini `xl/workbook.xml` iliskisinden coz (kural X-01)."""

    adlar = set(arsiv.namelist())
    if "xl/workbook.xml" not in adlar:
        raise XlsxOkumaHatasi("xl/workbook.xml bulunamadi")

    iliski_yolu = "xl/_rels/workbook.xml.rels"
    iliskiler: dict[str, str] = {}
    if iliski_yolu in adlar:
        kok = ElementTree.fromstring(arsiv.read(iliski_yolu))
        for oge in kok.findall(f"{{{PAKET_ILISKI_ALANI}}}Relationship"):
            kimlik = oge.get("Id")
            hedef = oge.get("Target")
            if kimlik and hedef:
                iliskiler[kimlik] = hedef.lstrip("/")

    kitap = ElementTree.fromstring(arsiv.read("xl/workbook.xml"))
    yollar: list[str] = []
    for sayfa in kitap.findall(".//m:sheets/m:sheet", AD_ALANLARI):
        kimlik = sayfa.get(f"{{{ILISKI_ALANI}}}id")
        hedef = iliskiler.get(kimlik or "")
        if not hedef:
            continue
        aday = hedef if hedef.startswith("xl/") else f"xl/{hedef}"
        if aday in adlar:
            yollar.append(aday)

    if yollar:
        return yollar

    # Iliski cozulemedi: bilinen yollari sirayla dene. Bu bir FALLBACK'tir,
    # birincil yol degildir.
    return [ad for ad in sorted(adlar) if ad.startswith("xl/worksheets/") and ad.endswith(".xml")]


def _paylasilan_metinler(arsiv: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in arsiv.namelist():
        return []
    kok = ElementTree.fromstring(arsiv.read("xl/sharedStrings.xml"))
    return [
        "".join(parca.text or "" for parca in oge.findall(f".//{{{ANA_AD_ALANI}}}t")) for oge in kok
    ]


def hucreleri_oku(yol: Path, sayfa_sirasi: int = 0) -> list[list[Hucre]]:
    """Bir sayfanin hucrelerini satir satir oku.

    Hucre TURU korunur (kural X-04); tur bilgisi olmadan tarih serisi
    ile sayi ayirt edilemez.
    """

    with zipfile.ZipFile(yol) as arsiv:
        yollar = _sayfa_yollari(arsiv)
        if sayfa_sirasi >= len(yollar):
            raise XlsxOkumaHatasi(f"Sayfa bulunamadi: sira {sayfa_sirasi}")
        sayfa_yolu = yollar[sayfa_sirasi]

        bilgi = arsiv.getinfo(sayfa_yolu)
        if bilgi.file_size > AZAMI_SAYFA_BAYTI:
            raise XlsxOkumaHatasi("Sayfa XML'i boyut sinirini asiyor")

        paylasilan = _paylasilan_metinler(arsiv)
        sayfa = ElementTree.fromstring(arsiv.read(sayfa_yolu))

    satirlar: list[list[Hucre]] = []
    for satir_ogesi in sayfa.findall(f".//{{{ANA_AD_ALANI}}}sheetData/{{{ANA_AD_ALANI}}}row"):
        hucreler: list[Hucre] = []
        for hucre_ogesi in satir_ogesi.findall(f"{{{ANA_AD_ALANI}}}c"):
            eslesme = HUCRE_DESENI.match(hucre_ogesi.get("r", ""))
            if not eslesme:
                continue
            tur = hucre_ogesi.get("t", "n")
            ham = hucre_ogesi.findtext(f"{{{ANA_AD_ALANI}}}v", default="")
            if tur == "s" and ham:
                sira = int(ham)
                ham = paylasilan[sira] if sira < len(paylasilan) else ""
            elif tur == "inlineStr":
                ham = "".join(
                    parca.text or "" for parca in hucre_ogesi.findall(f".//{{{ANA_AD_ALANI}}}t")
                )
            hucreler.append(
                Hucre(
                    sutun=eslesme.group(1),
                    satir=int(eslesme.group(2)),
                    ham=ham.strip(),
                    tur=tur,
                )
            )
        if hucreler:
            satirlar.append(hucreler)
    return satirlar


def baslik_satirini_bul(
    satirlar: list[list[Hucre]], zorunlu_basliklar: tuple[str, ...]
) -> int | None:
    """Zorunlu basliklarin tamamini tasiyan ilk satirin sirasini dondur."""

    hedefler = {baslik_normalize(baslik) for baslik in zorunlu_basliklar}
    for sira, hucreler in enumerate(satirlar):
        mevcut = {baslik_normalize(hucre.ham) for hucre in hucreler if not hucre.bos_mu}
        if hedefler <= mevcut:
            return sira
    return None


def tabloyu_coz(
    yol: Path,
    zorunlu_basliklar: tuple[str, ...],
    *,
    sayfa_sirasi: int = 0,
) -> Tablo | Ihlal:
    """Basliga gore indekslenmis tabloyu coz (kurallar X-02, X-03).

    Zorunlu baslik seti eksikse `BELGE_AILESI_BELIRSIZ` ihlali doner;
    tablo URETILMEZ.
    """

    try:
        satirlar = hucreleri_oku(yol, sayfa_sirasi)
    except (zipfile.BadZipFile, ElementTree.ParseError, XlsxOkumaHatasi) as hata:
        return Ihlal(
            kod=KarantinaKodu.KAYNAK_DOSYA_BOZUK,
            mesaj=f"XLSX okunamadi: {type(hata).__name__}",
        )

    baslik_sirasi = baslik_satirini_bul(satirlar, zorunlu_basliklar)
    if baslik_sirasi is None:
        return Ihlal(
            kod=KarantinaKodu.BELGE_AILESI_BELIRSIZ,
            mesaj="Zorunlu baslik seti bulunamadi",
            beklenen=", ".join(zorunlu_basliklar),
        )

    baslik_hucreleri = satirlar[baslik_sirasi]
    sutun_basliklari = {
        hucre.sutun: baslik_normalize(hucre.ham) for hucre in baslik_hucreleri if not hucre.bos_mu
    }

    cozulen: list[TabloSatiri] = []
    for hucreler in satirlar[baslik_sirasi + 1 :]:
        sutuna_gore = {hucre.sutun: hucre for hucre in hucreler}
        basliga_gore = {
            baslik: sutuna_gore[sutun]
            for sutun, baslik in sutun_basliklari.items()
            if sutun in sutuna_gore
        }
        if not basliga_gore:
            continue
        cozulen.append(
            TabloSatiri(
                satir_no=hucreler[0].satir,
                hucreler=sutuna_gore,
                basliga_gore=basliga_gore,
            )
        )

    return Tablo(
        basliklar=tuple(hucre.ham for hucre in baslik_hucreleri if not hucre.bos_mu),
        satirlar=tuple(cozulen),
        baslik_satir_no=baslik_hucreleri[0].satir,
    )


def tarih_serisi_coz(hucre: Hucre) -> date | None:
    """Excel tarih serisini takvim tarihine cevir (kural X-04).

    Metin hucreleri burada cozulmez; `normalizer.tarih_normalize`
    kullanilir. Seri disi degerler `None` doner ve cagiran karantina acar.
    """

    if hucre.tur not in {"n", ""}:
        return None
    try:
        seri = Decimal(hucre.ham)
    except (InvalidOperation, ValueError):
        return None
    if seri <= 0 or seri > 2_958_465:  # 9999-12-31 ustu
        return None
    return EXCEL_EPOCH + timedelta(days=int(seri))
