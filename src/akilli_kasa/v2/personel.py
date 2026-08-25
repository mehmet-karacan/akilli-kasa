"""D9 - Personel ve bordro.

Bordro belgesi banka maas hareketini IKINCI KEZ GELIR YAPMAZ;
`bordro_odeme_eslesmesi` ile ayni `islem`e baglanir (I-P3, karar K-05).

Bordro erisimi 2022-2026 araligini kapsar. `bordro_kaydi` uzerinde
HICBIR ALT TARIH SINIRI YOKTUR (karar K-08); bugunku global 2026 tabani
V2'de bulunmamaktadir.
"""

from datetime import date
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Identity,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from akilli_kasa.v2.temel import (
    Base,
    OlusturmaAuditMixin,
    Pii,
    TamAuditMixin,
    YasamDongusu,
    pii,
    tablo,
)
from akilli_kasa.v2.tipler import KIMLIK, ORAN, PARA, PARA_BIRIMI, TARIH

#: `bordro_kalemi.kalem_turu` kapali kumesi.
#: `BILGI` turu (SGK gun sayisi, kumulatif matrah vb.) I-P1 toplamlarina
#: GIRMEZ.
BORDRO_KALEM_TURLERI = (
    "KAZANC",
    "YASAL_KESINTI",
    "EK_KESINTI",
    "ISVEREN_MALIYETI",
    "BILGI",
)


class Personel(Base, TamAuditMixin):
    """Kisinin calisan kimligi."""

    __tablename__ = "personel"
    __table_args__ = (
        UniqueConstraint("kisi_id", name="uq_personel_kisi"),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.MUTABLE, "Kisinin calisan kimligi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kisi_id: Mapped[int] = mapped_column(KIMLIK, ForeignKey("kisi.id"), info=pii(Pii.P2))
    aciklama: Mapped[str | None] = mapped_column(Text, info=pii(Pii.P2))


class Istihdam(Base, TamAuditMixin):
    """Isveren-personel calisma donemi."""

    __tablename__ = "istihdam"
    __table_args__ = (
        CheckConstraint(
            "bitis_tarihi IS NULL OR bitis_tarihi >= baslangic_tarihi",
            name="donem_araligi_gecerli",
        ),
        CheckConstraint("durum IN ('AKTIF', 'SONA_ERDI')", name="durum_gecerli"),
        CheckConstraint(
            "durum <> 'SONA_ERDI' OR bitis_tarihi IS NOT NULL", name="sona_eren_istihdam_tarihli"
        ),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.DURUM_GECISLI, "Isveren-personel calisma donemi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    personel_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("personel.id"), index=True, info=pii(Pii.P0)
    )
    kurum_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kurum.id"), index=True, info=pii(Pii.P0)
    )
    kurum_birimi_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kurum_birimi.id"), info=pii(Pii.P0)
    )
    durum: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    unvan: Mapped[str | None] = mapped_column(String(150), info=pii(Pii.P2))
    baslangic_tarihi: Mapped[date] = mapped_column(TARIH, info=pii(Pii.P2))
    bitis_tarihi: Mapped[date | None] = mapped_column(TARIH, info=pii(Pii.P2))


class UcretSozlesmesi(Base, OlusturmaAuditMixin):
    """Ucret ve revizyonlari. Append-only: revizyon yeni satir acar."""

    __tablename__ = "ucret_sozlesmesi"
    __table_args__ = (
        UniqueConstraint("istihdam_id", "gecerlilik_baslangici", name="uq_ucret_gecerlilik"),
        CheckConstraint("brut_ucret > 0", name="brut_ucret_pozitif"),
        CheckConstraint(
            "artis_orani IS NULL OR artis_orani >= 0", name="artis_orani_negatif_degil"
        ),
        CheckConstraint(
            "gecerlilik_bitisi IS NULL OR gecerlilik_bitisi > gecerlilik_baslangici",
            name="gecerlilik_araligi_gecerli",
        ),
        tablo(YasamDongusu.APPEND_ONLY, "Ucret ve revizyonlari"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    istihdam_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("istihdam.id"), index=True, info=pii(Pii.P0)
    )
    kaynak_kayit_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kaynak_kayit.id"), info=pii(Pii.P0)
    )
    gecerlilik_baslangici: Mapped[date] = mapped_column(TARIH, info=pii(Pii.P2))
    gecerlilik_bitisi: Mapped[date | None] = mapped_column(TARIH, info=pii(Pii.P2))
    brut_ucret: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))
    artis_orani: Mapped[Decimal | None] = mapped_column(ORAN, info=pii(Pii.P2))


