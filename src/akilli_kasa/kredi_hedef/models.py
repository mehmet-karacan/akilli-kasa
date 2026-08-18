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


class KrediSozlesmesi(Base):
    __tablename__ = "kredi_sozlesmesi"
    __table_args__ = (
        CheckConstraint(
            "kredi_turu IN ('IHTIYAC', 'KONUT', 'TASIT', 'TICARI', 'DIGER')",
            name="kredi_turu_gecerli",
        ),
        CheckConstraint("durum IN ('AKTIF', 'KAPALI', 'IPTAL')", name="durum_gecerli"),
        CheckConstraint(
            "kapanis_turu IS NULL OR kapanis_turu IN ('NORMAL', 'ERKEN', 'YAPILANDIRMA', 'IPTAL')",
            name="kapanis_turu_gecerli",
        ),
        CheckConstraint(
            "length(sozlesme_referansi)=4",
            name="sozlesme_referansi_gecerli",
        ),
        CheckConstraint("kredi_tutari>0", name="kredi_tutari_pozitif"),
        CheckConstraint("sozlesme_faiz_orani>=0", name="faiz_orani_negatif_degil"),
        CheckConstraint("toplam_taksit_sayisi>0", name="taksit_sayisi_pozitif"),
        CheckConstraint(
            "planlanan_bitis_tarihi IS NULL OR planlanan_bitis_tarihi>=kullandirim_tarihi",
            name="planlanan_tarih_araligi_gecerli",
        ),
        CheckConstraint(
            "gercek_kapanis_tarihi IS NULL OR gercek_kapanis_tarihi>=kullandirim_tarihi",
            name="gercek_tarih_araligi_gecerli",
        ),
        CheckConstraint(
            "length(para_birimi)=3 AND para_birimi=upper(para_birimi)",
            name="para_birimi_gecerli",
        ),
        CheckConstraint("versiyon_no>=1", name="versiyon_no_pozitif"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    finansal_urun_id: Mapped[int] = mapped_column(ForeignKey("finansal_urun.id"), unique=True)
    bagli_odeme_banka_hesabi_id: Mapped[int | None] = mapped_column(ForeignKey("banka_hesabi.id"))
    kredi_turu: Mapped[str] = mapped_column(String(20))
    sozlesme_referansi: Mapped[str] = mapped_column(String(4))
    durum: Mapped[str] = mapped_column(String(20))
    kullandirim_tarihi: Mapped[date] = mapped_column(Date)
    planlanan_bitis_tarihi: Mapped[date | None] = mapped_column(Date)
    gercek_kapanis_tarihi: Mapped[date | None] = mapped_column(Date)
    kapanis_turu: Mapped[str | None] = mapped_column(String(20))
    kapanis_nedeni: Mapped[str | None] = mapped_column(String(150))
    kredi_tutari: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    sozlesme_faiz_orani: Mapped[Decimal] = mapped_column(Numeric(8, 4))
    toplam_taksit_sayisi: Mapped[int] = mapped_column()
    para_birimi: Mapped[str] = mapped_column(String(3))
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))
    guncellenme_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    guncelleyen_kullanici_id: Mapped[int | None] = mapped_column(ForeignKey("kullanici.id"))
    versiyon_no: Mapped[int] = mapped_column(default=1)


Index("ix_kredi_sozlesmesi_odeme_hesabi", KrediSozlesmesi.bagli_odeme_banka_hesabi_id)
Index("ix_kredi_sozlesmesi_durum", KrediSozlesmesi.durum)
Index("ix_kredi_sozlesmesi_olusturan", KrediSozlesmesi.olusturan_kullanici_id)
Index("ix_kredi_sozlesmesi_guncelleyen", KrediSozlesmesi.guncelleyen_kullanici_id)


