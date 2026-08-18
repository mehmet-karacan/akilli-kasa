import uuid as uuid_lib
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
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
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from akilli_kasa.db.base import Base
from akilli_kasa.db.tipler import KIMLIK_TURU


class KategoriTanimi(Base):
    __tablename__ = "kategori_tanimi"
    __table_args__ = (
        UniqueConstraint("kategori_kodu", name="uq_kategori_tanimi_kodu"),
        CheckConstraint(
            "tur IN ('GELIR', 'GIDER', 'IADE', 'TRANSFER', 'RAPOR_DISI')",
            name="tur_gecerli",
        ),
        CheckConstraint("trim(kategori_kodu)<>''", name="kod_bos_degil"),
        CheckConstraint("kategori_kodu=upper(kategori_kodu)", name="kod_buyuk"),
        CheckConstraint("trim(ad)<>''", name="ad_bos_degil"),
        CheckConstraint("sira_no>=0", name="sira_negatif_degil"),
        CheckConstraint("versiyon_no>=1", name="versiyon_no_pozitif"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    ust_kategori_id: Mapped[int | None] = mapped_column(ForeignKey("kategori_tanimi.id"))
    kategori_kodu: Mapped[str] = mapped_column(String(100))
    tur: Mapped[str] = mapped_column(String(20))
    ad: Mapped[str] = mapped_column(String(150))
    sira_no: Mapped[int] = mapped_column(Integer)
    aktif_mi: Mapped[bool] = mapped_column(Boolean)
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))
    guncellenme_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    guncelleyen_kullanici_id: Mapped[int | None] = mapped_column(ForeignKey("kullanici.id"))
    versiyon_no: Mapped[int] = mapped_column(Integer, default=1)


Index("ix_kategori_tanimi_ust", KategoriTanimi.ust_kategori_id)
Index("ix_kategori_tanimi_tur_aktif", KategoriTanimi.tur, KategoriTanimi.aktif_mi)
Index(
    "uq_kategori_tanimi_kok",
    KategoriTanimi.tur,
    KategoriTanimi.ad,
    unique=True,
    sqlite_where=KategoriTanimi.ust_kategori_id.is_(None),
    postgresql_where=KategoriTanimi.ust_kategori_id.is_(None),
)
Index(
    "uq_kategori_tanimi_alt",
    KategoriTanimi.ust_kategori_id,
    KategoriTanimi.ad,
    unique=True,
    sqlite_where=KategoriTanimi.ust_kategori_id.is_not(None),
    postgresql_where=KategoriTanimi.ust_kategori_id.is_not(None),
)


