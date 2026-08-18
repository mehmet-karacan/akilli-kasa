import uuid as uuid_lib
from datetime import date, datetime

from sqlalchemy import (
    JSON,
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


class Kisi(Base):
    __tablename__ = "kisi"
    __table_args__ = (CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),)

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    ad: Mapped[str] = mapped_column(String(100))
    ikinci_ad: Mapped[str | None] = mapped_column(String(100))
    soyad: Mapped[str] = mapped_column(String(100))
    tercih_edilen_ad: Mapped[str | None] = mapped_column(String(100))
    dogum_tarihi: Mapped[date | None] = mapped_column(Date)
    aciklama: Mapped[str | None] = mapped_column(Text)
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(
        ForeignKey(
            "kullanici.id",
            name="fk_kisi_olusturan_kullanici_id_kullanici",
            use_alter=True,
        )
    )
    guncellenme_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    guncelleyen_kullanici_id: Mapped[int | None] = mapped_column(
        ForeignKey(
            "kullanici.id",
            name="fk_kisi_guncelleyen_kullanici_id_kullanici",
            use_alter=True,
        )
    )
    versiyon_no: Mapped[int] = mapped_column(default=1)


class Kullanici(Base):
    __tablename__ = "kullanici"
    __table_args__ = (
        CheckConstraint("kullanici_turu IN ('INSAN', 'SISTEM')", name="tur_gecerli"),
        CheckConstraint("durum IN ('DAVETLI', 'AKTIF', 'ASKIDA', 'KAPALI')", name="durum_gecerli"),
        CheckConstraint(
            "(kullanici_turu = 'SISTEM' AND kisi_id IS NULL) OR "
            "(kullanici_turu = 'INSAN' AND kisi_id IS NOT NULL)",
            name="kisi_bagi_gecerli",
        ),
        CheckConstraint(
            "(durum = 'KAPALI' AND kapatilma_zamani IS NOT NULL) OR (durum <> 'KAPALI')",
            name="kapanis_gecerli",
        ),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kisi_id: Mapped[int | None] = mapped_column(ForeignKey("kisi.id"), index=True)
    kullanici_adi: Mapped[str] = mapped_column(String(100))
    gorunen_ad: Mapped[str] = mapped_column(String(150))
    e_posta: Mapped[str | None] = mapped_column(String(320))
    telefon: Mapped[str | None] = mapped_column(String(30))
    kullanici_turu: Mapped[str] = mapped_column(String(20))
    durum: Mapped[str] = mapped_column(String(20))
    son_giris_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    kapatilma_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    kapatilma_nedeni: Mapped[str | None] = mapped_column(Text)
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(
        ForeignKey("kullanici.id", name="fk_kullanici_olusturan_kullanici_id_kullanici")
    )
    guncellenme_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    guncelleyen_kullanici_id: Mapped[int | None] = mapped_column(
        ForeignKey("kullanici.id", name="fk_kullanici_guncelleyen_kullanici_id_kullanici")
    )
    versiyon_no: Mapped[int] = mapped_column(default=1)


Index("uq_kullanici_kullanici_adi_lower", func.lower(Kullanici.kullanici_adi), unique=True)


class KullaniciKimlikSaglayici(Base):
    __tablename__ = "kullanici_kimlik_saglayici"
    __table_args__ = (
        UniqueConstraint(
            "issuer",
            "subject",
            "baglanma_zamani",
            name="uq_kullanici_kimlik_saglayici_gecmisi",
        ),
        CheckConstraint(
            "baglantiyi_kesme_zamani IS NULL OR baglantiyi_kesme_zamani >= baglanma_zamani",
            name="tarih_araligi_gecerli",
        ),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"), index=True)
    issuer: Mapped[str] = mapped_column(String(500))
    subject: Mapped[str] = mapped_column(String(255))
    audience: Mapped[str] = mapped_column(String(255))
    e_posta: Mapped[str | None] = mapped_column(String(320))
    baglanma_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    baglantiyi_kesme_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    son_dogrulama_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))
    guncellenme_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    guncelleyen_kullanici_id: Mapped[int | None] = mapped_column(ForeignKey("kullanici.id"))
    versiyon_no: Mapped[int] = mapped_column(default=1)