class KrediOdemePlani(Base):
    __tablename__ = "kredi_odeme_plani"
    __table_args__ = (
        UniqueConstraint("kredi_sozlesmesi_id", "revizyon_no", name="uq_kredi_plan_revizyon"),
        CheckConstraint("revizyon_no>=1", name="revizyon_no_pozitif"),
        CheckConstraint(
            "durum IN ('TASLAK', 'GECERLI', 'YERINE_GECTI', 'IPTAL')",
            name="durum_gecerli",
        ),
        CheckConstraint(
            "plan_nedeni IN ('ILK_PLAN', 'YAPILANDIRMA', 'ERTELEME', 'DUZELTME')",
            name="plan_nedeni_gecerli",
        ),
        CheckConstraint(
            "gecerlilik_bitis_tarihi IS NULL OR "
            "gecerlilik_bitis_tarihi>=gecerlilik_baslangic_tarihi",
            name="tarih_araligi_gecerli",
        ),
        CheckConstraint("versiyon_no>=1", name="versiyon_no_pozitif"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kredi_sozlesmesi_id: Mapped[int] = mapped_column(ForeignKey("kredi_sozlesmesi.id"), index=True)
    yerine_gectigi_plan_id: Mapped[int | None] = mapped_column(
        ForeignKey("kredi_odeme_plani.id"), unique=True
    )
    kaynak_dosya_id: Mapped[int] = mapped_column(ForeignKey("kaynak_dosya.id"), unique=True)
    revizyon_no: Mapped[int] = mapped_column()
    gecerlilik_baslangic_tarihi: Mapped[date] = mapped_column(Date)
    gecerlilik_bitis_tarihi: Mapped[date | None] = mapped_column(Date)
    plan_nedeni: Mapped[str] = mapped_column(String(20))
    durum: Mapped[str] = mapped_column(String(20))
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))
    guncellenme_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    guncelleyen_kullanici_id: Mapped[int | None] = mapped_column(ForeignKey("kullanici.id"))
    versiyon_no: Mapped[int] = mapped_column(default=1)


Index("ix_kredi_plan_durum", KrediOdemePlani.kredi_sozlesmesi_id, KrediOdemePlani.durum)
Index(
    "uq_kredi_gecerli_plan",
    KrediOdemePlani.kredi_sozlesmesi_id,
    unique=True,
    sqlite_where=KrediOdemePlani.durum == "GECERLI",
    postgresql_where=KrediOdemePlani.durum == "GECERLI",
)
Index("ix_kredi_plan_olusturan", KrediOdemePlani.olusturan_kullanici_id)
Index("ix_kredi_plan_guncelleyen", KrediOdemePlani.guncelleyen_kullanici_id)


