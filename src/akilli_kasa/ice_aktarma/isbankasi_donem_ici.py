import re
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pypdf import PdfReader

from akilli_kasa.ice_aktarma.isbankasi_kart import MASKELI_KART, _parmak_izi
from akilli_kasa.ice_aktarma.whatsapp import HamKayitDTO, ParseSonucu
from akilli_kasa.normalizasyon import metin_normalize

HAREKET = re.compile(
    r"^(?P<tarih>\d{1,2}\.\d{1,2}\.\d{4})\s+"
    r"(?P<aciklama>.+?)\s+"
    r"(?P<tutar>\d{1,3}(?:,\d{3})*\.\d{2})(?P<isaret>[+-])$"
)


def _para(deger: str) -> Decimal:
    return Decimal(deger.replace(",", ""))


def _hareket_turu(aciklama: str, isaret: str) -> str:
    metin = metin_normalize(aciklama)
    if isaret == "+" and any(
        x in metin for x in ("hesaptan aktarım", "hesaptan aktarim", "borç ödeme")
    ):
        return "KART_ODEMESI"
    if isaret == "+" or any(x in metin for x in ("iade", "iptal")):
        return "KART_IADESI"
    return "KART_HARCAMASI"


class IsBankasiDonemIciParser:
    """IsCep donem ici hareket PDF'sindeki son isaretli tutar sutununu okur."""

    ad = "isbankasi_kredi_karti_donem_ici"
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
        return all(x in normalize for x in ("kredi karti dönem içi hareketleri", "işlem tarihi"))

    def parse(self, yol: Path) -> ParseSonucu:
        metin = "\n".join(sayfa.extract_text() or "" for sayfa in PdfReader(yol).pages)
        kart_sonu = self._kart_sonu(metin)
        return self.metni_parse_et(metin, kart_sonu)

    @staticmethod
    def _kart_sonu(metin: str) -> str:
        eslesme = MASKELI_KART.search(metin)
        return eslesme["son"] if eslesme else "bilinmiyor"

    def metni_parse_et(self, metin: str, kart_sonu: str) -> ParseSonucu:
        kayitlar = []
        kayip = 0
        hareket_alani = False
        for satir in metin.splitlines():
            temiz = satir.strip()
            if "İŞLEM TARİHİ" in temiz.upper() and "TUTAR" in temiz.upper():
                hareket_alani = True
                continue
            if not hareket_alani:
                continue
            eslesme = HAREKET.match(temiz)
            if not eslesme:
                if temiz and not temiz.startswith("*") and "Türkiye İş Bankası" not in temiz:
                    kayip += 1
                continue
            zaman = datetime.strptime(eslesme["tarih"], "%d.%m.%Y")
            if zaman.date() < self.baslangic_tarihi:
                continue
            tutar = _para(eslesme["tutar"])
            aciklama = eslesme["aciklama"].strip()
            kayit_turu = _hareket_turu(aciklama, eslesme["isaret"])
            imzali_tutar = -tutar if eslesme["isaret"] == "+" else tutar
            kayitlar.append(
                HamKayitDTO(
                    sira_no=len(kayitlar) + 1,
                    ham_metin=aciklama,
                    islem_zamani=zaman,
                    aciklama=aciklama,
                    gonderen=None,
                    kayit_turu=kayit_turu,
                    tutar=tutar,
                    para_birimi="TRY",
                    kaynak_hesap_referansi=f"isbankasi-kredi-karti-{kart_sonu}",
                    ham_veri={
                        "banka": "isbankasi",
                        "hesap_turu": "kredi_karti",
                        "kart_sonu": kart_sonu,
                        "yon": "ALACAK" if eslesme["isaret"] == "+" else "GIDER",
                        "imzali_tutar": str(imzali_tutar),
                        "hareket_turu": kayit_turu,
                        "parmak_izi": _parmak_izi(kart_sonu, zaman, imzali_tutar, aciklama),
                    },
                )
            )
        return ParseSonucu(kayitlar, kayip)
