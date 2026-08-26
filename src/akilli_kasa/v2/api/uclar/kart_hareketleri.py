"""Kart hareketleri uclari (API sozlesmesi 3.5).

**`kapsam_uyarisi` ZORUNLUDUR** (karar K-06). Tekil kart filtresi eksik
veri gosterebilir: bir kart hesabinda karti belirlenememis satirlar
varsa, tekil kart gorunumu onlari GOSTERMEZ ve toplamlar hesap
duzeyindeki toplamdan kucuk cikar. Kullanicidan bu gizlenmez.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from akilli_kasa.v2.api.bagimliliklar import v2_oturumu
from akilli_kasa.v2.api.hatalar import ApiHatasi, HataKodu
from akilli_kasa.v2.api.maskeleme import metni_maskele
from akilli_kasa.v2.api.tipler import Para, V2Sema
from akilli_kasa.v2.kart_kaniti import KartEkstresiSatiri
from akilli_kasa.v2.kurum_urun import FinansalUrun, Kart, KartHesabi

router = APIRouter(tags=["kart-hareketleri"])

#: Kart hesabi duzeyinde belirsiz satirlari iceren kalite durumu.
BELIRSIZ = "KART_BELIRSIZ"


class KartOzeti(V2Sema):
    """Tekil kart."""

    uuid: str
    gorunen_ad: str
    kart_sonu: str
    kart_formu: str
    hamil_turu: str


class HesapOzeti(V2Sema):
    """Kart hesabi."""

    uuid: str
    gorunen_ad: str


class SatirGorunumu(V2Sema):
    """Kart ekstresi satiri."""

    islem_tarihi: date
    islem_zamani: datetime | None
    satir_turu: str
    yon: str
    tutar: Para
    para_birimi: str
    taksit_sirasi: int | None
    toplam_taksit: int | None
    kart_cozumleme_yontemi: str
    kalite_durumu: str
    aciklama: str | None
    kart: KartOzeti | None


class HareketToplami(V2Sema):
    """Donem toplamlari."""

    harcama: Para
    odeme: Para
    para_birimi: str


class KapsamUyarisi(V2Sema):
    """Gorunumun eksik veri gosterip gostermedigi.

    Bos bir uyari degil, bir OLCUMDUR: kac satirin karti belirsiz ve
    bu satirlarin toplami ne kadar.
    """

    kart_belirsiz_satir: int
    kart_belirsiz_tutar: Para
    mesaj: str


class KartHareketleri(V2Sema):
    """Kart ya da kart hesabi hareket cevabi."""

    kart: KartOzeti | None
    kart_hesabi: HesapOzeti
    toplam: HareketToplami
    satirlar: tuple[SatirGorunumu, ...]
    kapsam_uyarisi: KapsamUyarisi


def _hesabi_bul(oturum: Session, urun_uuid: UUID) -> tuple[int, HesapOzeti]:
    satir = oturum.execute(
        select(KartHesabi.id, FinansalUrun.uuid, FinansalUrun.gorunen_ad)
        .join(FinansalUrun, FinansalUrun.id == KartHesabi.finansal_urun_id)
        .where(FinansalUrun.uuid == urun_uuid)
    ).one_or_none()
    if satir is None:
        raise ApiHatasi(
            HataKodu.URUN_BULUNAMADI,
            "Istenen kart hesabi bulunamadi.",
            detay={"uuid": str(urun_uuid)},
        )
    return satir[0], HesapOzeti(uuid=str(satir[1]), gorunen_ad=satir[2])


def _kart_ozeti(kart: Kart | None) -> KartOzeti | None:
    if kart is None:
        return None
    return KartOzeti(
        uuid=str(kart.uuid),
        gorunen_ad=kart.gorunen_ad,
        kart_sonu=kart.kart_sonu,
        kart_formu=kart.kart_formu,
        hamil_turu=kart.hamil_turu,
    )


def _kapsam(oturum: Session, hesap_id: int, tekil_kart: bool) -> KapsamUyarisi:
    """Hesap duzeyindeki belirsiz satirlari OLC ve bildir."""

    adet, tutar = oturum.execute(
        select(func.count(), func.coalesce(func.sum(KartEkstresiSatiri.tutar), 0)).where(
            KartEkstresiSatiri.kart_hesabi_id == hesap_id,
            KartEkstresiSatiri.kalite_durumu == BELIRSIZ,
        )
    ).one()
    if not adet:
        return KapsamUyarisi(
            kart_belirsiz_satir=0,
            kart_belirsiz_tutar=Decimal("0"),
            mesaj="Bu kart hesabindaki butun satirlarin karti belirlenmis durumda.",
        )
    kuyruk = (
        " Tekil kart filtresinde GORUNMEZLER."
        if tekil_kart
        else " Hesap duzeyindeki bu gorunume DAHILDIRLER."
    )
    return KapsamUyarisi(
        kart_belirsiz_satir=adet,
        kart_belirsiz_tutar=Decimal(str(tutar)),
        mesaj=f"Bu kart hesabinda {adet} satirin karti belirlenemedi.{kuyruk}",
    )


def _satirlari_getir(
    oturum: Session,
    sorgu: Select[tuple[KartEkstresiSatiri]],
    baslangic: date | None,
    bitis: date | None,
    limit: int,
) -> list[KartEkstresiSatiri]:
    if baslangic is not None:
        sorgu = sorgu.where(KartEkstresiSatiri.islem_tarihi >= baslangic)
    if bitis is not None:
        sorgu = sorgu.where(KartEkstresiSatiri.islem_tarihi <= bitis)
    return list(oturum.scalars(sorgu.order_by(KartEkstresiSatiri.islem_tarihi.desc()).limit(limit)))


def _cevap_kur(
    oturum: Session,
    satirlar: list[KartEkstresiSatiri],
    hesap: HesapOzeti,
    hesap_id: int,
    kart: Kart | None,
) -> KartHareketleri:
    kartlar = {
        satir.id: satir
        for satir in oturum.scalars(select(Kart).where(Kart.kart_hesabi_id == hesap_id))
    }
    harcama = sum((s.tutar for s in satirlar if s.yon == "-"), Decimal("0"))
    odeme = sum((s.tutar for s in satirlar if s.yon == "+"), Decimal("0"))
    return KartHareketleri(
        kart=_kart_ozeti(kart),
        kart_hesabi=hesap,
        toplam=HareketToplami(harcama=harcama, odeme=odeme, para_birimi="TRY"),
        satirlar=tuple(
            SatirGorunumu(
                islem_tarihi=satir.islem_tarihi,
                islem_zamani=satir.islem_zamani,
                satir_turu=satir.satir_turu,
                yon=satir.yon,
                tutar=satir.tutar,
                para_birimi=satir.para_birimi,
                taksit_sirasi=satir.taksit_sirasi,
                toplam_taksit=satir.toplam_taksit,
                kart_cozumleme_yontemi=satir.kart_cozumleme_yontemi,
                kalite_durumu=satir.kalite_durumu,
                aciklama=metni_maskele(satir.aciklama),
                kart=_kart_ozeti(kartlar.get(satir.kart_id) if satir.kart_id else None),
            )
            for satir in satirlar
        ),
        kapsam_uyarisi=_kapsam(oturum, hesap_id, tekil_kart=kart is not None),
    )


@router.get("/kart-hesaplari/{urun_uuid}/hareketler", response_model=KartHareketleri)
def kart_hesabi_hareketleri(
    urun_uuid: UUID,
    oturum: Annotated[Session, Depends(v2_oturumu)],
    baslangic: Annotated[date | None, Query()] = None,
    bitis: Annotated[date | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> KartHareketleri:
    """Kart hesabinin BUTUN satirlarini dondur.

    Karti belirsiz satirlar da DAHILDIR: hesap duzeyinde hangi karta ait
    olduklari bilinmese de o hesabin harcamasidirlar.
    """

    hesap_id, hesap = _hesabi_bul(oturum, urun_uuid)
    satirlar = _satirlari_getir(
        oturum,
        select(KartEkstresiSatiri).where(KartEkstresiSatiri.kart_hesabi_id == hesap_id),
        baslangic,
        bitis,
        limit,
    )
    return _cevap_kur(oturum, satirlar, hesap, hesap_id, None)


@router.get("/kartlar/{kart_uuid}/hareketler", response_model=KartHareketleri)
def kart_hareketleri(
    kart_uuid: UUID,
    oturum: Annotated[Session, Depends(v2_oturumu)],
    baslangic: Annotated[date | None, Query()] = None,
    bitis: Annotated[date | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> KartHareketleri:
    """TEKIL kartin satirlarini dondur.

    Bu gorunum eksik veri gosterebilir; `kapsam_uyarisi` bunu OLCEREK
    bildirir (karar K-06).
    """

    kart = oturum.scalar(select(Kart).where(Kart.uuid == kart_uuid))
    if kart is None:
        raise ApiHatasi(
            HataKodu.KAYNAK_BULUNAMADI,
            "Istenen kart bulunamadi.",
            detay={"uuid": str(kart_uuid)},
        )
    hesap_satiri = oturum.execute(
        select(FinansalUrun.uuid, FinansalUrun.gorunen_ad)
        .join(KartHesabi, KartHesabi.finansal_urun_id == FinansalUrun.id)
        .where(KartHesabi.id == kart.kart_hesabi_id)
    ).one()
    hesap = HesapOzeti(uuid=str(hesap_satiri[0]), gorunen_ad=hesap_satiri[1])

    satirlar = _satirlari_getir(
        oturum,
        select(KartEkstresiSatiri).where(KartEkstresiSatiri.kart_id == kart.id),
        baslangic,
        bitis,
        limit,
    )
    return _cevap_kur(oturum, satirlar, hesap, kart.kart_hesabi_id, kart)
