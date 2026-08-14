import hashlib
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from akilli_kasa.domain.models import Hesap, Kredi


@dataclass(frozen=True)
class HalkbankKrediOzeti:
    referans_sonu: str
    acilis_tarihi: datetime
    bitis_tarihi: datetime
    kredi_tutari: Decimal
    kalan_toplam_borc: Decimal
    kapama_tutari: Decimal
    faiz_orani: Decimal
    toplam_taksit: int
    kalan_taksit: int
    taksit_tutari: Decimal
    sonraki_taksit_tarihi: datetime
    blokeli_tutar: Decimal
    bloke_cozulme_tarihi: datetime


def kaynak_sha256(yollar: list[Path]) -> str:
    ozet = hashlib.sha256()
    for yol in sorted(yollar):
        ozet.update(hashlib.sha256(yol.read_bytes()).digest())
    return ozet.hexdigest()


class HalkbankKrediOzetiServisi:
    def ice_aktar(
        self, session: Session, ozet: HalkbankKrediOzeti, kaynak_yollari: list[Path]
    ) -> tuple[Kredi, bool]:
        sha256 = kaynak_sha256(kaynak_yollari)
        mevcut = session.scalar(select(Kredi).where(Kredi.kaynak_sha256 == sha256))
        if mevcut:
            return mevcut, False
        hesap_adi = f"Halkbank kredi •••• {ozet.referans_sonu}"
        hesap = session.scalar(select(Hesap).where(Hesap.ad == hesap_adi))
        if hesap is None:
            hesap = Hesap(
                ad=hesap_adi,
                tur="kredi",
                aktif=True,
                aciklama="Mobil banka kredi özeti kaynağından izlenen ihtiyaç kredisi.",
            )
            session.add(hesap)
            session.flush()
        kredi = session.scalar(select(Kredi).where(Kredi.hesap_id == hesap.id))
        if kredi is None:
            kredi = Kredi(hesap_id=hesap.id)
            session.add(kredi)
        kredi.banka = "halkbank"
        kredi.referans_sonu = ozet.referans_sonu
        kredi.acilis_tarihi = ozet.acilis_tarihi
        kredi.bitis_tarihi = ozet.bitis_tarihi
        kredi.kredi_tutari = ozet.kredi_tutari
        kredi.kalan_toplam_borc = ozet.kalan_toplam_borc
        kredi.kapama_tutari = ozet.kapama_tutari
        kredi.faiz_orani = ozet.faiz_orani
        kredi.toplam_taksit = ozet.toplam_taksit
        kredi.odenen_taksit = ozet.toplam_taksit - ozet.kalan_taksit
        kredi.taksit_tutari = ozet.taksit_tutari
        kredi.sonraki_taksit_tarihi = ozet.sonraki_taksit_tarihi
        kredi.blokeli_tutar = ozet.blokeli_tutar
        kredi.bloke_cozulme_tarihi = ozet.bloke_cozulme_tarihi
        kredi.kaynak_sha256 = sha256
        kredi.aktif = ozet.kalan_taksit > 0
        session.commit()
        return kredi, True
