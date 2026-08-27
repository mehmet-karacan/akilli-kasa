"""Bordro uclari (API sozlesmesi 3.8).

**Tarih filtresinin ALT SINIRI YOKTUR** (karar K-08): bordrolar 2022'ye
kadar gider ve 2026 oncesi istek REDDEDILMEZ. Legacy'de sekiz endpoint
`Query(2026, ge=2026)` imzasi tasiyordu ve 2022 bordrosu HIC
gorulemiyordu (bulgu B-23).
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.v2.api.bagimliliklar import v2_oturumu
from akilli_kasa.v2.api.hatalar import ApiHatasi, HataKodu
from akilli_kasa.v2.api.tipler import Para, V2Sema
from akilli_kasa.v2.personel import BordroKalemi, BordroKaydi

router = APIRouter(tags=["bordrolar"])


class BordroSatiri(V2Sema):
    """Bir bordro donemi."""

    uuid: str
    donem_yili: int
    donem_ayi: int
    odeme_tarihi: date | None
    brut_kazanc: Para
    net_odenen: Para
    para_birimi: str
    kalem_sayisi: int


class BordroListesi(V2Sema):
    """Bordro listesi ve donem kapsami."""

    bordrolar: tuple[BordroSatiri, ...]
    toplam: int
    en_eski_donem: str | None
    en_yeni_donem: str | None
    net_toplam: Para


class KalemGorunumu(V2Sema):
    """Bordro kalemi."""

    kalem_turu: str
    kalem_adi: str
    tutar: Para
    para_birimi: str


class BordroDetayi(V2Sema):
    """Bordro donemi ve kalemleri."""

    uuid: str
    donem_yili: int
    donem_ayi: int
    brut_kazanc: Para
    net_odenen: Para
    para_birimi: str
    kalemler: tuple[KalemGorunumu, ...]
    kalem_toplamlari: dict[str, str]
    kapsam_notu: str


@router.get("/bordrolar", response_model=BordroListesi)
def bordrolari_listele(
    oturum: Annotated[Session, Depends(v2_oturumu)],
    yil: Annotated[int | None, Query()] = None,
    ay: Annotated[int | None, Query(ge=1, le=12)] = None,
) -> BordroListesi:
    """Bordro donemlerini dondur. 2022 dahil butun donemler erisilebilir."""

    sorgu = select(BordroKaydi).order_by(
        BordroKaydi.donem_yili.desc(), BordroKaydi.donem_ayi.desc()
    )
    if yil is not None:
        sorgu = sorgu.where(BordroKaydi.donem_yili == yil)
    if ay is not None:
        sorgu = sorgu.where(BordroKaydi.donem_ayi == ay)

    kayitlar = list(oturum.scalars(sorgu))
    sayaclar = {
        kayit_id: adet
        for kayit_id, adet in oturum.execute(
            select(BordroKalemi.bordro_kaydi_id, func.count()).group_by(
                BordroKalemi.bordro_kaydi_id
            )
        ).all()
    }
    en_eski, en_yeni = oturum.execute(
        select(
            func.min(BordroKaydi.donem_yili * 100 + BordroKaydi.donem_ayi),
            func.max(BordroKaydi.donem_yili * 100 + BordroKaydi.donem_ayi),
        )
    ).one()

    return BordroListesi(
        bordrolar=tuple(
            BordroSatiri(
                uuid=str(kayit.uuid),
                donem_yili=kayit.donem_yili,
                donem_ayi=kayit.donem_ayi,
                odeme_tarihi=kayit.odeme_tarihi,
                brut_kazanc=kayit.brut_kazanc,
                net_odenen=kayit.net_odenen,
                para_birimi=kayit.para_birimi,
                kalem_sayisi=sayaclar.get(kayit.id, 0),
            )
            for kayit in kayitlar
        ),
        toplam=len(kayitlar),
        en_eski_donem=_donem_metni(en_eski),
        en_yeni_donem=_donem_metni(en_yeni),
        net_toplam=sum((kayit.net_odenen for kayit in kayitlar), start=_sifir()),
    )


@router.get("/bordrolar/{bordro_uuid}", response_model=BordroDetayi)
def bordro_detayi(
    bordro_uuid: UUID,
    oturum: Annotated[Session, Depends(v2_oturumu)],
) -> BordroDetayi:
    """Bordro donemini kalemleriyle dondur."""

    kayit = oturum.scalar(select(BordroKaydi).where(BordroKaydi.uuid == bordro_uuid))
    if kayit is None:
        raise ApiHatasi(
            HataKodu.BORDRO_BULUNAMADI,
            "Istenen bordro bulunamadi.",
            detay={"uuid": str(bordro_uuid)},
        )

    kalemler = list(
        oturum.scalars(
            select(BordroKalemi)
            .where(BordroKalemi.bordro_kaydi_id == kayit.id)
            .order_by(BordroKalemi.id)
        )
    )
    toplamlar: dict[str, str] = {}
    for tur, toplam in oturum.execute(
        select(BordroKalemi.kalem_turu, func.sum(BordroKalemi.tutar))
        .where(BordroKalemi.bordro_kaydi_id == kayit.id)
        .group_by(BordroKalemi.kalem_turu)
    ).all():
        toplamlar[tur] = f"{toplam:.2f}"

    return BordroDetayi(
        uuid=str(kayit.uuid),
        donem_yili=kayit.donem_yili,
        donem_ayi=kayit.donem_ayi,
        brut_kazanc=kayit.brut_kazanc,
        net_odenen=kayit.net_odenen,
        para_birimi=kayit.para_birimi,
        kalemler=tuple(
            KalemGorunumu(
                kalem_turu=kalem.kalem_turu,
                kalem_adi=kalem.kalem_adi,
                tutar=kalem.tutar,
                para_birimi=kalem.para_birimi,
            )
            for kalem in kalemler
        ),
        kalem_toplamlari=toplamlar,
        kapsam_notu=(
            "Brüt ve net değerler belgenin BİLDİRDİĞİ toplamlardır; kalem "
            "toplamından TÜRETİLMEZ. Bordro gövdesinde matrah ve teşvik "
            "kalemleri de bulunur ve toplama katılırsa net maaş bozulur."
        ),
    )


def _donem_metni(deger: int | None) -> str | None:
    if deger is None:
        return None
    return f"{deger // 100:04d}-{deger % 100:02d}"


def _sifir() -> Decimal:
    return Decimal("0")
