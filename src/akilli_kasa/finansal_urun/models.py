import uuid as uuid_lib
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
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
)
from sqlalchemy.orm import Mapped, mapped_column

from akilli_kasa.db.base import Base
from akilli_kasa.db.tipler import KIMLIK_TURU


class FinansalUrun(Base):
    __tablename__ = "finansal_urun"
    __table_args__ = (
        CheckConstraint(
            "urun_turu IN ('BANKA_HESABI', 'EK_HESAP', 'KART_HESABI', 'KREDI')",
            name="urun_turu_gecerli",
        ),
        CheckConstraint("durum IN ('AKTIF', 'KAPALI', 'IPTAL')", name="durum_gecerli"),
        CheckConstraint("detay_durumu = 'BEKLIYOR'", name="detay_durumu_gecerli"),
        CheckConstraint("trim(urun_kodu) <> ''", name="urun_kodu_bos_degil"),
        CheckConstraint("urun_kodu = upper(urun_kodu)", name="urun_kodu_buyuk"),
        CheckConstraint("trim(ad) <> ''", name="ad_bos_degil"),
        CheckConstraint(
            "length(para_birimi) = 3 AND para_birimi = upper(para_birimi)",
            name="para_birimi_gecerli",
        ),
        CheckConstraint(
            "kapanis_tarihi IS NULL OR acilis_tarihi IS NULL OR kapanis_tarihi >= acilis_tarihi",
            name="tarih_araligi_gecerli",
        ),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kurum_id: Mapped[int] = mapped_column(ForeignKey("kurum.id"), index=True)
    kurum_birimi_id: Mapped[int | None] = mapped_column(ForeignKey("kurum_birimi.id"))
    ust_finansal_urun_id: Mapped[int | None] = mapped_column(ForeignKey("finansal_urun.id"))
    urun_kodu: Mapped[str] = mapped_column(String(80), unique=True)
    urun_turu: Mapped[str] = mapped_column(String(30))
    durum: Mapped[str] = mapped_column(String(20))
    detay_durumu: Mapped[str] = mapped_column(String(20))
    acilis_tarihi: Mapped[date | None] = mapped_column(Date)
    kapanis_tarihi: Mapped[date | None] = mapped_column(Date)
    para_birimi: Mapped[str] = mapped_column(String(3))
    ad: Mapped[str] = mapped_column(String(150))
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
    "ix_finansal_urun_kurum_tur_durum",
    FinansalUrun.kurum_id,
    FinansalUrun.urun_turu,
    FinansalUrun.durum,
)
Index("ix_finansal_urun_kurum_birimi_id", FinansalUrun.kurum_birimi_id)
Index("ix_finansal_urun_ust_id", FinansalUrun.ust_finansal_urun_id)
Index("ix_finansal_urun_olusturan", FinansalUrun.olusturan_kullanici_id)
Index("ix_finansal_urun_guncelleyen", FinansalUrun.guncelleyen_kullanici_id)


class FinansalUrunSahibi(Base):
    __tablename__ = "finansal_urun_sahibi"
    __table_args__ = (
        CheckConstraint(
            "sahiplik_rolu IN ('SAHIP', 'ORTAK_SAHIP', 'HAMIL', 'YETKILI')",
            name="sahiplik_rolu_gecerli",
        ),
        CheckConstraint(
            "gecerlilik_bitis_tarihi IS NULL OR gecerlilik_baslangic_tarihi IS NULL OR "
            "gecerlilik_bitis_tarihi >= gecerlilik_baslangic_tarihi",
            name="tarih_araligi_gecerli",
        ),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    finansal_urun_id: Mapped[int] = mapped_column(ForeignKey("finansal_urun.id"), index=True)
    kisi_id: Mapped[int] = mapped_column(ForeignKey("kisi.id"), index=True)
    sahiplik_rolu: Mapped[str] = mapped_column(String(20))
    gecerlilik_baslangic_tarihi: Mapped[date | None] = mapped_column(Date)
    gecerlilik_bitis_tarihi: Mapped[date | None] = mapped_column(Date)
    birincil_mi: Mapped[bool] = mapped_column(Boolean)
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))
    guncellenme_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    guncelleyen_kullanici_id: Mapped[int | None] = mapped_column(ForeignKey("kullanici.id"))
    versiyon_no: Mapped[int] = mapped_column(default=1)


