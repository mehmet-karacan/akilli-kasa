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


class BankaHesabi(Base):
    __tablename__ = "banka_hesabi"
    __table_args__ = (
        CheckConstraint(
            "hesap_turu IN ('VADESIZ', 'VADELI', 'MAAS', 'BIRIKIM', 'DIGER')",
            name="hesap_turu_gecerli",
        ),
        CheckConstraint(
            "hesap_numarasi_sonu IS NULL OR length(hesap_numarasi_sonu)=4",
            name="hesap_sonu_gecerli",
        ),
        CheckConstraint("iban_sonu IS NULL OR length(iban_sonu)=4", name="iban_sonu_gecerli"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    finansal_urun_id: Mapped[int] = mapped_column(ForeignKey("finansal_urun.id"), unique=True)
    hesap_turu: Mapped[str] = mapped_column(String(20))
    hesap_numarasi_sonu: Mapped[str | None] = mapped_column(String(4))
    iban_sonu: Mapped[str | None] = mapped_column(String(4))
    sube_kodu: Mapped[str | None] = mapped_column(String(20))
    acilis_amaci: Mapped[str | None] = mapped_column(String(50))
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


Index("ix_banka_hesabi_olusturan", BankaHesabi.olusturan_kullanici_id)


class EkHesap(Base):
    __tablename__ = "ek_hesap"
    __table_args__ = (
        CheckConstraint("durum IN ('AKTIF', 'KAPALI')", name="durum_gecerli"),
        CheckConstraint(
            "kullandirim_faiz_orani IS NULL OR kullandirim_faiz_orani >= 0",
            name="faiz_orani_gecerli",
        ),
        CheckConstraint(
            "bitis_tarihi IS NULL OR baslangic_tarihi IS NULL OR bitis_tarihi>=baslangic_tarihi",
            name="tarih_araligi_gecerli",
        ),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    finansal_urun_id: Mapped[int] = mapped_column(ForeignKey("finansal_urun.id"), unique=True)
    bagli_banka_hesabi_id: Mapped[int] = mapped_column(ForeignKey("banka_hesabi.id"), index=True)
    sozlesme_referansi: Mapped[str | None] = mapped_column(String(80))
    kullandirim_faiz_orani: Mapped[Decimal | None] = mapped_column(Numeric(8, 4))
    baslangic_tarihi: Mapped[date | None] = mapped_column(Date)
    bitis_tarihi: Mapped[date | None] = mapped_column(Date)
    durum: Mapped[str] = mapped_column(String(20))
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


Index("ix_ek_hesap_olusturan", EkHesap.olusturan_kullanici_id)


class EkHesapDurumGoruntusu(Base):
    __tablename__ = "ek_hesap_durum_goruntusu"
    __table_args__ = (
        UniqueConstraint(
            "ek_hesap_id", "durum_zamani", "kaynak_sistemi", name="uq_ek_hesap_durum_kaniti"
        ),
        CheckConstraint(
            "(limit_tutari IS NULL OR limit_tutari>=0) AND "
            "(kullanilan_borc IS NULL OR kullanilan_borc>=0) AND "
            "(kalan_limit IS NULL OR kalan_limit>=0)",
            name="tutarlar_negatif_degil",
        ),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    ek_hesap_id: Mapped[int] = mapped_column(ForeignKey("ek_hesap.id"), index=True)
    durum_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    limit_tutari: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    kullanilan_borc: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    kalan_limit: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    para_birimi: Mapped[str] = mapped_column(String(3))
    kaynak_sistemi: Mapped[str] = mapped_column(String(50))
    aciklama: Mapped[str | None] = mapped_column(Text)
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


Index(
    "ix_ek_hesap_durum_zamani",
    EkHesapDurumGoruntusu.ek_hesap_id,
    EkHesapDurumGoruntusu.durum_zamani,
)
Index("ix_ek_hesap_durum_olusturan", EkHesapDurumGoruntusu.olusturan_kullanici_id)


class KartHesabi(Base):
    __tablename__ = "kart_hesabi"
    __table_args__ = (
        CheckConstraint(
            "hesap_kesim_gunu IS NULL OR hesap_kesim_gunu BETWEEN 1 AND 31",
            name="hesap_kesim_gunu_gecerli",
        ),
        CheckConstraint(
            "son_odeme_gunu IS NULL OR son_odeme_gunu BETWEEN 1 AND 31",
            name="son_odeme_gunu_gecerli",
        ),
        CheckConstraint(
            "otomatik_odeme_talimati_turu IS NULL OR "
            "otomatik_odeme_talimati_turu IN ('TAMAMI', 'ASGARI', 'YOK')",
            name="otomatik_odeme_gecerli",
        ),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    finansal_urun_id: Mapped[int] = mapped_column(ForeignKey("finansal_urun.id"), unique=True)
    bagli_odeme_banka_hesabi_id: Mapped[int | None] = mapped_column(ForeignKey("banka_hesabi.id"))
    kart_programi: Mapped[str | None] = mapped_column(String(100))
    kart_segmenti: Mapped[str | None] = mapped_column(String(50))
    hesap_kesim_gunu: Mapped[int | None] = mapped_column()
    son_odeme_gunu: Mapped[int | None] = mapped_column()
    otomatik_odeme_talimati_turu: Mapped[str | None] = mapped_column(String(20))
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


Index("ix_kart_hesabi_odeme_hesabi", KartHesabi.bagli_odeme_banka_hesabi_id)
Index("ix_kart_hesabi_olusturan", KartHesabi.olusturan_kullanici_id)


class Kart(Base):
    __tablename__ = "kart"
    __table_args__ = (
        CheckConstraint(
            "(kart_hesabi_id IS NOT NULL AND bagli_banka_hesabi_id IS NULL) OR "
            "(kart_hesabi_id IS NULL AND bagli_banka_hesabi_id IS NOT NULL)",
            name="hesap_xor_gecerli",
        ),
        CheckConstraint("length(kart_sonu)=4", name="kart_sonu_gecerli"),
        CheckConstraint("kart_turu IN ('KREDI', 'BANKA')", name="kart_turu_gecerli"),
        CheckConstraint("kart_formu IN ('FIZIKSEL', 'SANAL')", name="kart_formu_gecerli"),
        CheckConstraint("hamil_turu IN ('ASIL', 'EK')", name="hamil_turu_gecerli"),
        CheckConstraint("durum IN ('AKTIF', 'KAPALI', 'IPTAL')", name="durum_gecerli"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kart_hesabi_id: Mapped[int | None] = mapped_column(ForeignKey("kart_hesabi.id"))
    bagli_banka_hesabi_id: Mapped[int | None] = mapped_column(ForeignKey("banka_hesabi.id"))
    kart_hamili_kisi_id: Mapped[int] = mapped_column(ForeignKey("kisi.id"), index=True)
    yeniledigi_kart_id: Mapped[int | None] = mapped_column(ForeignKey("kart.id"), unique=True)
    kart_sonu: Mapped[str] = mapped_column(String(4))
    kart_turu: Mapped[str] = mapped_column(String(20))
    kart_formu: Mapped[str] = mapped_column(String(20))
    hamil_turu: Mapped[str] = mapped_column(String(20))
    marka: Mapped[str | None] = mapped_column(String(50))
    durum: Mapped[str] = mapped_column(String(20))
    verilis_tarihi: Mapped[date | None] = mapped_column(Date)
    son_kullanma_ayi: Mapped[int | None] = mapped_column()
    son_kullanma_yili: Mapped[int | None] = mapped_column()
    kapama_tarihi: Mapped[date | None] = mapped_column(Date)
    kapama_nedeni: Mapped[str | None] = mapped_column(String(150))
    ad: Mapped[str] = mapped_column(String(150))
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


Index("ix_kart_kart_hesabi", Kart.kart_hesabi_id)
Index("ix_kart_banka_hesabi", Kart.bagli_banka_hesabi_id)
Index("ix_kart_olusturan", Kart.olusturan_kullanici_id)
Index("uq_kart_hesabi_kart_sonu", Kart.kart_hesabi_id, Kart.kart_sonu, unique=True)


class KartDurumGoruntusu(Base):
    __tablename__ = "kart_durum_goruntusu"
    __table_args__ = (
        UniqueConstraint(
            "kart_hesabi_id", "durum_zamani", "kaynak_sistemi", name="uq_kart_durum_kaniti"
        ),
        CheckConstraint(
            "(kart_limiti IS NULL OR kart_limiti>=0) AND "
            "(kullanilabilir_limit IS NULL OR kullanilabilir_limit>=0) AND "
            "(guncel_borc IS NULL OR guncel_borc>=0)",
            name="tutarlar_negatif_degil",
        ),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kart_hesabi_id: Mapped[int] = mapped_column(ForeignKey("kart_hesabi.id"), index=True)
    durum_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    kart_limiti: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    kullanilabilir_limit: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    guncel_borc: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    ekstre_borcu: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    asgari_odeme: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    gelecek_taksit_toplami: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    para_birimi: Mapped[str] = mapped_column(String(3))
    kaynak_sistemi: Mapped[str] = mapped_column(String(50))
    aciklama: Mapped[str | None] = mapped_column(Text)
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


Index("ix_kart_durum_zamani", KartDurumGoruntusu.kart_hesabi_id, KartDurumGoruntusu.durum_zamani)
Index("ix_kart_durum_olusturan", KartDurumGoruntusu.olusturan_kullanici_id)
