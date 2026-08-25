"""D8 - Kisiler arasi borc.

Legacy `borc_kalemi` tek satirlik kaydi V2'de OLAY TABANLI modele ayrisir:
iliski basligi, kullandirim olayi, odeme olayi ve degerleme goruntusu.

Kalan borc hicbir kolonda saklanmaz; onayli odemelerden turetilir (I-B2).
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Identity,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from akilli_kasa.v2.temel import (
    Base,
    OlusturmaAuditMixin,
    Pii,
    TamAuditMixin,
    YasamDongusu,
    pii,
    tablo,
)
from akilli_kasa.v2.tipler import KIMLIK, ORAN, PARA, PARA_BIRIMI, TARIH, ZAMAN


class DegerBirimi(Base, TamAuditMixin):
    """TL disi deger birimi katalogu (altin, doviz, gram vb.)."""

    __tablename__ = "deger_birimi"
    __table_args__ = (
        CheckConstraint("trim(birim_kodu) <> ''", name="birim_kodu_bos_degil"),
        CheckConstraint("birim_kodu = upper(birim_kodu)", name="birim_kodu_buyuk_harf"),
        CheckConstraint(
            "birim_turu IN ('PARA', 'KIYMETLI_MADEN', 'DIGER')", name="birim_turu_gecerli"
        ),
        CheckConstraint("ondalik_basamak BETWEEN 0 AND 8", name="ondalik_basamak_gecerli"),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.KATALOG, "TL disi deger birimi katalogu"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    birim_kodu: Mapped[str] = mapped_column(String(20), unique=True, info=pii(Pii.P0))
    ad: Mapped[str] = mapped_column(String(100), info=pii(Pii.P0))
    birim_turu: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    ondalik_basamak: Mapped[int] = mapped_column(default=2, info=pii(Pii.P0))


class KisiBorcIliskisi(Base, TamAuditMixin):
    """Alacakli-borclu ikilisi arasindaki borc basligi."""

    __tablename__ = "kisi_borc_iliskisi"
    __table_args__ = (
        CheckConstraint("alacakli_kisi_id <> borclu_kisi_id", name="taraflar_farkli"),
        CheckConstraint("durum IN ('ACIK', 'KAPANDI', 'SILINDI', 'IPTAL')", name="durum_gecerli"),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.DURUM_GECISLI, "Kisiler arasi borc iliskisi basligi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    alacakli_kisi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kisi.id"), index=True, info=pii(Pii.P2)
    )
    borclu_kisi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kisi.id"), index=True, info=pii(Pii.P2)
    )
    deger_birimi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("deger_birimi.id"), info=pii(Pii.P0)
    )
    durum: Mapped[str] = mapped_column(String(20), default="ACIK", info=pii(Pii.P0))
    baslangic_tarihi: Mapped[date] = mapped_column(TARIH, info=pii(Pii.P2))
    aciklama: Mapped[str | None] = mapped_column(Text, info=pii(Pii.P2))


class KisiBorcKullandirimi(Base, OlusturmaAuditMixin):
    """Borcun verildigi olay.

    `kur x asil_miktar ~= try_karsiligi` kimligi validator tarafindan
    dogrulanir (I-B1). Gecersiz tarih TAHMIN EDILMEZ (I-B3).
    """

    __tablename__ = "kisi_borc_kullandirimi"
    __table_args__ = (
        CheckConstraint("asil_miktar > 0", name="asil_miktar_pozitif"),
        CheckConstraint("try_karsiligi > 0", name="try_karsiligi_pozitif"),
        CheckConstraint("kur > 0", name="kur_pozitif"),
        tablo(YasamDongusu.IMMUTABLE, "Borcun verildigi olay"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kisi_borc_iliskisi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kisi_borc_iliskisi.id"), index=True, info=pii(Pii.P0)
    )
    kaynak_kayit_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kaynak_kayit.id"), info=pii(Pii.P0)
    )
    olay_tarihi: Mapped[date] = mapped_column(TARIH, index=True, info=pii(Pii.P2))
    asil_miktar: Mapped[Decimal] = mapped_column(ORAN, info=pii(Pii.P2))
    kur: Mapped[Decimal] = mapped_column(ORAN, info=pii(Pii.P2))
    try_karsiligi: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))
    aciklama: Mapped[str | None] = mapped_column(Text, info=pii(Pii.P2))


class KisiBorcOdemeOlayi(Base, OlusturmaAuditMixin):
    """Geri odeme olayi.

    `anapara_karsiligi` ve `deger_farki` AYRI tutulur; deger farki kalan
    borcu AZALTMAZ (veri modeli bolum 10).
    """

    __tablename__ = "kisi_borc_odeme_olayi"
    __table_args__ = (
        CheckConstraint("asil_miktar > 0", name="asil_miktar_pozitif"),
        CheckConstraint("anapara_karsiligi >= 0", name="anapara_karsiligi_negatif_degil"),
        CheckConstraint("kur > 0", name="kur_pozitif"),
        CheckConstraint(
            "onay_durumu IN ('BEKLIYOR', 'ONAYLANDI', 'REDDEDILDI')", name="onay_durumu_gecerli"
        ),
        tablo(YasamDongusu.IMMUTABLE, "Kisi borcu geri odeme olayi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kisi_borc_iliskisi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kisi_borc_iliskisi.id"), index=True, info=pii(Pii.P0)
    )
    kaynak_kayit_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kaynak_kayit.id"), info=pii(Pii.P0)
    )
    islem_id: Mapped[int | None] = mapped_column(KIMLIK, ForeignKey("islem.id"), info=pii(Pii.P0))
    olay_tarihi: Mapped[date] = mapped_column(TARIH, index=True, info=pii(Pii.P2))
    asil_miktar: Mapped[Decimal] = mapped_column(ORAN, info=pii(Pii.P2))
    kur: Mapped[Decimal] = mapped_column(ORAN, info=pii(Pii.P2))
    try_karsiligi: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))
    anapara_karsiligi: Mapped[Decimal] = mapped_column(ORAN, info=pii(Pii.P2))
    deger_farki: Mapped[Decimal | None] = mapped_column(PARA, info=pii(Pii.P2))
    onay_durumu: Mapped[str] = mapped_column(String(20), default="BEKLIYOR", info=pii(Pii.P0))


class KisiBorcDegerlemeGoruntusu(Base, OlusturmaAuditMixin):
    """Belirli anda TL karsiligi goruntusu. Islem URETMEZ."""

    __tablename__ = "kisi_borc_degerleme_goruntusu"
    __table_args__ = (
        UniqueConstraint(
            "kisi_borc_iliskisi_id",
            "gozlem_zamani",
            "kaynak_sistemi",
            name="uq_kisi_borc_degerleme_kaniti",
        ),
        CheckConstraint("kur > 0", name="kur_pozitif"),
        CheckConstraint("kalan_asil_miktar >= 0", name="kalan_negatif_degil"),
        tablo(YasamDongusu.APPEND_ONLY, "Kisi borcunun TL karsiligi goruntusu"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kisi_borc_iliskisi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kisi_borc_iliskisi.id"), index=True, info=pii(Pii.P0)
    )
    kaynak_kayit_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kaynak_kayit.id"), info=pii(Pii.P0)
    )
    gozlem_zamani: Mapped[datetime] = mapped_column(ZAMAN, info=pii(Pii.P0))
    kaynak_sistemi: Mapped[str] = mapped_column(String(50), info=pii(Pii.P0))
    kalan_asil_miktar: Mapped[Decimal] = mapped_column(ORAN, info=pii(Pii.P2))
    kur: Mapped[Decimal] = mapped_column(ORAN, info=pii(Pii.P2))
    kalan_try_karsiligi: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))


Index(
    "ix_kisi_borc_iliskisi_taraflar",
    KisiBorcIliskisi.alacakli_kisi_id,
    KisiBorcIliskisi.borclu_kisi_id,
    KisiBorcIliskisi.durum,
)
Index("ix_kisi_borc_odeme_onay", KisiBorcOdemeOlayi.onay_durumu, KisiBorcOdemeOlayi.olay_tarihi)
