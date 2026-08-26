"""Veri tazeligi blogu (kural A-09).

Bir finans ekrani, verinin NE ZAMANA kadar guncel oldugunu ve ne
kadarinin KESIN oldugunu soylemeden guven vermez. Bu yuzden her
listeleme cevabi ayni blogu tasir ve blok tek yerde uretilir.
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.v2.api.tipler import VeriTazeligi
from akilli_kasa.v2.hareket import MutabakatAdayi
from akilli_kasa.v2.kart_kaniti import KartEkstresiSatiri
from akilli_kasa.v2.kaynak import KaynakIsleme, KaynakKayit


def veri_tazeligi(oturum: Session) -> VeriTazeligi:
    """Tazelik blogunu kanit zincirinden uret."""

    son_import = oturum.scalar(
        select(func.max(KaynakIsleme.bitis_zamani)).where(KaynakIsleme.durum == "TAMAMLANDI")
    )
    en_eski, en_yeni = oturum.execute(
        select(func.min(KaynakKayit.islem_tarihi), func.max(KaynakKayit.islem_tarihi))
    ).one()
    acik_aday = (
        oturum.scalar(
            select(func.count()).select_from(MutabakatAdayi).where(MutabakatAdayi.durum == "ACIK")
        )
        or 0
    )
    # Karti belirsiz satir sayisi bir DETAY DEGIL: kullanicinin
    # gordugu kart toplamlarinin ne kadarinin tekil karta
    # atfedilebildigini soyler.
    kart_belirsiz = (
        oturum.scalar(
            select(func.count())
            .select_from(KartEkstresiSatiri)
            .where(KartEkstresiSatiri.kalite_durumu == "KART_BELIRSIZ")
        )
        or 0
    )
    return VeriTazeligi(
        son_import_zamani=son_import,
        en_eski_kanit_tarihi=en_eski,
        en_yeni_kanit_tarihi=en_yeni,
        acik_mutabakat_adayi=acik_aday,
        kart_belirsiz_satir=kart_belirsiz,
    )
