import uuid
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from akilli_kasa.db.base import Base
from akilli_kasa.db.tipler import KIMLIK_TURU


class Kurum(Base):
    __tablename__ = "kurum"
    __table_args__ = (
        CheckConstraint("durum IN ('AKTIF', 'PASIF')", name="durum_gecerli"),
        CheckConstraint("length(ulke_kodu) = 2", name="ulke_kodu_gecerli"),
        CheckConstraint("satir_surumu >= 1", name="satir_surumu_pozitif"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(always=True), primary_key=True)
    ana_kurum_id: Mapped[int | None] = mapped_column(ForeignKey("kurum.id"))
    public_id: Mapped[uuid.UUID] = mapped_column(Uuid, default=uuid.uuid4, unique=True)
    kod: Mapped[str] = mapped_column(String(80), unique=True)
    unvan: Mapped[str] = mapped_column(String(255))
    kisa_ad: Mapped[str] = mapped_column(String(150))
    normalize_ad: Mapped[str] = mapped_column(String(255), index=True)
    kurum_turu: Mapped[str] = mapped_column(String(40))
    ulke_kodu: Mapped[str] = mapped_column(String(2), default="TR")
    swift_bic: Mapped[str | None] = mapped_column(String(11))
    durum: Mapped[str] = mapped_column(String(20), default="AKTIF")
    resmi_web_adresi: Mapped[str | None] = mapped_column(String(500))
    aciklama: Mapped[str | None] = mapped_column(Text)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_aktor_id: Mapped[int | None] = mapped_column(ForeignKey("aktor.id"))
    guncellenme_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    guncelleyen_aktor_id: Mapped[int | None] = mapped_column(ForeignKey("aktor.id"))
    satir_surumu: Mapped[int] = mapped_column(default=1)


class KurumBirimi(Base):
    __tablename__ = "kurum_birimi"
    __table_args__ = (
        UniqueConstraint("kurum_id", "kod"),
        CheckConstraint("durum IN ('AKTIF', 'PASIF')", name="durum_gecerli"),
        CheckConstraint("satir_surumu >= 1", name="satir_surumu_pozitif"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(always=True), primary_key=True)
    kurum_id: Mapped[int] = mapped_column(ForeignKey("kurum.id"), index=True)
    kod: Mapped[str] = mapped_column(String(50))
    ad: Mapped[str] = mapped_column(String(150))
    birim_turu: Mapped[str] = mapped_column(String(30))
    il: Mapped[str | None] = mapped_column(String(100))
    ilce: Mapped[str | None] = mapped_column(String(100))
    durum: Mapped[str] = mapped_column(String(20), default="AKTIF")
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_aktor_id: Mapped[int | None] = mapped_column(ForeignKey("aktor.id"))
    guncellenme_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    guncelleyen_aktor_id: Mapped[int | None] = mapped_column(ForeignKey("aktor.id"))
    satir_surumu: Mapped[int] = mapped_column(default=1)


class FinansalUrun(Base):
    __tablename__ = "finansal_urun"
    __table_args__ = (
        CheckConstraint(
            "urun_turu IN ('VADESIZ_HESAP', 'VADELI_HESAP', 'KART_HESABI', 'KREDI', "
            "'EK_HESAP', 'YATIRIM_HESABI', 'DIJITAL_CUZDAN', 'YAN_HAK_CUZDANI')",
            name="urun_turu_gecerli",
        ),
        CheckConstraint(
            "durum IN ('AKTIF', 'PASIF', 'KAPANACAK', 'KAPALI', 'BLOKELI')",
            name="durum_gecerli",
        ),
        CheckConstraint("length(para_birimi) = 3", name="para_birimi_gecerli"),
        CheckConstraint(
            "kapanis_tarihi IS NULL OR acilis_tarihi IS NULL OR kapanis_tarihi >= acilis_tarihi",
            name="tarih_araligi_gecerli",
        ),
        CheckConstraint("satir_surumu >= 1", name="satir_surumu_pozitif"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(always=True), primary_key=True)
    kurum_id: Mapped[int] = mapped_column(ForeignKey("kurum.id"), index=True)
    kurum_birimi_id: Mapped[int | None] = mapped_column(ForeignKey("kurum_birimi.id"))
    ust_finansal_urun_id: Mapped[int | None] = mapped_column(ForeignKey("finansal_urun.id"))
    public_id: Mapped[uuid.UUID] = mapped_column(Uuid, default=uuid.uuid4, unique=True)
    urun_kodu: Mapped[str | None] = mapped_column(String(100))
    urun_turu: Mapped[str] = mapped_column(String(30))
    durum: Mapped[str] = mapped_column(String(20), default="AKTIF")
    acilis_tarihi: Mapped[date | None] = mapped_column(Date)
    kapanis_tarihi: Mapped[date | None] = mapped_column(Date)
    para_birimi: Mapped[str] = mapped_column(String(3), default="TRY")
    ad: Mapped[str] = mapped_column(String(150))
    aciklama: Mapped[str | None] = mapped_column(Text)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_aktor_id: Mapped[int | None] = mapped_column(ForeignKey("aktor.id"))
    guncellenme_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    guncelleyen_aktor_id: Mapped[int | None] = mapped_column(ForeignKey("aktor.id"))
    satir_surumu: Mapped[int] = mapped_column(default=1)


class FinansalUrunSahibi(Base):
    __tablename__ = "finansal_urun_sahibi"
    __table_args__ = (
        CheckConstraint(
            "rol IN ('SAHIP', 'ORTAK_SAHIP', 'KART_HAMILI', 'YETKILI')", name="rol_gecerli"
        ),
        CheckConstraint(
            "bitis_tarihi IS NULL OR bitis_tarihi >= baslangic_tarihi",
            name="tarih_araligi_gecerli",
        ),
    )

    finansal_urun_id: Mapped[int] = mapped_column(
        ForeignKey("finansal_urun.id", ondelete="CASCADE"), primary_key=True
    )
    kisi_id: Mapped[int] = mapped_column(ForeignKey("kisi.id"), primary_key=True)
    rol: Mapped[str] = mapped_column(String(30), primary_key=True)
    baslangic_tarihi: Mapped[date] = mapped_column(Date, primary_key=True)
    bitis_tarihi: Mapped[date | None] = mapped_column(Date)
    birincil: Mapped[bool] = mapped_column(default=False)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_aktor_id: Mapped[int | None] = mapped_column(ForeignKey("aktor.id"))


class FinansalUrunReferansi(Base):
    __tablename__ = "finansal_urun_referansi"
    __table_args__ = (
        CheckConstraint(
            "referans_turu IN ('IBAN', 'HESAP_NO', 'KART_NO', 'KREDI_NO', 'MUSTERI_NO', "
            "'HARICI_KOD')",
            name="referans_turu_gecerli",
        ),
        CheckConstraint("durum IN ('AKTIF', 'PASIF')", name="durum_gecerli"),
        CheckConstraint("length(normalize_hash) = 64", name="normalize_hash_gecerli"),
        CheckConstraint(
            "gecerlilik_bitis_tarihi IS NULL OR gecerlilik_baslangic_tarihi IS NULL OR "
            "gecerlilik_bitis_tarihi >= gecerlilik_baslangic_tarihi",
            name="tarih_araligi_gecerli",
        ),
        Index(
            "ix_finansal_urun_referansi_cozumleme",
            "kurum_id",
            "referans_turu",
            "normalize_hash",
            unique=True,
            sqlite_where=text("durum = 'AKTIF'"),
            postgresql_where=text("durum = 'AKTIF'"),
        ),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(always=True), primary_key=True)
    finansal_urun_id: Mapped[int] = mapped_column(ForeignKey("finansal_urun.id"), index=True)
    kurum_id: Mapped[int] = mapped_column(ForeignKey("kurum.id"))
    referans_turu: Mapped[str] = mapped_column(String(20))
    kaynak_sistem: Mapped[str] = mapped_column(String(80))
    maskeli_deger: Mapped[str] = mapped_column(String(255))
    son_dort: Mapped[str | None] = mapped_column(String(4))
    normalize_hash: Mapped[str] = mapped_column(String(64))
    durum: Mapped[str] = mapped_column(String(20), default="AKTIF")
    gecerlilik_baslangic_tarihi: Mapped[date | None] = mapped_column(Date)
    gecerlilik_bitis_tarihi: Mapped[date | None] = mapped_column(Date)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_aktor_id: Mapped[int | None] = mapped_column(ForeignKey("aktor.id"))
