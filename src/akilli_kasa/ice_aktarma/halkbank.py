import hashlib
import re
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pypdf import PdfReader

from akilli_kasa.ice_aktarma.whatsapp import HamKayitDTO, ParseSonucu
from akilli_kasa.normalizasyon import metin_normalize

SATIR = re.compile(
    r"^(?P<tarih>\d{2}-\d{2}-\d{4})\s+"
    r"(?P<tutar>-?[\d.]+,\d{2})\s+"
    r"(?P<bakiye>-?[\d.]+,\d{2})(?P<aciklama>.*)$"
)
HESAP_SONU = re.compile(r"Hesap No\s*:\s*\*+(?P<son>\d{4})", re.IGNORECASE)


def _para(deger: str) -> Decimal:
    return Decimal(deger.replace(".", "").replace(",", "."))


def _parmak_izi(zaman: datetime, tutar: Decimal, aciklama: str) -> str:
    metin = f"halkbank|{zaman.date().isoformat()}|{tutar}|{metin_normalize(aciklama)}"
    return hashlib.sha256(metin.encode()).hexdigest()


def _atlanacak_satir(satir: str) -> bool:
    metin = metin_normalize(satir)
    return not metin or any(
        ifade in metin
        for ifade in (
            "sayfa no",
            "türkiye halk bankası",
            "halkbank com tr",
            "işlem tarihi",
            "işlem tutarı",
            "hesap özeti",
            "müşteri bilgileriniz",
            "hesap bilgileriniz",
            "bakiye bilgileriniz",
        )
    )


class HalkbankHesapOzetiParser:
    ad = "halkbank_hesap_ozeti"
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
        return all(alan in normalize for alan in ("halkbank", "hesap özeti", "işlem tutarı"))

    def parse(self, yol: Path) -> ParseSonucu:
        sayfalar = [sayfa.extract_text() or "" for sayfa in PdfReader(yol).pages]
        hesap_sonu = self._hesap_sonu(sayfalar[0])
        return self.metinleri_parse_et(sayfalar, hesap_sonu)

    @staticmethod
    def _hesap_sonu(metin: str) -> str:
        eslesme = HESAP_SONU.search(metin)
        return eslesme["son"] if eslesme else "bilinmiyor"

    def metinleri_parse_et(self, sayfalar: list[str], hesap_sonu: str) -> ParseSonucu:
        kayitlar: list[HamKayitDTO] = []
        kayip = 0
        for sayfa in sayfalar:
            aktif: dict | None = None
            for satir in sayfa.splitlines():
                eslesme = SATIR.match(satir.strip())
                if eslesme:
                    if aktif:
                        self._kaydi_ekle(kayitlar, aktif, hesap_sonu)
                    aktif = {
                        "zaman": datetime.strptime(eslesme["tarih"], "%d-%m-%Y"),
                        "tutar": _para(eslesme["tutar"]),
                        "bakiye": _para(eslesme["bakiye"]),
                        "aciklama": [eslesme["aciklama"].strip()],
                    }
                elif aktif and not _atlanacak_satir(satir):
                    aktif["aciklama"].append(satir.strip())
                elif satir.strip() and not aktif:
                    kayip += 1
            if aktif:
                self._kaydi_ekle(kayitlar, aktif, hesap_sonu)
        for sira, kayit in enumerate(kayitlar, 1):
            kayit.sira_no = sira
        return ParseSonucu(kayitlar, kayip)

    def _kaydi_ekle(self, kayitlar: list[HamKayitDTO], veri: dict, hesap_sonu: str) -> None:
        zaman: datetime = veri["zaman"]
        if zaman.date() < self.baslangic_tarihi:
            return
        imzali_tutar: Decimal = veri["tutar"]
        aciklama = " ".join(x for x in veri["aciklama"] if x).strip() or "Hesap hareketi"
        kayitlar.append(
            HamKayitDTO(
                sira_no=0,
                ham_metin=aciklama,
                islem_zamani=zaman,
                aciklama=aciklama,
                gonderen=None,
                kayit_turu="BANKA_HAREKETI",
                tutar=abs(imzali_tutar),
                para_birimi="TRY",
                kaynak_hesap_referansi=f"halkbank-vadesiz-{hesap_sonu}",
                ham_veri={
                    "banka": "halkbank",
                    "hesap_sonu": hesap_sonu,
                    "yon": "GELIR" if imzali_tutar > 0 else "GIDER",
                    "imzali_tutar": str(imzali_tutar),
                    "bakiye": str(veri["bakiye"]),
                    "parmak_izi": _parmak_izi(zaman, imzali_tutar, aciklama),
                },
            )
        )
