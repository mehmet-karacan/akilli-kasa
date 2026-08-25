"""Kisi borcu iliskisi, kullandirim, odeme ve degerleme yazma kurallari."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from akilli_kasa.kimlik.models import Kisi
from akilli_kasa.kisi_borcu.models import (
    DegerBirimi,
    KisiBorcDegerlemeGoruntusu,
    KisiBorcIliskisi,
    KisiBorcKullandirimi,
    KisiBorcOdemeOlayi,
)
from akilli_kasa.kisi_borcu.service import (
    kalan_miktar_hesapla,
    kisi_borcu_detayi,
    kisi_borcu_iliskisini_bul,
    sahip_kisi_id,
)

DURUM_DEGERLERI = frozenset({"ACIK", "KAPANDI", "IPTAL", "UYUSMAZLIK"})
FAIZ_TURLERI = frozenset({"FAIZSIZ", "SABIT", "DEGISKEN"})
ODEME_TURLERI = frozenset({"NORMAL", "KISMI", "NIHAI", "TERS_KAYIT"})


def kisiler_listele(session: Session) -> list[dict[str, object]]:
    """Borc iliskisi kurulurken secilebilecek mevcut kisileri dondurur.

    Yeni kisi bu ekrandan eklenemez: kisi kataloguna yalniz admin script yazabilir.
    """

    sahip_id = sahip_kisi_id(session)
    kisiler = session.scalars(select(Kisi).order_by(Kisi.soyad, Kisi.ad))
    return [
        {
            "id": kisi.id,
            "uuid": str(kisi.uuid),
            "ad_soyad": " ".join(p for p in (kisi.ad, kisi.ikinci_ad, kisi.soyad) if p),
            "sahibi_mi": kisi.id == sahip_id,
        }
        for kisi in kisiler
    ]


def _deger_birimini_bul(session: Session, kod: str) -> DegerBirimi:
    birim = session.scalar(select(DegerBirimi).where(DegerBirimi.kod == kod.strip().upper()))
    if birim is None or not birim.aktif_mi:
        raise ValueError("Gecerli bir deger birimi seciniz")
    return birim


def _kisiyi_bul(session: Session, kisi_id: int) -> Kisi:
    kisi = session.get(Kisi, kisi_id)
    if kisi is None:
        raise ValueError("Kisi bulunamadi")
    return kisi


def _kur_alanlarini_dogrula(
    tl_birim_kuru_fiyati: Decimal | None,
    tl_karsiligi: Decimal | None,
    kur_fiyat_zamani: datetime | None,
    kur_fiyat_kaynagi: str | None,
) -> None:
    alanlar = (tl_birim_kuru_fiyati, tl_karsiligi, kur_fiyat_zamani, kur_fiyat_kaynagi)
    doluluk = [alan is not None for alan in alanlar]
    if any(doluluk) and not all(doluluk):
        raise ValueError(
            "Kur bilgisi girildiyse kur, TL karsiligi, kur zamani ve kur kaynagi birlikte "
            "verilmelidir"
        )
    if tl_birim_kuru_fiyati is not None and tl_birim_kuru_fiyati <= 0:
        raise ValueError("Kur pozitif olmalidir")
    if tl_karsiligi is not None and tl_karsiligi < 0:
        raise ValueError("TL karsiligi negatif olamaz")


def kisi_borcu_iliskisi_olustur(
    session: Session,
    *,
    alacakli_kisi_id: int,
    borclu_kisi_id: int,
    deger_birimi_kod: str,
    baslangic_tarihi: date,
    ilk_miktar: Decimal,
    aciklama: str,
    olusturan_kullanici_id: int,
    faiz_turu: str = "FAIZSIZ",
    sozlesme_turu: str = "DIJITAL_KAYIT",
    tl_birim_kuru_fiyati: Decimal | None = None,
    tl_karsiligi: Decimal | None = None,
    kur_fiyat_zamani: datetime | None = None,
    kur_fiyat_kaynagi: str | None = None,
) -> dict[str, object]:
    if alacakli_kisi_id == borclu_kisi_id:
        raise ValueError("Alacakli ve borclu farkli kisiler olmalidir")
    if ilk_miktar <= 0:
        raise ValueError("Ilk tutar pozitif olmalidir")
    if faiz_turu not in FAIZ_TURLERI:
        raise ValueError("Faiz turu gecersiz")
    aciklama = aciklama.strip()
    if not aciklama:
        raise ValueError("Aciklama bos olamaz")
    _kur_alanlarini_dogrula(tl_birim_kuru_fiyati, tl_karsiligi, kur_fiyat_zamani, kur_fiyat_kaynagi)

    alacakli = _kisiyi_bul(session, alacakli_kisi_id)
    borclu = _kisiyi_bul(session, borclu_kisi_id)
    birim = _deger_birimini_bul(session, deger_birimi_kod)

    iliski = KisiBorcIliskisi(
        alacakli_kisi_id=alacakli.id,
        borclu_kisi_id=borclu.id,
        deger_birimi_id=birim.id,
        sozlesme_turu=sozlesme_turu,
        durum="ACIK",
        baslangic_tarihi=baslangic_tarihi,
        faiz_turu=faiz_turu,
        aciklama=aciklama,
        olusturan_kullanici_id=olusturan_kullanici_id,
        versiyon_no=1,
    )
    session.add(iliski)
    session.flush()

    session.add(
        KisiBorcKullandirimi(
            kisi_borc_iliskisi_id=iliski.id,
            kullandirim_turu="ILK",
            kullandirim_tarihi=baslangic_tarihi,
            miktar=ilk_miktar,
            deger_birimi_id=birim.id,
            tl_birim_kuru_fiyati=tl_birim_kuru_fiyati,
            tl_karsiligi=tl_karsiligi,
            kur_fiyat_zamani=kur_fiyat_zamani,
            kur_fiyat_kaynagi=kur_fiyat_kaynagi,
            aciklama=None,
            olusturan_kullanici_id=olusturan_kullanici_id,
        )
    )
    session.flush()
    return kisi_borcu_detayi(session, str(iliski.uuid))


def kisi_borcu_kullandirim_ekle(
    session: Session,
    *,
    iliski_uuid: str,
    tarih: date,
    miktar: Decimal,
    olusturan_kullanici_id: int,
    aciklama: str | None = None,
    tl_birim_kuru_fiyati: Decimal | None = None,
    tl_karsiligi: Decimal | None = None,
    kur_fiyat_zamani: datetime | None = None,
    kur_fiyat_kaynagi: str | None = None,
) -> dict[str, object]:
    if miktar <= 0:
        raise ValueError("Tutar pozitif olmalidir")
    _kur_alanlarini_dogrula(tl_birim_kuru_fiyati, tl_karsiligi, kur_fiyat_zamani, kur_fiyat_kaynagi)
    iliski = kisi_borcu_iliskisini_bul(session, iliski_uuid)
    if iliski.durum != "ACIK":
        raise ValueError("Sadece acik borc iliskisine kullandirim eklenebilir")

    session.add(
        KisiBorcKullandirimi(
            kisi_borc_iliskisi_id=iliski.id,
            kullandirim_turu="EK",
            kullandirim_tarihi=tarih,
            miktar=miktar,
            deger_birimi_id=iliski.deger_birimi_id,
            tl_birim_kuru_fiyati=tl_birim_kuru_fiyati,
            tl_karsiligi=tl_karsiligi,
            kur_fiyat_zamani=kur_fiyat_zamani,
            kur_fiyat_kaynagi=kur_fiyat_kaynagi,
            aciklama=(aciklama or "").strip() or None,
            olusturan_kullanici_id=olusturan_kullanici_id,
        )
    )
    session.flush()
    return kisi_borcu_detayi(session, iliski_uuid)


def kisi_borcu_odeme_ekle(
    session: Session,
    *,
    iliski_uuid: str,
    tarih: date,
    odenen_miktar: Decimal,
    odeme_deger_birimi_kod: str,
    anapara_karsiligi_miktar: Decimal,
    olusturan_kullanici_id: int,
    odeme_turu: str = "KISMI",
    aciklama: str | None = None,
    tl_birim_kuru_fiyati: Decimal | None = None,
    tl_karsiligi: Decimal | None = None,
    kur_fiyat_zamani: datetime | None = None,
    kur_fiyat_kaynagi: str | None = None,
) -> dict[str, object]:
    if odenen_miktar <= 0:
        raise ValueError("Odenen tutar pozitif olmalidir")
    if anapara_karsiligi_miktar <= 0:
        raise ValueError("Anapara karsiligi pozitif olmalidir")
    if odeme_turu not in ODEME_TURLERI:
        raise ValueError("Odeme turu gecersiz")
    _kur_alanlarini_dogrula(tl_birim_kuru_fiyati, tl_karsiligi, kur_fiyat_zamani, kur_fiyat_kaynagi)
    iliski = kisi_borcu_iliskisini_bul(session, iliski_uuid)
    if iliski.durum != "ACIK":
        raise ValueError("Sadece acik borc iliskisine odeme eklenebilir")
    odeme_birimi = _deger_birimini_bul(session, odeme_deger_birimi_kod)

    session.add(
        KisiBorcOdemeOlayi(
            kisi_borc_iliskisi_id=iliski.id,
            odeme_tarihi=tarih,
            odenen_miktar=odenen_miktar,
            odeme_deger_birimi_id=odeme_birimi.id,
            anapara_karsiligi_miktar=anapara_karsiligi_miktar,
            anapara_deger_birimi_id=iliski.deger_birimi_id,
            tl_birim_kuru_fiyati=tl_birim_kuru_fiyati,
            tl_karsiligi=tl_karsiligi,
            kur_fiyat_zamani=kur_fiyat_zamani,
            kur_fiyat_kaynagi=kur_fiyat_kaynagi,
            odeme_turu=odeme_turu,
            mutabakat_durumu="ONAYLANDI",
            aciklama=(aciklama or "").strip() or None,
            olusturan_kullanici_id=olusturan_kullanici_id,
        )
    )
    session.flush()
    return kisi_borcu_detayi(session, iliski_uuid)


def kisi_borcu_degerleme_ekle(
    session: Session,
    *,
    iliski_uuid: str,
    tl_birim_kuru_fiyati: Decimal,
    kur_fiyat_kaynagi: str,
    olusturan_kullanici_id: int,
    degerleme_zamani: datetime | None = None,
) -> dict[str, object]:
    if tl_birim_kuru_fiyati <= 0:
        raise ValueError("Kur pozitif olmalidir")
    kaynak = kur_fiyat_kaynagi.strip()
    if not kaynak:
        raise ValueError("Kur kaynagi bos olamaz")
    iliski = kisi_borcu_iliskisini_bul(session, iliski_uuid)
    kalan = kalan_miktar_hesapla(session, iliski.id)
    tl_karsiligi = (kalan * tl_birim_kuru_fiyati).quantize(Decimal("0.01"))

    session.add(
        KisiBorcDegerlemeGoruntusu(
            kisi_borc_iliskisi_id=iliski.id,
            degerleme_zamani=degerleme_zamani or datetime.now().astimezone(),
            kalan_miktar=kalan,
            deger_birimi_id=iliski.deger_birimi_id,
            tl_birim_kuru_fiyati=tl_birim_kuru_fiyati,
            tl_karsiligi=tl_karsiligi,
            kur_fiyat_kaynagi=kaynak,
            olusturan_kullanici_id=olusturan_kullanici_id,
        )
    )
    session.flush()
    return kisi_borcu_detayi(session, iliski_uuid)


def kisi_borcu_durumunu_guncelle(
    session: Session,
    *,
    iliski_uuid: str,
    durum: str,
    olusturan_kullanici_id: int,
    gercek_kapanis_tarihi: date | None = None,
    aciklama: str | None = None,
) -> dict[str, object]:
    durum = durum.strip().upper()
    if durum not in DURUM_DEGERLERI:
        raise ValueError("Durum gecersiz")
    if durum == "KAPANDI" and gercek_kapanis_tarihi is None:
        raise ValueError("Kapanis icin gercek kapanis tarihi zorunludur")
    iliski = kisi_borcu_iliskisini_bul(session, iliski_uuid)

    iliski.durum = durum
    iliski.gercek_kapanis_tarihi = gercek_kapanis_tarihi if durum == "KAPANDI" else None
    if aciklama is not None:
        temiz = aciklama.strip()
        if temiz:
            iliski.aciklama = temiz
    iliski.guncelleyen_kullanici_id = olusturan_kullanici_id
    iliski.guncellenme_zamani = datetime.now().astimezone()
    iliski.versiyon_no += 1
    session.flush()
    return kisi_borcu_detayi(session, iliski_uuid)
