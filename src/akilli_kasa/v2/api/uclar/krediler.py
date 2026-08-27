"""Kredi uclari (API sozlesmesi endpoint listesi).

Elde bulunan plan KALAN plandir, tam plan degil: 24 taksitlik bir
kredinin belgesi o gun itibariyla kalan 23 taksidi listeler. Bu bir
eksiklik DEGILDIR (bulgu I-K4) ve cevapta acikca gorunur.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from akilli_kasa.v2.api.bagimliliklar import v2_oturumu
from akilli_kasa.v2.api.hatalar import ApiHatasi, HataKodu
from akilli_kasa.v2.api.tipler import Oran, Para, V2Sema
from akilli_kasa.v2.kredi_kaniti import (
    KrediOdemePlani,
    KrediPlanTaksiti,
    KrediTaksitiBileseni,
)
from akilli_kasa.v2.kurum_urun import FinansalUrun, KrediSozlesmesi, Kurum

router = APIRouter(tags=["krediler"])


class BilesenGorunumu(V2Sema):
    """Taksidin bir bileseni.

    Belgede AYRISMAMIS bir bilesen icin satir YOKTUR; `0` yazmak
    "bilinmiyor" degil "sifir tutar" demektir (bulgu B-18).
    """

    bilesen_turu: str
    tutar: Para


class TaksitGorunumu(V2Sema):
    """Plandaki tek taksit."""

    taksit_sirasi: int
    vade_tarihi: date
    brut_taksit: Para
    kalan_anapara: Para
    durum: str
    bilesenler: tuple[BilesenGorunumu, ...]


class PlanGorunumu(V2Sema):
    """Bir plan revizyonu."""

    revizyon_no: int
    durum: str
    gecerlilik_baslangici: date
    toplam_taksit: int
    listelenen_taksit: int
    ozet_kalan_taksit: int | None
    para_birimi: str
    taksitler: tuple[TaksitGorunumu, ...]


class KrediDetayi(V2Sema):
    """Kredi sozlesmesi, plani ve taksitleri."""

    uuid: str
    gorunen_ad: str
    kurum: str
    kredi_turu: str
    durum: str
    kredi_tutari: Para
    faiz_orani: Oran | None
    toplam_taksit: int
    kullandirim_tarihi: date | None
    para_birimi: str
    planlar: tuple[PlanGorunumu, ...]
    kapsam_notu: str


@router.get("/krediler/{urun_uuid}", response_model=KrediDetayi)
def kredi_detayi(
    urun_uuid: UUID,
    oturum: Annotated[Session, Depends(v2_oturumu)],
) -> KrediDetayi:
    """Kredi detayini plan revizyonlariyla dondur."""

    satir = oturum.execute(
        select(KrediSozlesmesi, FinansalUrun, Kurum)
        .join(FinansalUrun, FinansalUrun.id == KrediSozlesmesi.finansal_urun_id)
        .join(Kurum, Kurum.id == FinansalUrun.kurum_id)
        .where(FinansalUrun.uuid == urun_uuid)
    ).one_or_none()
    if satir is None:
        raise ApiHatasi(
            HataKodu.KREDI_BULUNAMADI,
            "Istenen kredi bulunamadi.",
            detay={"uuid": str(urun_uuid)},
        )
    sozlesme, urun, kurum = satir

    planlar = list(
        oturum.scalars(
            select(KrediOdemePlani)
            .where(KrediOdemePlani.kredi_sozlesmesi_id == sozlesme.id)
            .order_by(KrediOdemePlani.revizyon_no)
        )
    )
    plan_gorunumleri = tuple(_plan_gorunumu(oturum, plan) for plan in planlar)

    return KrediDetayi(
        uuid=str(urun.uuid),
        gorunen_ad=urun.gorunen_ad,
        kurum=kurum.kurum_kodu,
        kredi_turu=sozlesme.kredi_turu,
        durum=sozlesme.durum,
        kredi_tutari=sozlesme.kredi_tutari,
        faiz_orani=sozlesme.faiz_orani,
        toplam_taksit=sozlesme.toplam_taksit,
        kullandirim_tarihi=sozlesme.kullandirim_tarihi,
        para_birimi=sozlesme.para_birimi,
        planlar=plan_gorunumleri,
        kapsam_notu=(
            "Listelenen taksit sayısı toplam taksitten az olabilir: belge o gün "
            "itibarıyla KALAN planı gösterir, ödenmiş taksitler bu plana ait "
            "değildir."
        ),
    )


def _plan_gorunumu(oturum: Session, plan: KrediOdemePlani) -> PlanGorunumu:
    """Bir plan revizyonunu taksitleriyle gorunume cevir."""

    taksitler = list(
        oturum.scalars(
            select(KrediPlanTaksiti)
            .where(KrediPlanTaksiti.kredi_odeme_plani_id == plan.id)
            .order_by(KrediPlanTaksiti.taksit_sirasi)
        )
    )
    bilesenler: dict[int, list[KrediTaksitiBileseni]] = {}
    if taksitler:
        for bilesen in oturum.scalars(
            select(KrediTaksitiBileseni)
            .where(
                KrediTaksitiBileseni.kredi_plan_taksiti_id.in_([taksit.id for taksit in taksitler])
            )
            .order_by(KrediTaksitiBileseni.bilesen_turu)
        ):
            bilesenler.setdefault(bilesen.kredi_plan_taksiti_id, []).append(bilesen)

    return PlanGorunumu(
        revizyon_no=plan.revizyon_no,
        durum=plan.durum,
        gecerlilik_baslangici=plan.gecerlilik_baslangici,
        toplam_taksit=plan.toplam_taksit,
        listelenen_taksit=len(taksitler),
        ozet_kalan_taksit=plan.ozet_kalan_taksit,
        para_birimi=plan.para_birimi,
        taksitler=tuple(
            TaksitGorunumu(
                taksit_sirasi=taksit.taksit_sirasi,
                vade_tarihi=taksit.vade_tarihi,
                brut_taksit=taksit.brut_taksit,
                kalan_anapara=taksit.kalan_anapara,
                durum=taksit.durum,
                bilesenler=tuple(
                    BilesenGorunumu(bilesen_turu=b.bilesen_turu, tutar=b.tutar)
                    for b in bilesenler.get(taksit.id, [])
                ),
            )
            for taksit in taksitler
        ),
    )
