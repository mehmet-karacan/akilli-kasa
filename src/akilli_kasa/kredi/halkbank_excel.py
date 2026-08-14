import hashlib
import re
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from akilli_kasa.domain.models import Hesap, Kredi, KrediTaksiti
from akilli_kasa.ice_aktarma.halkbank_excel import _para, _tarih
from akilli_kasa.ice_aktarma.xlsx import xlsx_satirlari


@dataclass(frozen=True)
class HalkbankKrediPlani:
    referans_sonu: str
    kredi_tutari: Decimal
    kalan_toplam_borc: Decimal
    kalan_taksit: int
    faiz_orani: Decimal
    toplam_taksit: int
    acilis_tarihi: datetime
    kapama_tutari: Decimal
    taksitler: list[dict]


class HalkbankKrediExcelServisi:
    def parse(self, yol: Path) -> HalkbankKrediPlani:
        satirlar = xlsx_satirlari(yol)
        baslik = next(
            i
            for i, x in enumerate(satirlar)
            if x.get("A") == "Hesap No" and x.get("B") == "Kredi Tutarı"
        )
        ozet = satirlar[baslik + 1]
        taksit_baslik = next(
            i
            for i, x in enumerate(satirlar)
            if x.get("A") == "Taksit No" and x.get("B") == "Taksit Tarihi"
        )
        taksitler = []
        for satir in satirlar[taksit_baslik + 1 :]:
            if not satir.get("A", "").isdigit() or not all(
                satir.get(x) for x in ("B", "C", "D", "E", "F")
            ):
                continue
            taksitler.append(
                {
                    "sira_no": int(satir["A"]),
                    "taksit_tarihi": _tarih(satir["B"]),
                    "taksit_tutari": _para(satir["E"]),
                    "anapara": _para(satir["C"]),
                    "faiz": Decimal("0"),
                    "kkdf": Decimal("0"),
                    "bsmv": Decimal("0"),
                    "finansman_maliyeti": _para(satir["D"]),
                    "kalan_anapara": _para(satir["F"]),
                    "odeme_tarihi": None,
                    "odeme_tutari": None,
                    "durum": "BEKLIYOR",
                }
            )
        if not taksitler:
            raise ValueError("Halkbank kredi XLSX taksitleri bulunamadi")
        referans = re.sub(r"\D", "", ozet["A"])
        return HalkbankKrediPlani(
            referans_sonu=referans[-4:],
            kredi_tutari=_para(ozet["B"]),
            kalan_toplam_borc=_para(ozet["C"]),
            kalan_taksit=int(_para(ozet["D"])),
            faiz_orani=_para(ozet["E"].replace("%", "")),
            toplam_taksit=int(_para(ozet["F"])),
            acilis_tarihi=_tarih(ozet["G"]),
            kapama_tutari=_para(ozet["H"]),
            taksitler=taksitler,
        )

    def ice_aktar(self, session: Session, yol: Path) -> tuple[Kredi, bool]:
        sha256 = hashlib.sha256(yol.read_bytes()).hexdigest()
        plan = self.parse(yol)
        hesap = session.scalar(
            select(Hesap).where(Hesap.ad == f"Halkbank kredi •••• {plan.referans_sonu}")
        )
        if hesap is None:
            hesap = Hesap(
                ad=f"Halkbank kredi •••• {plan.referans_sonu}",
                tur="kredi",
                aktif=True,
                aciklama="Halkbank kredi izleme tablosundan takip edilen kredi.",
            )
            session.add(hesap)
            session.flush()
        kredi = session.scalar(select(Kredi).where(Kredi.hesap_id == hesap.id))
        if kredi and kredi.kaynak_sha256 == sha256:
            return kredi, False
        if kredi is None:
            kredi = Kredi(hesap_id=hesap.id)
            session.add(kredi)
        kredi.banka = "halkbank"
        kredi.referans_sonu = plan.referans_sonu
        kredi.acilis_tarihi = plan.acilis_tarihi
        kredi.kredi_tutari = plan.kredi_tutari
        kredi.kalan_toplam_borc = plan.kalan_toplam_borc
        kredi.kapama_tutari = plan.kapama_tutari
        kredi.faiz_orani = plan.faiz_orani
        kredi.toplam_taksit = plan.toplam_taksit
        kredi.odenen_taksit = plan.toplam_taksit - plan.kalan_taksit
        kredi.taksit_tutari = plan.taksitler[0]["taksit_tutari"]
        kredi.sonraki_taksit_tarihi = plan.taksitler[0]["taksit_tarihi"]
        kredi.bitis_tarihi = plan.taksitler[-1]["taksit_tarihi"]
        kredi.kaynak_sha256 = sha256
        kredi.aktif = plan.kalan_taksit > 0
        session.flush()
        session.execute(delete(KrediTaksiti).where(KrediTaksiti.kredi_id == kredi.id))
        session.add_all(KrediTaksiti(kredi_id=kredi.id, **x) for x in plan.taksitler)
        session.commit()
        return kredi, True
