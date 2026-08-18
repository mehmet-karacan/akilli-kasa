from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.kimlik.models import Kisi
from akilli_kasa.kisi_borcu.models import (
    DegerBirimi,
    KisiBorcDegerlemeGoruntusu,
    KisiBorcIliskisi,
    KisiBorcKullandirimi,
    KisiBorcOdemeOlayi,
)


def _kisi_adi(kisi: Kisi) -> str:
    return " ".join(parca for parca in (kisi.ad, kisi.ikinci_ad, kisi.soyad) if parca)


def kisi_borcu_ozetleri(session: Session) -> list[dict[str, object]]:
    """Acik kisi borclarini asil birim ve en son kanitli degerlemeyle dondurur."""

    sonuclar = []
    iliskiler = session.scalars(
        select(KisiBorcIliskisi)
        .where(KisiBorcIliskisi.durum == "ACIK")
        .order_by(KisiBorcIliskisi.baslangic_tarihi, KisiBorcIliskisi.id)
    )
    for iliski in iliskiler:
        toplam_alinan = session.scalar(
            select(func.coalesce(func.sum(KisiBorcKullandirimi.miktar), 0)).where(
                KisiBorcKullandirimi.kisi_borc_iliskisi_id == iliski.id
            )
        )
        toplam_odenen = session.scalar(
            select(func.coalesce(func.sum(KisiBorcOdemeOlayi.anapara_karsiligi_miktar), 0)).where(
                KisiBorcOdemeOlayi.kisi_borc_iliskisi_id == iliski.id,
                KisiBorcOdemeOlayi.mutabakat_durumu == "ONAYLANDI",
            )
        )
        alinan = Decimal(toplam_alinan or 0)
        odenen = Decimal(toplam_odenen or 0)
        kalan = max(Decimal("0"), alinan - odenen)
        degerleme = session.scalar(
            select(KisiBorcDegerlemeGoruntusu)
            .where(KisiBorcDegerlemeGoruntusu.kisi_borc_iliskisi_id == iliski.id)
            .order_by(
                KisiBorcDegerlemeGoruntusu.degerleme_zamani.desc(),
                KisiBorcDegerlemeGoruntusu.id.desc(),
            )
            .limit(1)
        )
        alacakli = session.get(Kisi, iliski.alacakli_kisi_id)
        borclu = session.get(Kisi, iliski.borclu_kisi_id)
        birim = session.get(DegerBirimi, iliski.deger_birimi_id)
        if alacakli is None or borclu is None or birim is None:
            raise ValueError("Kisi borcu taraf veya birim bagi eksik")
        degerleme_guncel = degerleme is not None and degerleme.kalan_miktar == kalan
        sonuclar.append(
            {
                "uuid": str(iliski.uuid),
                "alacakli": _kisi_adi(alacakli),
                "borclu": _kisi_adi(borclu),
                "durum": iliski.durum,
                "baslangic_tarihi": iliski.baslangic_tarihi,
                "deger_birimi": birim.kod,
                "toplam_alinan": alinan,
                "toplam_odenen": odenen,
                "kalan_miktar": kalan,
                "degerleme_gerekli": not degerleme_guncel,
                "son_degerleme": None
                if degerleme is None
                else {
                    "degerleme_zamani": degerleme.degerleme_zamani,
                    "kalan_miktar": degerleme.kalan_miktar,
                    "tl_birim_kuru_fiyati": degerleme.tl_birim_kuru_fiyati,
                    "tl_karsiligi": degerleme.tl_karsiligi,
                    "kur_fiyat_kaynagi": degerleme.kur_fiyat_kaynagi,
                    "guncel_mi": degerleme_guncel,
                },
            }
        )
    return sonuclar
