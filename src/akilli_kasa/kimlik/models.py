import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from akilli_kasa.db.base import Base
from akilli_kasa.db.tipler import KIMLIK_TURU


class Kullanici(Base):
    __tablename__ = "kullanici"
    __table_args__ = (
        UniqueConstraint("kimlik_saglayici", "kimlik_saglayici_subject"),
        CheckConstraint("durum IN ('AKTIF', 'PASIF', 'BLOKELI')", name="durum_gecerli"),
        CheckConstraint("satir_surumu >= 1", name="satir_surumu_pozitif"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(always=True), primary_key=True)
    kisi_id: Mapped[int | None] = mapped_column(ForeignKey("kisi.id"), index=True)
    public_id: Mapped[uuid.UUID] = mapped_column(Uuid, default=uuid.uuid4, unique=True)
    kimlik_saglayici: Mapped[str] = mapped_column(String(50))
    kimlik_saglayici_subject: Mapped[str] = mapped_column(String(255))
    email: Mapped[str | None] = mapped_column(String(320))
    gorunen_ad: Mapped[str] = mapped_column(String(150))
    durum: Mapped[str] = mapped_column(String(20), default="AKTIF")
    son_giris_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_aktor_id: Mapped[int | None] = mapped_column(ForeignKey("aktor.id"))
    guncellenme_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    guncelleyen_aktor_id: Mapped[int | None] = mapped_column(ForeignKey("aktor.id"))
    satir_surumu: Mapped[int] = mapped_column(default=1)


class Aktor(Base):
    __tablename__ = "aktor"
    __table_args__ = (
        CheckConstraint(
            "tur IN ('KULLANICI', 'SISTEM', 'WORKER', 'MIGRASYON')",
            name="tur_gecerli",
        ),
        CheckConstraint("durum IN ('AKTIF', 'PASIF')", name="durum_gecerli"),
        CheckConstraint("satir_surumu >= 1", name="satir_surumu_pozitif"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(always=True), primary_key=True)
    kullanici_id: Mapped[int | None] = mapped_column(
        ForeignKey(
            "kullanici.id",
            name="fk_aktor_kullanici_id_kullanici",
            use_alter=True,
        ),
        index=True,
    )
    kod: Mapped[str] = mapped_column(String(100), unique=True)
    tur: Mapped[str] = mapped_column(String(20))
    ad: Mapped[str] = mapped_column(String(150))
    durum: Mapped[str] = mapped_column(String(20), default="AKTIF")
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    guncellenme_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    satir_surumu: Mapped[int] = mapped_column(default=1)


class DenetimOlayi(Base):
    __tablename__ = "denetim_olayi"

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(always=True), primary_key=True)
    aktor_id: Mapped[int] = mapped_column(ForeignKey("aktor.id"), index=True)
    kaynak_dosya_id: Mapped[int | None] = mapped_column(ForeignKey("kaynak_dosya.id"))
    hedef_turu: Mapped[str] = mapped_column(String(80))
    hedef_id: Mapped[int] = mapped_column(KIMLIK_TURU)
    olay_turu: Mapped[str] = mapped_column(String(80))
    olay_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp(), index=True
    )
    correlation_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    onceki_ozet: Mapped[dict | None] = mapped_column(JSON)
    sonraki_ozet: Mapped[dict | None] = mapped_column(JSON)
    aciklama: Mapped[str | None] = mapped_column(Text)
