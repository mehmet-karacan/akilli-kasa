from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.config import ayarlari_al
from akilli_kasa.kimlik.models import Kisi, Kullanici
from akilli_kasa.kisi_borcu.models import (
    DegerBirimi,
    KisiBorcDegerlemeGoruntusu,
    KisiBorcIliskisi,
    KisiBorcKullandirimi,
    KisiBorcOdemeOlayi,
)


def _kisi_adi(kisi: Kisi) -> str:
    return " ".join(parca for parca in (kisi.ad, kisi.ikinci_ad, kisi.soyad) if parca)


def sahip_kisi_id(session: Session) -> int | None:
    """Yerel tek kullanicinin (uygulama sahibinin) kisi kimligini dondurur."""

    ayarlar = ayarlari_al()
    return session.scalar(
        select(Kullanici.kisi_id).where(Kullanici.kullanici_adi == ayarlar.yerel_kullanici_adi)
    )


def _toplam_alinan(session: Session, iliski_id: int) -> Decimal:
    toplam = session.scalar(
        select(func.coalesce(func.sum(KisiBorcKullandirimi.miktar), 0)).where(
            KisiBorcKullandirimi.kisi_borc_iliskisi_id == iliski_id
        )
    )
    return Decimal(toplam or 0)


def _toplam_odenen(session: Session, iliski_id: int) -> Decimal:
    toplam = session.scalar(
        select(func.coalesce(func.sum(KisiBorcOdemeOlayi.anapara_karsiligi_miktar), 0)).where(
            KisiBorcOdemeOlayi.kisi_borc_iliskisi_id == iliski_id,
            KisiBorcOdemeOlayi.mutabakat_durumu == "ONAYLANDI",
        )
    )
    return Decimal(toplam or 0)


def kalan_miktar_hesapla(session: Session, iliski_id: int) -> Decimal:
    """Bir kisi borcu iliskisinin guncel kalan miktarini (kullandirim - onayli odeme) hesaplar."""

    alinan = _toplam_alinan(session, iliski_id)
    odenen = _toplam_odenen(session, iliski_id)
    return max(Decimal("0"), alinan - odenen)


def _son_degerleme(session: Session, iliski_id: int) -> KisiBorcDegerlemeGoruntusu | None:
    return session.scalar(
        select(KisiBorcDegerlemeGoruntusu)
        .where(KisiBorcDegerlemeGoruntusu.kisi_borc_iliskisi_id == iliski_id)
        .order_by(
            KisiBorcDegerlemeGoruntusu.degerleme_zamani.desc(),
            KisiBorcDegerlemeGoruntusu.id.desc(),
        )
        .limit(1)
    )


