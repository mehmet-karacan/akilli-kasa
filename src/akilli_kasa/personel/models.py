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


class Personel(Base):
    __tablename__ = "personel"
    __table_args__ = (
        CheckConstraint("durum IN ('AKTIF', 'PASIF')", name="durum_gecerli"),
        CheckConstraint(
            "personel_kodu IS NULL OR trim(personel_kodu) <> ''",
            name="personel_kodu_bos_degil",
        ),
        CheckConstraint(
            "son_isten_ayrilis_tarihi IS NULL OR ilk_ise_giris_tarihi IS NULL OR "
            "son_isten_ayrilis_tarihi >= ilk_ise_giris_tarihi",
            name="tarih_araligi_gecerli",
        ),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kisi_id: Mapped[int] = mapped_column(ForeignKey("kisi.id"), unique=True)
    personel_kodu: Mapped[str | None] = mapped_column(String(80), unique=True)
    durum: Mapped[str] = mapped_column(String(20))
    ilk_ise_giris_tarihi: Mapped[date | None] = mapped_column(Date)
    son_isten_ayrilis_tarihi: Mapped[date | None] = mapped_column(Date)
    aciklama: Mapped[str | None] = mapped_column(Text)
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))
    guncellenme_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    guncelleyen_kullanici_id: Mapped[int | None] = mapped_column(ForeignKey("kullanici.id"))
    versiyon_no: Mapped[int] = mapped_column(default=1)


Index("ix_personel_olusturan", Personel.olusturan_kullanici_id)
Index("ix_personel_guncelleyen", Personel.guncelleyen_kullanici_id)


class Istihdam(Base):
    __tablename__ = "istihdam"
    __table_args__ = (
        UniqueConstraint(
            "isveren_kurum_id", "istihdam_referansi", name="uq_istihdam_kurum_referans"
        ),
        CheckConstraint("durum IN ('PLANLI', 'AKTIF', 'ASKIDA', 'SONLANDI')", name="durum_gecerli"),
        CheckConstraint(
            "bitis_tarihi IS NULL OR bitis_tarihi >= baslangic_tarihi",
            name="tarih_araligi_gecerli",
        ),
        CheckConstraint(
            "(durum = 'SONLANDI' AND bitis_tarihi IS NOT NULL) OR durum <> 'SONLANDI'",
            name="sonlanma_gecerli",
        ),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    personel_id: Mapped[int] = mapped_column(ForeignKey("personel.id"), index=True)
    isveren_kurum_id: Mapped[int] = mapped_column(ForeignKey("kurum.id"), index=True)
    kurum_birimi_id: Mapped[int | None] = mapped_column(ForeignKey("kurum_birimi.id"))
    istihdam_referansi: Mapped[str | None] = mapped_column(String(100))
    durum: Mapped[str] = mapped_column(String(20))
    baslangic_tarihi: Mapped[date] = mapped_column(Date)
    bitis_tarihi: Mapped[date | None] = mapped_column(Date)
    unvan: Mapped[str | None] = mapped_column(String(150))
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
    "ix_istihdam_personel_kurum_tarih",
    Istihdam.personel_id,
    Istihdam.isveren_kurum_id,
    Istihdam.baslangic_tarihi,
    Istihdam.bitis_tarihi,
)
Index("ix_istihdam_kurum_birimi_id", Istihdam.kurum_birimi_id)
Index("ix_istihdam_olusturan", Istihdam.olusturan_kullanici_id)
Index("ix_istihdam_guncelleyen", Istihdam.guncelleyen_kullanici_id)