class YanHakTanimi(Base, TamAuditMixin):
    """Yan hak katalogu."""

    __tablename__ = "yan_hak_tanimi"
    __table_args__ = (
        CheckConstraint("trim(yan_hak_kodu) <> ''", name="yan_hak_kodu_bos_degil"),
        CheckConstraint("yan_hak_kodu = upper(yan_hak_kodu)", name="yan_hak_kodu_buyuk_harf"),
        CheckConstraint("olcu_birimi IN ('TUTAR', 'GUN', 'ADET')", name="olcu_birimi_gecerli"),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.KATALOG, "Yan hak katalogu"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    yan_hak_kodu: Mapped[str] = mapped_column(String(60), unique=True, info=pii(Pii.P0))
    ad: Mapped[str] = mapped_column(String(150), info=pii(Pii.P0))
    olcu_birimi: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    aciklama: Mapped[str | None] = mapped_column(Text, info=pii(Pii.P0))


class BordroKaydi(Base, OlusturmaAuditMixin):
    """Bir donem bordro belgesi.

    Donem tekilligi `(istihdam_id, donem_yili, donem_ayi)` uzerindedir.
    Alt tarih siniri YOKTUR; 2022 ve oncesi donemler yazilabilir (K-08).
    """

    __tablename__ = "bordro_kaydi"
    __table_args__ = (
        UniqueConstraint("istihdam_id", "donem_yili", "donem_ayi", name="uq_bordro_kaydi_donem"),
        CheckConstraint("donem_ayi BETWEEN 1 AND 12", name="donem_ayi_gecerli"),
        CheckConstraint("donem_yili BETWEEN 1900 AND 2999", name="donem_yili_gecerli"),
        CheckConstraint("net_odenen >= 0", name="net_odenen_negatif_degil"),
        CheckConstraint("brut_kazanc >= 0", name="brut_kazanc_negatif_degil"),
        CheckConstraint(
            "sgk_gun_sayisi IS NULL OR sgk_gun_sayisi BETWEEN 0 AND 31",
            name="sgk_gun_sayisi_gecerli",
        ),
        tablo(YasamDongusu.APPEND_ONLY, "Bir donem bordro belgesi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    istihdam_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("istihdam.id"), index=True, info=pii(Pii.P0)
    )
    kaynak_dosya_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kaynak_dosya.id"), index=True, info=pii(Pii.P0)
    )
    donem_yili: Mapped[int] = mapped_column(info=pii(Pii.P1))
    donem_ayi: Mapped[int] = mapped_column(info=pii(Pii.P1))
    odeme_tarihi: Mapped[date | None] = mapped_column(TARIH, info=pii(Pii.P2))
    brut_kazanc: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))
    net_odenen: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))
    sgk_gun_sayisi: Mapped[int | None] = mapped_column(info=pii(Pii.P2))


class BordroKalemi(Base, OlusturmaAuditMixin):
    """Bordro icindeki normalize satir.

    Butun bordro satirlari normalize kalem olarak yazilir; serbest metin
    blok SAKLANMAZ (I-P2).
    """

    __tablename__ = "bordro_kalemi"
    __table_args__ = (
        UniqueConstraint("bordro_kaydi_id", "sira_no", name="uq_bordro_kalemi_sira"),
        CheckConstraint("sira_no > 0", name="sira_no_pozitif"),
        CheckConstraint(
            "kalem_turu IN (" + ", ".join(f"'{tur}'" for tur in BORDRO_KALEM_TURLERI) + ")",
            name="kalem_turu_gecerli",
        ),
        CheckConstraint("tutar >= 0", name="tutar_negatif_degil"),
        CheckConstraint("trim(kalem_adi) <> ''", name="kalem_adi_bos_degil"),
        tablo(YasamDongusu.IMMUTABLE, "Bordro icindeki normalize satir"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    bordro_kaydi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("bordro_kaydi.id"), index=True, info=pii(Pii.P0)
    )
    kaynak_kayit_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kaynak_kayit.id"), info=pii(Pii.P0)
    )
    sira_no: Mapped[int] = mapped_column(info=pii(Pii.P0))
    kalem_turu: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    kalem_adi: Mapped[str] = mapped_column(String(150), info=pii(Pii.P2))
    tutar: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))


