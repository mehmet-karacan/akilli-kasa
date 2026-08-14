import hashlib
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from akilli_kasa.ice_aktarma.whatsapp import HamKayitDTO, ParseSonucu
from akilli_kasa.ice_aktarma.xlsx import xlsx_satirlari
from akilli_kasa.normalizasyon import metin_normalize


def _tarih(deger: str) -> datetime:
    for bicim in ("%d.%m.%Y", "%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(deger.strip(), bicim)
        except ValueError:
            continue
    raise ValueError("Desteklenmeyen Halkbank XLSX tarihi")


def _para(deger: str) -> Decimal:
    temiz = deger.strip().replace("TL", "").replace(" ", "")
    if "," in temiz:
        temiz = temiz.replace(".", "").replace(",", ".")
    try:
        return Decimal(temiz)
    except InvalidOperation as exc:
        raise ValueError("Desteklenmeyen Halkbank XLSX tutari") from exc


def _parmak_izi(zaman: datetime, tutar: Decimal, aciklama: str) -> str:
    ham = f"halkbank|{zaman.date().isoformat()}|{tutar}|{metin_normalize(aciklama)}"
    return hashlib.sha256(ham.encode()).hexdigest()


class HalkbankHesapExcelParser:
    ad = "halkbank_hesap_excel"
    surum = "1.0"

    def __init__(self, baslangic_tarihi: date = date(2026, 1, 1)) -> None:
        self.baslangic_tarihi = baslangic_tarihi

    def destekler_mi(self, yol: Path) -> bool:
        if yol.suffix.lower() != ".xlsx":
            return False
        try:
            satirlar = xlsx_satirlari(yol)
        except (OSError, ValueError):
            return False
        return any(
            x.get("A") == "İşlem Tarihi"
            and x.get("B") == "Açıklama"
            and x.get("C") == "İşlem Tutarı"
            for x in satirlar
        )

    def parse(self, yol: Path) -> ParseSonucu:
        satirlar = xlsx_satirlari(yol)
        hesap_satiri = next((x for x in satirlar if x.get("A") == "Hesap Numarası"), {})
        hesap_degeri = hesap_satiri.get("B") or yol.parent.name
        rakamlar = re.sub(r"\D", "", hesap_degeri)
        hesap_sonu = (
            rakamlar[-4:] if len(rakamlar) >= 4 else re.sub(r"\D", "", yol.parent.name)[-4:]
        )
        baslik = next(
            i
            for i, x in enumerate(satirlar)
            if x.get("A") == "İşlem Tarihi" and x.get("C") == "İşlem Tutarı"
        )
        kayitlar = []
        kayip = 0
        for satir in satirlar[baslik + 1 :]:
            if not all(satir.get(x) for x in ("A", "B", "C")):
                if any(satir.values()):
                    kayip += 1
                continue
            try:
                zaman = _tarih(satir["A"])
                imzali_tutar = _para(satir["C"])
                bakiye = _para(satir["D"]) if satir.get("D") else None
            except ValueError:
                kayip += 1
                continue
            if zaman.date() < self.baslangic_tarihi or imzali_tutar == 0:
                continue
            aciklama = satir["B"].strip() or "Hesap hareketi"
            kayitlar.append(
                HamKayitDTO(
                    sira_no=len(kayitlar) + 1,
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
                        "bakiye": str(bakiye) if bakiye is not None else None,
                        "parmak_izi": _parmak_izi(zaman, imzali_tutar, aciklama),
                    },
                )
            )
        return ParseSonucu(kayitlar, kayip)