class KrediPlanTaksiti(Base):
    __tablename__ = "kredi_plan_taksiti"
    __table_args__ = (
        UniqueConstraint("kredi_odeme_plani_id", "sira_no", name="uq_kredi_taksit_sira"),
        CheckConstraint("sira_no>0", name="sira_no_pozitif"),
        CheckConstraint("planlanan_taksit_tutari>0", name="taksit_tutari_pozitif"),
        CheckConstraint("plan_sonrasi_kalan_anapara>=0", name="kalan_anapara_negatif_degil"),
        CheckConstraint(
            "istisna_durumu IS NULL OR istisna_durumu IN ('ERTELENDI', 'ATLANDI', 'DUZELTILDI')",
            name="istisna_durumu_gecerli",
        ),
        CheckConstraint(
            "length(para_birimi)=3 AND para_birimi=upper(para_birimi)",
            name="para_birimi_gecerli",
        ),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kredi_odeme_plani_id: Mapped[int] = mapped_column(
        ForeignKey("kredi_odeme_plani.id"), index=True
    )
    kaynak_kayit_id: Mapped[int | None] = mapped_column(ForeignKey("kaynak_kayit.id"))
    sira_no: Mapped[int] = mapped_column()
    vade_tarihi: Mapped[date] = mapped_column(Date)
    planlanan_taksit_tutari: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    plan_sonrasi_kalan_anapara: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    para_birimi: Mapped[str] = mapped_column(String(3))
    istisna_durumu: Mapped[str | None] = mapped_column(String(20))
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


Index("ix_kredi_plan_taksit_vade", KrediPlanTaksiti.vade_tarihi)
Index("ix_kredi_plan_taksit_kaynak", KrediPlanTaksiti.kaynak_kayit_id)
Index("ix_kredi_plan_taksit_olusturan", KrediPlanTaksiti.olusturan_kullanici_id)


class KrediTaksitiBileseni(Base):
    __tablename__ = "kredi_taksiti_bileseni"
    __table_args__ = (
        UniqueConstraint("kredi_plan_taksiti_id", "bilesen_turu", name="uq_kredi_taksit_bilesen"),
        CheckConstraint(
            "bilesen_turu IN ('ANAPARA', 'FAIZ', 'KKDF', 'BSMV', 'SIGORTA', "
            "'KOMISYON', 'GECIKME_FAIZI', 'DIGER', 'AYRISMAYAN_FINANSMAN_MALIYETI')",
            name="bilesen_turu_gecerli",
        ),
        CheckConstraint("planlanan_tutar>=0", name="planlanan_tutar_negatif_degil"),
        CheckConstraint(
            "toplama_etkisi IN ('EKLE', 'CIKAR', 'BILGI')",
            name="toplama_etkisi_gecerli",
        ),
        CheckConstraint(
            "length(para_birimi)=3 AND para_birimi=upper(para_birimi)",
            name="para_birimi_gecerli",
        ),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kredi_plan_taksiti_id: Mapped[int] = mapped_column(
        ForeignKey("kredi_plan_taksiti.id"), index=True
    )
    kaynak_kayit_id: Mapped[int | None] = mapped_column(ForeignKey("kaynak_kayit.id"))
    bilesen_turu: Mapped[str] = mapped_column(String(40))
    planlanan_tutar: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    toplama_etkisi: Mapped[str] = mapped_column(String(10))
    para_birimi: Mapped[str] = mapped_column(String(3))
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


Index("ix_kredi_bilesen_kaynak", KrediTaksitiBileseni.kaynak_kayit_id)
Index("ix_kredi_bilesen_olusturan", KrediTaksitiBileseni.olusturan_kullanici_id)


class KrediDurumGoruntusu(Base):
    __tablename__ = "kredi_durum_goruntusu"
    __table_args__ = (
        UniqueConstraint(
            "kredi_sozlesmesi_id",
            "durum_zamani",
            "kaynak_sistemi",
            name="uq_kredi_durum_kaniti",
        ),
        CheckConstraint(
            "(kalan_anapara IS NULL OR kalan_anapara>=0) AND "
            "(kalan_toplam_borc IS NULL OR kalan_toplam_borc>=0) AND "
            "(kapama_tutari IS NULL OR kapama_tutari>=0) AND "
            "(blokeli_tutar IS NULL OR blokeli_tutar>=0) AND "
            "(sonraki_taksit_tutari IS NULL OR sonraki_taksit_tutari>=0)",
            name="tutarlar_negatif_degil",
        ),
        CheckConstraint(
            "(odenen_taksit_sayisi IS NULL OR odenen_taksit_sayisi>=0) AND "
            "(kalan_taksit_sayisi IS NULL OR kalan_taksit_sayisi>=0)",
            name="sayilar_negatif_degil",
        ),
        CheckConstraint(
            "length(para_birimi)=3 AND para_birimi=upper(para_birimi)",
            name="para_birimi_gecerli",
        ),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(), primary_key=True)
    kredi_sozlesmesi_id: Mapped[int] = mapped_column(ForeignKey("kredi_sozlesmesi.id"), index=True)
    kaynak_dosya_id: Mapped[int] = mapped_column(ForeignKey("kaynak_dosya.id"), index=True)
    durum_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    kalan_anapara: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    kalan_toplam_borc: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    kapama_tutari: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    odenen_taksit_sayisi: Mapped[int | None] = mapped_column()
    kalan_taksit_sayisi: Mapped[int | None] = mapped_column()
    blokeli_tutar: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    bloke_cozulme_tarihi: Mapped[date | None] = mapped_column(Date)
    sonraki_taksit_tarihi: Mapped[date | None] = mapped_column(Date)
    sonraki_taksit_tutari: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    para_birimi: Mapped[str] = mapped_column(String(3))
    kaynak_sistemi: Mapped[str] = mapped_column(String(50))
    aciklama: Mapped[str | None] = mapped_column(Text)
    uuid: Mapped[uuid_lib.UUID] = mapped_column(Uuid, default=uuid_lib.uuid4, unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    olusturan_kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanici.id"))


Index(
    "ix_kredi_durum_zamani",
    KrediDurumGoruntusu.kredi_sozlesmesi_id,
    KrediDurumGoruntusu.durum_zamani,
)
Index("ix_kredi_durum_olusturan", KrediDurumGoruntusu.olusturan_kullanici_id)