class IslemKategoriAtamasi(Base):
    __tablename__ = "islem_kategori_atamasi"
    __table_args__ = (
        CheckConstraint(
            "atama_turu IN ('LEGACY_GECIS', 'KURAL', 'KULLANICI', 'MODEL', 'DUZELTME')",
            name="atama_turu_gecerli",
        ),
        CheckConstraint("durum IN ('GECERLI', 'YERINE_GECTI', 'IPTAL')", name="durum_gecerli"),
        CheckConstraint(
            "guven_skoru IS NULL OR guven_skoru BETWEEN 0 AND 100",
            name="guven_skoru_gecerli",
        ),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    islem_id: Mapped[int] = mapped_column(ForeignKey("islem.id"), index=True)
    kategori_tanimi_id: Mapped[int] = mapped_column(ForeignKey("kategori_tanimi.id"), index=True)
    onceki_atama_id: Mapped[int | None] = mapped_column(ForeignKey("islem_kategori_atamasi.id"))
    kaynak_kayit_id: Mapped[int | None] = mapped_column(ForeignKey("kaynak_kayit.id"))
    atama_turu: Mapped[str] = mapped_column(String(20))
    guven_skoru: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    gerekce: Mapped[str] = mapped_column(String(250))
    durum: Mapped[str] = mapped_column(String(20))
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


Index(
    "uq_islem_kategori_atamasi_gecerli",
    IslemKategoriAtamasi.islem_id,
    unique=True,
    sqlite_where=text("durum='GECERLI'"),
    postgresql_where=text("durum='GECERLI'"),
)
Index("ix_islem_kategori_atamasi_kaynak", IslemKategoriAtamasi.kaynak_kayit_id)


class KarsiTaraf(Base):
    __tablename__ = "karsi_taraf"
    __table_args__ = (
        UniqueConstraint("karsi_taraf_turu", "normalize_ad", name="uq_karsi_taraf_normalize"),
        CheckConstraint(
            "karsi_taraf_turu IN ('KISI', 'KURUM', 'ISYERI', 'BANKA', 'DIGER')",
            name="tur_gecerli",
        ),
        CheckConstraint(
            "NOT (kisi_id IS NOT NULL AND kurum_id IS NOT NULL)", name="tek_domain_bagi"
        ),
        CheckConstraint("trim(ad)<>'' AND trim(normalize_ad)<>''", name="adlar_bos_degil"),
        CheckConstraint("versiyon_no>=1", name="versiyon_no_pozitif"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kisi_id: Mapped[int | None] = mapped_column(ForeignKey("kisi.id"))
    kurum_id: Mapped[int | None] = mapped_column(ForeignKey("kurum.id"))
    karsi_taraf_turu: Mapped[str] = mapped_column(String(20))
    ad: Mapped[str] = mapped_column(String(200))
    normalize_ad: Mapped[str] = mapped_column(String(200))
    aktif_mi: Mapped[bool] = mapped_column(Boolean)
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))
    guncellenme_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    guncelleyen_kullanici_id: Mapped[int | None] = mapped_column(ForeignKey("kullanici.id"))
    versiyon_no: Mapped[int] = mapped_column(Integer, default=1)


Index("ix_karsi_taraf_kisi", KarsiTaraf.kisi_id)
Index("ix_karsi_taraf_kurum", KarsiTaraf.kurum_id)


class KarsiTarafAliasi(Base):
    __tablename__ = "karsi_taraf_aliasi"
    __table_args__ = (
        UniqueConstraint("normalize_alias", "alias_turu", name="uq_karsi_taraf_aliasi"),
        CheckConstraint(
            "alias_turu IN ('TAM_ESLESME', 'ICERIR', 'REGEX', 'BANKA_REFERANSI')",
            name="alias_turu_gecerli",
        ),
        CheckConstraint("trim(alias)<>'' AND trim(normalize_alias)<>''", name="alias_bos_degil"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    karsi_taraf_id: Mapped[int] = mapped_column(ForeignKey("karsi_taraf.id"), index=True)
    alias: Mapped[str] = mapped_column(String(300))
    normalize_alias: Mapped[str] = mapped_column(String(300))
    alias_turu: Mapped[str] = mapped_column(String(30))
    kaynak_sistemi: Mapped[str] = mapped_column(String(50))
    aktif_mi: Mapped[bool] = mapped_column(Boolean)
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


class IslemKarsiTarafi(Base):
    __tablename__ = "islem_karsi_tarafi"
    __table_args__ = (
        UniqueConstraint("islem_id", "rol", name="uq_islem_karsi_tarafi_rol"),
        CheckConstraint("rol IN ('GONDEREN', 'ALICI', 'ISYERI', 'ARACI')", name="rol_gecerli"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    islem_id: Mapped[int] = mapped_column(ForeignKey("islem.id"), index=True)
    karsi_taraf_id: Mapped[int] = mapped_column(ForeignKey("karsi_taraf.id"), index=True)
    kaynak_kayit_id: Mapped[int | None] = mapped_column(ForeignKey("kaynak_kayit.id"))
    rol: Mapped[str] = mapped_column(String(20))
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


class KategorilendirmeKurali(Base):
    __tablename__ = "kategorilendirme_kurali"
    __table_args__ = (
        UniqueConstraint("kural_kodu", "surum_no", name="uq_kategorilendirme_kurali_surumu"),
        CheckConstraint("oncelik>=0 AND surum_no>=1", name="sayilar_gecerli"),
        CheckConstraint(
            "trim(kural_kodu)<>'' AND kural_kodu=upper(kural_kodu)", name="kod_gecerli"
        ),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kategori_tanimi_id: Mapped[int] = mapped_column(ForeignKey("kategori_tanimi.id"), index=True)
    kural_kodu: Mapped[str] = mapped_column(String(100))
    ad: Mapped[str] = mapped_column(String(150))
    kosullar: Mapped[dict[str, object]] = mapped_column(JSON)
    oncelik: Mapped[int] = mapped_column(Integer)
    stop_processing_mi: Mapped[bool] = mapped_column(Boolean)
    aktif_mi: Mapped[bool] = mapped_column(Boolean)
    surum_no: Mapped[int] = mapped_column(Integer)
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


class KuralUygulamaKaydi(Base):
    __tablename__ = "kural_uygulama_kaydi"
    __table_args__ = (UniqueConstraint("kural_id", "islem_id", name="uq_kural_uygulama_kaydi"),)

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kural_id: Mapped[int] = mapped_column(ForeignKey("kategorilendirme_kurali.id"), index=True)
    islem_id: Mapped[int] = mapped_column(ForeignKey("islem.id"), index=True)
    islem_kategori_atamasi_id: Mapped[int | None] = mapped_column(
        ForeignKey("islem_kategori_atamasi.id")
    )
    kaynak_kayit_id: Mapped[int | None] = mapped_column(ForeignKey("kaynak_kayit.id"))
    onceki_ozet: Mapped[dict[str, object] | None] = mapped_column(JSON)
    sonraki_ozet: Mapped[dict[str, object] | None] = mapped_column(JSON)
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


class KayitMutabakatAdayi(Base):
    __tablename__ = "kayit_mutabakat_adayi"
    __table_args__ = (
        UniqueConstraint(
            "sol_kaynak_kayit_id", "sag_kaynak_kayit_id", name="uq_kayit_mutabakat_adayi"
        ),
        CheckConstraint("sol_kaynak_kayit_id<sag_kaynak_kayit_id", name="kayit_sirasi_gecerli"),
        CheckConstraint(
            "durum IN ('ADAY', 'ONAYLANDI', 'REDDEDILDI', 'GECERSIZ')", name="durum_gecerli"
        ),
        CheckConstraint(
            "tutar_skoru BETWEEN 0 AND 100 AND tarih_skoru BETWEEN 0 AND 100 AND "
            "metin_skoru BETWEEN 0 AND 100 AND baglam_skoru BETWEEN 0 AND 100 AND "
            "toplam_skor BETWEEN 0 AND 100",
            name="skorlar_gecerli",
        ),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    sol_kaynak_kayit_id: Mapped[int] = mapped_column(ForeignKey("kaynak_kayit.id"), index=True)
    sag_kaynak_kayit_id: Mapped[int] = mapped_column(ForeignKey("kaynak_kayit.id"), index=True)
    tutar_skoru: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    tarih_skoru: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    metin_skoru: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    baglam_skoru: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    toplam_skor: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    gerekceler: Mapped[dict[str, object]] = mapped_column(JSON)
    durum: Mapped[str] = mapped_column(String(20))
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


class MutabakatKarari(Base):
    __tablename__ = "mutabakat_karari"
    __table_args__ = (
        UniqueConstraint("kayit_mutabakat_adayi_id", name="uq_mutabakat_karari_aday"),
        CheckConstraint("karar IN ('ONAYLANDI', 'REDDEDILDI')", name="karar_gecerli"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kayit_mutabakat_adayi_id: Mapped[int] = mapped_column(ForeignKey("kayit_mutabakat_adayi.id"))
    karar: Mapped[str] = mapped_column(String(20))
    karar_notu: Mapped[str | None] = mapped_column(Text)
    karar_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    karar_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


class KrediOdemeEslemeAdayi(Base):
    __tablename__ = "kredi_odeme_esleme_adayi"
    __table_args__ = (
        UniqueConstraint("kredi_plan_taksiti_id", "islem_id", name="uq_kredi_odeme_esleme_adayi"),
        CheckConstraint(
            "durum IN ('KANIT_BEKLIYOR', 'ADAY', 'ONAYLANDI', 'REDDEDILDI')",
            name="durum_gecerli",
        ),
        CheckConstraint(
            "guven_skoru IS NULL OR guven_skoru BETWEEN 0 AND 100",
            name="guven_skoru_gecerli",
        ),
        CheckConstraint("durum<>'KANIT_BEKLIYOR' OR islem_id IS NULL", name="bekleyen_islem_bos"),
        CheckConstraint("durum<>'ONAYLANDI' OR islem_id IS NOT NULL", name="onayli_islem_var"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kredi_plan_taksiti_id: Mapped[int] = mapped_column(
        ForeignKey("kredi_plan_taksiti.id"), index=True
    )
    islem_id: Mapped[int | None] = mapped_column(ForeignKey("islem.id"), index=True)
    kaynak_kayit_id: Mapped[int | None] = mapped_column(ForeignKey("kaynak_kayit.id"))
    durum: Mapped[str] = mapped_column(String(20))
    guven_skoru: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    gerekce: Mapped[str] = mapped_column(String(250))
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


Index(
    "uq_kredi_odeme_esleme_adayi_kanit_bekleyen",
    KrediOdemeEslemeAdayi.kredi_plan_taksiti_id,
    unique=True,
    sqlite_where=KrediOdemeEslemeAdayi.islem_id.is_(None),
    postgresql_where=KrediOdemeEslemeAdayi.islem_id.is_(None),
)
