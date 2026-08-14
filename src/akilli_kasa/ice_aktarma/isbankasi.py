import hashlib
import re
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pypdf import PdfReader

from akilli_kasa.ice_aktarma.whatsapp import HamKayitDTO, ParseSonucu
from akilli_kasa.normalizasyon import metin_normalize

SATIR = re.compile(
    r"^(?P<tarih>\d{2}/\d{2}/\d{4}-\d{2}:\d{2}:\d{2})\s+"
    r"(?P<kanal>\S+)\s+"
    r"(?P<tutar>-?[\d.]+,\d{2})\s+"
    r"(?P<bakiye>-?[\d.]+,\d{2})\s+"
    r"(?P<ek_bakiye>-?[\d.]+,\d{2})\s+"
    r"(?P<kod>[A-ZÇĞİÖŞÜ]{2})\s+"
    r"(?P<tip>.+)$"
)
ISLEM_TIPLERI = ("Para Çekme", "Kredi", "FAST", "Fatura", "Diğer", "Ücret")


def _para(deger: str) -> Decimal:
    return Decimal(deger.replace(".", "").replace(",", "."))


def _parmak_izi(zaman: datetime, tutar: Decimal, aciklama: str) -> str:
    metin = f"{zaman.isoformat()}|{tutar}|{metin_normalize(aciklama)}"
    return hashlib.sha256(metin.encode()).hexdigest()


def _islem_turu_ve_ilk_aciklama(metin: str) -> tuple[str, str]:
    for tur in ISLEM_TIPLERI:
        if metin == tur:
            return tur, ""
        if metin.startswith(tur + " "):
            return tur, metin[len(tur) + 1 :]
    parcalar = metin.split(maxsplit=1)
    return parcalar[0], parcalar[1] if len(parcalar) == 2 else ""


def _atlanacak_satir(satir: str) -> bool:
    metin = satir.strip()
    return (
        not metin
        or metin.startswith("Sayfa ")
        or metin.startswith("(*)")
        or "Tarih/Saat" in metin
        or "İşlem Tutarı" in metin
        or "Bakiyesi İşlem" in metin
        or "Bu Hesap Özeti" in metin
        or "Türkiye İş Bankası" in metin
        or "İşlem saatleri" in metin
    )


class IsBankasiHesapOzetiParser:
    ad = "isbankasi_hesap_ozeti"
    surum = "1.0"

    def __init__(self, baslangic_tarihi: date = date(2026, 1, 1)) -> None:
        self.baslangic_tarihi = baslangic_tarihi

    def destekler_mi(self, yol: Path) -> bool:
        if yol.suffix.lower() != ".pdf":
            return False
        try:
            ilk_sayfa = PdfReader(yol).pages[0].extract_text() or ""
        except (OSError, ValueError):
            return False
        normalize = metin_normalize(ilk_sayfa)
        return all(alan in normalize for alan in ("hesap özeti", "tarih saat", "tutarı"))

    def parse(self, yol: Path) -> ParseSonucu:
        sayfalar = [sayfa.extract_text() or "" for sayfa in PdfReader(yol).pages]
        return self.metinleri_parse_et(sayfalar)

    def metinleri_parse_et(self, sayfalar: list[str]) -> ParseSonucu:
        kayitlar: list[HamKayitDTO] = []
        kayip = 0
        for sayfa in sayfalar:
            aktif: dict | None = None
            for satir in sayfa.splitlines():
                eslesme = SATIR.match(satir.strip())
                if eslesme:
                    if aktif:
                        self._kaydi_ekle(kayitlar, aktif)
                    zaman = datetime.strptime(eslesme["tarih"], "%d/%m/%Y-%H:%M:%S")
                    islem_turu, ilk_aciklama = _islem_turu_ve_ilk_aciklama(eslesme["tip"])
                    aktif = {
                        "zaman": zaman,
                        "kanal": eslesme["kanal"],
                        "tutar": _para(eslesme["tutar"]),
                        "bakiye": _para(eslesme["bakiye"]),
                        "ek_bakiye": _para(eslesme["ek_bakiye"]),
                        "kod": eslesme["kod"],
                        "islem_turu": islem_turu,
                        "aciklama": [ilk_aciklama] if ilk_aciklama else [],
                    }
                elif aktif and not _atlanacak_satir(satir):
                    aktif["aciklama"].append(satir.strip())
                elif satir.strip() and not aktif:
                    kayip += 1
            if aktif:
                self._kaydi_ekle(kayitlar, aktif)
        for sira, kayit in enumerate(kayitlar, 1):
            kayit.sira_no = sira
        return ParseSonucu(kayitlar, kayip)

    def _kaydi_ekle(self, kayitlar: list[HamKayitDTO], veri: dict) -> None:
        zaman: datetime = veri["zaman"]
        if zaman.date() < self.baslangic_tarihi:
            return
        imzali_tutar: Decimal = veri["tutar"]
        aciklama = " ".join(veri["aciklama"]).strip() or veri["islem_turu"]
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
                ham_veri={
                    "banka": "isbankasi",
                    "yon": "GELIR" if imzali_tutar > 0 else "GIDER",
                    "imzali_tutar": str(imzali_tutar),
                    "bakiye": str(veri["bakiye"]),
                    "ek_hesap_bakiyesi": str(veri["ek_bakiye"]),
                    "kanal": veri["kanal"],
                    "islem_kodu": veri["kod"],
                    "islem_turu": veri["islem_turu"],
                    "parmak_izi": _parmak_izi(zaman, imzali_tutar, aciklama),
                },
            )
        )
