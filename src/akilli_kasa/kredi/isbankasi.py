import hashlib
import re
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from pypdf import PdfReader
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from akilli_kasa.domain.models import Hesap, Kredi, KrediTaksiti

PARA = r"-?\d{1,3}(?:\.\d{3})*,\d{2}"
TAKSIT = re.compile(
    rf"^(?P<sira>\d{{1,2}})\s+(?P<taksit_tarihi>\d{{2}}\.\d{{2}}\.\d{{4}})\s+"
    rf"(?P<taksit>{PARA})\s+(?P<anapara>{PARA})\s+(?P<faiz>{PARA})\s+"
    rf"(?P<kkdf>{PARA})\s+(?P<bsmv>{PARA})\s+(?P<kalan>{PARA})"
    rf"(?:\s+(?P<odeme_tarihi>\d{{2}}\.\d{{2}}\.\d{{4}})\s+"
    rf"(?P<odeme_tutari>{PARA})\s+(?P<durum>\S+))?$"
)


def _para(deger: str) -> Decimal:
    return Decimal(deger.replace(".", "").replace(",", "."))


def _alan(metin: str, etiket: str, desen: str) -> str:
    eslesme = re.search(rf"{re.escape(etiket)}\s*:\s*({desen})", metin, re.IGNORECASE)
    if not eslesme:
        raise ValueError(f"Kredi alani bulunamadi: {etiket}")
    return eslesme.group(1)


@dataclass(frozen=True)
class KrediPlani:
    referans_sonu: str
    acilis_tarihi: datetime
    kredi_tutari: Decimal
    kalan_toplam_borc: Decimal
    faiz_orani: Decimal
    toplam_taksit: int
    odenen_taksit: int
    taksitler: list[dict]


class IsBankasiKrediPlaniServisi:
    def parse(self, yol: Path) -> KrediPlani:
        metin = "\n".join(sayfa.extract_text() or "" for sayfa in PdfReader(yol).pages)
        if "Kredinizin ödeme planı" not in metin:
            raise ValueError("Is Bankasi kredi odeme plani taninamadi")
        referans = _alan(metin, "Kredi Numarası", r"[\d\s-]+")
        taksitler = []
        for satir in metin.splitlines():
            eslesme = TAKSIT.match(satir.strip())
            if not eslesme:
                continue
            veri = eslesme.groupdict()
            taksitler.append(
                {
                    "sira_no": int(veri["sira"]),
                    "taksit_tarihi": datetime.strptime(veri["taksit_tarihi"], "%d.%m.%Y"),
                    "taksit_tutari": _para(veri["taksit"]),
                    "anapara": _para(veri["anapara"]),
                    "faiz": _para(veri["faiz"]),
                    "kkdf": _para(veri["kkdf"]),
                    "bsmv": _para(veri["bsmv"]),
                    "kalan_anapara": _para(veri["kalan"]),
                    "odeme_tarihi": datetime.strptime(veri["odeme_tarihi"], "%d.%m.%Y")
                    if veri["odeme_tarihi"]
                    else None,
                    "odeme_tutari": _para(veri["odeme_tutari"]) if veri["odeme_tutari"] else None,
                    "durum": "ODENDI" if veri["durum"] else "BEKLIYOR",
                }
            )
        toplam = int(_alan(metin, "Toplam Taksit", r"\d+"))
        if len(taksitler) != toplam:
            raise ValueError("Kredi taksit satiri sayisi toplam taksitle uyusmuyor")
        return KrediPlani(
            referans_sonu=re.sub(r"\D", "", referans)[-4:],
            acilis_tarihi=datetime.strptime(
                _alan(metin, "Kredi Açılış Tarihi", r"\d{2}\.\d{2}\.\d{4}"), "%d.%m.%Y"
            ),
            kredi_tutari=_para(_alan(metin, "Kredi Tutarı", PARA)),
            kalan_toplam_borc=_para(_alan(metin, "Kalan Toplam Borç", PARA)),
            faiz_orani=Decimal(_alan(metin, "Akdi Faiz Oranı", r"\d+(?:,\d+)?").replace(",", ".")),
            toplam_taksit=toplam,
            odenen_taksit=int(_alan(metin, "Ödenen Taksit", r"\d+")),
            taksitler=taksitler,
        )

    def ice_aktar(self, session: Session, yol: Path) -> tuple[Kredi, bool]:
        sha256 = hashlib.sha256(yol.read_bytes()).hexdigest()
        mevcut = session.scalar(select(Kredi).where(Kredi.kaynak_sha256 == sha256))
        if mevcut:
            return mevcut, False
        plan = self.parse(yol)
        hesap = session.scalar(
            select(Hesap).where(Hesap.ad == f"İş Bankası kredi •••• {plan.referans_sonu}")
        )
        if hesap is None:
            hesap = Hesap(
                ad=f"İş Bankası kredi •••• {plan.referans_sonu}",
                tur="kredi",
                aktif=True,
                aciklama="Ödeme planı PDF kaynağından izlenen tüketici kredisi.",
            )
            session.add(hesap)
            session.flush()
        kredi = session.scalar(select(Kredi).where(Kredi.hesap_id == hesap.id))
        if kredi is None:
            kredi = Kredi(hesap_id=hesap.id)
            session.add(kredi)
        kredi.banka = "isbankasi"
        kredi.referans_sonu = plan.referans_sonu
        kredi.acilis_tarihi = plan.acilis_tarihi
        kredi.kredi_tutari = plan.kredi_tutari
        kredi.kalan_toplam_borc = plan.kalan_toplam_borc
        kredi.faiz_orani = plan.faiz_orani
        kredi.toplam_taksit = plan.toplam_taksit
        kredi.odenen_taksit = plan.odenen_taksit
        kredi.kaynak_sha256 = sha256
        kredi.aktif = plan.odenen_taksit < plan.toplam_taksit
        session.flush()
        session.execute(delete(KrediTaksiti).where(KrediTaksiti.kredi_id == kredi.id))
        session.add_all(KrediTaksiti(kredi_id=kredi.id, **veri) for veri in plan.taksitler)
        session.commit()
        return kredi, True
