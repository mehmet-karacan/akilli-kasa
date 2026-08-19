"""Kategori katalogu okuma ve yazma kurallari."""

from __future__ import annotations

import re
import unicodedata

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.mutabakat_hedef.models import KategoriTanimi

KATEGORI_TURLERI = frozenset({"GELIR", "GIDER", "IADE", "TRANSFER", "RAPOR_DISI"})


def _kod_parcasi(value: str) -> str:
    ascii_value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Z0-9]+", "_", ascii_value.upper()).strip("_") or "KATEGORI"


def kategori_sunumu(row: KategoriTanimi) -> dict[str, object]:
    """Normalize satiri API'nin geriye uyumlu katalog bicimine cevir."""

    return {
        "id": row.id,
        "ad": row.ad,
        "ust_kategori_id": row.ust_kategori_id,
        "tur": row.tur,
        "aktif": row.aktif_mi,
        "sira": row.sira_no,
        "uuid": row.uuid,
    }


def kategorileri_listele(session: Session) -> list[dict[str, object]]:
    rows = session.scalars(
        select(KategoriTanimi).order_by(
            KategoriTanimi.tur,
            KategoriTanimi.ust_kategori_id.nulls_first(),
            KategoriTanimi.sira_no,
            KategoriTanimi.ad,
        )
    )
    return [kategori_sunumu(row) for row in rows]


def kategori_olustur(
    session: Session,
    *,
    ad: str,
    tur: str,
    olusturan_kullanici_id: int,
) -> dict[str, object]:
    temiz_ad = ad.strip()
    temiz_tur = tur.strip().upper()
    if not temiz_ad:
        raise ValueError("Kategori adi bos olamaz")
    if temiz_tur not in KATEGORI_TURLERI:
        raise ValueError("Kategori turu gecersiz")
    if session.scalar(
        select(KategoriTanimi.id).where(
            KategoriTanimi.ust_kategori_id.is_(None),
            KategoriTanimi.tur == temiz_tur,
            func.lower(KategoriTanimi.ad) == temiz_ad.casefold(),
        )
    ):
        raise ValueError("Kategori zaten mevcut")

    taban_kod = f"OZEL_{temiz_tur}_{_kod_parcasi(temiz_ad)}"[:91]
    kategori_kodu = taban_kod
    sira = 2
    while session.scalar(
        select(KategoriTanimi.id).where(KategoriTanimi.kategori_kodu == kategori_kodu)
    ):
        kategori_kodu = f"{taban_kod}_{sira}"
        sira += 1
    sonraki_sira = (
        int(
            session.scalar(
                select(func.coalesce(func.max(KategoriTanimi.sira_no), -1)).where(
                    KategoriTanimi.tur == temiz_tur,
                    KategoriTanimi.ust_kategori_id.is_(None),
                )
            )
            or 0
        )
        + 1
    )
    row = KategoriTanimi(
        ust_kategori_id=None,
        kategori_kodu=kategori_kodu,
        tur=temiz_tur,
        ad=temiz_ad,
        sira_no=sonraki_sira,
        aktif_mi=True,
        olusturan_kullanici_id=olusturan_kullanici_id,
        versiyon_no=1,
    )
    session.add(row)
    session.flush()
    return kategori_sunumu(row)
