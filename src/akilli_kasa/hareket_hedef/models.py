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
    Integer,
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


class BelgeKarantinaNedeni(Base):
    __tablename__ = "belge_karantina_nedeni"
    __table_args__ = (
        UniqueConstraint("kaynak_dosya_id", "neden_kodu", name="uq_karantina_nedeni"),
        CheckConstraint("durum IN ('ACIK', 'COZULDU', 'GECERSIZ')", name="durum_gecerli"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kaynak_dosya_id: Mapped[int] = mapped_column(ForeignKey("kaynak_dosya.id"), index=True)
    kaynak_isleme_id: Mapped[int | None] = mapped_column(ForeignKey("kaynak_isleme.id"))
    neden_kodu: Mapped[str] = mapped_column(String(50))
    aciklama: Mapped[str] = mapped_column(String(500))
    durum: Mapped[str] = mapped_column(String(20))
    cozulme_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cozen_kullanici_id: Mapped[int | None] = mapped_column(ForeignKey("kullanici.id"))
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


class IslemAyagi(Base):
    __tablename__ = "islem_ayagi"
    __table_args__ = (
        CheckConstraint(
            "ayak_turu IN ('VARLIK', 'BORC', 'HARICI', 'GIDER_ETKISI', 'GELIR_ETKISI')",
            name="ayak_turu_gecerli",
        ),
        CheckConstraint("yon IN ('ARTIS', 'AZALIS')", name="yon_gecerli"),
        CheckConstraint("tutar>0", name="tutar_pozitif"),
        CheckConstraint(
            "NOT (finansal_urun_id IS NOT NULL AND kisi_borc_iliskisi_id IS NOT NULL)",
            name="tek_domain_bagi",
        ),
        CheckConstraint(
            "length(para_birimi)=3 AND para_birimi=upper(para_birimi)",
            name="para_birimi_gecerli",
        ),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    islem_id: Mapped[int] = mapped_column(ForeignKey("islem.id", ondelete="CASCADE"), index=True)
    finansal_urun_id: Mapped[int | None] = mapped_column(ForeignKey("finansal_urun.id"))
    kisi_borc_iliskisi_id: Mapped[int | None] = mapped_column(ForeignKey("kisi_borc_iliskisi.id"))
    sira_no: Mapped[int] = mapped_column(Integer)
    ayak_turu: Mapped[str] = mapped_column(String(20))
    yon: Mapped[str] = mapped_column(String(10))
    tutar: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    para_birimi: Mapped[str] = mapped_column(String(3))
    aciklama: Mapped[str | None] = mapped_column(String(250))
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


Index("uq_islem_ayagi_sira", IslemAyagi.islem_id, IslemAyagi.sira_no, unique=True)
Index("ix_islem_ayagi_urun", IslemAyagi.finansal_urun_id)
Index("ix_islem_ayagi_kisi_borcu", IslemAyagi.kisi_borc_iliskisi_id)


class IslemBileseni(Base):
    __tablename__ = "islem_bileseni"
    __table_args__ = (
        CheckConstraint(
            "bilesen_turu IN ('ANAPARA', 'FAIZ', 'KKDF', 'BSMV', 'VERGI', 'KOMISYON', "
            "'SIGORTA', 'GECIKME_FAIZI', 'DIGER')",
            name="bilesen_turu_gecerli",
        ),
        CheckConstraint("tutar>=0", name="tutar_negatif_degil"),
        CheckConstraint(
            "length(para_birimi)=3 AND para_birimi=upper(para_birimi)",
            name="para_birimi_gecerli",
        ),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    islem_id: Mapped[int] = mapped_column(ForeignKey("islem.id", ondelete="CASCADE"), index=True)
    kaynak_kayit_id: Mapped[int | None] = mapped_column(ForeignKey("kaynak_kayit.id"))
    bilesen_turu: Mapped[str] = mapped_column(String(30))
    tutar: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    para_birimi: Mapped[str] = mapped_column(String(3))
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


Index("uq_islem_bileseni", IslemBileseni.islem_id, IslemBileseni.bilesen_turu, unique=True)
Index("ix_islem_bileseni_kaynak", IslemBileseni.kaynak_kayit_id)


class HesapEkstresi(Base):
    __tablename__ = "hesap_ekstresi"
    __table_args__ = (
        UniqueConstraint("kaynak_dosya_id", "revizyon_no", name="uq_hesap_ekstresi_kaynak"),
        CheckConstraint("revizyon_no>0", name="revizyon_no_pozitif"),
        CheckConstraint(
            "durum IN ('TASLAK', 'ONAYLANDI', 'YERINE_GECTI', 'IPTAL')",
            name="durum_gecerli",
        ),
        CheckConstraint("donem_bitis_tarihi>=donem_baslangic_tarihi", name="donem_gecerli"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    banka_hesabi_id: Mapped[int] = mapped_column(ForeignKey("banka_hesabi.id"), index=True)
    kaynak_dosya_id: Mapped[int] = mapped_column(ForeignKey("kaynak_dosya.id"), index=True)
    yerine_gectigi_ekstre_id: Mapped[int | None] = mapped_column(ForeignKey("hesap_ekstresi.id"))
    donem_baslangic_tarihi: Mapped[date] = mapped_column(Date)
    donem_bitis_tarihi: Mapped[date] = mapped_column(Date)
    acilis_bakiyesi: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    kapanis_bakiyesi: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    para_birimi: Mapped[str] = mapped_column(String(3))
    revizyon_no: Mapped[int] = mapped_column(Integer)
    durum: Mapped[str] = mapped_column(String(20))
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


class HesapEkstresiSatiri(Base):
    __tablename__ = "hesap_ekstresi_satiri"
    __table_args__ = (
        UniqueConstraint("hesap_ekstresi_id", "kaynak_kayit_id", name="uq_hesap_satiri_kaynak"),
        CheckConstraint("yon IN ('BORC', 'ALACAK')", name="yon_gecerli"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    hesap_ekstresi_id: Mapped[int] = mapped_column(ForeignKey("hesap_ekstresi.id"), index=True)
    kaynak_kayit_id: Mapped[int] = mapped_column(ForeignKey("kaynak_kayit.id"), unique=True)
    sira_no: Mapped[int] = mapped_column(Integer)
    islem_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    valor_tarihi: Mapped[date | None] = mapped_column(Date)
    yon: Mapped[str] = mapped_column(String(10))
    tutar: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    bakiye: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    banka_islem_kodu: Mapped[str | None] = mapped_column(String(50))
    aciklama: Mapped[str | None] = mapped_column(Text)
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


class KartEkstresi(Base):
    __tablename__ = "kart_ekstresi"
    __table_args__ = (
        UniqueConstraint("kaynak_dosya_id", "revizyon_no", name="uq_kart_ekstresi_kaynak"),
        CheckConstraint("revizyon_no>0", name="revizyon_no_pozitif"),
        CheckConstraint(
            "durum IN ('TASLAK', 'ONAYLANDI', 'YERINE_GECTI', 'IPTAL')",
            name="durum_gecerli",
        ),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kart_hesabi_id: Mapped[int] = mapped_column(ForeignKey("kart_hesabi.id"), index=True)
    kaynak_dosya_id: Mapped[int] = mapped_column(ForeignKey("kaynak_dosya.id"), index=True)
    yerine_gectigi_ekstre_id: Mapped[int | None] = mapped_column(ForeignKey("kart_ekstresi.id"))
    donem: Mapped[str] = mapped_column(String(7), index=True)
    hesap_kesim_tarihi: Mapped[date | None] = mapped_column(Date)
    son_odeme_tarihi: Mapped[date | None] = mapped_column(Date)
    onceki_donem_borcu: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    harcama_toplami: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    iade_toplami: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    odeme_toplami: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    faiz_toplami: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    ucret_toplami: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    vergi_toplami: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    donem_borcu: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    asgari_odeme: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    para_birimi: Mapped[str] = mapped_column(String(3))
    revizyon_no: Mapped[int] = mapped_column(Integer)
    durum: Mapped[str] = mapped_column(String(20))
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


class KartEkstresiSatiri(Base):
    __tablename__ = "kart_ekstresi_satiri"
    __table_args__ = (
        UniqueConstraint("kart_ekstresi_id", "kaynak_kayit_id", name="uq_kart_satiri_kaynak"),
        CheckConstraint(
            "satir_turu IN ('HARCAMA', 'IADE', 'IPTAL', 'ODEME', 'FAIZ', 'UCRET', "
            "'VERGI', 'NAKIT_AVANS', 'PUAN_BILGI')",
            name="satir_turu_gecerli",
        ),
        CheckConstraint("tutar>=0", name="tutar_negatif_degil"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kart_ekstresi_id: Mapped[int] = mapped_column(ForeignKey("kart_ekstresi.id"), index=True)
    kaynak_kayit_id: Mapped[int] = mapped_column(ForeignKey("kaynak_kayit.id"), unique=True)
    sira_no: Mapped[int] = mapped_column(Integer)
    islem_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    satir_turu: Mapped[str] = mapped_column(String(20))
    tutar: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    para_birimi: Mapped[str] = mapped_column(String(3))
    taksit_sirasi: Mapped[int | None] = mapped_column(Integer)
    toplam_taksit: Mapped[int | None] = mapped_column(Integer)
    aciklama: Mapped[str | None] = mapped_column(Text)
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


class KartTaksitPlani(Base):
    __tablename__ = "kart_taksit_plani"
    __table_args__ = (
        CheckConstraint(
            "orijinal_tutar IS NULL OR orijinal_tutar>0", name="orijinal_tutar_pozitif"
        ),
        CheckConstraint("toplam_taksit>1", name="toplam_taksit_gecerli"),
        CheckConstraint("durum IN ('AKTIF', 'TAMAMLANDI', 'IPTAL')", name="durum_gecerli"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kart_hesabi_id: Mapped[int] = mapped_column(ForeignKey("kart_hesabi.id"), index=True)
    kart_id: Mapped[int | None] = mapped_column(ForeignKey("kart.id"))
    kaynak_kayit_id: Mapped[int] = mapped_column(ForeignKey("kaynak_kayit.id"), unique=True)
    isyeri_id: Mapped[int | None] = mapped_column(ForeignKey("isyeri.id"))
    islem_tarihi: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    orijinal_tutar: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    toplam_taksit: Mapped[int] = mapped_column(Integer)
    durum: Mapped[str] = mapped_column(String(20))
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


class KartTaksiti(Base):
    __tablename__ = "kart_taksiti"
    __table_args__ = (
        UniqueConstraint("kart_taksit_plani_id", "sira_no", name="uq_kart_taksiti_sira"),
        CheckConstraint("sira_no>0", name="sira_no_pozitif"),
        CheckConstraint(
            "beklenen_tutar IS NULL OR beklenen_tutar>0", name="beklenen_tutar_pozitif"
        ),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kart_taksit_plani_id: Mapped[int] = mapped_column(
        ForeignKey("kart_taksit_plani.id"), index=True
    )
    sira_no: Mapped[int] = mapped_column(Integer)
    beklenen_donem: Mapped[str] = mapped_column(String(7))
    vade_tarihi: Mapped[date | None] = mapped_column(Date)
    beklenen_tutar: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


class KartTaksitYansimasi(Base):
    __tablename__ = "kart_taksit_yansimasi"
    __table_args__ = (
        UniqueConstraint("kart_taksiti_id", "kart_ekstresi_satiri_id", name="uq_taksit_yansimasi"),
        CheckConstraint("yansiyan_tutar>0", name="yansiyan_tutar_pozitif"),
        CheckConstraint(
            "mutabakat_durumu IN ('BEKLIYOR', 'ONAYLANDI', 'REDDEDILDI')",
            name="mutabakat_durumu_gecerli",
        ),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kart_taksiti_id: Mapped[int] = mapped_column(ForeignKey("kart_taksiti.id"), index=True)
    kart_ekstresi_satiri_id: Mapped[int] = mapped_column(
        ForeignKey("kart_ekstresi_satiri.id"), unique=True
    )
    yansiyan_tutar: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    mutabakat_durumu: Mapped[str] = mapped_column(String(20))
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


class KartHesabiOdemesi(Base):
    __tablename__ = "kart_hesabi_odemesi"
    __table_args__ = (
        CheckConstraint("odeme_tutari>0", name="odeme_tutari_pozitif"),
        CheckConstraint(
            "mutabakat_durumu IN ('BEKLIYOR', 'ONAYLANDI', 'REDDEDILDI')",
            name="mutabakat_durumu_gecerli",
        ),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kart_hesabi_id: Mapped[int] = mapped_column(ForeignKey("kart_hesabi.id"), index=True)
    islem_id: Mapped[int] = mapped_column(ForeignKey("islem.id"), unique=True)
    kaynak_kayit_id: Mapped[int | None] = mapped_column(ForeignKey("kaynak_kayit.id"))
    odeme_tarihi: Mapped[date] = mapped_column(Date)
    odeme_tutari: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    para_birimi: Mapped[str] = mapped_column(String(3))
    mutabakat_durumu: Mapped[str] = mapped_column(String(20))
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


class KartEkstresiOdemeDagitimi(Base):
    __tablename__ = "kart_ekstresi_odeme_dagitimi"
    __table_args__ = (
        UniqueConstraint(
            "kart_hesabi_odemesi_id", "kart_ekstresi_id", name="uq_kart_odeme_dagitim"
        ),
        CheckConstraint("dagitilan_tutar>0", name="dagitilan_tutar_pozitif"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kart_hesabi_odemesi_id: Mapped[int] = mapped_column(ForeignKey("kart_hesabi_odemesi.id"))
    kart_ekstresi_id: Mapped[int] = mapped_column(ForeignKey("kart_ekstresi.id"))
    dagitilan_tutar: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


class KrediOdemeOlayi(Base):
    __tablename__ = "kredi_odeme_olayi"
    __table_args__ = (
        CheckConstraint("toplam_tutar>0", name="toplam_tutar_pozitif"),
        CheckConstraint(
            "odeme_turu IN ('NORMAL', 'KISMI', 'EK_ODEME', 'GECIKMIS', 'ERKEN_KAPAMA', "
            "'NIHAI_KAPAMA', 'TERS_KAYIT')",
            name="odeme_turu_gecerli",
        ),
        CheckConstraint(
            "mutabakat_durumu IN ('BEKLIYOR', 'ONAYLANDI', 'REDDEDILDI')",
            name="mutabakat_durumu_gecerli",
        ),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kredi_sozlesmesi_id: Mapped[int] = mapped_column(ForeignKey("kredi_sozlesmesi.id"), index=True)
    islem_id: Mapped[int] = mapped_column(ForeignKey("islem.id"), unique=True)
    kaynak_kayit_id: Mapped[int | None] = mapped_column(ForeignKey("kaynak_kayit.id"))
    odeme_turu: Mapped[str] = mapped_column(String(20))
    odeme_tarihi: Mapped[date] = mapped_column(Date)
    toplam_tutar: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    para_birimi: Mapped[str] = mapped_column(String(3))
    mutabakat_durumu: Mapped[str] = mapped_column(String(20))
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


class KrediOdemeDagitimi(Base):
    __tablename__ = "kredi_odeme_dagitimi"
    __table_args__ = (
        UniqueConstraint(
            "kredi_odeme_olayi_id", "kredi_plan_taksiti_id", name="uq_kredi_odeme_dagitim"
        ),
        CheckConstraint("eslesen_tutar>0", name="eslesen_tutar_pozitif"),
        CheckConstraint(
            "mutabakat_durumu IN ('BEKLIYOR', 'ONAYLANDI', 'REDDEDILDI')",
            name="mutabakat_durumu_gecerli",
        ),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kredi_odeme_olayi_id: Mapped[int] = mapped_column(ForeignKey("kredi_odeme_olayi.id"))
    kredi_plan_taksiti_id: Mapped[int] = mapped_column(ForeignKey("kredi_plan_taksiti.id"))
    kaynak_kayit_id: Mapped[int | None] = mapped_column(ForeignKey("kaynak_kayit.id"))
    eslesen_tutar: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    bag_turu: Mapped[str] = mapped_column(String(30))
    mutabakat_durumu: Mapped[str] = mapped_column(String(20))
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


class KrediOdemeDagitimiBileseni(Base):
    __tablename__ = "kredi_odeme_dagitimi_bileseni"
    __table_args__ = (
        UniqueConstraint("kredi_odeme_dagitimi_id", "bilesen_turu", name="uq_kredi_odeme_bilesen"),
        CheckConstraint("gerceklesen_tutar>=0", name="tutar_negatif_degil"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kredi_odeme_dagitimi_id: Mapped[int] = mapped_column(ForeignKey("kredi_odeme_dagitimi.id"))
    kaynak_kayit_id: Mapped[int | None] = mapped_column(ForeignKey("kaynak_kayit.id"))
    bilesen_turu: Mapped[str] = mapped_column(String(40))
    gerceklesen_tutar: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    para_birimi: Mapped[str] = mapped_column(String(3))
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


class BordroOdemeEslesmesi(Base):
    __tablename__ = "bordro_odeme_eslesmesi"
    __table_args__ = (
        UniqueConstraint("bordro_kaydi_id", "islem_id", name="uq_bordro_odeme_eslesmesi"),
        CheckConstraint("eslesen_tutar>0", name="eslesen_tutar_pozitif"),
        CheckConstraint(
            "mutabakat_durumu IN ('BEKLIYOR', 'ONAYLANDI', 'REDDEDILDI')",
            name="mutabakat_durumu_gecerli",
        ),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    bordro_kaydi_id: Mapped[int] = mapped_column(ForeignKey("bordro_kaydi.id"), index=True)
    islem_id: Mapped[int] = mapped_column(ForeignKey("islem.id"), index=True)
    kaynak_kayit_id: Mapped[int | None] = mapped_column(ForeignKey("kaynak_kayit.id"))
    eslesen_tutar: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    mutabakat_durumu: Mapped[str] = mapped_column(String(20))
    eslesme_nedeni: Mapped[str] = mapped_column(String(250))
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))