Index(
    "uq_finansal_urun_sahibi_aktif",
    FinansalUrunSahibi.finansal_urun_id,
    FinansalUrunSahibi.kisi_id,
    FinansalUrunSahibi.sahiplik_rolu,
    unique=True,
    sqlite_where=FinansalUrunSahibi.gecerlilik_bitis_tarihi.is_(None),
    postgresql_where=FinansalUrunSahibi.gecerlilik_bitis_tarihi.is_(None),
)
Index(
    "uq_finansal_urun_birincil_sahip",
    FinansalUrunSahibi.finansal_urun_id,
    unique=True,
    sqlite_where=(
        FinansalUrunSahibi.birincil_mi.is_(True)
        & FinansalUrunSahibi.gecerlilik_bitis_tarihi.is_(None)
    ),
    postgresql_where=(
        FinansalUrunSahibi.birincil_mi.is_(True)
        & FinansalUrunSahibi.gecerlilik_bitis_tarihi.is_(None)
    ),
)
Index("ix_finansal_urun_sahibi_olusturan", FinansalUrunSahibi.olusturan_kullanici_id)
Index("ix_finansal_urun_sahibi_guncelleyen", FinansalUrunSahibi.guncelleyen_kullanici_id)


class FinansalUrunReferansi(Base):
    __tablename__ = "finansal_urun_referansi"
    __table_args__ = (
        UniqueConstraint(
            "finansal_urun_id",
            "referans_turu",
            "referans_sonu",
            "kaynak_sistemi",
            name="uq_finansal_urun_referans_kaniti",
        ),
        CheckConstraint(
            "referans_turu IN ('HESAP_SONU', 'KART_SONU', 'KREDI_SONU', 'DIGER_MASKELI')",
            name="referans_turu_gecerli",
        ),
        CheckConstraint(
            "length(referans_sonu) = 4 AND "
            "substr(referans_sonu, 1, 1) BETWEEN '0' AND '9' AND "
            "substr(referans_sonu, 2, 1) BETWEEN '0' AND '9' AND "
            "substr(referans_sonu, 3, 1) BETWEEN '0' AND '9' AND "
            "substr(referans_sonu, 4, 1) BETWEEN '0' AND '9'",
            name="referans_sonu_gecerli",
        ),
        CheckConstraint("trim(kaynak_sistemi) <> ''", name="kaynak_sistemi_bos_degil"),
        CheckConstraint(
            "gecerlilik_bitis_tarihi IS NULL OR gecerlilik_baslangic_tarihi IS NULL OR "
            "gecerlilik_bitis_tarihi >= gecerlilik_baslangic_tarihi",
            name="tarih_araligi_gecerli",
        ),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    finansal_urun_id: Mapped[int] = mapped_column(ForeignKey("finansal_urun.id"), index=True)
    referans_turu: Mapped[str] = mapped_column(String(30))
    referans_sonu: Mapped[str] = mapped_column(String(4))
    kaynak_sistemi: Mapped[str] = mapped_column(String(50))
    gecerlilik_baslangic_tarihi: Mapped[date | None] = mapped_column(Date)
    gecerlilik_bitis_tarihi: Mapped[date | None] = mapped_column(Date)
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


Index(
    "ix_finansal_urun_referansi_son",
    FinansalUrunReferansi.referans_turu,
    FinansalUrunReferansi.referans_sonu,
)
Index("ix_finansal_urun_referansi_olusturan", FinansalUrunReferansi.olusturan_kullanici_id)
