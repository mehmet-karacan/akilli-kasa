"""Projeksiyonlarin ortak kaynak secimi.

Kaynak kanit zinciri APPEND_ONLY'dir: bir parser hatasi duzeltilip
surum yukseltildiginde eski satirlar SILINMEZ, yeni bir `kaynak_isleme`
acilir ve yeni satir kumesi onun altina yazilir (bulgu B-07, karar
K-04). Bu, kanit acisindan dogrudur ama projeksiyon acisindan bir
tuzaktir: hicbir filtre konmazsa AYNI hareket hem eski hem yeni
surumden iki kez projelenir.

Bu modul o tuzagi tek yerde kapatir: **projeksiyon yalnizca her
dosyanin EN GUNCEL tamamlanmis islemesini okur.** Eski isleme ve
satirlari veritabaninda durmaya devam eder; yalnizca canonical akisa
girmez.
"""

from __future__ import annotations

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from akilli_kasa.v2.kaynak import KaynakIsleme


def guncel_isleme_secimi() -> Select[tuple[int]]:
    """Her kaynak dosya icin en guncel tamamlanmis isleme kimligi.

    "En guncel" olcutu `kaynak_isleme.id`dir: isleme kayitlari
    APPEND_ONLY oldugundan artan kimlik, yazilma sirasini ve dolayisiyla
    parser surum ilerlemesini dogrudan yansitir.
    """

    return (
        select(func.max(KaynakIsleme.id))
        .where(KaynakIsleme.durum == "TAMAMLANDI")
        .group_by(KaynakIsleme.kaynak_dosya_id)
    )


def guncel_isleme_idleri(session: Session) -> set[int]:
    """Guncel isleme kimliklerini kume olarak dondur."""

    return {kimlik for (kimlik,) in session.execute(guncel_isleme_secimi()).all()}
