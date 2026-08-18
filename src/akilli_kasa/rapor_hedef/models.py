import uuid as uuid_lib
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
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


class HesapBakiyeGoruntusu(Base):
    __tablename__ = "hesap_bakiye_goruntusu"
    __table_args__ = (
        UniqueConstraint(
            "banka_hesabi_id",
            "gozlem_zamani",
            "kaynak_sistemi",
            name="uq_hesap_bakiye_kaniti",
        ),
        CheckConstraint(
            "muhasebe_bakiyesi IS NOT NULL OR kullanilabilir_bakiye IS NOT NULL",
            name="en_az_bir_bakiye_var",
        ),
        CheckConstraint(
            "length(para_birimi)=3 AND para_birimi=upper(para_birimi)",
            name="para_birimi_gecerli",
        ),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    banka_hesabi_id: Mapped[int] = mapped_column(ForeignKey("banka_hesabi.id"), index=True)
    kaynak_dosya_id: Mapped[int] = mapped_column(ForeignKey("kaynak_dosya.id"), index=True)
    kaynak_kayit_id: Mapped[int | None] = mapped_column(ForeignKey("kaynak_kayit.id"))
    gozlem_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    muhasebe_bakiyesi: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    kullanilabilir_bakiye: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    para_birimi: Mapped[str] = mapped_column(String(3))
    kaynak_sistemi: Mapped[str] = mapped_column(String(50))
    aciklama: Mapped[str | None] = mapped_column(Text)
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


Index(
    "ix_hesap_bakiye_gozlem",
    HesapBakiyeGoruntusu.banka_hesabi_id,
    HesapBakiyeGoruntusu.gozlem_zamani,
)


class BorcGoruntusu(Base):
    __tablename__ = "borc_goruntusu"
    __table_args__ = (
        UniqueConstraint(
            "kesim_zamani", "para_birimi", "kaynak_sistemi", name="uq_borc_goruntusu_kaniti"
        ),
        CheckConstraint("toplam_borc>=0", name="toplam_borc_negatif_degil"),
        CheckConstraint("durum IN ('ONAYLANDI', 'IPTAL')", name="durum_gecerli"),
        CheckConstraint(
            "length(para_birimi)=3 AND para_birimi=upper(para_birimi)",
            name="para_birimi_gecerli",
        ),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kesim_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    para_birimi: Mapped[str] = mapped_column(String(3))
    toplam_borc: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    kaynak_sistemi: Mapped[str] = mapped_column(String(50))
    durum: Mapped[str] = mapped_column(String(20))
    aciklama: Mapped[str | None] = mapped_column(Text)
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


class BorcGoruntusuKalemi(Base):
    __tablename__ = "borc_goruntusu_kalemi"
    __table_args__ = (
        CheckConstraint(
            "kalem_turu IN ('KART_BORCU', 'KREDI', 'EK_HESAP', 'KISI_BORCU', 'DIGER')",
            name="kalem_turu_gecerli",
        ),
        CheckConstraint("tutar>=0", name="tutar_negatif_degil"),
        CheckConstraint(
            "length(para_birimi)=3 AND para_birimi=upper(para_birimi)",
            name="para_birimi_gecerli",
        ),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    borc_goruntusu_id: Mapped[int] = mapped_column(ForeignKey("borc_goruntusu.id"), index=True)
    kurum_id: Mapped[int] = mapped_column(ForeignKey("kurum.id"), index=True)
    finansal_urun_id: Mapped[int | None] = mapped_column(ForeignKey("finansal_urun.id"))
    kalem_turu: Mapped[str] = mapped_column(String(20))
    tutar: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    para_birimi: Mapped[str] = mapped_column(String(3))
    aciklama: Mapped[str | None] = mapped_column(Text)
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


Index(
    "uq_borc_kalemi_urunlu",
    BorcGoruntusuKalemi.borc_goruntusu_id,
    BorcGoruntusuKalemi.kurum_id,
    BorcGoruntusuKalemi.kalem_turu,
    BorcGoruntusuKalemi.finansal_urun_id,
    unique=True,
    sqlite_where=BorcGoruntusuKalemi.finansal_urun_id.is_not(None),
    postgresql_where=BorcGoruntusuKalemi.finansal_urun_id.is_not(None),
)
Index(
    "uq_borc_kalemi_kurum",
    BorcGoruntusuKalemi.borc_goruntusu_id,
    BorcGoruntusuKalemi.kurum_id,
    BorcGoruntusuKalemi.kalem_turu,
    unique=True,
    sqlite_where=BorcGoruntusuKalemi.finansal_urun_id.is_(None),
    postgresql_where=BorcGoruntusuKalemi.finansal_urun_id.is_(None),
)


class BorcGoruntusuKaynagi(Base):
    __tablename__ = "borc_goruntusu_kaynagi"
    __table_args__ = (
        UniqueConstraint("borc_goruntusu_id", "kaynak_dosya_id", name="uq_borc_goruntusu_kaynagi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    borc_goruntusu_id: Mapped[int] = mapped_column(ForeignKey("borc_goruntusu.id"), index=True)
    kaynak_dosya_id: Mapped[int] = mapped_column(ForeignKey("kaynak_dosya.id"), index=True)
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))
