"""Yaklasan odemeler ve takvim uclari (API sozlesmesi 3.6 ve 3.7).

Iki baglayici kural bu ucun bicimini belirler:

- **`kalan` her zaman TURETILIR**, saklanmis bir kolondan okunmaz:
  odeme eslesmeleri degistikce saklanmis bir kalan sessizce eskir.
- **`BELIRSIZ` grubu GIZLENMEZ.** Kaynakta vadesi ya da tutari
  olmayan bir yukumluluk vardir ve kullanicinin eksik veriyi gormesi
  bir kabul kriteridir; listeden dusurmek sorunu ortadan kaldirmaz,
  yalnizca gorunmez kilar.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.v2.api.bagimliliklar import v2_oturumu
from akilli_kasa.v2.api.hatalar import ApiHatasi, HataKodu
from akilli_kasa.v2.api.tipler import Donem, Para, UrunOzeti, V2Sema
from akilli_kasa.v2.kurum_urun import FinansalUrun
from akilli_kasa.v2.yukumluluk import (
    Yukumluluk,
    YukumlulukDonemi,
    YukumlulukIslemEslesmesi,
)

router = APIRouter(tags=["odemeler"])

#: Varsayilan ufuk (gun).
VARSAYILAN_UFUK = 30

#: Azami ufuk; sinirsiz sorgu kabul edilmez.
AZAMI_UFUK = 365

#: "Bu hafta" esigi (gun).
HAFTA_ESIGI = 7


class VadeGorunumu(V2Sema):
    """Tek bir odeme vadesi."""

    uuid: str
    yukumluluk_turu: str
    baslik: str
    urun: UrunOzeti | None
    vade_tarihi: date | None
    vade_zamani: datetime | None
    toplam_odeme_tutari: Para | None
    asgari_odeme_tutari: Para | None
    odenen: Para
    kalan: Para | None
    durum: str
    aciklama: str | None = None


class VadeToplami(V2Sema):
    """Ufuk icindeki toplam."""

    adet: int
    tutar: Para
    para_birimi: str


class YaklasanOdemeler(V2Sema):
    """Yaklasan odemeler cevabi."""

    ufuk: Donem
    gruplar: dict[str, tuple[VadeGorunumu, ...]]
    toplam: VadeToplami


class TakvimGunu(V2Sema):
    """Takvimde bir gun ve o gunun vadeleri."""

    tarih: date
    vadeler: tuple[VadeGorunumu, ...]


class TakvimCevabi(V2Sema):
    """Ay bazli vade takvimi."""

    ay: str
    gunler: tuple[TakvimGunu, ...]
    belirsiz: tuple[VadeGorunumu, ...]


def _odenen_toplami(oturum: Session, donem_idleri: list[int]) -> dict[int, Decimal]:
    """Her vade icin ONAYLANMIS odeme toplami.

    Yalnizca `ONAYLANDI` eslesmeler kalan hesabina girer; aday
    eslesmeler bir odemenin YAPILDIGINI kanitlamaz.
    """

    if not donem_idleri:
        return {}
    satirlar = oturum.execute(
        select(
            YukumlulukIslemEslesmesi.yukumluluk_donemi_id,
            func.coalesce(func.sum(YukumlulukIslemEslesmesi.eslesen_tutar), 0),
        )
        .where(
            YukumlulukIslemEslesmesi.yukumluluk_donemi_id.in_(donem_idleri),
            YukumlulukIslemEslesmesi.eslesme_durumu == "ONAYLANDI",
        )
        .group_by(YukumlulukIslemEslesmesi.yukumluluk_donemi_id)
    ).all()
    return {donem_id: Decimal(str(tutar)) for donem_id, tutar in satirlar}


def _vade_gorunumu(
    donem: YukumlulukDonemi,
    yukumluluk: Yukumluluk,
    urun: FinansalUrun | None,
    odenen: Decimal,
) -> VadeGorunumu:
    toplam = donem.toplam_odeme_tutari
    kalan = None if toplam is None else Decimal(str(toplam)) - odenen
    return VadeGorunumu(
        uuid=str(donem.uuid),
        yukumluluk_turu=yukumluluk.yukumluluk_turu,
        baslik=yukumluluk.baslik,
        urun=(
            UrunOzeti(
                uuid=str(urun.uuid),
                gorunen_ad=urun.gorunen_ad,
                urun_turu=urun.urun_turu,
            )
            if urun is not None
            else None
        ),
        vade_tarihi=donem.vade_tarihi,
        vade_zamani=donem.vade_zamani,
        toplam_odeme_tutari=toplam,
        asgari_odeme_tutari=donem.asgari_odeme_tutari,
        odenen=odenen,
        kalan=kalan,
        durum=donem.durum,
        aciklama=("Kaynakta tutar bilgisi yok; tutar uydurulmadi." if toplam is None else None),
    )


def _vadeleri_getir(
    oturum: Session, bas: date | None, bit: date | None
) -> list[tuple[YukumlulukDonemi, Yukumluluk, FinansalUrun | None]]:
    sorgu = (
        select(YukumlulukDonemi, Yukumluluk, FinansalUrun)
        .join(Yukumluluk, Yukumluluk.id == YukumlulukDonemi.yukumluluk_id)
        .outerjoin(FinansalUrun, FinansalUrun.id == Yukumluluk.finansal_urun_id)
        .where(YukumlulukDonemi.durum != "IPTAL")
        .order_by(YukumlulukDonemi.vade_tarihi)
    )
    if bas is not None:
        sorgu = sorgu.where(YukumlulukDonemi.vade_tarihi >= bas)
    if bit is not None:
        sorgu = sorgu.where(YukumlulukDonemi.vade_tarihi <= bit)
    return [(donem, yukumluluk, urun) for donem, yukumluluk, urun in oturum.execute(sorgu)]


class YukumlulukSatiri(V2Sema):
    """Bir odeme yukumlulugu ve vade ozeti."""

    uuid: str
    yukumluluk_turu: str
    tekrar_deseni: str
    durum: str
    baslik: str
    urun: UrunOzeti | None
    vade_sayisi: int
    bekleyen_vade: int
    ilk_vade: date | None
    son_vade: date | None
    kalan_toplam: Para
    para_birimi: str


class YukumlulukListesi(V2Sema):
    """Yukumluluk listesi."""

    yukumluluklar: tuple[YukumlulukSatiri, ...]
    toplam: int
    kalan_genel_toplam: Para


@router.get("/yukumluluklar", response_model=YukumlulukListesi)
def yukumluluklari_listele(
    oturum: Annotated[Session, Depends(v2_oturumu)],
    durum: Annotated[str | None, Query()] = None,
) -> YukumlulukListesi:
    """Yukumluluklari vade ozetiyle dondur.

    `kalan_toplam` SAKLANMIS bir kolondan okunmaz; vadelerden ve
    onaylanmis odemelerden TURETILIR. Saklanmis bir kalan, bir odeme
    eslesmesi degistiginde sessizce eskir.
    """

    sorgu = (
        select(Yukumluluk, FinansalUrun)
        .outerjoin(FinansalUrun, FinansalUrun.id == Yukumluluk.finansal_urun_id)
        .order_by(Yukumluluk.id)
    )
    if durum:
        sorgu = sorgu.where(Yukumluluk.durum == durum)
    satirlar = list(oturum.execute(sorgu))

    donemler: dict[int, list[YukumlulukDonemi]] = {}
    for donem in oturum.scalars(select(YukumlulukDonemi).order_by(YukumlulukDonemi.vade_tarihi)):
        donemler.setdefault(donem.yukumluluk_id, []).append(donem)

    odenenler = _odenen_toplami(
        oturum, [donem.id for liste in donemler.values() for donem in liste]
    )

    gorunumler: list[YukumlulukSatiri] = []
    genel = Decimal("0")
    for yukumluluk, urun in satirlar:
        liste = donemler.get(yukumluluk.id, [])
        kalan = Decimal("0")
        bekleyen = 0
        for donem in liste:
            if donem.toplam_odeme_tutari is None:
                continue
            artan = Decimal(str(donem.toplam_odeme_tutari)) - odenenler.get(donem.id, Decimal("0"))
            if artan > 0 and donem.durum not in {"ODENDI", "IPTAL"}:
                kalan += artan
                bekleyen += 1
        genel += kalan
        gorunumler.append(
            YukumlulukSatiri(
                uuid=str(yukumluluk.uuid),
                yukumluluk_turu=yukumluluk.yukumluluk_turu,
                tekrar_deseni=yukumluluk.tekrar_deseni,
                durum=yukumluluk.durum,
                baslik=yukumluluk.baslik,
                urun=(
                    UrunOzeti(
                        uuid=str(urun.uuid),
                        gorunen_ad=urun.gorunen_ad,
                        urun_turu=urun.urun_turu,
                    )
                    if urun is not None
                    else None
                ),
                vade_sayisi=len(liste),
                bekleyen_vade=bekleyen,
                ilk_vade=liste[0].vade_tarihi if liste else None,
                son_vade=liste[-1].vade_tarihi if liste else None,
                kalan_toplam=kalan,
                para_birimi=liste[0].para_birimi if liste else "TRY",
            )
        )

    return YukumlulukListesi(
        yukumluluklar=tuple(gorunumler),
        toplam=len(gorunumler),
        kalan_genel_toplam=genel,
    )


@router.get("/yaklasan-odemeler", response_model=YaklasanOdemeler)
def yaklasan_odemeler(
    oturum: Annotated[Session, Depends(v2_oturumu)],
    ufuk_gunu: Annotated[int, Query(ge=1, le=AZAMI_UFUK)] = VARSAYILAN_UFUK,
) -> YaklasanOdemeler:
    """Ufuk icindeki vadeleri gruplayarak dondur."""

    bugun = date.today()
    bitis = bugun + timedelta(days=ufuk_gunu)

    # Gecikmisler ufkun DISINDA kalir ama listeden dusmez: gecmis bir
    # vade, gelecekteki vadelerden daha aciltir.
    satirlar = _vadeleri_getir(oturum, None, bitis)
    odenenler = _odenen_toplami(oturum, [donem.id for donem, _, _ in satirlar])

    gruplar: dict[str, list[VadeGorunumu]] = {
        "gecikmis": [],
        "bu_hafta": [],
        "bu_ay": [],
        "belirsiz": [],
    }
    toplam_tutar = Decimal("0")
    adet = 0

    for donem, yukumluluk, urun in satirlar:
        gorunum = _vade_gorunumu(donem, yukumluluk, urun, odenenler.get(donem.id, Decimal("0")))
        if gorunum.kalan is not None and gorunum.kalan <= 0:
            continue
        if donem.durum == "BELIRSIZ" or donem.toplam_odeme_tutari is None:
            gruplar["belirsiz"].append(gorunum)
            continue
        if donem.vade_tarihi < bugun:
            gruplar["gecikmis"].append(gorunum)
        elif donem.vade_tarihi <= bugun + timedelta(days=HAFTA_ESIGI):
            gruplar["bu_hafta"].append(gorunum)
        else:
            gruplar["bu_ay"].append(gorunum)
        adet += 1
        toplam_tutar += gorunum.kalan or Decimal("0")

    return YaklasanOdemeler(
        ufuk=Donem(baslangic=bugun, bitis=bitis),
        gruplar={ad: tuple(liste) for ad, liste in gruplar.items()},
        toplam=VadeToplami(adet=adet, tutar=toplam_tutar, para_birimi="TRY"),
    )


@router.get("/takvim", response_model=TakvimCevabi)
def takvim(
    oturum: Annotated[Session, Depends(v2_oturumu)],
    ay: Annotated[str | None, Query(pattern=r"^\d{4}-\d{2}$")] = None,
) -> TakvimCevabi:
    """Ay bazli vade takvimini dondur."""

    bugun = date.today()
    hedef = ay or f"{bugun.year:04d}-{bugun.month:02d}"
    try:
        yil, aylik = (int(parca) for parca in hedef.split("-"))
        bas = date(yil, aylik, 1)
    except ValueError as hata:
        raise ApiHatasi(
            HataKodu.GECERSIZ_TARIH_ARALIGI,
            "Ay degeri YYYY-MM biciminde olmalidir.",
            durum_kodu=400,
            detay={"ay": hedef},
        ) from hata
    bit = date(yil + (aylik == 12), (aylik % 12) + 1, 1) - timedelta(days=1)

    satirlar = _vadeleri_getir(oturum, bas, bit)
    odenenler = _odenen_toplami(oturum, [donem.id for donem, _, _ in satirlar])

    gunler: dict[date, list[VadeGorunumu]] = {}
    belirsiz: list[VadeGorunumu] = []
    for donem, yukumluluk, urun in satirlar:
        gorunum = _vade_gorunumu(donem, yukumluluk, urun, odenenler.get(donem.id, Decimal("0")))
        if donem.durum == "BELIRSIZ" or donem.toplam_odeme_tutari is None:
            belirsiz.append(gorunum)
            continue
        gunler.setdefault(donem.vade_tarihi, []).append(gorunum)

    return TakvimCevabi(
        ay=hedef,
        gunler=tuple(
            TakvimGunu(tarih=tarih, vadeler=tuple(vadeler))
            for tarih, vadeler in sorted(gunler.items())
        ),
        belirsiz=tuple(belirsiz),
    )
