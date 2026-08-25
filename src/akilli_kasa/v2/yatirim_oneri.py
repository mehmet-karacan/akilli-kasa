"""D12 - Yatirim ve oneri (extension point).

Her iki alt domain de FEATURE FLAG arkasindadir ve Faz B'de veri uretmez;
sema kurulur, islevsellik Faz G kapsamindadir (karar K-10).

Baglayici guvenlik sinirlari:

    I-A1  onerim; veri_kesim_zamani, model_surumu, harness_surumu ve
          aciklama alanlarini NOT NULL tasir
    I-A2  her onerim en az bir onerim_kaniti tasir; kanitsiz oneri yazilamaz
    I-A3  ajan hicbir finansal tabloya yazamaz; yazma yalniz onerim_onayi
          'ONAYLANDI' olduktan sonra kullanici oturumunda gerceklesir
    I-A4  ajan_calistirma.gonderilen_baglam ham belge, ham OCR metni veya
          P3 sinifi hicbir alan icermez
    I-A5  onerim_onayi IMMUTABLE'dir; onay geri alinmaz, yeni karar yazilir
"""

from datetime import date, datetime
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
from sqlalchemy.dialects.postgresql import JSONB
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
from akilli_kasa.v2.tipler import KIMLIK, ORAN, PARA, PARA_BIRIMI, TARIH, ZAMAN


class YatirimHesabi(Base, TamAuditMixin):
    """Araci kurum veya platform hesabi."""

    __tablename__ = "yatirim_hesabi"
    __table_args__ = (
        CheckConstraint("durum IN ('AKTIF', 'KAPALI')", name="durum_gecerli"),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.DURUM_GECISLI, "Araci kurum veya platform hesabi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    finansal_urun_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("finansal_urun.id"), unique=True, info=pii(Pii.P0)
    )
    durum: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    hesap_numarasi_sonu: Mapped[str | None] = mapped_column(String(4), info=pii(Pii.P1))


class YatirimAraci(Base, TamAuditMixin):
    """Enstruman katalogu (hisse, fon, doviz, kiymetli maden)."""

    __tablename__ = "yatirim_araci"
    __table_args__ = (
        CheckConstraint("trim(sembol) <> ''", name="sembol_bos_degil"),
        CheckConstraint("sembol = upper(sembol)", name="sembol_buyuk_harf"),
        CheckConstraint(
            "arac_turu IN ('HISSE', 'FON', 'DOVIZ', 'KIYMETLI_MADEN', 'TAHVIL', 'DIGER')",
            name="arac_turu_gecerli",
        ),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.KATALOG, "Yatirim enstrumani katalogu"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    sembol: Mapped[str] = mapped_column(String(30), unique=True, info=pii(Pii.P0))
    ad: Mapped[str] = mapped_column(String(150), info=pii(Pii.P0))
    arac_turu: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))


class YatirimIslemi(Base, OlusturmaAuditMixin):
    """Alis, satis veya temettu olayi."""

    __tablename__ = "yatirim_islemi"
    __table_args__ = (
        CheckConstraint(
            "islem_turu IN ('ALIS', 'SATIS', 'TEMETTU', 'BEDELSIZ', 'UCRET')",
            name="islem_turu_gecerli",
        ),
        CheckConstraint("miktar > 0", name="miktar_pozitif"),
        CheckConstraint("birim_fiyat >= 0", name="birim_fiyat_negatif_degil"),
        CheckConstraint("toplam_tutar >= 0", name="toplam_tutar_negatif_degil"),
        tablo(YasamDongusu.IMMUTABLE, "Yatirim alis/satis/temettu olayi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    yatirim_hesabi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("yatirim_hesabi.id"), index=True, info=pii(Pii.P0)
    )
    yatirim_araci_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("yatirim_araci.id"), index=True, info=pii(Pii.P0)
    )
    islem_id: Mapped[int | None] = mapped_column(KIMLIK, ForeignKey("islem.id"), info=pii(Pii.P0))
    kaynak_kayit_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kaynak_kayit.id"), info=pii(Pii.P0)
    )
    islem_turu: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    islem_tarihi: Mapped[date] = mapped_column(TARIH, index=True, info=pii(Pii.P2))
    miktar: Mapped[Decimal] = mapped_column(ORAN, info=pii(Pii.P2))
    birim_fiyat: Mapped[Decimal] = mapped_column(ORAN, info=pii(Pii.P2))
    toplam_tutar: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))


