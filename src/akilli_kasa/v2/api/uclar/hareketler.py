"""Canonical hareket defteri uclari (API sozlesmesi 3.2 ve 3.3)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.v2.api.bagimliliklar import v2_oturumu
from akilli_kasa.v2.api.hatalar import ApiHatasi, HataKodu
from akilli_kasa.v2.api.maskeleme import metni_maskele
from akilli_kasa.v2.api.sayfalama import (
    VARSAYILAN_LIMIT,
    Imlec,
    imleci_coz,
    limiti_dogrula,
)
from akilli_kasa.v2.api.tazelik import veri_tazeligi
from akilli_kasa.v2.api.tipler import Para, UrunOzeti, V2Sema, VeriTazeligi
from akilli_kasa.v2.hareket import Islem, IslemAyagi, IslemKaynagi
from akilli_kasa.v2.kaynak import KaynakIsleme, KaynakKayit
from akilli_kasa.v2.kurum_urun import FinansalUrun

router = APIRouter(tags=["hareketler"])

#: Canonical akista GORUNMEYEN islem durumu.
#:
#: IPTAL edilmis islemler eskimis bir parser surumunden turemistir ve
#: yanlis deger tasir; silinmezler ama defterde GORUNMEZLER.
GIZLI_DURUMLAR = ("IPTAL",)


class AyakGorunumu(V2Sema):
    """Bir islemin tek ayagi."""

    yon: str
    tutar: Para
    para_birimi: str
    urun: UrunOzeti | None


class HareketOzeti(V2Sema):
    """Defter satiri."""

    uuid: str
    olay_tarihi: date
    olay_zamani: datetime | None
    olay_turu: str
    durum: str
    kaynak_niteligi: str
    aciklama: str | None
    ayak: AyakGorunumu | None
    kanit_sayisi: int


class HareketListesi(V2Sema):
    """Sayfalanmis defter cevabi."""

    hareketler: tuple[HareketOzeti, ...]
    next_cursor: str | None
    veri_tazeligi: VeriTazeligi


class KanitGorunumu(V2Sema):
    """Bir hareketin arkasindaki tek kaynak kanit."""

    kanit_turu: str
    kayit_turu: str | None
    sayfa_no: int | None
    ham_metin: str | None
    isleyici_adi: str | None
    isleyici_surumu: str | None


class HareketDetayi(V2Sema):
    """Tekil hareket ve butun ayaklariyla kaniti."""

    uuid: str
    olay_tarihi: date
    olay_zamani: datetime | None
    olay_turu: str
    durum: str
    kaynak_niteligi: str
    aciklama: str | None
    ayaklar: tuple[AyakGorunumu, ...]
    kanitlar: tuple[KanitGorunumu, ...]


def _urun_ozeti(urun: FinansalUrun | None) -> UrunOzeti | None:
    if urun is None:
        return None
    return UrunOzeti(uuid=str(urun.uuid), gorunen_ad=urun.gorunen_ad, urun_turu=urun.urun_turu)


def _ayak_gorunumu(ayak: IslemAyagi, urunler: dict[int, FinansalUrun]) -> AyakGorunumu:
    return AyakGorunumu(
        yon=ayak.yon,
        tutar=ayak.tutar,
        para_birimi=ayak.para_birimi,
        urun=_urun_ozeti(urunler.get(ayak.finansal_urun_id)),
    )


@router.get("/hareketler", response_model=HareketListesi)
def hareketleri_listele(
    oturum: Annotated[Session, Depends(v2_oturumu)],
    urun: Annotated[UUID | None, Query(description="Finansal urun uuid'i")] = None,
    baslangic: Annotated[date | None, Query()] = None,
    bitis: Annotated[date | None, Query()] = None,
    limit: Annotated[int, Query()] = VARSAYILAN_LIMIT,
    cursor: Annotated[str | None, Query()] = None,
) -> HareketListesi:
    """Canonical hareket defterini sayfalayarak dondur.

    Tarih filtrelerinin ALT SINIRI YOKTUR (kural A-07, karar K-08):
    varsayilan donem bir sunum tercihidir, veri kisiti degildir. Daha
    eski bir donem istenirse istek REDDEDILMEZ.
    """

    if baslangic and bitis and bitis < baslangic:
        raise ApiHatasi(
            HataKodu.GECERSIZ_TARIH_ARALIGI,
            "Bitis tarihi baslangictan once olamaz.",
            durum_kodu=400,
        )

    limit = limiti_dogrula(limit)
    imlec = imleci_coz(cursor)

    sorgu = (
        select(Islem, IslemAyagi)
        .join(IslemAyagi, IslemAyagi.islem_id == Islem.id)
        .where(Islem.durum.not_in(GIZLI_DURUMLAR))
        .order_by(Islem.id.desc())
        .limit(limit + 1)
    )
    if imlec is not None:
        sorgu = sorgu.where(Islem.id < imlec.deger)
    if baslangic is not None:
        sorgu = sorgu.where(Islem.olay_tarihi >= baslangic)
    if bitis is not None:
        sorgu = sorgu.where(Islem.olay_tarihi <= bitis)
    if urun is not None:
        urun_id = oturum.scalar(select(FinansalUrun.id).where(FinansalUrun.uuid == urun))
        if urun_id is None:
            raise ApiHatasi(
                HataKodu.URUN_BULUNAMADI,
                "Istenen finansal urun bulunamadi.",
                detay={"uuid": str(urun)},
            )
        sorgu = sorgu.where(IslemAyagi.finansal_urun_id == urun_id)

    satirlar = oturum.execute(sorgu).all()
    devam_var = len(satirlar) > limit
    satirlar = satirlar[:limit]

    urunler = _urunleri_yukle(oturum, [ayak.finansal_urun_id for _, ayak in satirlar])
    kanit_sayaclari = _kanit_sayaclari(oturum, [islem.id for islem, _ in satirlar])

    hareketler = tuple(
        HareketOzeti(
            uuid=str(islem.uuid),
            olay_tarihi=islem.olay_tarihi,
            olay_zamani=islem.olay_zamani,
            olay_turu=islem.olay_turu,
            durum=islem.durum,
            kaynak_niteligi=islem.kaynak_niteligi,
            aciklama=metni_maskele(islem.aciklama),
            ayak=_ayak_gorunumu(ayak, urunler),
            kanit_sayisi=kanit_sayaclari.get(islem.id, 0),
        )
        for islem, ayak in satirlar
    )
    sonraki = Imlec(deger=satirlar[-1][0].id).kodla() if devam_var and satirlar else None

    return HareketListesi(
        hareketler=hareketler,
        next_cursor=sonraki,
        veri_tazeligi=veri_tazeligi(oturum),
    )


@router.get("/hareketler/{hareket_uuid}", response_model=HareketDetayi)
def hareket_detayi(
    hareket_uuid: UUID,
    oturum: Annotated[Session, Depends(v2_oturumu)],
) -> HareketDetayi:
    """Tekil hareketi butun ayaklari ve KANITIYLA dondur.

    Kanit listesi bos DONEMEZ: kanitsiz finansal kayit uretilemez
    (karar K-04) ve bu uc, o iddianin kullaniciya gorunen yuzudur.
    """

    islem = oturum.scalar(select(Islem).where(Islem.uuid == hareket_uuid))
    if islem is None:
        raise ApiHatasi(
            HataKodu.HAREKET_BULUNAMADI,
            "Istenen hareket bulunamadi.",
            detay={"uuid": str(hareket_uuid)},
        )

    ayaklar = list(oturum.scalars(select(IslemAyagi).where(IslemAyagi.islem_id == islem.id)))
    urunler = _urunleri_yukle(oturum, [ayak.finansal_urun_id for ayak in ayaklar])

    kanit_satirlari = oturum.execute(
        select(IslemKaynagi, KaynakKayit, KaynakIsleme)
        .outerjoin(KaynakKayit, KaynakKayit.id == IslemKaynagi.kaynak_kayit_id)
        .outerjoin(KaynakIsleme, KaynakIsleme.id == KaynakKayit.kaynak_isleme_id)
        .where(IslemKaynagi.islem_id == islem.id)
        .order_by(IslemKaynagi.id)
    ).all()

    return HareketDetayi(
        uuid=str(islem.uuid),
        olay_tarihi=islem.olay_tarihi,
        olay_zamani=islem.olay_zamani,
        olay_turu=islem.olay_turu,
        durum=islem.durum,
        kaynak_niteligi=islem.kaynak_niteligi,
        aciklama=metni_maskele(islem.aciklama),
        ayaklar=tuple(_ayak_gorunumu(ayak, urunler) for ayak in ayaklar),
        kanitlar=tuple(
            KanitGorunumu(
                kanit_turu=kaynak.kanit_turu,
                kayit_turu=kayit.kayit_turu if kayit else None,
                sayfa_no=kayit.sayfa_no if kayit else None,
                ham_metin=metni_maskele(kayit.ham_metin) if kayit else None,
                isleyici_adi=isleme.isleyici_adi if isleme else None,
                isleyici_surumu=isleme.isleyici_surumu if isleme else None,
            )
            for kaynak, kayit, isleme in kanit_satirlari
        ),
    )


def _urunleri_yukle(oturum: Session, kimlikler: list[int]) -> dict[int, FinansalUrun]:
    """Ayaklarin urunlerini TEK sorguda yukle (N+1 onlenir)."""

    benzersiz = {kimlik for kimlik in kimlikler if kimlik}
    if not benzersiz:
        return {}
    return {
        urun.id: urun
        for urun in oturum.scalars(select(FinansalUrun).where(FinansalUrun.id.in_(benzersiz)))
    }


def _kanit_sayaclari(oturum: Session, islem_idleri: list[int]) -> dict[int, int]:
    """Her hareketin kanit sayisini TEK sorguda getir."""

    if not islem_idleri:
        return {}
    satirlar = oturum.execute(
        select(IslemKaynagi.islem_id, func.count())
        .where(IslemKaynagi.islem_id.in_(islem_idleri))
        .group_by(IslemKaynagi.islem_id)
    ).all()
    return {islem_id: adet for islem_id, adet in satirlar}
