"""Aylik plan kalemi yazma kurallari."""

from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.domain.models import PlanKalemi
from akilli_kasa.mutabakat_hedef.models import KategoriTanimi


def plan_olustur(
    session: Session,
    *,
    ad: str,
    donem: str,
    hedef_tutar: Decimal,
    para_birimi: str,
    kategori_tanimi_id: int | None,
    olusturan_kullanici_id: int,
) -> PlanKalemi:
    temiz_ad = ad.strip()
    if not temiz_ad:
        raise ValueError("Plan adi bos olamaz")
    try:
        donem_yili, donem_ayi = (int(parca) for parca in donem.split("-"))
    except ValueError as exc:
        raise ValueError("Plan donemi YYYY-AA biciminde olmalidir") from exc
    if len(donem) != 7 or donem[4] != "-" or donem_yili < 1 or not 1 <= donem_ayi <= 12:
        raise ValueError("Plan donemi YYYY-AA biciminde olmalidir")
    if hedef_tutar <= 0:
        raise ValueError("Plan hedef tutari pozitif olmalidir")
    para_birimi = para_birimi.strip().upper()
    if len(para_birimi) != 3 or not para_birimi.isalpha():
        raise ValueError("Para birimi uc harfli kod olmalidir")
    if kategori_tanimi_id is not None and session.get(KategoriTanimi, kategori_tanimi_id) is None:
        raise ValueError("Normalize kategori bulunamadi")
    mevcut = session.scalar(
        select(PlanKalemi.id).where(
            PlanKalemi.donem == donem,
            PlanKalemi.kategori_tanimi_id == kategori_tanimi_id,
            func.lower(PlanKalemi.ad) == temiz_ad.lower(),
            PlanKalemi.aktif.is_(True),
        )
    )
    if mevcut is not None:
        raise ValueError("Ayni donem ve kategori icin plan zaten mevcut")
    row = PlanKalemi(
        ad=temiz_ad,
        donem=donem,
        hedef_tutar=hedef_tutar,
        para_birimi=para_birimi,
        kategori_id=None,
        kategori_tanimi_id=kategori_tanimi_id,
        aktif=True,
        olusturan_kullanici_id=olusturan_kullanici_id,
        versiyon_no=1,
    )
    session.add(row)
    session.flush()
    return row