class YatirimLotu(Base, TamAuditMixin):
    """Maliyet takibi icin lot."""

    __tablename__ = "yatirim_lotu"
    __table_args__ = (
        CheckConstraint("acilis_miktari > 0", name="acilis_miktari_pozitif"),
        CheckConstraint("kalan_miktar >= 0", name="kalan_miktar_negatif_degil"),
        CheckConstraint("kalan_miktar <= acilis_miktari", name="kalan_miktar_acilisi_asmaz"),
        CheckConstraint("durum IN ('ACIK', 'KAPANDI')", name="durum_gecerli"),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.DURUM_GECISLI, "Maliyet takibi icin yatirim lotu"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    yatirim_islemi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("yatirim_islemi.id"), index=True, info=pii(Pii.P0)
    )
    acilis_miktari: Mapped[Decimal] = mapped_column(ORAN, info=pii(Pii.P2))
    kalan_miktar: Mapped[Decimal] = mapped_column(ORAN, info=pii(Pii.P2))
    birim_maliyet: Mapped[Decimal] = mapped_column(ORAN, info=pii(Pii.P2))
    durum: Mapped[str] = mapped_column(String(20), default="ACIK", info=pii(Pii.P0))


class PiyasaFiyati(Base, OlusturmaAuditMixin):
    """Arac ve tarih bazli fiyat."""

    __tablename__ = "piyasa_fiyati"
    __table_args__ = (
        UniqueConstraint(
            "yatirim_araci_id", "fiyat_tarihi", "kaynak_sistemi", name="uq_piyasa_fiyati"
        ),
        CheckConstraint("fiyat >= 0", name="fiyat_negatif_degil"),
        tablo(YasamDongusu.APPEND_ONLY, "Arac ve tarih bazli piyasa fiyati"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    yatirim_araci_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("yatirim_araci.id"), index=True, info=pii(Pii.P0)
    )
    fiyat_tarihi: Mapped[date] = mapped_column(TARIH, index=True, info=pii(Pii.P0))
    kaynak_sistemi: Mapped[str] = mapped_column(String(50), info=pii(Pii.P0))
    fiyat: Mapped[Decimal] = mapped_column(ORAN, info=pii(Pii.P0))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))


class YatirimPozisyonGoruntusu(Base, OlusturmaAuditMixin):
    """Anlik pozisyon goruntusu. Islem URETMEZ."""

    __tablename__ = "yatirim_pozisyon_goruntusu"
    __table_args__ = (
        UniqueConstraint(
            "yatirim_hesabi_id",
            "yatirim_araci_id",
            "gozlem_zamani",
            name="uq_yatirim_pozisyon_kaniti",
        ),
        CheckConstraint("miktar >= 0", name="miktar_negatif_degil"),
        tablo(YasamDongusu.APPEND_ONLY, "Anlik yatirim pozisyon goruntusu"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    yatirim_hesabi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("yatirim_hesabi.id"), index=True, info=pii(Pii.P0)
    )
    yatirim_araci_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("yatirim_araci.id"), index=True, info=pii(Pii.P0)
    )
    gozlem_zamani: Mapped[datetime] = mapped_column(ZAMAN, info=pii(Pii.P0))
    miktar: Mapped[Decimal] = mapped_column(ORAN, info=pii(Pii.P2))
    guncel_deger: Mapped[Decimal | None] = mapped_column(PARA, info=pii(Pii.P2))
    maliyet_degeri: Mapped[Decimal | None] = mapped_column(PARA, info=pii(Pii.P2))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))


