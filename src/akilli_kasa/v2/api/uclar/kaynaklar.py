"""Kaynak kanit ve import uclari (API sozlesmesi 3.9 ve 3.10).

Bu uclar mimarinin en onemli iddiasinin gorunen yuzudur: **her finansal
sonuc bir kaynaga baglidir ve o kaynak gorulebilir.**

Gercek dosya adi ve saklama yolu P3 sinifidir ve HICBIR CEVAPTA yer
almaz (kural A-06). Disariya turetilmis gosterim adi ve icerik ozeti
verilir.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.v2.api.bagimliliklar import v2_oturumu
from akilli_kasa.v2.api.hatalar import ApiHatasi, HataKodu
from akilli_kasa.v2.api.sayfalama import VARSAYILAN_LIMIT, limiti_dogrula
from akilli_kasa.v2.api.tipler import V2Sema
from akilli_kasa.v2.kaynak import (
    BelgeOzeti,
    BelgeSiniflandirma,
    KaynakDosya,
    KaynakIsleme,
    KaynakKarantina,
    KaynakKayit,
)

router = APIRouter(tags=["kaynaklar"])


class IslemeOzeti(V2Sema):
    """Bir dosyanin tek isleme kosusu."""

    uuid: str
    isleyici_adi: str
    isleyici_surumu: str
    deneme_no: int
    durum: str
    baslama_zamani: datetime
    bitis_zamani: datetime | None
    uretilen_kayit_sayisi: int
    hata_kodu: str | None
    guncel_mi: bool


class SiniflandirmaOzeti(V2Sema):
    """Belge ailesi ve ice aktarma politikasi."""

    belge_ailesi: str
    ice_aktarma_politikasi: str
    dedektor_adi: str
    dedektor_surumu: str


class OzetGorunumu(V2Sema):
    """Belgenin satir disi bildirdigi ozet."""

    uretici: str
    uretici_surumu: str
    alanlar: dict[str, Any]


class KaynakDetayi(V2Sema):
    """Kaynak belgenin kanit gecmisi."""

    uuid: str
    gorunen_ad: str
    uzanti: str
    boyut_bayt: int
    ilk_gorulme_zamani: datetime
    icerik_ozeti_onodu: str
    islemeler: tuple[IslemeOzeti, ...]
    siniflandirma: SiniflandirmaOzeti | None
    belge_ozetleri: tuple[OzetGorunumu, ...]
    kaynak_kayit_sayisi: int
    karantina_kodlari: tuple[str, ...]


class ImportSatiri(V2Sema):
    """Import kosusu listesi satiri."""

    uuid: str
    isleyici_adi: str
    isleyici_surumu: str
    durum: str
    baslama_zamani: datetime
    bitis_zamani: datetime | None
    uretilen_kayit_sayisi: int
    belge_ailesi: str | None
    hata_kodu: str | None


class ImportListesi(V2Sema):
    """Import kosulari cevabi."""

    importlar: tuple[ImportSatiri, ...]
    toplam: int
    durum_dagilimi: dict[str, int]


@router.get("/kaynaklar/{dosya_uuid}", response_model=KaynakDetayi)
def kaynak_detayi(
    dosya_uuid: UUID,
    oturum: Annotated[Session, Depends(v2_oturumu)],
) -> KaynakDetayi:
    """Kaynak belgenin butun isleme gecmisini dondur.

    Eski parser surumlerinin islemeleri de gorunur ve `guncel_mi` ile
    isaretlenir: kanit zinciri APPEND_ONLY'dir, eski kosu silinmez ve
    hangi kosunun canonical akisa girdigi acikca durur.
    """

    dosya = oturum.scalar(select(KaynakDosya).where(KaynakDosya.uuid == dosya_uuid))
    if dosya is None:
        raise ApiHatasi(
            HataKodu.KAYNAK_BULUNAMADI,
            "Istenen kaynak belge bulunamadi.",
            detay={"uuid": str(dosya_uuid)},
        )

    islemeler = list(
        oturum.scalars(
            select(KaynakIsleme)
            .where(KaynakIsleme.kaynak_dosya_id == dosya.id)
            .order_by(KaynakIsleme.id)
        )
    )
    guncel_id = max(
        (isleme.id for isleme in islemeler if isleme.durum == "TAMAMLANDI"),
        default=None,
    )
    isleme_idleri = [isleme.id for isleme in islemeler]

    siniflandirma = None
    if guncel_id is not None:
        siniflandirma = oturum.scalar(
            select(BelgeSiniflandirma).where(BelgeSiniflandirma.kaynak_isleme_id == guncel_id)
        )

    ozetler = (
        list(
            oturum.scalars(
                select(BelgeOzeti)
                .where(BelgeOzeti.kaynak_isleme_id == guncel_id)
                .order_by(BelgeOzeti.uretici, BelgeOzeti.uretici_surumu)
            )
        )
        if guncel_id is not None
        else []
    )

    kayit_sayisi = (
        oturum.scalar(
            select(func.count())
            .select_from(KaynakKayit)
            .where(KaynakKayit.kaynak_isleme_id == guncel_id)
        )
        or 0
        if guncel_id is not None
        else 0
    )

    karantinalar = (
        list(
            oturum.scalars(
                select(KaynakKarantina.neden_kodu).where(
                    KaynakKarantina.kaynak_isleme_id.in_(isleme_idleri)
                )
            )
        )
        if isleme_idleri
        else []
    )

    return KaynakDetayi(
        uuid=str(dosya.uuid),
        gorunen_ad=dosya.gorunen_ad,
        uzanti=dosya.uzanti,
        boyut_bayt=dosya.boyut_bayt,
        ilk_gorulme_zamani=dosya.ilk_gorulme_zamani,
        # Tam sha256 de bir kimlikleyicidir; sunum icin onod yeter.
        icerik_ozeti_onodu=dosya.sha256[:12],
        islemeler=tuple(
            IslemeOzeti(
                uuid=str(isleme.uuid),
                isleyici_adi=isleme.isleyici_adi,
                isleyici_surumu=isleme.isleyici_surumu,
                deneme_no=isleme.deneme_no,
                durum=isleme.durum,
                baslama_zamani=isleme.baslama_zamani,
                bitis_zamani=isleme.bitis_zamani,
                uretilen_kayit_sayisi=isleme.uretilen_kayit_sayisi,
                hata_kodu=isleme.hata_kodu,
                guncel_mi=isleme.id == guncel_id,
            )
            for isleme in islemeler
        ),
        siniflandirma=(
            SiniflandirmaOzeti(
                belge_ailesi=siniflandirma.belge_ailesi,
                ice_aktarma_politikasi=siniflandirma.ice_aktarma_politikasi,
                dedektor_adi=siniflandirma.dedektor_adi,
                dedektor_surumu=siniflandirma.dedektor_surumu,
            )
            if siniflandirma is not None
            else None
        ),
        belge_ozetleri=tuple(
            OzetGorunumu(
                uretici=ozet.uretici,
                uretici_surumu=ozet.uretici_surumu,
                alanlar=dict(ozet.alanlar),
            )
            for ozet in ozetler
        ),
        kaynak_kayit_sayisi=kayit_sayisi,
        karantina_kodlari=tuple(karantinalar),
    )


@router.get("/importlar", response_model=ImportListesi)
def importlari_listele(
    oturum: Annotated[Session, Depends(v2_oturumu)],
    durum: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query()] = VARSAYILAN_LIMIT,
) -> ImportListesi:
    """Import kosularini dondur."""

    limit = limiti_dogrula(limit)
    sorgu = (
        select(KaynakIsleme, BelgeSiniflandirma.belge_ailesi)
        .outerjoin(
            BelgeSiniflandirma,
            BelgeSiniflandirma.kaynak_isleme_id == KaynakIsleme.id,
        )
        .order_by(KaynakIsleme.id.desc())
        .limit(limit)
    )
    if durum:
        sorgu = sorgu.where(KaynakIsleme.durum == durum)

    satirlar = oturum.execute(sorgu).all()
    toplam = oturum.scalar(select(func.count()).select_from(KaynakIsleme)) or 0
    dagilim = {
        ad: adet
        for ad, adet in oturum.execute(
            select(KaynakIsleme.durum, func.count()).group_by(KaynakIsleme.durum)
        ).all()
    }

    return ImportListesi(
        importlar=tuple(
            ImportSatiri(
                uuid=str(isleme.uuid),
                isleyici_adi=isleme.isleyici_adi,
                isleyici_surumu=isleme.isleyici_surumu,
                durum=isleme.durum,
                baslama_zamani=isleme.baslama_zamani,
                bitis_zamani=isleme.bitis_zamani,
                uretilen_kayit_sayisi=isleme.uretilen_kayit_sayisi,
                belge_ailesi=aile,
                hata_kodu=isleme.hata_kodu,
            )
            for isleme, aile in satirlar
        ),
        toplam=toplam,
        durum_dagilimi=dagilim,
    )
