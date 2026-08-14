import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

import xlrd

from akilli_kasa.ice_aktarma.isbankasi import _parmak_izi
from akilli_kasa.ice_aktarma.whatsapp import HamKayitDTO, ParseSonucu


def _para(deger: object) -> Decimal:
    if isinstance(deger, (int, float)):
        return Decimal(str(deger))
    temiz = str(deger).strip().replace("TL", "").replace(" ", "")
    if "," in temiz:
        temiz = temiz.replace(".", "").replace(",", ".")
    try:
        return Decimal(temiz)
    except InvalidOperation as exc:
        raise ValueError("Desteklenmeyen Is Bankasi XLS tutari") from exc


def _tarih(deger: object, datemode: int) -> datetime:
    if isinstance(deger, (int, float)):
        return datetime(*xlrd.xldate_as_tuple(deger, datemode))
    for bicim in ("%d/%m/%Y-%H:%M:%S", "%d.%m.%Y - %H:%M:%S", "%d.%m.%Y"):
        try:
            return datetime.strptime(str(deger).strip(), bicim)
        except ValueError:
            continue
    raise ValueError("Desteklenmeyen Is Bankasi XLS tarihi")


class IsBankasiHesapExcelParser:
    ad = "isbankasi_hesap_excel"
    surum = "1.0"

    def __init__(self, baslangic_tarihi: date = date(2026, 1, 1)) -> None:
        self.baslangic_tarihi = baslangic_tarihi

    def destekler_mi(self, yol: Path) -> bool:
        if yol.suffix.lower() != ".xls":
            return False
        try:
            kitap = xlrd.open_workbook(yol, on_demand=True)
            sayfa = kitap.sheet_by_index(0)
            basliklar = {str(sayfa.cell_value(15, x)).strip() for x in range(sayfa.ncols)}
            kitap.release_resources()
        except (OSError, ValueError, xlrd.XLRDError, IndexError):
            return False
        return {"Tarih/Saat", "İşlem Tutarı*", "Bakiye", "Açıklama"}.issubset(basliklar)

    def parse(self, yol: Path) -> ParseSonucu:
        kitap = xlrd.open_workbook(yol)
        return self.sayfayi_parse_et(kitap.sheet_by_index(0), kitap.datemode)

    def sayfayi_parse_et(self, sayfa, datemode: int = 0) -> ParseSonucu:
        iban = str(sayfa.cell_value(10, 4))
        rakamlar = re.sub(r"\D", "", iban)
        hesap_sonu = rakamlar[-4:] if len(rakamlar) >= 4 else "bilinmiyor"
        baslik = next(
            satir
            for satir in range(sayfa.nrows)
            if str(sayfa.cell_value(satir, 0)).strip() == "Tarih/Saat"
        )
        kayitlar = []
        kayip = 0
        for satir in range(baslik + 1, sayfa.nrows):
            degerler = [sayfa.cell_value(satir, sutun) for sutun in range(sayfa.ncols)]
            if not any(str(x).strip() for x in degerler):
                continue
            try:
                zaman = _tarih(degerler[0], datemode)
                imzali_tutar = _para(degerler[3])
                bakiye = _para(degerler[4])
                ek_bakiye = _para(degerler[5])
            except (ValueError, IndexError):
                kayip += 1
                continue
            if zaman.date() < self.baslangic_tarihi or imzali_tutar == 0:
                continue
            aciklama = str(degerler[8]).strip() or str(degerler[7]).strip() or "Hesap hareketi"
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
                    kaynak_hesap_referansi=f"isbankasi-vadesiz-{hesap_sonu}",
                    ham_veri={
                        "banka": "isbankasi",
                        "hesap_sonu": hesap_sonu,
                        "yon": "GELIR" if imzali_tutar > 0 else "GIDER",
                        "imzali_tutar": str(imzali_tutar),
                        "bakiye": str(bakiye),
                        "ek_hesap_bakiyesi": str(ek_bakiye),
                        "kanal": str(degerler[2]).strip(),
                        "islem_kodu": str(degerler[6]).strip(),
                        "islem_turu": str(degerler[7]).strip(),
                        "referans": str(degerler[14]).strip(),
                        "parmak_izi": _parmak_izi(zaman, imzali_tutar, aciklama),
                    },
                )
            )
        return ParseSonucu(kayitlar, kayip)