class AjanBaglantiProfili(Base, TamAuditMixin):
    """Ajan/harness baglanti tanimi.

    `erisim_modu` VARSAYILAN OLARAK `SALT_OKUNUR`'dur (I-A3).
    """

    __tablename__ = "ajan_baglanti_profili"
    __table_args__ = (
        CheckConstraint("trim(profil_kodu) <> ''", name="profil_kodu_bos_degil"),
        CheckConstraint(
            "erisim_modu IN ('SALT_OKUNUR', 'ONAYLI_YAZMA')", name="erisim_modu_gecerli"
        ),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.MUTABLE, "Ajan/harness baglanti tanimi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    profil_kodu: Mapped[str] = mapped_column(String(60), unique=True, info=pii(Pii.P0))
    ad: Mapped[str] = mapped_column(String(150), info=pii(Pii.P0))
    erisim_modu: Mapped[str] = mapped_column(String(20), default="SALT_OKUNUR", info=pii(Pii.P0))
    aktif_mi: Mapped[bool] = mapped_column(default=False, info=pii(Pii.P0))


class OnerimIstegi(Base, OlusturmaAuditMixin):
    """Kullanicinin oneri talebi."""

    __tablename__ = "onerim_istegi"
    __table_args__ = (
        CheckConstraint("trim(istek_metni) <> ''", name="istek_metni_bos_degil"),
        tablo(YasamDongusu.APPEND_ONLY, "Kullanicinin oneri talebi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    istek_metni: Mapped[str] = mapped_column(Text, info=pii(Pii.P1))
    istek_zamani: Mapped[datetime] = mapped_column(ZAMAN, info=pii(Pii.P0))


class AjanCalistirma(Base, OlusturmaAuditMixin):
    """Tekil ajan kosusu.

    `gonderilen_baglam` ham belge, ham OCR metni veya P3 sinifi hicbir
    alan ICEREMEZ (I-A4); yalniz maskeli ve toplulastirilmis gorunum.
    """

    __tablename__ = "ajan_calistirma"
    __table_args__ = (
        CheckConstraint("durum IN ('BASLADI', 'TAMAMLANDI', 'BASARISIZ')", name="durum_gecerli"),
        CheckConstraint("trim(model_surumu) <> ''", name="model_surumu_bos_degil"),
        CheckConstraint("trim(harness_surumu) <> ''", name="harness_surumu_bos_degil"),
        tablo(YasamDongusu.APPEND_ONLY, "Tekil ajan kosusu"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    ajan_baglanti_profili_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("ajan_baglanti_profili.id"), index=True, info=pii(Pii.P0)
    )
    onerim_istegi_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("onerim_istegi.id"), index=True, info=pii(Pii.P0)
    )
    durum: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    model_surumu: Mapped[str] = mapped_column(String(60), info=pii(Pii.P0))
    harness_surumu: Mapped[str] = mapped_column(String(60), info=pii(Pii.P0))
    baslama_zamani: Mapped[datetime] = mapped_column(ZAMAN, info=pii(Pii.P0))
    bitis_zamani: Mapped[datetime | None] = mapped_column(ZAMAN, info=pii(Pii.P0))
    gonderilen_baglam: Mapped[dict[str, object] | None] = mapped_column(JSONB, info=pii(Pii.P1))


class Onerim(Base, OlusturmaAuditMixin):
    """Uretilen oneri. Zorunlu alanlar I-A1 geregi NOT NULL'dur."""

    __tablename__ = "onerim"
    __table_args__ = (
        CheckConstraint("trim(baslik) <> ''", name="baslik_bos_degil"),
        CheckConstraint("trim(aciklama) <> ''", name="aciklama_bos_degil"),
        CheckConstraint("trim(model_surumu) <> ''", name="model_surumu_bos_degil"),
        CheckConstraint("trim(harness_surumu) <> ''", name="harness_surumu_bos_degil"),
        tablo(YasamDongusu.APPEND_ONLY, "Uretilen oneri"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    ajan_calistirma_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("ajan_calistirma.id"), index=True, info=pii(Pii.P0)
    )
    baslik: Mapped[str] = mapped_column(String(200), info=pii(Pii.P2))
    aciklama: Mapped[str] = mapped_column(Text, info=pii(Pii.P2))
    veri_kesim_zamani: Mapped[datetime] = mapped_column(ZAMAN, info=pii(Pii.P0))
    model_surumu: Mapped[str] = mapped_column(String(60), info=pii(Pii.P0))
    harness_surumu: Mapped[str] = mapped_column(String(60), info=pii(Pii.P0))


class OnerimKaniti(Base, OlusturmaAuditMixin):
    """Onerinin dayandigi kanit. Kanitsiz oneri yazilamaz (I-A2)."""

    __tablename__ = "onerim_kaniti"
    __table_args__ = (
        CheckConstraint(
            "kanit_turu IN ('TURETILMIS_OZET', 'SNAPSHOT', 'YUKUMLULUK', 'ISLEM_TOPLAMI')",
            name="kanit_turu_gecerli",
        ),
        CheckConstraint("trim(referans) <> ''", name="referans_bos_degil"),
        tablo(YasamDongusu.IMMUTABLE, "Onerinin dayandigi kanit"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    onerim_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("onerim.id"), index=True, info=pii(Pii.P0)
    )
    kanit_turu: Mapped[str] = mapped_column(String(30), info=pii(Pii.P0))
    referans: Mapped[str] = mapped_column(String(250), info=pii(Pii.P1))


class OnerimOnayi(Base, OlusturmaAuditMixin):
    """Kullanici onayi veya reddi.

    IMMUTABLE'dir: onay geri alinmaz, yeni karar yazilir (I-A5).
    Ajan hicbir finansal kaydi bu onay olmadan degistiremez (I-A3).
    """

    __tablename__ = "onerim_onayi"
    __table_args__ = (
        CheckConstraint("karar IN ('ONAYLANDI', 'REDDEDILDI')", name="karar_gecerli"),
        tablo(YasamDongusu.IMMUTABLE, "Oneri hakkinda kullanici karari"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    onerim_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("onerim.id"), index=True, info=pii(Pii.P0)
    )
    karar: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    karar_veren_kullanici_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kullanici.id"), info=pii(Pii.P0)
    )
    karar_zamani: Mapped[datetime] = mapped_column(ZAMAN, info=pii(Pii.P0))
    gerekce: Mapped[str | None] = mapped_column(Text, info=pii(Pii.P1))


Index(
    "ix_yatirim_pozisyon_gozlem",
    YatirimPozisyonGoruntusu.yatirim_hesabi_id,
    YatirimPozisyonGoruntusu.gozlem_zamani.desc(),
)
Index(
    "ix_piyasa_fiyati_arac_tarih",
    PiyasaFiyati.yatirim_araci_id,
    PiyasaFiyati.fiyat_tarihi.desc(),
)