def _iliski_ozeti(
    session: Session, iliski: KisiBorcIliskisi, *, sahip_id: int | None
) -> dict[str, object]:
    alinan = _toplam_alinan(session, iliski.id)
    odenen = _toplam_odenen(session, iliski.id)
    kalan = max(Decimal("0"), alinan - odenen)
    degerleme = _son_degerleme(session, iliski.id)
    alacakli = session.get(Kisi, iliski.alacakli_kisi_id)
    borclu = session.get(Kisi, iliski.borclu_kisi_id)
    birim = session.get(DegerBirimi, iliski.deger_birimi_id)
    if alacakli is None or borclu is None or birim is None:
        raise ValueError("Kisi borcu taraf veya birim bagi eksik")
    degerleme_guncel = degerleme is not None and degerleme.kalan_miktar == kalan
    return {
        "uuid": str(iliski.uuid),
        "alacakli": _kisi_adi(alacakli),
        "alacakli_kisi_id": alacakli.id,
        "borclu": _kisi_adi(borclu),
        "borclu_kisi_id": borclu.id,
        "sahip_kisi_id": sahip_id,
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


def kisi_borcu_ozetleri(session: Session) -> list[dict[str, object]]:
    """Acik kisi borclarini asil birim ve en son kanitli degerlemeyle dondurur."""

    sahip_id = sahip_kisi_id(session)
    iliskiler = session.scalars(
        select(KisiBorcIliskisi)
        .where(KisiBorcIliskisi.durum == "ACIK")
        .order_by(KisiBorcIliskisi.baslangic_tarihi, KisiBorcIliskisi.id)
    )
    return [_iliski_ozeti(session, iliski, sahip_id=sahip_id) for iliski in iliskiler]


def kisi_borcu_tumu(session: Session) -> list[dict[str, object]]:
    """Durumu ne olursa olsun (ACIK/KAPANDI/IPTAL/UYUSMAZLIK) tum kisi borclarini dondurur."""

    sahip_id = sahip_kisi_id(session)
    iliskiler = session.scalars(
        select(KisiBorcIliskisi).order_by(KisiBorcIliskisi.baslangic_tarihi, KisiBorcIliskisi.id)
    )
    return [_iliski_ozeti(session, iliski, sahip_id=sahip_id) for iliski in iliskiler]


def kisi_borcu_iliskisini_bul(session: Session, iliski_uuid: str) -> KisiBorcIliskisi:
    try:
        deger = UUID(iliski_uuid)
    except ValueError as exc:
        raise ValueError("Kisi borcu iliskisi kimligi gecersiz") from exc
    iliski = session.scalar(select(KisiBorcIliskisi).where(KisiBorcIliskisi.uuid == deger))
    if iliski is None:
        raise ValueError("Kisi borcu iliskisi bulunamadi")
    return iliski


def kisi_borcu_detayi(session: Session, iliski_uuid: str) -> dict[str, object]:
    """Bir kisi borcu iliskisinin ozeti ile tum kullandirim/odeme/degerleme kayitlarini dondurur."""

    iliski = kisi_borcu_iliskisini_bul(session, iliski_uuid)
    ozet = _iliski_ozeti(session, iliski, sahip_id=sahip_kisi_id(session))
    birimler = {row.id: row.kod for row in session.scalars(select(DegerBirimi))}
    kullandirimlar = session.scalars(
        select(KisiBorcKullandirimi)
        .where(KisiBorcKullandirimi.kisi_borc_iliskisi_id == iliski.id)
        .order_by(KisiBorcKullandirimi.kullandirim_tarihi, KisiBorcKullandirimi.id)
    )
    odemeler = session.scalars(
        select(KisiBorcOdemeOlayi)
        .where(KisiBorcOdemeOlayi.kisi_borc_iliskisi_id == iliski.id)
        .order_by(KisiBorcOdemeOlayi.odeme_tarihi, KisiBorcOdemeOlayi.id)
    )
    degerlemeler = session.scalars(
        select(KisiBorcDegerlemeGoruntusu)
        .where(KisiBorcDegerlemeGoruntusu.kisi_borc_iliskisi_id == iliski.id)
        .order_by(KisiBorcDegerlemeGoruntusu.degerleme_zamani, KisiBorcDegerlemeGoruntusu.id)
    )
    return {
        **ozet,
        "sozlesme_turu": iliski.sozlesme_turu,
        "planlanan_vade_tarihi": iliski.planlanan_vade_tarihi,
        "gercek_kapanis_tarihi": iliski.gercek_kapanis_tarihi,
        "faiz_turu": iliski.faiz_turu,
        "faiz_orani": iliski.faiz_orani,
        "aciklama": iliski.aciklama,
        "kullandirimlar": [
            {
                "uuid": str(x.uuid),
                "tur": x.kullandirim_turu,
                "tarih": x.kullandirim_tarihi,
                "miktar": x.miktar,
                "deger_birimi": birimler.get(x.deger_birimi_id),
                "tl_birim_kuru_fiyati": x.tl_birim_kuru_fiyati,
                "tl_karsiligi": x.tl_karsiligi,
                "kur_fiyat_zamani": x.kur_fiyat_zamani,
                "kur_fiyat_kaynagi": x.kur_fiyat_kaynagi,
                "aciklama": x.aciklama,
            }
            for x in kullandirimlar
        ],
        "odemeler": [
            {
                "uuid": str(x.uuid),
                "tarih": x.odeme_tarihi,
                "odenen_miktar": x.odenen_miktar,
                "odeme_deger_birimi": birimler.get(x.odeme_deger_birimi_id),
                "anapara_karsiligi_miktar": x.anapara_karsiligi_miktar,
                "anapara_deger_birimi": birimler.get(x.anapara_deger_birimi_id),
                "tl_birim_kuru_fiyati": x.tl_birim_kuru_fiyati,
                "tl_karsiligi": x.tl_karsiligi,
                "kur_fiyat_zamani": x.kur_fiyat_zamani,
                "kur_fiyat_kaynagi": x.kur_fiyat_kaynagi,
                "odeme_turu": x.odeme_turu,
                "mutabakat_durumu": x.mutabakat_durumu,
                "aciklama": x.aciklama,
            }
            for x in odemeler
        ],
        "degerlemeler": [
            {
                "degerleme_zamani": x.degerleme_zamani,
                "kalan_miktar": x.kalan_miktar,
                "deger_birimi": birimler.get(x.deger_birimi_id),
                "tl_birim_kuru_fiyati": x.tl_birim_kuru_fiyati,
                "tl_karsiligi": x.tl_karsiligi,
                "kur_fiyat_kaynagi": x.kur_fiyat_kaynagi,
            }
            for x in degerlemeler
        ],
    }
