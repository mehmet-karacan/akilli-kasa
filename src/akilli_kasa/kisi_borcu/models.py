import uuid as uuid_lib
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from akilli_kasa.db.base import Base
from akilli_kasa.db.tipler import KIMLIK_TURU


class DegerBirimi(Base):
    __tablename__ = "deger_birimi"
    __table_args__ = (
        CheckConstraint("tur IN ('PARA', 'ALTIN')", name="tur_gecerli"),
        CheckConstraint("ondalik_hassasiyeti BETWEEN 0 AND 8", name="hassasiyet_gecerli"),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kod: Mapped[str] = mapped_column(String(20), unique=True)
    tur: Mapped[str] = mapped_column(String(20))
    ad: Mapped[str] = mapped_column(String(100))
    olcu_birimi: Mapped[str] = mapped_column(String(30))
    ondalik_hassasiyeti: Mapped[int] = mapped_column(Integer)
    aktif_mi: Mapped[bool] = mapped_column(default=True)
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))
    guncellenme_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    guncelleyen_kullanici_id: Mapped[int | None] = mapped_column(ForeignKey("kullanici.id"))
    versiyon_no: Mapped[int] = mapped_column(default=1)


class KisiBorcIliskisi(Base):
    __tablename__ = "kisi_borc_iliskisi"
    __table_args__ = (
        CheckConstraint("alacakli_kisi_id <> borclu_kisi_id", name="taraflar_farkli"),
        CheckConstraint(
            "sozlesme_turu IN ('SOZLU', 'YAZILI', 'DIJITAL_KAYIT')",
            name="sozlesme_turu_gecerli",
        ),
        CheckConstraint(
            "durum IN ('ACIK', 'KAPANDI', 'IPTAL', 'UYUSMAZLIK')", name="durum_gecerli"
        ),
        CheckConstraint(
            "faiz_turu IS NULL OR faiz_turu IN ('FAIZSIZ', 'SABIT', 'DEGISKEN')",
            name="faiz_turu_gecerli",
        ),
        CheckConstraint(
            "planlanan_vade_tarihi IS NULL OR planlanan_vade_tarihi >= baslangic_tarihi",
            name="vade_gecerli",
        ),
        CheckConstraint(
            "gercek_kapanis_tarihi IS NULL OR gercek_kapanis_tarihi >= baslangic_tarihi",
            name="kapanis_gecerli",
        ),
        CheckConstraint(
            "(durum = 'KAPANDI' AND gercek_kapanis_tarihi IS NOT NULL) OR durum <> 'KAPANDI'",
            name="kapali_durum_gecerli",
        ),
        CheckConstraint("faiz_orani IS NULL OR faiz_orani >= 0", name="faiz_orani_gecerli"),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    alacakli_kisi_id: Mapped[int] = mapped_column(ForeignKey("kisi.id"), index=True)
    borclu_kisi_id: Mapped[int] = mapped_column(ForeignKey("kisi.id"), index=True)
    deger_birimi_id: Mapped[int] = mapped_column(ForeignKey("deger_birimi.id"), index=True)
    sozlesme_turu: Mapped[str] = mapped_column(String(20))
    durum: Mapped[str] = mapped_column(String(20))
    baslangic_tarihi: Mapped[date] = mapped_column(Date)
    planlanan_vade_tarihi: Mapped[date | None] = mapped_column(Date)
    gercek_kapanis_tarihi: Mapped[date | None] = mapped_column(Date)
    faiz_turu: Mapped[str | None] = mapped_column(String(20))
    faiz_orani: Mapped[Decimal | None] = mapped_column(Numeric(12, 8))
    aciklama: Mapped[str | None] = mapped_column(Text)
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))
    guncellenme_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    guncelleyen_kullanici_id: Mapped[int | None] = mapped_column(ForeignKey("kullanici.id"))
    versiyon_no: Mapped[int] = mapped_column(default=1)


