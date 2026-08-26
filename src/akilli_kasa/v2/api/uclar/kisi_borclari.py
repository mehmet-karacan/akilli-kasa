"""Kisi borcu uclari (API sozlesmesi endpoint listesi).

Kisi cozumlemesi MANUEL ONAY KAPISIDIR (dogrulama V-B2) ve burada
kapinin arkasinda BASKA BIR INSANIN kimligi ve borcun YONU vardir.
"Kim kime borclu" yanlis kurulursa iki kisinin mali gecmisi ters
cevrilir; bu, ad benzerligiyle otomatik kurulacak bir sey degildir.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from akilli_kasa.v2.api.bagimliliklar import v2_oturumu, yazma_oturumu
from akilli_kasa.v2.api.hatalar import ApiHatasi, HataKodu
from akilli_kasa.v2.api.tipler import Oran, Para, V2Sema
from akilli_kasa.v2.ice_aktarma.kisi_borcu_projeksiyonu import (
    BorcAtamaHatasi,
    KisiBorcuAtamasi,
    borc_adaylari,
)
from akilli_kasa.v2.kimlik import Kisi, Kullanici
from akilli_kasa.v2.kisi_borcu import (
    DegerBirimi,
    KisiBorcIliskisi,
    KisiBorcKullandirimi,
)
from akilli_kasa.v2.seed import SISTEM_KULLANICI_ADI

router = APIRouter(tags=["kisi-borclari"])


class BorcAdayiGorunumu(V2Sema):
    """Taraflari henuz atanmamis borc kaniti."""

    kaynak_gorunen_ad: str
    olay_sayisi: int
    ilk_olay: date
    son_olay: date
    doviz_birimi: str
    toplam_asil_miktar: Oran
    toplam_try: Para
    atanmis_mi: bool


class BorcAdayListesi(V2Sema):
    """Aday listesi ve kapi notu."""

    adaylar: tuple[BorcAdayiGorunumu, ...]
    atanmamis_borc: int
    kapi_notu: str


class KisiOzeti(V2Sema):
    """Borcun bir tarafi."""

    uuid: str
    gorunen_ad: str


class KullandirimGorunumu(V2Sema):
    """Tek bir borc olayi."""

    olay_tarihi: date
    asil_miktar: Oran
    kur: Oran
    try_karsiligi: Para
    aciklama: str | None


class BorcGorunumu(V2Sema):
    """Kisi borcu iliskisi ve olaylari."""

    uuid: str
    alacakli: KisiOzeti
    borclu: KisiOzeti
    deger_birimi: str
    durum: str
    baslangic_tarihi: date
    aciklama: str | None
    kullandirimlar: tuple[KullandirimGorunumu, ...]
    toplam_asil_miktar: Oran
    toplam_try: Para


class BorcAtamaIstegi(V2Sema):
    """Borcun taraflarini belirleyen karar."""

    kaynak_gorunen_ad: str
    alacakli_kisi_uuid: str | None = None
    alacakli_ad: str | None = None
    alacakli_soyad: str | None = None
    borclu_kisi_uuid: str | None = None
    borclu_ad: str | None = None
    borclu_soyad: str | None = None
    deger_birimi: str = "USD"
    aciklama: str | None = None


def _kisi_ozeti(kisi: Kisi) -> KisiOzeti:
    return KisiOzeti(uuid=str(kisi.uuid), gorunen_ad=f"{kisi.ad} {kisi.soyad}")


@router.get("/kisi-borcu-adaylari", response_model=BorcAdayListesi)
def borc_adaylarini_listele(
    oturum: Annotated[Session, Depends(v2_oturumu)],
) -> BorcAdayListesi:
    """Kanitta gorulen, taraflari atanmamis borclari dondur."""

    adaylar = borc_adaylari(oturum)
    return BorcAdayListesi(
        adaylar=tuple(
            BorcAdayiGorunumu(
                kaynak_gorunen_ad=aday.kaynak_gorunen_ad,
                olay_sayisi=aday.olay_sayisi,
                ilk_olay=aday.ilk_olay,
                son_olay=aday.son_olay,
                doviz_birimi=aday.doviz_birimi,
                toplam_asil_miktar=aday.toplam_asil_miktar,
                toplam_try=aday.toplam_try,
                atanmis_mi=aday.atanmis_mi,
            )
            for aday in adaylar
        ),
        atanmamis_borc=sum(1 for aday in adaylar if not aday.atanmis_mi),
        kapi_notu=(
            "Borcun taraflari ve YONU kullanici kararidir (dogrulama V-B2). "
            "Kim kime borclu yanlis kurulursa iki kisinin mali gecmisi ters "
            "cevrilir; ad benzerligiyle otomatik kurulmaz."
        ),
    )


@router.get("/kisi-borclari", response_model=tuple[BorcGorunumu, ...])
def borclari_listele(
    oturum: Annotated[Session, Depends(v2_oturumu)],
) -> tuple[BorcGorunumu, ...]:
    """Kurulmus borc iliskilerini dondur."""

    return tuple(
        _borc_gorunumu(oturum, iliski)
        for iliski in oturum.scalars(
            select(KisiBorcIliskisi).order_by(KisiBorcIliskisi.baslangic_tarihi)
        )
    )


@router.get("/kisi-borclari/{borc_uuid}", response_model=BorcGorunumu)
def borc_detayi(
    borc_uuid: UUID,
    oturum: Annotated[Session, Depends(v2_oturumu)],
) -> BorcGorunumu:
    """Tek borc iliskisini olaylariyla dondur."""

    iliski = oturum.scalar(select(KisiBorcIliskisi).where(KisiBorcIliskisi.uuid == borc_uuid))
    if iliski is None:
        raise ApiHatasi(
            HataKodu.KAYNAK_BULUNAMADI,
            "Istenen kisi borcu bulunamadi.",
            detay={"uuid": str(borc_uuid)},
        )
    return _borc_gorunumu(oturum, iliski)


@router.post("/kisi-borclari", response_model=BorcGorunumu)
def borc_ata(
    istek: BorcAtamaIstegi,
    oturum: Annotated[Session, Depends(yazma_oturumu)],
) -> BorcGorunumu:
    """Borcun taraflarini belirle ve iliskiyi kur."""

    aday = next(
        (
            secilen
            for secilen in borc_adaylari(oturum)
            if secilen.kaynak_gorunen_ad == istek.kaynak_gorunen_ad
        ),
        None,
    )
    if aday is None:
        raise ApiHatasi(
            HataKodu.KAYNAK_BULUNAMADI,
            "Istenen borc kaniti bulunamadi.",
            detay={"kaynak": istek.kaynak_gorunen_ad},
        )

    kullanici_id = oturum.scalar(
        select(Kullanici.id).where(Kullanici.kullanici_adi == SISTEM_KULLANICI_ADI)
    )
    if kullanici_id is None:
        raise ApiHatasi(
            HataKodu.KAYNAK_BULUNAMADI, "Karar verecek kullanici bulunamadi.", durum_kodu=500
        )

    try:
        alacakli = _kisiyi_coz(
            oturum,
            istek.alacakli_kisi_uuid,
            istek.alacakli_ad,
            istek.alacakli_soyad,
            kullanici_id,
        )
        borclu = _kisiyi_coz(
            oturum, istek.borclu_kisi_uuid, istek.borclu_ad, istek.borclu_soyad, kullanici_id
        )
        iliski = KisiBorcuAtamasi(kullanici_id=kullanici_id).uygula(
            oturum,
            kaynak_dosya_id=aday.kaynak_dosya_id,
            alacakli_kisi_id=alacakli.id,
            borclu_kisi_id=borclu.id,
            deger_birimi_kodu=istek.deger_birimi,
            aciklama=istek.aciklama,
        )
    except BorcAtamaHatasi as hata:
        oturum.rollback()
        raise ApiHatasi(HataKodu.GECERSIZ_KARAR, str(hata), durum_kodu=409) from hata

    gorunum = _borc_gorunumu(oturum, iliski)
    oturum.commit()
    return gorunum


def _kisiyi_coz(
    oturum: Session,
    kisi_uuid: str | None,
    ad: str | None,
    soyad: str | None,
    kullanici_id: int,
) -> Kisi:
    """Mevcut kisiyi bul ya da YENI kisi yarat. Karar cagirandan gelir."""

    if kisi_uuid:
        kisi = oturum.scalar(select(Kisi).where(Kisi.uuid == kisi_uuid))
        if kisi is None:
            raise BorcAtamaHatasi("Belirtilen kisi bulunamadi.")
        return kisi
    if not ad or not soyad:
        raise BorcAtamaHatasi("Yeni kisi icin ad ve soyad zorunludur; kisi ADSIZ yaratilmaz.")
    kisi = Kisi(
        ad=ad.strip(),
        soyad=soyad.strip(),
        aciklama="Kisi borcu atamasiyla olusturuldu",
        olusturan_kullanici_id=kullanici_id,
    )
    oturum.add(kisi)
    oturum.flush()
    return kisi


def _borc_gorunumu(oturum: Session, iliski: KisiBorcIliskisi) -> BorcGorunumu:
    alacakli = oturum.get(Kisi, iliski.alacakli_kisi_id)
    borclu = oturum.get(Kisi, iliski.borclu_kisi_id)
    birim = oturum.get(DegerBirimi, iliski.deger_birimi_id)
    assert alacakli is not None and borclu is not None and birim is not None

    kullandirimlar = list(
        oturum.scalars(
            select(KisiBorcKullandirimi)
            .where(KisiBorcKullandirimi.kisi_borc_iliskisi_id == iliski.id)
            .order_by(KisiBorcKullandirimi.olay_tarihi)
        )
    )
    return BorcGorunumu(
        uuid=str(iliski.uuid),
        alacakli=_kisi_ozeti(alacakli),
        borclu=_kisi_ozeti(borclu),
        deger_birimi=birim.birim_kodu,
        durum=iliski.durum,
        baslangic_tarihi=iliski.baslangic_tarihi,
        aciklama=iliski.aciklama,
        kullandirimlar=tuple(
            KullandirimGorunumu(
                olay_tarihi=k.olay_tarihi,
                asil_miktar=k.asil_miktar,
                kur=k.kur,
                try_karsiligi=k.try_karsiligi,
                aciklama=k.aciklama,
            )
            for k in kullandirimlar
        ),
        toplam_asil_miktar=sum((k.asil_miktar for k in kullandirimlar), Decimal("0")),
        toplam_try=sum((k.try_karsiligi for k in kullandirimlar), Decimal("0")),
    )
