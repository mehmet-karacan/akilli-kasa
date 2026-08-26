"""Mutabakat aday ve karar uclari (API sozlesmesi bolum 8 notu).

**Bu modul V2 API'sinin TEK YAZAN yuzeyidir.** Geri kalan uclar salt
okunurdur; yazma yolu import ve projeksiyon betikleridir. Buradaki
yazma bir istisna degil, MIMARININ GEREGIDIR: mutabakat onayi bir
insan kararidir ve otomatiklestirilemez (risk R-05).

Her karar bir `denetim_olayi` uretir. Karar `mutabakat_karari`
tablosunda IMMUTABLE olarak durur; fikir degisirse eski karar
silinmez, yeni karar yazilir.
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.v2.api.bagimliliklar import v2_oturumu, yazma_oturumu
from akilli_kasa.v2.api.hatalar import ApiHatasi, HataKodu
from akilli_kasa.v2.api.maskeleme import metni_maskele
from akilli_kasa.v2.api.tipler import Para, V2Sema
from akilli_kasa.v2.hareket import MutabakatAdayi
from akilli_kasa.v2.ice_aktarma.mutabakat_karari import (
    KararHatasi,
    MutabakatKarariUygulayici,
)
from akilli_kasa.v2.kaynak import KaynakKayit
from akilli_kasa.v2.kimlik import Kullanici
from akilli_kasa.v2.seed import SISTEM_KULLANICI_ADI

router = APIRouter(tags=["mutabakat"])


class AdayTarafi(V2Sema):
    """Adayin bir tarafindaki kaynak kayit."""

    kayit_turu: str
    islem_tarihi: str | None
    tutar: Para | None
    aciklama: str | None


class AdayGorunumu(V2Sema):
    """Mutabakat adayi."""

    uuid: str
    aday_turu: str
    skor: str
    durum: str
    gerekce: str | None
    sol: AdayTarafi | None
    sag: AdayTarafi | None


class AdayListesi(V2Sema):
    """Aday listesi ve skor dagilimi.

    Skor dagilimi bir sus degil, ESIK SECIMININ girdisidir (risk R-05):
    esik ancak gercek dagilim gorulduginde secilebilir.
    """

    adaylar: tuple[AdayGorunumu, ...]
    skor_dagilimi: dict[str, int]
    durum_dagilimi: dict[str, int]


class KararIstegi(V2Sema):
    """Aday karari."""

    karar: Annotated[str, Field(pattern="^(ONAYLANDI|REDDEDILDI)$")]
    gerekce: str | None = None


class KararCevabi(V2Sema):
    """Karar sonucu."""

    aday_uuid: str
    karar: str
    uretilen_islem_uuid: str | None
    iptal_edilen_islem: int


def _taraf(oturum: Session, kayit_id: int) -> AdayTarafi | None:
    kayit = oturum.get(KaynakKayit, kayit_id)
    if kayit is None:
        return None
    return AdayTarafi(
        kayit_turu=kayit.kayit_turu,
        islem_tarihi=kayit.islem_tarihi.isoformat() if kayit.islem_tarihi else None,
        tutar=kayit.tutar,
        aciklama=metni_maskele(kayit.aciklama),
    )


@router.get("/mutabakat-adaylari", response_model=AdayListesi)
def adaylari_listele(
    oturum: Annotated[Session, Depends(v2_oturumu)],
    durum: Annotated[str, Query()] = "ACIK",
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> AdayListesi:
    """Mutabakat adaylarini ve skor dagilimini dondur."""

    adaylar = list(
        oturum.scalars(
            select(MutabakatAdayi)
            .where(MutabakatAdayi.durum == durum)
            .order_by(MutabakatAdayi.skor.desc(), MutabakatAdayi.id)
            .limit(limit)
        )
    )
    skor_dagilimi = {
        str(skor): adet
        for skor, adet in oturum.execute(
            select(MutabakatAdayi.skor, func.count())
            .where(MutabakatAdayi.durum == durum)
            .group_by(MutabakatAdayi.skor)
            .order_by(MutabakatAdayi.skor.desc())
        ).all()
    }
    durum_dagilimi = {
        ad: adet
        for ad, adet in oturum.execute(
            select(MutabakatAdayi.durum, func.count()).group_by(MutabakatAdayi.durum)
        ).all()
    }

    return AdayListesi(
        adaylar=tuple(
            AdayGorunumu(
                uuid=str(aday.uuid),
                aday_turu=aday.aday_turu,
                skor=str(aday.skor),
                durum=aday.durum,
                gerekce=aday.gerekce,
                sol=_taraf(oturum, aday.sol_kaynak_kayit_id),
                sag=_taraf(oturum, aday.sag_kaynak_kayit_id),
            )
            for aday in adaylar
        ),
        skor_dagilimi=skor_dagilimi,
        durum_dagilimi=durum_dagilimi,
    )


@router.post("/mutabakat-adaylari/{aday_uuid}/karar", response_model=KararCevabi)
def aday_karari(
    aday_uuid: UUID,
    istek: KararIstegi,
    oturum: Annotated[Session, Depends(yazma_oturumu)],
) -> KararCevabi:
    """Aday hakkinda karar ver ve karari UYGULA.

    Onay, iki belgede ayri gorunen tek olayi birlestirir: iki ayakli bir
    TRANSFER yazilir, eski tek ayakli islemler IPTAL edilir ve her iki
    kaynak kayit yeni isleme kanit olarak baglanir.
    """

    aday = oturum.scalar(select(MutabakatAdayi).where(MutabakatAdayi.uuid == aday_uuid))
    if aday is None:
        raise ApiHatasi(
            HataKodu.KAYNAK_BULUNAMADI,
            "Istenen mutabakat adayi bulunamadi.",
            detay={"uuid": str(aday_uuid)},
        )

    kullanici_id = oturum.scalar(
        select(Kullanici.id).where(Kullanici.kullanici_adi == SISTEM_KULLANICI_ADI)
    )
    if kullanici_id is None:
        raise ApiHatasi(
            HataKodu.KAYNAK_BULUNAMADI,
            "Karar verecek kullanici bulunamadi.",
            durum_kodu=500,
        )

    try:
        sonuc = MutabakatKarariUygulayici(kullanici_id=kullanici_id).uygula(
            oturum, aday, istek.karar, gerekce=istek.gerekce
        )
    except KararHatasi as hata:
        raise ApiHatasi(
            HataKodu.GECERSIZ_KARAR,
            str(hata),
            durum_kodu=409,
            detay={"uuid": str(aday_uuid)},
        ) from hata

    oturum.commit()
    return KararCevabi(
        aday_uuid=sonuc.aday_uuid,
        karar=sonuc.karar,
        uretilen_islem_uuid=sonuc.uretilen_islem_uuid,
        iptal_edilen_islem=sonuc.iptal_edilen_islem,
    )