class KisiBorcKullandirimi(Base):
    __tablename__ = "kisi_borc_kullandirimi"
    __table_args__ = (
        CheckConstraint("kullandirim_turu IN ('ILK', 'EK')", name="tur_gecerli"),
        CheckConstraint("miktar > 0", name="miktar_pozitif"),
        CheckConstraint(
            "(tl_birim_kuru_fiyati IS NULL AND tl_karsiligi IS NULL AND "
            "kur_fiyat_zamani IS NULL AND kur_fiyat_kaynagi IS NULL) OR "
            "(tl_birim_kuru_fiyati > 0 AND tl_karsiligi >= 0 AND "
            "kur_fiyat_zamani IS NOT NULL AND kur_fiyat_kaynagi IS NOT NULL)",
            name="degerleme_butunlugu",
        ),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kisi_borc_iliskisi_id: Mapped[int] = mapped_column(
        ForeignKey("kisi_borc_iliskisi.id"), index=True
    )
    islem_id: Mapped[int | None] = mapped_column(ForeignKey("islem.id"), index=True)
    kaynak_dosya_id: Mapped[int | None] = mapped_column(ForeignKey("kaynak_dosya.id"))
    kullandirim_turu: Mapped[str] = mapped_column(String(20))
    kullandirim_tarihi: Mapped[date] = mapped_column(Date, index=True)
    miktar: Mapped[Decimal] = mapped_column(Numeric(24, 8))
    deger_birimi_id: Mapped[int] = mapped_column(ForeignKey("deger_birimi.id"))
    tl_birim_kuru_fiyati: Mapped[Decimal | None] = mapped_column(Numeric(24, 10))
    tl_karsiligi: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    kur_fiyat_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    kur_fiyat_kaynagi: Mapped[str | None] = mapped_column(String(100))
    aciklama: Mapped[str | None] = mapped_column(Text)
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


class KisiBorcOdemeOlayi(Base):
    __tablename__ = "kisi_borc_odeme_olayi"
    __table_args__ = (
        CheckConstraint("odenen_miktar > 0", name="odenen_miktar_pozitif"),
        CheckConstraint("anapara_karsiligi_miktar > 0", name="anapara_miktari_pozitif"),
        CheckConstraint(
            "odeme_turu IN ('NORMAL', 'KISMI', 'NIHAI', 'TERS_KAYIT')",
            name="odeme_turu_gecerli",
        ),
        CheckConstraint(
            "mutabakat_durumu IN ('BEKLIYOR', 'ONAYLANDI', 'REDDEDILDI')",
            name="mutabakat_durumu_gecerli",
        ),
        CheckConstraint(
            "(tl_birim_kuru_fiyati IS NULL AND tl_karsiligi IS NULL AND "
            "kur_fiyat_zamani IS NULL AND kur_fiyat_kaynagi IS NULL) OR "
            "(tl_birim_kuru_fiyati > 0 AND tl_karsiligi >= 0 AND "
            "kur_fiyat_zamani IS NOT NULL AND kur_fiyat_kaynagi IS NOT NULL)",
            name="degerleme_butunlugu",
        ),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kisi_borc_iliskisi_id: Mapped[int] = mapped_column(
        ForeignKey("kisi_borc_iliskisi.id"), index=True
    )
    islem_id: Mapped[int | None] = mapped_column(ForeignKey("islem.id"), index=True)
    kaynak_dosya_id: Mapped[int | None] = mapped_column(ForeignKey("kaynak_dosya.id"))
    odeme_tarihi: Mapped[date] = mapped_column(Date, index=True)
    odenen_miktar: Mapped[Decimal] = mapped_column(Numeric(24, 8))
    odeme_deger_birimi_id: Mapped[int] = mapped_column(ForeignKey("deger_birimi.id"))
    anapara_karsiligi_miktar: Mapped[Decimal] = mapped_column(Numeric(24, 8))
    anapara_deger_birimi_id: Mapped[int] = mapped_column(ForeignKey("deger_birimi.id"))
    tl_birim_kuru_fiyati: Mapped[Decimal | None] = mapped_column(Numeric(24, 10))
    tl_karsiligi: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    kur_fiyat_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    kur_fiyat_kaynagi: Mapped[str | None] = mapped_column(String(100))
    odeme_turu: Mapped[str] = mapped_column(String(20))
    mutabakat_durumu: Mapped[str] = mapped_column(String(20))
    aciklama: Mapped[str | None] = mapped_column(Text)
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


class KisiBorcDegerlemeGoruntusu(Base):
    __tablename__ = "kisi_borc_degerleme_goruntusu"
    __table_args__ = (
        UniqueConstraint(
            "kisi_borc_iliskisi_id",
            "degerleme_zamani",
            "kur_fiyat_kaynagi",
            name="uq_kisi_borc_degerleme_kaynak",
        ),
        CheckConstraint("kalan_miktar >= 0", name="kalan_miktar_gecerli"),
        CheckConstraint("tl_birim_kuru_fiyati > 0", name="kur_fiyat_pozitif"),
        CheckConstraint("tl_karsiligi >= 0", name="tl_karsiligi_gecerli"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kisi_borc_iliskisi_id: Mapped[int] = mapped_column(
        ForeignKey("kisi_borc_iliskisi.id"), index=True
    )
    kaynak_dosya_id: Mapped[int | None] = mapped_column(ForeignKey("kaynak_dosya.id"))
    degerleme_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    kalan_miktar: Mapped[Decimal] = mapped_column(Numeric(24, 8))
    deger_birimi_id: Mapped[int] = mapped_column(ForeignKey("deger_birimi.id"))
    tl_birim_kuru_fiyati: Mapped[Decimal] = mapped_column(Numeric(24, 10))
    tl_karsiligi: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    kur_fiyat_kaynagi: Mapped[str] = mapped_column(String(100))
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


Index(
    "ix_kisi_borc_iliskisi_taraf_durum",
    KisiBorcIliskisi.alacakli_kisi_id,
    KisiBorcIliskisi.borclu_kisi_id,
    KisiBorcIliskisi.durum,
)
