"""D6 - Kredi kanitlari.

Iki Faz A bulgusu burada kapatilir:

- B-20  Yeniden import taksitleri SILIP YENIDEN YAZIYORDU. V2'de her yeni
        plan belgesi yeni bir `kredi_odeme_plani` revizyonu acar; eski
        revizyon `ARSIV` durumuna gecer ve satirlari silinmez.
- B-18  Kaynak belgede ayrismayan `faiz`/`kkdf`/`bsmv` bilesenleri NULL
        yerine 0 yaziliyordu. V2'de ayrismamis bilesen icin SATIR YAZILMAZ;
        yalniz `FINANSMAN_MALIYETI` bileseni uretilir.

Aritmetik invariantlar (I-K1..I-K6) plan yazilirken zorunlu olarak
dogrulanir; ihlal halinde plan yazilmaz ve isleme karantinaya gecer.
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Identity,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from akilli_kasa.v2.temel import Base, OlusturmaAuditMixin, Pii, YasamDongusu, pii, tablo
from akilli_kasa.v2.tipler import KIMLIK, PARA, PARA_BIRIMI, TARIH, ZAMAN

#: `kredi_taksiti_bileseni.bilesen_turu` kapali kumesi.
#: Kaynak yalniz toplam finansman maliyeti veriyorsa yalniz
#: `FINANSMAN_MALIYETI` yazilir; maliyet UYDURULARAK BOLUNMEZ (V-L7).
KREDI_BILESEN_TURLERI = (
    "ANAPARA",
    "FAIZ",
    "KKDF",
    "BSMV",
    "FINANSMAN_MALIYETI",
    "DIGER",
)


class KrediOdemePlani(Base, OlusturmaAuditMixin):
    """Kredinin bir plan revizyonu.

    Yalnizca bir revizyon `GECERLI` olabilir; bu, kismi tekil indeksle
    uygulanir. Eski revizyon SILINMEZ, `ARSIV` durumuna gecer.
    """

    __tablename__ = "kredi_odeme_plani"
    __table_args__ = (
        UniqueConstraint("kredi_sozlesmesi_id", "revizyon_no", name="uq_kredi_plani_revizyon"),
        UniqueConstraint("id", "kredi_sozlesmesi_id", name="uq_kredi_plani_bilesik"),
        CheckConstraint("revizyon_no > 0", name="revizyon_no_pozitif"),
        CheckConstraint("durum IN ('GECERLI', 'ARSIV', 'IPTAL')", name="durum_gecerli"),
        CheckConstraint("toplam_taksit > 0", name="toplam_taksit_pozitif"),
        CheckConstraint(
            "ozet_kalan_taksit IS NULL OR ozet_kalan_taksit BETWEEN 0 AND toplam_taksit",
            name="ozet_kalan_taksit_gecerli",
        ),
        CheckConstraint(
            "ozet_kalan_borc IS NULL OR ozet_kalan_borc >= 0", name="ozet_kalan_borc_negatif_degil"
        ),
        tablo(YasamDongusu.APPEND_ONLY, "Kredinin bir plan revizyonu"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kredi_sozlesmesi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kredi_sozlesmesi.id"), index=True, info=pii(Pii.P0)
    )
    kaynak_dosya_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kaynak_dosya.id"), index=True, info=pii(Pii.P0)
    )
    revizyon_no: Mapped[int] = mapped_column(default=1, info=pii(Pii.P0))
    durum: Mapped[str] = mapped_column(String(20), default="GECERLI", info=pii(Pii.P0))
    gecerlilik_baslangici: Mapped[date] = mapped_column(TARIH, info=pii(Pii.P1))
    toplam_taksit: Mapped[int] = mapped_column(info=pii(Pii.P1))
    ozet_kalan_taksit: Mapped[int | None] = mapped_column(info=pii(Pii.P2))
    ozet_kalan_borc: Mapped[Decimal | None] = mapped_column(PARA, info=pii(Pii.P2))
    ozet_kapama_tutari: Mapped[Decimal | None] = mapped_column(PARA, info=pii(Pii.P2))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))


class KrediPlanTaksiti(Base, OlusturmaAuditMixin):
    """Plandaki tekil taksit.

    `kalan_anapara` monoton azalir ve son taksitte sifirdir (I-K2, I-K3);
    bu, plan yazilirken validator tarafindan dogrulanir.
    """

    __tablename__ = "kredi_plan_taksiti"
    __table_args__ = (
        UniqueConstraint(
            "kredi_odeme_plani_id", "taksit_sirasi", name="uq_kredi_plan_taksiti_sira"
        ),
        UniqueConstraint("id", "kredi_odeme_plani_id", name="uq_kredi_plan_taksiti_bilesik"),
        CheckConstraint("taksit_sirasi > 0", name="taksit_sirasi_pozitif"),
        CheckConstraint("brut_taksit > 0", name="brut_taksit_pozitif"),
        CheckConstraint("kalan_anapara >= 0", name="kalan_anapara_negatif_degil"),
        CheckConstraint(
            "durum IN ('BEKLIYOR', 'KISMI_ODENDI', 'ODENDI', 'GECIKMIS', 'IPTAL')",
            name="durum_gecerli",
        ),
        tablo(YasamDongusu.IMMUTABLE, "Plandaki tekil taksit"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kredi_odeme_plani_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kredi_odeme_plani.id"), index=True, info=pii(Pii.P0)
    )
    #: Taksidin turedigi ham satir.
    #:
    #: Taksit bir kanittan turer ve kendisinden de yukumluluk vadesi
    #: turer. Bu bag olmadan zincir ORTADA KOPAR: vade, kaynagina kadar
    #: izlenemez ve invariant G7.8 (kanitsiz yukumluluk donemi) ihlal
    #: edilir. Ihlali gercek veride bu kontrol yakaladi.
    kaynak_kayit_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kaynak_kayit.id"), index=True, info=pii(Pii.P0)
    )
    taksit_sirasi: Mapped[int] = mapped_column(info=pii(Pii.P1))
    vade_tarihi: Mapped[date] = mapped_column(TARIH, index=True, info=pii(Pii.P2))
    brut_taksit: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))
    kalan_anapara: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))
    durum: Mapped[str] = mapped_column(String(20), default="BEKLIYOR", info=pii(Pii.P0))


class KrediTaksitiBileseni(Base, OlusturmaAuditMixin):
    """Taksidin anapara/faiz/KKDF/BSMV ayrisimi.

    Kaynak belgede AYRISMAMIS bir bilesen icin satir YAZILMAZ.
    `0` yazmak yasaktir: `0` "bilinmiyor" degil "sifir tutar" anlamina
    gelir ve rapor katmanini yaniltir (bulgu B-18).
    """

    __tablename__ = "kredi_taksiti_bileseni"
    __table_args__ = (
        UniqueConstraint("kredi_plan_taksiti_id", "bilesen_turu", name="uq_kredi_taksit_bileseni"),
        CheckConstraint(
            "bilesen_turu IN (" + ", ".join(f"'{tur}'" for tur in KREDI_BILESEN_TURLERI) + ")",
            name="bilesen_turu_gecerli",
        ),
        CheckConstraint("tutar >= 0", name="tutar_negatif_degil"),
        tablo(YasamDongusu.IMMUTABLE, "Taksidin bilesen ayrisimi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kredi_plan_taksiti_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kredi_plan_taksiti.id"), index=True, info=pii(Pii.P0)
    )
    bilesen_turu: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    tutar: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))


class KrediOdemeOlayi(Base, OlusturmaAuditMixin):
    """Gercek kredi odeme olayi.

    Kredi kalan borcu ve kullandirim toplami tek seferlik gider DEGILDIR;
    gider yalniz bu olay uzerinden dogar (karar K-05).
    """

    __tablename__ = "kredi_odeme_olayi"
    __table_args__ = (
        CheckConstraint("tutar > 0", name="tutar_pozitif"),
        CheckConstraint(
            "odeme_turu IN ('TAKSIT', 'ARA_ODEME', 'KAPAMA', 'GECIKME_FAIZI')",
            name="odeme_turu_gecerli",
        ),
        tablo(YasamDongusu.APPEND_ONLY, "Gercek kredi odeme olayi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kredi_sozlesmesi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kredi_sozlesmesi.id"), index=True, info=pii(Pii.P0)
    )
    kaynak_kayit_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kaynak_kayit.id"), info=pii(Pii.P0)
    )
    odeme_tarihi: Mapped[date] = mapped_column(TARIH, index=True, info=pii(Pii.P2))
    odeme_turu: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    tutar: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))


class KrediOdemeDagitimi(Base, OlusturmaAuditMixin):
    """Odemenin plan taksitlerine dagitimi."""

    __tablename__ = "kredi_odeme_dagitimi"
    __table_args__ = (
        UniqueConstraint(
            "kredi_odeme_olayi_id", "kredi_plan_taksiti_id", name="uq_kredi_odeme_dagitimi"
        ),
        CheckConstraint("dagitilan_tutar > 0", name="dagitilan_tutar_pozitif"),
        tablo(YasamDongusu.APPEND_ONLY, "Kredi odemesinin taksitlere dagitimi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kredi_odeme_olayi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kredi_odeme_olayi.id"), index=True, info=pii(Pii.P0)
    )
    kredi_plan_taksiti_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kredi_plan_taksiti.id"), index=True, info=pii(Pii.P0)
    )
    dagitilan_tutar: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))


class KrediOdemeDagitimiBileseni(Base, OlusturmaAuditMixin):
    """Dagitimin bilesen kirilimi. Ayrismamis bilesen icin satir yazilmaz."""

    __tablename__ = "kredi_odeme_dagitimi_bileseni"
    __table_args__ = (
        UniqueConstraint(
            "kredi_odeme_dagitimi_id", "bilesen_turu", name="uq_kredi_dagitim_bileseni"
        ),
        CheckConstraint(
            "bilesen_turu IN (" + ", ".join(f"'{tur}'" for tur in KREDI_BILESEN_TURLERI) + ")",
            name="bilesen_turu_gecerli",
        ),
        CheckConstraint("tutar >= 0", name="tutar_negatif_degil"),
        tablo(YasamDongusu.APPEND_ONLY, "Kredi odeme dagitiminin bilesen kirilimi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kredi_odeme_dagitimi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kredi_odeme_dagitimi.id"), index=True, info=pii(Pii.P0)
    )
    bilesen_turu: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    tutar: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))


class KrediDurumGoruntusu(Base, OlusturmaAuditMixin):
    """Kalan borc ve sonraki taksit anlik goruntusu. Islem URETMEZ.

    Sonraki taksit yalniz KAYNAKTA BILINIYORSA yazilir; tahmin edilmez.
    """

    __tablename__ = "kredi_durum_goruntusu"
    __table_args__ = (
        UniqueConstraint(
            "kredi_sozlesmesi_id", "gozlem_zamani", "kaynak_sistemi", name="uq_kredi_durum_kaniti"
        ),
        CheckConstraint(
            "kalan_toplam_borc IS NULL OR kalan_toplam_borc >= 0",
            name="kalan_borc_negatif_degil",
        ),
        CheckConstraint(
            "kalan_taksit_adedi IS NULL OR kalan_taksit_adedi >= 0",
            name="kalan_taksit_negatif_degil",
        ),
        CheckConstraint(
            "(sonraki_taksit_tarihi IS NULL) = (sonraki_taksit_tutari IS NULL)",
            name="sonraki_taksit_alanlari_birlikte",
        ),
        tablo(YasamDongusu.APPEND_ONLY, "Kredi kalan borc ve sonraki taksit goruntusu"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kredi_sozlesmesi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kredi_sozlesmesi.id"), index=True, info=pii(Pii.P0)
    )
    kaynak_kayit_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kaynak_kayit.id"), info=pii(Pii.P0)
    )
    gozlem_zamani: Mapped[datetime] = mapped_column(ZAMAN, info=pii(Pii.P0))
    kaynak_sistemi: Mapped[str] = mapped_column(String(50), info=pii(Pii.P0))
    kalan_toplam_borc: Mapped[Decimal | None] = mapped_column(PARA, info=pii(Pii.P2))
    kalan_anapara: Mapped[Decimal | None] = mapped_column(PARA, info=pii(Pii.P2))
    kalan_taksit_adedi: Mapped[int | None] = mapped_column(info=pii(Pii.P2))
    sonraki_taksit_tarihi: Mapped[date | None] = mapped_column(TARIH, info=pii(Pii.P2))
    sonraki_taksit_tutari: Mapped[Decimal | None] = mapped_column(PARA, info=pii(Pii.P2))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))


Index(
    "uq_kredi_gecerli_plan",
    KrediOdemePlani.kredi_sozlesmesi_id,
    unique=True,
    postgresql_where=KrediOdemePlani.durum == "GECERLI",
)
Index("ix_kredi_plan_taksiti_vade", KrediPlanTaksiti.vade_tarihi, KrediPlanTaksiti.durum)
Index(
    "ix_kredi_durum_gozlem",
    KrediDurumGoruntusu.kredi_sozlesmesi_id,
    KrediDurumGoruntusu.gozlem_zamani.desc(),
)
