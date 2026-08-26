"""Finansal urun uclari (API sozlesmesi 3.4).

Urunun gosterim adi GERCEK NUMARA TASIMAZ; yalniz son dort hane
gorunur ve o da maskeli referans kanitindan gelir (karar K-09).
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.v2.api.bagimliliklar import v2_oturumu
from akilli_kasa.v2.api.hatalar import ApiHatasi, HataKodu
from akilli_kasa.v2.api.tazelik import veri_tazeligi
from akilli_kasa.v2.api.tipler import Para, V2Sema, VeriTazeligi
from akilli_kasa.v2.hareket import Islem, IslemAyagi, IslemKaynagi
from akilli_kasa.v2.kaynak import KaynakIsleme, KaynakKayit
from akilli_kasa.v2.kurum_urun import FinansalUrun, FinansalUrunReferansi, Kurum

router = APIRouter(tags=["finansal-urunler"])

#: Defterde gorunmeyen islem durumlari.
GIZLI_DURUMLAR = ("IPTAL",)


class KurumOzeti(V2Sema):
    """Urunun bagli oldugu kurum."""

    kod: str
    ad: str


class ReferansOzeti(V2Sema):
    """Maskeli urun referansi. TAM REFERANS ASLA DONMEZ."""

    referans_turu: str
    referans_sonu: str


class UrunHareketOzeti(V2Sema):
    """Urunun hareket toplamlari."""

    hareket_sayisi: int
    giris_toplami: Para
    cikis_toplami: Para
    ilk_hareket_tarihi: date | None
    son_hareket_tarihi: date | None
    para_birimi: str


class UrunVeriKalitesi(V2Sema):
    """Urunun kanit kalitesi.

    Kullanicinin gordugu toplamin ne kadarinin kesin oldugunu bilmesi
    gerekir; kanit dosyasi sayisi ve son kanit tarihi bunu soyler.
    """

    kanit_dosya_sayisi: int
    son_kanit_tarihi: date | None
    referans_sayisi: int


class UrunSatiri(V2Sema):
    """Liste gorunumu."""

    uuid: str
    gorunen_ad: str
    urun_turu: str
    durum: str
    para_birimi: str
    kurum: KurumOzeti
    hareket_sayisi: int


class UrunListesi(V2Sema):
    """Urun listesi cevabi."""

    urunler: tuple[UrunSatiri, ...]
    veri_tazeligi: VeriTazeligi


class UrunDetayi(V2Sema):
    """Urun detay cevabi."""

    uuid: str
    gorunen_ad: str
    urun_turu: str
    durum: str
    para_birimi: str
    kurum: KurumOzeti
    referanslar: tuple[ReferansOzeti, ...]
    hareket_ozeti: UrunHareketOzeti
    veri_kalitesi: UrunVeriKalitesi


def _kurum_ozeti(kurum: Kurum) -> KurumOzeti:
    return KurumOzeti(kod=kurum.kurum_kodu, ad=kurum.kisa_ad)


@router.get("/finansal-urunler", response_model=UrunListesi)
def urunleri_listele(oturum: Annotated[Session, Depends(v2_oturumu)]) -> UrunListesi:
    """Butun finansal urunleri ve hareket sayilarini dondur."""

    satirlar = oturum.execute(
        select(FinansalUrun, Kurum)
        .join(Kurum, Kurum.id == FinansalUrun.kurum_id)
        .order_by(FinansalUrun.urun_turu, FinansalUrun.gorunen_ad)
    ).all()

    sayaclar = {
        urun_id: adet
        for urun_id, adet in oturum.execute(
            select(IslemAyagi.finansal_urun_id, func.count())
            .join(Islem, Islem.id == IslemAyagi.islem_id)
            .where(Islem.durum.not_in(GIZLI_DURUMLAR))
            .group_by(IslemAyagi.finansal_urun_id)
        ).all()
    }

    return UrunListesi(
        urunler=tuple(
            UrunSatiri(
                uuid=str(urun.uuid),
                gorunen_ad=urun.gorunen_ad,
                urun_turu=urun.urun_turu,
                durum=urun.durum,
                para_birimi=urun.para_birimi,
                kurum=_kurum_ozeti(kurum),
                hareket_sayisi=sayaclar.get(urun.id, 0),
            )
            for urun, kurum in satirlar
        ),
        veri_tazeligi=veri_tazeligi(oturum),
    )


@router.get("/finansal-urunler/{urun_uuid}", response_model=UrunDetayi)
def urun_detayi(
    urun_uuid: UUID,
    oturum: Annotated[Session, Depends(v2_oturumu)],
) -> UrunDetayi:
    """Tek urunun detayini, referans kanitlarini ve kalitesini dondur."""

    satir = oturum.execute(
        select(FinansalUrun, Kurum)
        .join(Kurum, Kurum.id == FinansalUrun.kurum_id)
        .where(FinansalUrun.uuid == urun_uuid)
    ).one_or_none()
    if satir is None:
        raise ApiHatasi(
            HataKodu.URUN_BULUNAMADI,
            "Istenen finansal urun bulunamadi.",
            detay={"uuid": str(urun_uuid)},
        )
    urun, kurum = satir

    referanslar = list(
        oturum.scalars(
            select(FinansalUrunReferansi)
            .where(FinansalUrunReferansi.finansal_urun_id == urun.id)
            .order_by(FinansalUrunReferansi.referans_turu)
        )
    )

    giris = _yon_toplami(oturum, urun.id, "+")
    cikis = _yon_toplami(oturum, urun.id, "-")
    adet, ilk, son = oturum.execute(
        select(func.count(), func.min(Islem.olay_tarihi), func.max(Islem.olay_tarihi))
        .select_from(IslemAyagi)
        .join(Islem, Islem.id == IslemAyagi.islem_id)
        .where(IslemAyagi.finansal_urun_id == urun.id, Islem.durum.not_in(GIZLI_DURUMLAR))
    ).one()

    dosya_sayisi, son_kanit = oturum.execute(
        select(
            func.count(func.distinct(KaynakIsleme.kaynak_dosya_id)),
            func.max(KaynakKayit.islem_tarihi),
        )
        .select_from(IslemAyagi)
        .join(Islem, Islem.id == IslemAyagi.islem_id)
        .join(IslemKaynagi, IslemKaynagi.islem_id == Islem.id)
        .join(KaynakKayit, KaynakKayit.id == IslemKaynagi.kaynak_kayit_id)
        .join(KaynakIsleme, KaynakIsleme.id == KaynakKayit.kaynak_isleme_id)
        .where(IslemAyagi.finansal_urun_id == urun.id, Islem.durum.not_in(GIZLI_DURUMLAR))
    ).one()

    return UrunDetayi(
        uuid=str(urun.uuid),
        gorunen_ad=urun.gorunen_ad,
        urun_turu=urun.urun_turu,
        durum=urun.durum,
        para_birimi=urun.para_birimi,
        kurum=_kurum_ozeti(kurum),
        referanslar=tuple(
            ReferansOzeti(
                referans_turu=referans.referans_turu,
                referans_sonu=referans.referans_sonu,
            )
            for referans in referanslar
        ),
        hareket_ozeti=UrunHareketOzeti(
            hareket_sayisi=adet or 0,
            giris_toplami=giris,
            cikis_toplami=cikis,
            ilk_hareket_tarihi=ilk,
            son_hareket_tarihi=son,
            para_birimi=urun.para_birimi,
        ),
        veri_kalitesi=UrunVeriKalitesi(
            kanit_dosya_sayisi=dosya_sayisi or 0,
            son_kanit_tarihi=son_kanit,
            referans_sayisi=len(referanslar),
        ),
    )


def _yon_toplami(oturum: Session, urun_id: int, yon: str) -> Decimal:
    """Bir urunun tek yondeki toplami.

    IPTAL islemler HARIC: eskimis parser surumunden turemis ve yanlis
    deger tasiyorlar.
    """

    toplam = oturum.scalar(
        select(func.coalesce(func.sum(IslemAyagi.tutar), 0))
        .join(Islem, Islem.id == IslemAyagi.islem_id)
        .where(
            IslemAyagi.finansal_urun_id == urun_id,
            IslemAyagi.yon == yon,
            Islem.durum.not_in(GIZLI_DURUMLAR),
        )
    )
    return Decimal(str(toplam or 0))
