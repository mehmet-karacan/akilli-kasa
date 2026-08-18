import uuid as uuid_lib
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from akilli_kasa.db.base import Base
from akilli_kasa.db.tipler import KIMLIK_TURU


class Kurum(Base):
    __tablename__ = "kurum"
    __table_args__ = (
        CheckConstraint("trim(kurum_kodu) <> ''", name="kurum_kodu_bos_degil"),
        CheckConstraint("kurum_kodu = upper(kurum_kodu)", name="kurum_kodu_buyuk_harf"),
        CheckConstraint(
            "kurum_turu IN ('BANKA', 'ISVEREN', 'SIGORTA', "
            "'YAN_HAK_SAGLAYICI', 'ODEME_KURULUSU', 'DIGER')",
            name="kurum_turu_gecerli",
        ),
        CheckConstraint("durum IN ('AKTIF', 'PASIF', 'BIRLESTIRILDI')", name="durum_gecerli"),
        CheckConstraint("trim(kisa_ad) <> ''", name="kisa_ad_bos_degil"),
        CheckConstraint(
            "ulke_kodu IS NULL OR (length(ulke_kodu) = 2 AND ulke_kodu = upper(ulke_kodu))",
            name="ulke_kodu_gecerli",
        ),
        CheckConstraint(
            "swift_bic IS NULL OR (length(swift_bic) IN (8, 11) AND swift_bic = upper(swift_bic))",
            name="swift_bic_gecerli",
        ),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kurum_kodu: Mapped[str] = mapped_column(String(50), unique=True)
    kurum_turu: Mapped[str] = mapped_column(String(30))
    durum: Mapped[str] = mapped_column(String(20))
    hukuki_unvan: Mapped[str | None] = mapped_column(String(250))
    kisa_ad: Mapped[str] = mapped_column(String(150))
    ulke_kodu: Mapped[str | None] = mapped_column(String(2))
    swift_bic: Mapped[str | None] = mapped_column(String(11))
    aciklama: Mapped[str | None] = mapped_column(Text)
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))
    guncellenme_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    guncelleyen_kullanici_id: Mapped[int | None] = mapped_column(ForeignKey("kullanici.id"))
    versiyon_no: Mapped[int] = mapped_column(default=1)


Index(
    "uq_kurum_swift_bic_dolu",
    Kurum.swift_bic,
    unique=True,
    sqlite_where=Kurum.swift_bic.is_not(None),
    postgresql_where=Kurum.swift_bic.is_not(None),
)
Index("ix_kurum_tur_durum", Kurum.kurum_turu, Kurum.durum)
Index("ix_kurum_kisa_ad", Kurum.kisa_ad)


class KurumBirimi(Base):
    __tablename__ = "kurum_birimi"
    __table_args__ = (
        UniqueConstraint("kurum_id", "birim_kodu", name="uq_kurum_birimi_kurum_kod"),
        CheckConstraint(
            "ust_kurum_birimi_id IS NULL OR ust_kurum_birimi_id <> id",
            name="ust_birim_kendisi_degil",
        ),
        CheckConstraint(
            "birim_turu IN ('SUBE', 'ISYERI', 'GENEL_MUDURLUK', 'ORGANIZASYON', 'DIGER')",
            name="birim_turu_gecerli",
        ),
        CheckConstraint("durum IN ('AKTIF', 'PASIF')", name="durum_gecerli"),
        CheckConstraint("trim(ad) <> ''", name="ad_bos_degil"),
        CheckConstraint(
            "ulke_kodu IS NULL OR (length(ulke_kodu) = 2 AND ulke_kodu = upper(ulke_kodu))",
            name="ulke_kodu_gecerli",
        ),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kurum_id: Mapped[int] = mapped_column(ForeignKey("kurum.id"), index=True)
    ust_kurum_birimi_id: Mapped[int | None] = mapped_column(
        ForeignKey("kurum_birimi.id"), index=True
    )
    birim_kodu: Mapped[str | None] = mapped_column(String(50))
    birim_turu: Mapped[str] = mapped_column(String(30))
    durum: Mapped[str] = mapped_column(String(20))
    ad: Mapped[str] = mapped_column(String(150))
    sehir: Mapped[str | None] = mapped_column(String(100))
    ulke_kodu: Mapped[str | None] = mapped_column(String(2))
    aciklama: Mapped[str | None] = mapped_column(Text)
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))
    guncellenme_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    guncelleyen_kullanici_id: Mapped[int | None] = mapped_column(ForeignKey("kullanici.id"))
    versiyon_no: Mapped[int] = mapped_column(default=1)


Index("ix_kurum_birimi_kurum_durum", KurumBirimi.kurum_id, KurumBirimi.durum)
Index("ix_kurum_birimi_kurum_ad", KurumBirimi.kurum_id, KurumBirimi.ad)