Index(
    "uq_kullanici_kimlik_saglayici_etkin_subject",
    KullaniciKimlikSaglayici.issuer,
    KullaniciKimlikSaglayici.subject,
    unique=True,
    sqlite_where=KullaniciKimlikSaglayici.baglantiyi_kesme_zamani.is_(None),
    postgresql_where=KullaniciKimlikSaglayici.baglantiyi_kesme_zamani.is_(None),
)


class Rol(Base):
    __tablename__ = "rol"
    __table_args__ = (
        CheckConstraint("durum IN ('AKTIF', 'KAPALI')", name="durum_gecerli"),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kod: Mapped[str] = mapped_column(String(80), unique=True)
    ad: Mapped[str] = mapped_column(String(150))
    aciklama: Mapped[str | None] = mapped_column(Text)
    sistem_rolu_mu: Mapped[bool] = mapped_column(default=False)
    durum: Mapped[str] = mapped_column(String(20))
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))
    guncellenme_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    guncelleyen_kullanici_id: Mapped[int | None] = mapped_column(ForeignKey("kullanici.id"))
    versiyon_no: Mapped[int] = mapped_column(default=1)


class Yetki(Base):
    __tablename__ = "yetki"

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kod: Mapped[str] = mapped_column(String(100), unique=True)
    modul_kodu: Mapped[str] = mapped_column(String(80), index=True)
    ad: Mapped[str] = mapped_column(String(150))
    aciklama: Mapped[str | None] = mapped_column(Text)
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


class RolYetki(Base):
    __tablename__ = "rol_yetki"
    __table_args__ = (
        UniqueConstraint("rol_id", "yetki_id", "gecerlilik_baslangic_zamani"),
        CheckConstraint(
            "gecerlilik_bitis_zamani IS NULL OR "
            "gecerlilik_bitis_zamani > gecerlilik_baslangic_zamani",
            name="tarih_araligi_gecerli",
        ),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    rol_id: Mapped[int] = mapped_column(ForeignKey("rol.id"), index=True)
    yetki_id: Mapped[int] = mapped_column(ForeignKey("yetki.id"), index=True)
    gecerlilik_baslangic_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    gecerlilik_bitis_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


class KullaniciRol(Base):
    __tablename__ = "kullanici_rol"
    __table_args__ = (
        UniqueConstraint("kullanici_id", "rol_id", "gecerlilik_baslangic_zamani"),
        CheckConstraint(
            "gecerlilik_bitis_zamani IS NULL OR "
            "gecerlilik_bitis_zamani > gecerlilik_baslangic_zamani",
            name="tarih_araligi_gecerli",
        ),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"), index=True)
    rol_id: Mapped[int] = mapped_column(ForeignKey("rol.id"), index=True)
    gecerlilik_baslangic_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    gecerlilik_bitis_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    atanma_nedeni: Mapped[str | None] = mapped_column(Text)
    sona_erme_nedeni: Mapped[str | None] = mapped_column(Text)
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))
    guncellenme_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    guncelleyen_kullanici_id: Mapped[int | None] = mapped_column(ForeignKey("kullanici.id"))
    versiyon_no: Mapped[int] = mapped_column(default=1)


class DenetimOlayi(Base):
    __tablename__ = "denetim_olayi"
    __table_args__ = (
        CheckConstraint(
            "islem_kaynagi IN ('KULLANICI', 'SISTEM', 'WORKER', 'MIGRASYON')",
            name="islem_kaynagi_gecerli",
        ),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    yuruten_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"), index=True)
    tetikleyen_kullanici_id: Mapped[int | None] = mapped_column(ForeignKey("kullanici.id"))
    kaynak_dosya_id: Mapped[int | None] = mapped_column(ForeignKey("kaynak_dosya.id"))
    hedef_turu: Mapped[str] = mapped_column(String(80))
    hedef_uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, index=True)
    olay_turu: Mapped[str] = mapped_column(String(80))
    islem_kaynagi: Mapped[str] = mapped_column(String(20))
    olay_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp(), index=True
    )
    correlation_uuid: Mapped[uuid_lib.UUID | None] = mapped_column(Uuid)
    onceki_ozet: Mapped[dict | None] = mapped_column(JSON)
    sonraki_ozet: Mapped[dict | None] = mapped_column(JSON)
    aciklama: Mapped[str | None] = mapped_column(Text)
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
