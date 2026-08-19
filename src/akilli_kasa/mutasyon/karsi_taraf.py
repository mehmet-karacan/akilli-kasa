"""Isyeri karsi taraf katalogu okuma ve yazma kurallari."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from akilli_kasa.mutabakat_hedef.models import KarsiTaraf
from akilli_kasa.normalizasyon import metin_normalize


def isyeri_sunumu(row: KarsiTaraf) -> dict[str, object]:
    return {
        "id": row.id,
        "ad": row.ad,
        "normalize_ad": row.normalize_ad,
        "aktif": row.aktif_mi,
        "uuid": row.uuid,
        "olusturulma_zamani": row.olusturulma_zamani,
        "guncellenme_zamani": row.guncellenme_zamani,
    }


def isyerlerini_listele(session: Session) -> list[dict[str, object]]:
    rows = session.scalars(
        select(KarsiTaraf)
        .where(KarsiTaraf.karsi_taraf_turu == "ISYERI")
        .order_by(KarsiTaraf.aktif_mi.desc(), KarsiTaraf.ad)
    )
    return [isyeri_sunumu(row) for row in rows]


def isyeri_olustur(
    session: Session,
    *,
    ad: str,
    olusturan_kullanici_id: int,
) -> dict[str, object]:
    temiz_ad = ad.strip()
    normalize_ad = metin_normalize(temiz_ad)
    if not temiz_ad or not normalize_ad:
        raise ValueError("Isyeri adi bos olamaz")
    if session.scalar(
        select(KarsiTaraf.id).where(
            KarsiTaraf.karsi_taraf_turu == "ISYERI",
            KarsiTaraf.normalize_ad == normalize_ad,
        )
    ):
        raise ValueError("Isyeri zaten mevcut")
    row = KarsiTaraf(
        kisi_id=None,
        kurum_id=None,
        karsi_taraf_turu="ISYERI",
        ad=temiz_ad,
        normalize_ad=normalize_ad,
        aktif_mi=True,
        olusturan_kullanici_id=olusturan_kullanici_id,
        versiyon_no=1,
    )
    session.add(row)
    session.flush()
    return isyeri_sunumu(row)
