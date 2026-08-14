import hashlib
import re
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pypdf import PdfReader

from akilli_kasa.ice_aktarma.whatsapp import HamKayitDTO, ParseSonucu
from akilli_kasa.normalizasyon import metin_normalize

TARIH = re.compile(r"^(?P<tarih>\d{2}/\d{2}/\d{4})(?P<devam>.*)$")
PARA = re.compile(r"(?<!\d)(?P<deger>-?\d{1,3}(?:\.\d{3})*,\d{2})(?!\d)")
TAKSIT = re.compile(r"(?P<sira>\d{1,2})/(?P<toplam>\d{1,2})")
KART_SONU = re.compile(r"(?P<son>\d{4})\s*$")
MASKELI_KART = re.compile(r"\d{4}\s*(?:\*+\s*)+(?P<son>\d{4})")


def _para(deger: str) -> Decimal:
    return Decimal(deger.replace(".", "").replace(",", "."))


def _parmak_izi(kart_sonu: str, zaman: datetime, tutar: Decimal, aciklama: str) -> str:
    metin = f"{kart_sonu}|{zaman.date().isoformat()}|{tutar}|{metin_normalize(aciklama)}"
    return hashlib.sha256(metin.encode()).hexdigest()


def _bilgi_satiri(aciklama: str) -> bool:
    metin = metin_normalize(aciklama)
    return any(
        ifade in metin
        for ifade in (
            "bir önceki hesap özeti bakiyeniz",
            "önceki dönem tl hesap özeti borcu",
            "toplam kart limiti",
            "kullanılabilir kart limiti",
            "müşteri limiti",
        )
    )


def _hareket_turu(aciklama: str, tutar: Decimal) -> str:
    metin = metin_normalize(aciklama)
    if any(x in metin for x in ("hesaptan aktarım", "hesaptan aktarim", "borç ödeme")):
        return "KART_ODEMESI"
    if "iade" in metin or "iptal" in metin:
        return "KART_IADESI"
    return "KART_HARCAMASI" if tutar >= 0 else "KART_ALACAK_HAREKETI"


class IsBankasiKrediKartiParser:
    ad = "isbankasi_kredi_karti_ozeti"
    surum = "1.0"

    def __init__(self, baslangic_tarihi: date = date(2026, 1, 1)) -> None:
        self.baslangic_tarihi = baslangic_tarihi

    def destekler_mi(self, yol: Path) -> bool:
        if yol.suffix.lower() != ".pdf":
            return False
        try:
            metin = PdfReader(yol).pages[0].extract_text() or ""
        except (OSError, ValueError):
            return False
        normalize = metin_normalize(metin)
        return all(
            alan in normalize for alan in ("kredi", "kart", "hesap", "özeti", "taksit", "bilgisi")
        )

    def parse(self, yol: Path) -> ParseSonucu:
        sayfalar = [sayfa.extract_text() or "" for sayfa in PdfReader(yol).pages]
        kart_sonu = self._kart_sonu(sayfalar[0])
        return self.metinleri_parse_et(sayfalar, kart_sonu)

    @staticmethod
    def _kart_sonu(metin: str) -> str:
        maskeli = MASKELI_KART.search(metin)
        if maskeli:
            return maskeli["son"]
        for satir in metin.splitlines():
            if "Kart Numarası" not in satir:
                continue
            eslesme = KART_SONU.search(satir.replace("*", ""))
            if eslesme:
                return eslesme["son"]
        return "bilinmiyor"

    def metinleri_parse_et(self, sayfalar: list[str], kart_sonu: str) -> ParseSonucu:
        kayitlar: list[HamKayitDTO] = []
        kayip = 0
        for sayfa in sayfalar:
            aktif: list[str] | None = None
            for satir in sayfa.splitlines():
                eslesme = TARIH.match(satir.strip())
                if eslesme:
                    if aktif:
                        kayip += self._kaydi_ekle(kayitlar, aktif, kart_sonu)
                    aktif = [eslesme["tarih"], eslesme["devam"].strip()]
                elif aktif and not self._alt_bilgi_baslangici(satir):
                    aktif.append(satir.strip())
                elif aktif:
                    kayip += self._kaydi_ekle(kayitlar, aktif, kart_sonu)
                    aktif = None
            if aktif:
                kayip += self._kaydi_ekle(kayitlar, aktif, kart_sonu)
        for sira, kayit in enumerate(kayitlar, 1):
            kayit.sira_no = sira
        return ParseSonucu(kayitlar, kayip)

    @staticmethod
    def _alt_bilgi_baslangici(satir: str) -> bool:
        metin = metin_normalize(satir)
        return any(
            metin.startswith(x)
            for x in ("müşteri limiti", "sayfa ", "faiz oranı", "hesap kesim tarihi")
        )

    def _kaydi_ekle(self, kayitlar: list[HamKayitDTO], parcalar: list[str], kart_sonu: str) -> int:
        zaman = datetime.strptime(parcalar[0], "%d/%m/%Y")
        if zaman.date() < self.baslangic_tarihi:
            return 0
        govde = " ".join(x for x in parcalar[1:] if x).strip()
        tutarlar = list(PARA.finditer(govde))
        if not tutarlar:
            return 1
        ilk_tutar = tutarlar[0]
        aciklama = govde[: ilk_tutar.start()].strip(" -*")
        if not aciklama or _bilgi_satiri(aciklama):
            return 0
        imzali_tutar = _para(ilk_tutar["deger"])
        taksit = TAKSIT.search(govde[ilk_tutar.end() :])
        kayit_turu = _hareket_turu(aciklama, imzali_tutar)
        kayitlar.append(
            HamKayitDTO(
                sira_no=0,
                ham_metin=aciklama,
                islem_zamani=zaman,
                aciklama=aciklama,
                gonderen=None,
                kayit_turu=kayit_turu,
                tutar=abs(imzali_tutar),
                para_birimi="TRY",
                kaynak_hesap_referansi=f"isbankasi-kredi-karti-{kart_sonu}",
                ham_veri={
                    "banka": "isbankasi",
                    "hesap_turu": "kredi_karti",
                    "kart_sonu": kart_sonu,
                    "yon": "GIDER" if imzali_tutar > 0 else "ALACAK",
                    "imzali_tutar": str(imzali_tutar),
                    "hareket_turu": kayit_turu,
                    "taksit_sirasi": int(taksit["sira"]) if taksit else None,
                    "taksit_sayisi": int(taksit["toplam"]) if taksit else None,
                    "parmak_izi": _parmak_izi(kart_sonu, zaman, imzali_tutar, aciklama),
                },
            )
        )
        return 0
