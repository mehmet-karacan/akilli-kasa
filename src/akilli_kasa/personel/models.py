import uuid
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from akilli_kasa.db.base import Base
from akilli_kasa.db.tipler import KIMLIK_TURU


class Kisi(Base):
    __tablename__ = "kisi"
    __table_args__ = (
        CheckConstraint("durum IN ('AKTIF', 'PASIF')", name="durum_gecerli"),
        CheckConstraint("satir_surumu >= 1", name="satir_surumu_pozitif"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(always=True), primary_key=True)
    public_id: Mapped[uuid.UUID] = mapped_column(Uuid, default=uuid.uuid4, unique=True)
    ad: Mapped[str] = mapped_column(String(100))
    ikinci_ad: Mapped[str | None] = mapped_column(String(100))
    soyad: Mapped[str] = mapped_column(String(100))
    tercih_edilen_ad: Mapped[str | None] = mapped_column(String(100))
    dogum_tarihi: Mapped[date | None] = mapped_column(Date)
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


class Personel(Base):
    __tablename__ = "personel"
    __table_args__ = (
        CheckConstraint("durum IN ('AKTIF', 'PASIF', 'AYRILDI')", name="durum_gecerli"),
        CheckConstraint(
            "isten_ayrilis_tarihi IS NULL OR isten_ayrilis_tarihi >= ise_giris_tarihi",
            name="tarih_araligi_gecerli",
        ),
        CheckConstraint("satir_surumu >= 1", name="satir_surumu_pozitif"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(always=True), primary_key=True)
    kisi_id: Mapped[int] = mapped_column(ForeignKey("kisi.id"), unique=True)
    personel_no: Mapped[str | None] = mapped_column(String(50))
    sgk_sicil_sonu: Mapped[str | None] = mapped_column(String(8))
    durum: Mapped[str] = mapped_column(String(20), default="AKTIF")
    ise_giris_tarihi: Mapped[date] = mapped_column(Date)
    isten_ayrilis_tarihi: Mapped[date | None] = mapped_column(Date)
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


class Istihdam(Base):
    __tablename__ = "istihdam"
    __table_args__ = (
        CheckConstraint("durum IN ('AKTIF', 'PASIF', 'SONLANDI')", name="durum_gecerli"),
        CheckConstraint(
            "bitis_tarihi IS NULL OR bitis_tarihi >= baslangic_tarihi",
            name="tarih_araligi_gecerli",
        ),
        CheckConstraint("satir_surumu >= 1", name="satir_surumu_pozitif"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(always=True), primary_key=True)
    personel_id: Mapped[int] = mapped_column(ForeignKey("personel.id"), index=True)
    isveren_kurum_id: Mapped[int] = mapped_column(ForeignKey("kurum.id"), index=True)
    personel_no: Mapped[str | None] = mapped_column(String(50))
    istihdam_turu: Mapped[str] = mapped_column(String(30))
    durum: Mapped[str] = mapped_column(String(20), default="AKTIF")
    baslangic_tarihi: Mapped[date] = mapped_column(Date)
    bitis_tarihi: Mapped[date | None] = mapped_column(Date)
    unvan: Mapped[str | None] = mapped_column(String(150))
    departman: Mapped[str | None] = mapped_column(String(150))
    isyeri: Mapped[str | None] = mapped_column(String(150))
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
