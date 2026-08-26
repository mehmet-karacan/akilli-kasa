"""Belge metin, tablo ve OCR cikaricilari (kurallar P-01, P-02, P-06).

Bulgu B-13 burada kapatilir. Bugunku legacy kod su satiri tasiyor:

    ocr = not any(sayfalar)

Yani TEK BIR sayfada metin katmani varsa BUTUN BELGE OCR'siz kabul
ediliyor; karma belgelerde taranmis sayfalar SESSIZCE BOS geciliyor.

V2 sozlesmesi SAYFA BAZLIDIR:

    her sayfa icin:
        metin = metin_katmani(sayfa)
        eger metin bos veya cok kisa ise:
            metin = ocr(sayfa)
            sayfa.kaynak = 'OCR'
        degilse:
            sayfa.kaynak = 'METIN_KATMANI'

Sayfa kaynagi ve OCR guveni `kaynak_kayit` uzerinde kanit olarak
saklanir; OCR guveni ile alan cikarim guveni AYRI tutulur (kural P-06).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from typing import Final, Protocol

#: Bir sayfanin metin katmanini "dolu" saymak icin gereken en az
#: alfanumerik karakter sayisi. Bunun altindaki sayfalar taranmis kabul
#: edilir ve OCR'a duser.
METIN_KATMANI_ESIGI: Final[int] = 24

#: OCR icin sayfa goruntusu cozunurlugu.
OCR_DPI: Final[int] = 200

#: OCR dil paketleri.
OCR_DILLERI: Final[str] = "tur+eng"


class OcrAraciEksik(RuntimeError):
    """OCR araci zinciri eksik.

    Bu bir BELGE HATASI DEGIL, ORTAM HATASIDIR ve belge basina karantina
    olarak raporlanmaz: 66 PDF'i "bozuk belge" diye isaretlemek gercek
    sorunu gizler. Import DURUR ve kurulum eksigi acikca bildirilir.
    """


class MetinKaynagi(StrEnum):
    """`kaynak_kayit.metin_kaynagi` kapali kumesi."""

    METIN_KATMANI = "METIN_KATMANI"
    TABLO = "TABLO"
    OCR = "OCR"
    MANUEL = "MANUEL"


@dataclass(frozen=True, slots=True)
class KelimeKutusu:
    """OCR kelimesinin metni, konumu ve guveni.

    Konum, capa etiketi tabanli bolge secimi icin kullanilir (kural G-01).
    """

    metin: str
    x0: int
    y0: int
    x1: int
    y1: int
    guven: Decimal

    @property
    def merkez_y(self) -> int:
        return (self.y0 + self.y1) // 2


@dataclass(frozen=True, slots=True)
class SayfaMetni:
    """Tek bir sayfanin cikarilmis metni ve kaynagi."""

    sayfa_no: int
    metin: str
    kaynak: MetinKaynagi
    #: Yalniz `OCR` kaynakli sayfalarda dolu (kural P-06).
    ocr_guveni: Decimal | None = None
    kelime_kutulari: tuple[KelimeKutusu, ...] = field(default=())

    @property
    def satirlar(self) -> list[str]:
        return [satir for satir in self.metin.splitlines() if satir.strip()]

    @property
    def bos_mu(self) -> bool:
        return not self.metin.strip()


class BelgeMetinCikarici(Protocol):
    """Sayfa bazli metin cikarma sozlesmesi."""

    ad: str
    surum: str

    def destekler_mi(self, yol: Path) -> bool: ...

    def sayfalari_cikar(self, yol: Path) -> list[SayfaMetni]: ...


def _metin_dolu_mu(metin: str) -> bool:
    """Metin katmaninin gercekten veri tasiyip tasimadigini belirle.

    Bazi taranmis PDF'ler bos veya birkac karakterlik "metin katmani"
    tasir; bunlar dolu SAYILMAZ ve sayfa OCR'a duser.
    """

    return len(re.sub(r"[^0-9A-Za-zÇĞİÖŞÜçğıöşü]", "", metin)) >= METIN_KATMANI_ESIGI


def _ocr_guveni_hesapla(kutular: list[KelimeKutusu]) -> Decimal | None:
    """Kelime guvenlerinin ortalamasini dondur.

    Bu, sayfanin OCR MOTOR guvenidir; alan bazli cikarim guveni AYRI
    olcuulur (kural P-06).
    """

    gecerli = [kutu.guven for kutu in kutular if kutu.guven >= 0]
    if not gecerli:
        return None
    toplam = sum(gecerli, Decimal("0"))
    return (toplam / len(gecerli) / Decimal("100")).quantize(Decimal("0.0001"))


def gorseli_ocr_et(goruntu: object) -> tuple[str, list[KelimeKutusu]]:
    """Bir goruntuyu OCR'la; metni ve kelime kutularini dondur.

    Kelime kutulari capa etiketi tabanli bolge secimi icin gereklidir
    (kural G-01); bugunku legacy kod bunun yerine SABIT ORANSAL KIRPMA
    kullaniyordu (bulgu B-14).
    """

    import pytesseract

    veri = pytesseract.image_to_data(goruntu, lang=OCR_DILLERI, output_type=pytesseract.Output.DICT)
    kutular: list[KelimeKutusu] = []
    for sira, kelime in enumerate(veri["text"]):
        temiz = kelime.strip()
        if not temiz:
            continue
        try:
            guven = Decimal(str(veri["conf"][sira]))
        except Exception:  # pragma: no cover - tesseract bicim degisikligi
            guven = Decimal("-1")
        kutular.append(
            KelimeKutusu(
                metin=temiz,
                x0=int(veri["left"][sira]),
                y0=int(veri["top"][sira]),
                x1=int(veri["left"][sira]) + int(veri["width"][sira]),
                y1=int(veri["top"][sira]) + int(veri["height"][sira]),
                guven=guven,
            )
        )
    metin = pytesseract.image_to_string(goruntu, lang=OCR_DILLERI)
    return metin, kutular


class PdfSayfaCikarici:
    """PDF metnini SAYFA BAZLI cikarir; gerektiginde sayfayi OCR'lar.

    Bulgu B-13'un dogrudan cevabi: karma belgelerde metin katmanli
    sayfalar metinden, taranmis sayfalar OCR'dan okunur. Hicbir sayfa
    sessizce bos gecilmez.
    """

    ad = "pdf_sayfa_cikarici"
    surum = "2.0"

    def __init__(
        self,
        *,
        ocr_etkin: bool = True,
        dpi: int = OCR_DPI,
        duzen_modu: bool = False,
    ) -> None:
        """Cikarici olustur.

        `duzen_modu` KOLON YAPISINI KORUR. Coklu kolonlu belgelerde
        (bordro gibi) varsayilan cikarim etiketleri ve degerleri AYRI
        BLOKLARA dagitir ve etiket-deger eslesmesi kaybolur. Duzen modu
        ayni satirda tutar:

            varsayilan : "Adi Soyadi" ... (baska blokta) ... "ORNEK KISI"
            duzen modu : "Adi Soyadi        ORNEK KISI"
        """

        self.ocr_etkin = ocr_etkin
        self.dpi = dpi
        self.duzen_modu = duzen_modu

    def destekler_mi(self, yol: Path) -> bool:
        return yol.suffix.lower() == ".pdf"

    def sayfalari_cikar(self, yol: Path) -> list[SayfaMetni]:
        from pypdf import PdfReader

        okuyucu = PdfReader(yol)
        if self.duzen_modu:
            ham_sayfalar = [
                (sayfa.extract_text(extraction_mode="layout") or "").strip()
                for sayfa in okuyucu.pages
            ]
        else:
            ham_sayfalar = [(sayfa.extract_text() or "").strip() for sayfa in okuyucu.pages]

        ocr_gereken = [sira for sira, metin in enumerate(ham_sayfalar) if not _metin_dolu_mu(metin)]
        ocr_goruntuleri = self._ocr_goruntuleri(yol, ocr_gereken, len(ham_sayfalar))

        sayfalar: list[SayfaMetni] = []
        for sira, metin in enumerate(ham_sayfalar):
            if sira not in ocr_gereken:
                sayfalar.append(
                    SayfaMetni(
                        sayfa_no=sira + 1,
                        metin=metin,
                        kaynak=MetinKaynagi.METIN_KATMANI,
                    )
                )
                continue

            goruntu = ocr_goruntuleri.get(sira)
            if goruntu is None:
                # OCR yapilamadi; sayfa bos DEGIL, kaynagi belirsiz olarak
                # isaretlenir ve validator karantina uretir.
                sayfalar.append(SayfaMetni(sayfa_no=sira + 1, metin=metin, kaynak=MetinKaynagi.OCR))
                continue

            ocr_metni, kutular = gorseli_ocr_et(goruntu)
            sayfalar.append(
                SayfaMetni(
                    sayfa_no=sira + 1,
                    metin=ocr_metni,
                    kaynak=MetinKaynagi.OCR,
                    ocr_guveni=_ocr_guveni_hesapla(kutular),
                    kelime_kutulari=tuple(kutular),
                )
            )
        return sayfalar

    def _ocr_goruntuleri(
        self, yol: Path, gereken: list[int], toplam_sayfa: int
    ) -> dict[int, object]:
        """Yalniz OCR gereken sayfalari goruntuye cevir.

        Butun belgeyi goruntuye cevirmek pahalidir; metin katmanli
        sayfalar atlanir.
        """

        if not self.ocr_etkin or not gereken:
            return {}
        from pdf2image import convert_from_path
        from pdf2image.exceptions import PDFInfoNotInstalledError, PDFPageCountError

        goruntuler: dict[int, object] = {}
        for sira in gereken:
            sayfa_no = sira + 1
            if sayfa_no > toplam_sayfa:  # pragma: no cover - savunma
                continue
            try:
                uretilen = convert_from_path(
                    yol, dpi=self.dpi, first_page=sayfa_no, last_page=sayfa_no
                )
            except (PDFInfoNotInstalledError, PDFPageCountError) as hata:
                raise OcrAraciEksik(
                    "PDF sayfasi goruntuye cevrilemedi: poppler kurulu degil.\n"
                    "Taranmis sayfalar OCR'lanamaz ve SESSIZCE BOS GECILEMEZ "
                    "(bulgu B-13).\n"
                    "Kurulum:\n"
                    "    brew install poppler"
                ) from hata
            if uretilen:
                goruntuler[sira] = uretilen[0]
        return goruntuler


class GorselCikarici:
    """Tek goruntu dosyasini OCR'lar ve kelime kutularini korur."""

    ad = "gorsel_cikarici"
    surum = "2.0"

    UZANTILAR: Final[frozenset[str]] = frozenset(
        {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp"}
    )

    def destekler_mi(self, yol: Path) -> bool:
        return yol.suffix.lower() in self.UZANTILAR

    def sayfalari_cikar(self, yol: Path) -> list[SayfaMetni]:
        from PIL import Image

        with Image.open(yol) as goruntu:
            metin, kutular = gorseli_ocr_et(goruntu)
        return [
            SayfaMetni(
                sayfa_no=1,
                metin=metin,
                kaynak=MetinKaynagi.OCR,
                ocr_guveni=_ocr_guveni_hesapla(kutular),
                kelime_kutulari=tuple(kutular),
            )
        ]


@dataclass(frozen=True, slots=True)
class CapaEslesmesi:
    """Bir capa etiketinin OCR kutularindaki karsiligi.

    OCR kelimeleri AYRI kutulara boler; "Kalan Borc" gibi cok kelimeli
    etiketler ardisik kutulara yayilir. Bu yuzden capa tek bir kutu degil,
    ayni satirdaki ardisik kutu DIZISIDIR.
    """

    kutular: tuple[KelimeKutusu, ...]

    @property
    def x1(self) -> int:
        return max(kutu.x1 for kutu in self.kutular)

    @property
    def merkez_y(self) -> int:
        return sum(kutu.merkez_y for kutu in self.kutular) // len(self.kutular)

    @property
    def guven(self) -> Decimal:
        toplam = sum((kutu.guven for kutu in self.kutular), Decimal("0"))
        return toplam / len(self.kutular)


def _satirlara_ayir(
    kutular: tuple[KelimeKutusu, ...], satir_toleransi: int
) -> list[list[KelimeKutusu]]:
    """Kelime kutularini gorsel satirlara grupla ve her satiri SOLDAN SAGA sirala.

    Gruplama dikey yakinliga, satir ici siralama YATAY konuma gore yapilir.
    Ikisi karistirilirsa ayni satirdaki kelimeler y farkina gore siralanir
    ve "Toplam Limit: 20.000,00 TL" -> "Limit: TL 20.000,00 Toplam" olur;
    cok kelimeli capa etiketi bu yuzden eslesmez.

    Gruplama, satirin ILK kutusunun y degerine gore yapilir; son eklenen
    kutuya gore yapilirsa esik degeri satir boyunca kayar.
    """

    satirlar: list[list[KelimeKutusu]] = []
    for kutu in sorted(kutular, key=lambda kutu: kutu.merkez_y):
        if satirlar and abs(satirlar[-1][0].merkez_y - kutu.merkez_y) <= satir_toleransi:
            satirlar[-1].append(kutu)
        else:
            satirlar.append([kutu])
    for satir in satirlar:
        satir.sort(key=lambda kutu: kutu.x0)
    return satirlar


def capa_bul(
    kutular: tuple[KelimeKutusu, ...],
    etiket: str,
    *,
    satir_toleransi: int = 12,
    en_az_guven: Decimal | None = None,
) -> CapaEslesmesi | None:
    """Etiket metnini tasiyan ardisik kutu dizisini bul (kural G-01).

    Bolge secimi SABIT ORANSAL KIRPMA ile degil, capa etiketinin
    konumuna gore yapilir (bulgu B-14).

    Cok kelimeli etiketler ardisik kutularda aranir; OCR "Kalan Borc"u
    iki ayri kutuya boldugu icin tek kutuda arama YETMEZ.
    """

    from akilli_kasa.v2.ice_aktarma.normalizer import baslik_normalize

    hedef = baslik_normalize(etiket)
    if not hedef:
        return None
    hedef_kelime_sayisi = len(hedef.split())

    for satir in _satirlara_ayir(kutular, satir_toleransi):
        for baslangic in range(len(satir)):
            # OCR ayni etiketi tek kutuya da ("SON ÖDEME") ardisik kutulara
            # da ("Kalan" + "Borc:") koyabilir. Bu yuzden sabit kutu sayisi
            # yerine, hedef kelime sayisina ulasana kadar kutu eklenir.
            aday: list[KelimeKutusu] = []
            for kutu in satir[baslangic : baslangic + hedef_kelime_sayisi]:
                if en_az_guven is not None and kutu.guven < en_az_guven:
                    aday = []
                    break
                aday.append(kutu)
                # Noktalama OCR'da etikete yapisabilir ("Borc:"); bu yuzden
                # tam esitlik yerine on ek karsilastirmasi yapilir.
                birlesik = baslik_normalize(" ".join(k.metin for k in aday))
                if birlesik == hedef or birlesik.startswith(hedef + " "):
                    return CapaEslesmesi(tuple(aday))
    return None


def capaya_gore_deger(
    kutular: tuple[KelimeKutusu, ...],
    etiket: str,
    *,
    satir_toleransi: int = 12,
    en_az_guven: Decimal | None = None,
) -> str | None:
    """Capa etiketinin SAGINDAKI ayni satir degerini dondur (kural G-01).

    Capa bulunamazsa `None` doner; kritik alan icin deger URETILMEZ ve
    cagiran `OCR_GUVENI_DUSUK` karantinasi acar (kural G-03).
    """

    capa = capa_bul(kutular, etiket, satir_toleransi=satir_toleransi, en_az_guven=en_az_guven)
    if capa is None:
        return None

    ayni_satir = [
        kutu
        for kutu in kutular
        if kutu.x0 >= capa.x1 and abs(kutu.merkez_y - capa.merkez_y) <= satir_toleransi
    ]
    if not ayni_satir:
        return None
    ayni_satir.sort(key=lambda kutu: kutu.x0)
    return " ".join(kutu.metin for kutu in ayni_satir).strip(": ").strip()


def capanin_altindaki_deger(
    kutular: tuple[KelimeKutusu, ...],
    etiket: str,
    *,
    satir_toleransi: int = 12,
    azami_dikey_mesafe: int = 90,
    yatay_toleransi: int = 60,
) -> str | None:
    """Capa etiketinin ALTINDAKI degeri dondur (kural G-01).

    Ekran goruntulerinde deger cogu zaman etiketin SAGINDA degil
    ALTINDADIR:

        Hesap Bakiyesi
        1.234,56 TL

    Yalniz saga bakan arama bu duzende hicbir deger bulamaz.

    Deger, capanin yatay hizasina yakin ve hemen altindaki ilk satirdan
    okunur; uzak satirlar ILGISIZ kabul edilir.
    """

    capa = capa_bul(kutular, etiket, satir_toleransi=satir_toleransi)
    if capa is None:
        return None

    capa_x = min(kutu.x0 for kutu in capa.kutular)
    adaylar = [
        kutu
        for kutu in kutular
        if kutu.merkez_y > capa.merkez_y + satir_toleransi
        and kutu.merkez_y - capa.merkez_y <= azami_dikey_mesafe
        and abs(kutu.x0 - capa_x) <= yatay_toleransi
    ]
    if not adaylar:
        return None

    en_yakin_y = min(kutu.merkez_y for kutu in adaylar)
    satir = [kutu for kutu in adaylar if abs(kutu.merkez_y - en_yakin_y) <= satir_toleransi]
    satir.sort(key=lambda kutu: kutu.x0)
    return " ".join(kutu.metin for kutu in satir).strip()


def capa_degeri(
    kutular: tuple[KelimeKutusu, ...],
    etiket: str,
    *,
    satir_toleransi: int = 12,
) -> str | None:
    """Capa degerini once SAGDA, sonra ALTTA ara.

    Ekran goruntusu duzenleri ikisini de kullanir; tek yone bakan arama
    belgelerin bir kisminda hicbir deger bulamaz.
    """

    sagdaki = capaya_gore_deger(kutular, etiket, satir_toleransi=satir_toleransi)
    if sagdaki:
        return sagdaki
    return capanin_altindaki_deger(kutular, etiket, satir_toleransi=satir_toleransi)