class BordroYanHak(Base, OlusturmaAuditMixin):
    """Donemdeki yan hak kullanimi."""

    __tablename__ = "bordro_yan_hak"
    __table_args__ = (
        UniqueConstraint("bordro_kaydi_id", "yan_hak_tanimi_id", name="uq_bordro_yan_hak"),
        CheckConstraint("miktar >= 0", name="miktar_negatif_degil"),
        tablo(YasamDongusu.IMMUTABLE, "Donemdeki yan hak kullanimi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    bordro_kaydi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("bordro_kaydi.id"), index=True, info=pii(Pii.P0)
    )
    yan_hak_tanimi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("yan_hak_tanimi.id"), index=True, info=pii(Pii.P0)
    )
    miktar: Mapped[Decimal] = mapped_column(ORAN, info=pii(Pii.P2))


class UcretBildirimiKaniti(Base, OlusturmaAuditMixin):
    """Ucret artisi, prim veya ozel odul belgesi."""

    __tablename__ = "ucret_bildirimi_kaniti"
    __table_args__ = (
        CheckConstraint(
            "bildirim_turu IN ('UCRET_ARTISI', 'PRIM', 'OZEL_ODUL')",
            name="bildirim_turu_gecerli",
        ),
        CheckConstraint("net_tutar IS NULL OR net_tutar >= 0", name="net_tutar_negatif_degil"),
        CheckConstraint(
            "bildirim_turu <> 'UCRET_ARTISI' OR gecerlilik_tarihi IS NOT NULL",
            name="ucret_artisi_gecerlilik_tasir",
        ),
        CheckConstraint(
            "bildirim_turu = 'UCRET_ARTISI' OR net_tutar IS NOT NULL",
            name="prim_net_tutar_tasir",
        ),
        tablo(YasamDongusu.APPEND_ONLY, "Ucret artisi, prim veya ozel odul belgesi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    istihdam_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("istihdam.id"), index=True, info=pii(Pii.P0)
    )
    kaynak_dosya_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kaynak_dosya.id"), index=True, info=pii(Pii.P0)
    )
    ucret_sozlesmesi_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("ucret_sozlesmesi.id"), info=pii(Pii.P0)
    )
    bildirim_turu: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    bildirim_tarihi: Mapped[date | None] = mapped_column(TARIH, info=pii(Pii.P2))
    gecerlilik_tarihi: Mapped[date | None] = mapped_column(TARIH, info=pii(Pii.P2))
    net_tutar: Mapped[Decimal | None] = mapped_column(PARA, info=pii(Pii.P2))
    artis_orani: Mapped[Decimal | None] = mapped_column(ORAN, info=pii(Pii.P2))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))


class BordroOdemeEslesmesi(Base, OlusturmaAuditMixin):
    """Bordro ile banka maas hareketinin bagi.

    Bu tablo, bordronun banka maas hareketini ikinci kez gelir yapmasini
    engelleyen kanittir (I-P3).
    """

    __tablename__ = "bordro_odeme_eslesmesi"
    __table_args__ = (
        UniqueConstraint("bordro_kaydi_id", "islem_id", name="uq_bordro_odeme_eslesmesi"),
        CheckConstraint("eslesen_tutar > 0", name="eslesen_tutar_pozitif"),
        CheckConstraint(
            "eslesme_yontemi IN ('OTOMATIK_YUKSEK_GUVEN', 'MANUEL_ONAY', 'KAYNAK_BELGESI')",
            name="eslesme_yontemi_gecerli",
        ),
        CheckConstraint(
            "eslesme_durumu IN ('ACIK', 'ONAYLANDI', 'REDDEDILDI')", name="eslesme_durumu_gecerli"
        ),
        tablo(YasamDongusu.APPEND_ONLY, "Bordro ile banka maas hareketinin bagi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    bordro_kaydi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("bordro_kaydi.id"), index=True, info=pii(Pii.P0)
    )
    islem_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("islem.id"), index=True, info=pii(Pii.P0)
    )
    eslesen_tutar: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))
    eslesme_yontemi: Mapped[str] = mapped_column(String(30), info=pii(Pii.P0))
    eslesme_durumu: Mapped[str] = mapped_column(String(20), default="ACIK", info=pii(Pii.P0))


Index("ix_bordro_kaydi_donem", BordroKaydi.donem_yili, BordroKaydi.donem_ayi)
Index("ix_istihdam_donem", Istihdam.personel_id, Istihdam.baslangic_tarihi)
Index(
    "ix_ucret_sozlesmesi_gecerlilik",
    UcretSozlesmesi.istihdam_id,
    UcretSozlesmesi.gecerlilik_baslangici,
)
