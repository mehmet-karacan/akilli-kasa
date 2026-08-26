"""Kart adayi ve kart atama uclari (dogrulama V-B2).

Kart hamili adi belgede yazar ama iki belgedeki ayni adin ayni kisi
oldugu OTOMATIK KABUL EDILEMEZ. Bu uc, o karari kullaniciya birakir ve
karari denetim olayina yazar.
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from akilli_kasa.v2.api.bagimliliklar import v2_oturumu, yazma_oturumu
from akilli_kasa.v2.api.hatalar import ApiHatasi, HataKodu
from akilli_kasa.v2.api.maskeleme import metni_maskele
from akilli_kasa.v2.api.tipler import V2Sema
from akilli_kasa.v2.ice_aktarma.kart_atamasi import (
    AtamaHatasi,
    KartAtamasi,
    kart_adaylari,
)
from akilli_kasa.v2.kimlik import Kisi, Kullanici
from akilli_kasa.v2.kurum_urun import FinansalUrun, Kart, KartHesabi
from akilli_kasa.v2.seed import SISTEM_KULLANICI_ADI

router = APIRouter(tags=["kartlar"])


class KartAdayiGorunumu(V2Sema):
    """Kanitta gorulen, henuz kimliklendirilmemis kart."""

    kart_hesabi_uuid: str
    kart_hesabi_adi: str
    kart_sonu: str
    kart_formu: str
    hamil_turu: str
    ham_baglam: str | None
    satir_sayisi: int
    atanmis_mi: bool


class KartAdayListesi(V2Sema):
    """Aday listesi ve kapi durumu."""

    adaylar: tuple[KartAdayiGorunumu, ...]
    atanmamis_kart: int
    kapi_notu: str


class KisiOzeti(V2Sema):
    """Kart hamili. Ad P2 sinifidir ve yetki kontrolunden gecer."""

    uuid: str
    gorunen_ad: str


class KartGorunumu(V2Sema):
    """Atanmis kart."""

    uuid: str
    kart_sonu: str
    kart_formu: str
    hamil_turu: str
    durum: str
    gorunen_ad: str
    hamil: KisiOzeti


class AtamaIstegi(V2Sema):
    """Kart atama karari."""

    kart_sonu: Annotated[str, Field(pattern=r"^\d{4}$")]
    kart_formu: Annotated[str, Field(pattern="^(FIZIKSEL|SANAL)$")] = "FIZIKSEL"
    hamil_turu: Annotated[str, Field(pattern="^(ASIL|EK)$")] = "ASIL"
    gorunen_ad: str
    #: Mevcut kisiye baglamak icin uuid; yeni kisi icin ad ve soyad.
    kisi_uuid: str | None = None
    ad: str | None = None
    soyad: str | None = None


@router.get("/kart-adaylari", response_model=KartAdayListesi)
def kart_adaylarini_listele(
    oturum: Annotated[Session, Depends(v2_oturumu)],
) -> KartAdayListesi:
    """Kanitta gorulen kartlari ve atanma durumlarini dondur."""

    adaylar = kart_adaylari(oturum)
    hesaplar = {
        hesap_id: (str(uuid), ad)
        for hesap_id, uuid, ad in oturum.execute(
            select(KartHesabi.id, FinansalUrun.uuid, FinansalUrun.gorunen_ad).join(
                FinansalUrun, FinansalUrun.id == KartHesabi.finansal_urun_id
            )
        ).all()
    }

    gorunumler = []
    for aday in adaylar:
        hesap = hesaplar.get(aday.kart_hesabi_id)
        if hesap is None:
            continue
        gorunumler.append(
            KartAdayiGorunumu(
                kart_hesabi_uuid=hesap[0],
                kart_hesabi_adi=hesap[1],
                kart_sonu=aday.kart_sonu,
                kart_formu=aday.kart_formu,
                hamil_turu=aday.hamil_turu,
                # Ham baglam kart numarasi icerir; maskelenerek doner.
                ham_baglam=metni_maskele(aday.ham_baglam),
                satir_sayisi=aday.satir_sayisi,
                atanmis_mi=aday.atanmis_mi,
            )
        )

    atanmamis = sum(1 for gorunum in gorunumler if not gorunum.atanmis_mi)
    return KartAdayListesi(
        adaylar=tuple(gorunumler),
        atanmamis_kart=atanmamis,
        kapi_notu=(
            "Kart hamili adi belgede yazar ama iki belgedeki ayni adin ayni kisi "
            "oldugu otomatik kabul EDILMEZ. Atama kullanici kararidir "
            "(dogrulama V-B2); atanmamis kartin ekstre satirlari kart kimligi "
            "TASIMAZ."
        ),
    )


@router.post("/kart-hesaplari/{urun_uuid}/kartlar", response_model=KartGorunumu)
def kart_ata(
    urun_uuid: UUID,
    istek: AtamaIstegi,
    oturum: Annotated[Session, Depends(yazma_oturumu)],
) -> KartGorunumu:
    """Karti bir kisiye bagla ve denetim olayi yaz."""

    hesap_id = oturum.scalar(
        select(KartHesabi.id)
        .join(FinansalUrun, FinansalUrun.id == KartHesabi.finansal_urun_id)
        .where(FinansalUrun.uuid == urun_uuid)
    )
    if hesap_id is None:
        raise ApiHatasi(
            HataKodu.URUN_BULUNAMADI,
            "Istenen kart hesabi bulunamadi.",
            detay={"uuid": str(urun_uuid)},
        )

    kisi_id: int | None = None
    if istek.kisi_uuid:
        kisi_id = oturum.scalar(select(Kisi.id).where(Kisi.uuid == istek.kisi_uuid))
        if kisi_id is None:
            raise ApiHatasi(
                HataKodu.KAYNAK_BULUNAMADI,
                "Belirtilen kisi bulunamadi.",
                detay={"uuid": istek.kisi_uuid},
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
        kart = KartAtamasi(kullanici_id=kullanici_id).uygula(
            oturum,
            kart_hesabi_id=hesap_id,
            kart_sonu=istek.kart_sonu,
            kisi_id=kisi_id,
            yeni_kisi_ad=istek.ad,
            yeni_kisi_soyad=istek.soyad,
            kart_formu=istek.kart_formu,
            hamil_turu=istek.hamil_turu,
            gorunen_ad=istek.gorunen_ad,
        )
    except AtamaHatasi as hata:
        raise ApiHatasi(HataKodu.GECERSIZ_KARAR, str(hata), durum_kodu=409) from hata

    kisi = oturum.get(Kisi, kart.kart_hamili_kisi_id)
    assert kisi is not None
    oturum.commit()

    return KartGorunumu(
        uuid=str(kart.uuid),
        kart_sonu=kart.kart_sonu,
        kart_formu=kart.kart_formu,
        hamil_turu=kart.hamil_turu,
        durum=kart.durum,
        gorunen_ad=kart.gorunen_ad,
        hamil=KisiOzeti(uuid=str(kisi.uuid), gorunen_ad=f"{kisi.ad} {kisi.soyad}"),
    )


@router.get("/kartlar", response_model=tuple[KartGorunumu, ...])
def kartlari_listele(
    oturum: Annotated[Session, Depends(v2_oturumu)],
) -> tuple[KartGorunumu, ...]:
    """Atanmis kartlari dondur."""

    satirlar = oturum.execute(
        select(Kart, Kisi).join(Kisi, Kisi.id == Kart.kart_hamili_kisi_id).order_by(Kart.id)
    ).all()
    return tuple(
        KartGorunumu(
            uuid=str(kart.uuid),
            kart_sonu=kart.kart_sonu,
            kart_formu=kart.kart_formu,
            hamil_turu=kart.hamil_turu,
            durum=kart.durum,
            gorunen_ad=kart.gorunen_ad,
            hamil=KisiOzeti(uuid=str(kisi.uuid), gorunen_ad=f"{kisi.ad} {kisi.soyad}"),
        )
        for kart, kisi in satirlar
    )