class UcretSozlesmesi(Base):
    __tablename__ = "ucret_sozlesmesi"
    __table_args__ = (
        UniqueConstraint("istihdam_id", "revizyon_no", name="uq_ucret_istihdam_revizyon"),
        CheckConstraint("revizyon_no >= 1", name="revizyon_no_pozitif"),
        CheckConstraint("ucret_turu IN ('AYLIK', 'GUNLUK', 'SAATLIK')", name="ucret_turu_gecerli"),
        CheckConstraint("durum IN ('TASLAK', 'ONAYLANDI', 'IPTAL')", name="durum_gecerli"),
        CheckConstraint(
            "gecerlilik_bitis_tarihi IS NULL OR "
            "gecerlilik_bitis_tarihi >= gecerlilik_baslangic_tarihi",
            name="tarih_araligi_gecerli",
        ),
        CheckConstraint(
            "(brut_ucret_tutari IS NOT NULL AND brut_ucret_tutari > 0) OR "
            "(net_ucret_tutari IS NOT NULL AND net_ucret_tutari > 0)",
            name="ucret_tutari_zorunlu",
        ),
        CheckConstraint(
            "(brut_ucret_tutari IS NULL OR brut_ucret_tutari > 0) AND "
            "(net_ucret_tutari IS NULL OR net_ucret_tutari > 0)",
            name="ucret_tutarlari_pozitif",
        ),
        CheckConstraint(
            "length(para_birimi) = 3 AND para_birimi = upper(para_birimi)",
            name="para_birimi_gecerli",
        ),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    istihdam_id: Mapped[int] = mapped_column(ForeignKey("istihdam.id"), index=True)
    kaynak_dosya_id: Mapped[int | None] = mapped_column(ForeignKey("kaynak_dosya.id"))
    yerine_gectigi_ucret_sozlesmesi_id: Mapped[int | None] = mapped_column(
        ForeignKey("ucret_sozlesmesi.id"), unique=True
    )
    revizyon_no: Mapped[int] = mapped_column()
    ucret_turu: Mapped[str] = mapped_column(String(20))
    durum: Mapped[str] = mapped_column(String(20))
    gecerlilik_baslangic_tarihi: Mapped[date] = mapped_column(Date)
    gecerlilik_bitis_tarihi: Mapped[date | None] = mapped_column(Date)
    brut_ucret_tutari: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    net_ucret_tutari: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    para_birimi: Mapped[str] = mapped_column(String(3))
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
    "ix_ucret_sozlesmesi_gecerlilik",
    UcretSozlesmesi.istihdam_id,
    UcretSozlesmesi.gecerlilik_baslangic_tarihi,
    UcretSozlesmesi.gecerlilik_bitis_tarihi,
)
Index("ix_ucret_sozlesmesi_kaynak_dosya_id", UcretSozlesmesi.kaynak_dosya_id)
Index("ix_ucret_sozlesmesi_olusturan", UcretSozlesmesi.olusturan_kullanici_id)
Index("ix_ucret_sozlesmesi_guncelleyen", UcretSozlesmesi.guncelleyen_kullanici_id)


class YanHakTanimi(Base):
    __tablename__ = "yan_hak_tanimi"
    __table_args__ = (
        UniqueConstraint(
            "istihdam_id",
            "yan_hak_kodu",
            "gecerlilik_baslangic_tarihi",
            name="uq_yan_hak_istihdam_kod_baslangic",
        ),
        CheckConstraint(
            "yan_hak_turu IN ('YEMEK', 'YOL', 'INTERNET', 'SAGLIK', 'BIRIKIM', 'DIGER')",
            name="yan_hak_turu_gecerli",
        ),
        CheckConstraint(
            "saglama_bicimi IN ('NAKIT', 'KART_CUZDAN', 'AYNI', 'SIGORTA', 'DIGER')",
            name="saglama_bicimi_gecerli",
        ),
        CheckConstraint("durum IN ('PLANLI', 'AKTIF', 'SONLANDI')", name="durum_gecerli"),
        CheckConstraint(
            "gecerlilik_bitis_tarihi IS NULL OR "
            "gecerlilik_bitis_tarihi >= gecerlilik_baslangic_tarihi",
            name="tarih_araligi_gecerli",
        ),
        CheckConstraint(
            "(durum = 'SONLANDI' AND gecerlilik_bitis_tarihi IS NOT NULL) OR durum <> 'SONLANDI'",
            name="sonlanma_gecerli",
        ),
        CheckConstraint("trim(yan_hak_kodu) <> ''", name="yan_hak_kodu_bos_degil"),
        CheckConstraint("yan_hak_kodu = upper(yan_hak_kodu)", name="yan_hak_kodu_buyuk"),
        CheckConstraint("trim(ad) <> ''", name="ad_bos_degil"),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    istihdam_id: Mapped[int] = mapped_column(ForeignKey("istihdam.id"), index=True)
    saglayici_kurum_id: Mapped[int | None] = mapped_column(ForeignKey("kurum.id"))
    yan_hak_kodu: Mapped[str] = mapped_column(String(80))
    yan_hak_turu: Mapped[str] = mapped_column(String(20))
    saglama_bicimi: Mapped[str] = mapped_column(String(20))
    durum: Mapped[str] = mapped_column(String(20))
    gecerlilik_baslangic_tarihi: Mapped[date] = mapped_column(Date)
    gecerlilik_bitis_tarihi: Mapped[date | None] = mapped_column(Date)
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
    "ix_yan_hak_tanimi_gecerlilik",
    YanHakTanimi.istihdam_id,
    YanHakTanimi.yan_hak_kodu,
    YanHakTanimi.gecerlilik_baslangic_tarihi,
    YanHakTanimi.gecerlilik_bitis_tarihi,
)
Index("ix_yan_hak_tanimi_saglayici_kurum_id", YanHakTanimi.saglayici_kurum_id)
Index("ix_yan_hak_tanimi_olusturan", YanHakTanimi.olusturan_kullanici_id)
Index("ix_yan_hak_tanimi_guncelleyen", YanHakTanimi.guncelleyen_kullanici_id)
