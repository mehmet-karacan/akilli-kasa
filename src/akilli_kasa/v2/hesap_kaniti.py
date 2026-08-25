"""D4 - Hesap kanitlari.

Ekstre satiri canonical hareketin kanididir. Ek hesap limiti ve bakiyesi
ISLEM DEGILDIR; yalniz snapshot uretir (dogrulama V-H5).
Snapshot tablolari append-only'dir: eski goruntu yeni goruntu tarafindan
GUNCELLENMEZ (dogrulama V-S4).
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
from sqlalchemy.orm import Mapped, mapped_column

from akilli_kasa.v2.temel import Base, OlusturmaAuditMixin, Pii, YasamDongusu, pii, tablo
from akilli_kasa.v2.tipler import KIMLIK, PARA, PARA_BIRIMI, TARIH, ZAMAN


class HesapEkstresi(Base, OlusturmaAuditMixin):
    """Bir hesabin bir donem ekstre belgesi."""

    __tablename__ = "hesap_ekstresi"
    __table_args__ = (
        UniqueConstraint(
            "banka_hesabi_id",
            "donem_baslangici",
            "donem_bitisi",
            "kaynak_dosya_id",
            name="uq_hesap_ekstresi_donem_kaynak",
        ),
        UniqueConstraint("id", "banka_hesabi_id", name="uq_hesap_ekstresi_bilesik"),
        CheckConstraint("donem_bitisi >= donem_baslangici", name="donem_araligi_gecerli"),
        tablo(YasamDongusu.APPEND_ONLY, "Bir hesabin bir donem ekstre belgesi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    banka_hesabi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("banka_hesabi.id"), index=True, info=pii(Pii.P0)
    )
    kaynak_dosya_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kaynak_dosya.id"), index=True, info=pii(Pii.P0)
    )
    donem_baslangici: Mapped[date] = mapped_column(TARIH, info=pii(Pii.P1))
    donem_bitisi: Mapped[date] = mapped_column(TARIH, info=pii(Pii.P1))
    acilis_bakiyesi: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))
    kapanis_bakiyesi: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))


class HesapEkstresiSatiri(Base, OlusturmaAuditMixin):
    """Ekstre satiri; canonical hareketin kaniti.

    `satir_sonrasi_bakiye` belgede bakiye zinciri varsa doldurulur ve
    dogrulanir; yoksa NULL kalir ve HESAPLANMAZ (dogrulama V-H4).
    """

    __tablename__ = "hesap_ekstresi_satiri"
    __table_args__ = (
        UniqueConstraint("kaynak_kayit_id", name="uq_hesap_satiri_kaynak"),
        UniqueConstraint("hesap_ekstresi_id", "sira_no", name="uq_hesap_satiri_sira"),
        CheckConstraint("sira_no > 0", name="sira_no_pozitif"),
        CheckConstraint("tutar > 0", name="tutar_pozitif"),
        CheckConstraint("yon IN ('+', '-')", name="yon_gecerli"),
        CheckConstraint(
            "satir_turu IN ('HAVALE', 'EFT', 'FAST', 'KART_ODEMESI', 'OTOMATIK_ODEME', "
            "'MAAS', 'FAIZ', 'UCRET', 'VERGI', 'NAKIT', 'DIGER')",
            name="satir_turu_gecerli",
        ),
        CheckConstraint(
            "islem_zamani IS NULL OR islem_tarihi IS NOT NULL",
            name="zamanli_satir_tarih_tasir",
        ),
        tablo(YasamDongusu.IMMUTABLE, "Ekstre satiri; canonical hareketin kaniti"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    hesap_ekstresi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("hesap_ekstresi.id"), index=True, info=pii(Pii.P0)
    )
    kaynak_kayit_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kaynak_kayit.id"), info=pii(Pii.P0)
    )
    sira_no: Mapped[int] = mapped_column(info=pii(Pii.P0))
    islem_tarihi: Mapped[date] = mapped_column(TARIH, index=True, info=pii(Pii.P2))
    islem_zamani: Mapped[datetime | None] = mapped_column(ZAMAN, info=pii(Pii.P2))
    valor_tarihi: Mapped[date | None] = mapped_column(TARIH, info=pii(Pii.P2))
    satir_turu: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    yon: Mapped[str] = mapped_column(String(1), info=pii(Pii.P2))
    tutar: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))
    satir_sonrasi_bakiye: Mapped[Decimal | None] = mapped_column(PARA, info=pii(Pii.P2))
    kanal_kodu: Mapped[str | None] = mapped_column(String(30), info=pii(Pii.P1))
    aciklama: Mapped[str | None] = mapped_column(Text, info=pii(Pii.P2))


class HesapBakiyeGoruntusu(Base, OlusturmaAuditMixin):
    """Belirli bir anda gozlenen hesap bakiyesi. Islem URETMEZ."""

    __tablename__ = "hesap_bakiye_goruntusu"
    __table_args__ = (
        UniqueConstraint(
            "banka_hesabi_id", "gozlem_zamani", "kaynak_sistemi", name="uq_hesap_bakiye_kaniti"
        ),
        CheckConstraint("trim(kaynak_sistemi) <> ''", name="kaynak_sistemi_bos_degil"),
        tablo(YasamDongusu.APPEND_ONLY, "Belirli bir anda gozlenen hesap bakiyesi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    banka_hesabi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("banka_hesabi.id"), index=True, info=pii(Pii.P0)
    )
    kaynak_kayit_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kaynak_kayit.id"), info=pii(Pii.P0)
    )
    gozlem_zamani: Mapped[datetime] = mapped_column(ZAMAN, info=pii(Pii.P0))
    kaynak_sistemi: Mapped[str] = mapped_column(String(50), info=pii(Pii.P0))
    bakiye: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))
    kullanilabilir_bakiye: Mapped[Decimal | None] = mapped_column(PARA, info=pii(Pii.P2))
    bloke_tutari: Mapped[Decimal | None] = mapped_column(PARA, info=pii(Pii.P2))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))


class EkHesapDurumGoruntusu(Base, OlusturmaAuditMixin):
    """Ek hesap limit ve kullanim goruntusu. Islem URETMEZ (V-H5)."""

    __tablename__ = "ek_hesap_durum_goruntusu"
    __table_args__ = (
        UniqueConstraint(
            "ek_hesap_id", "gozlem_zamani", "kaynak_sistemi", name="uq_ek_hesap_durum_kaniti"
        ),
        CheckConstraint("limit_tutari IS NULL OR limit_tutari >= 0", name="limit_negatif_degil"),
        CheckConstraint(
            "kullanilan_tutar IS NULL OR kullanilan_tutar >= 0", name="kullanilan_negatif_degil"
        ),
        CheckConstraint(
            "limit_tutari IS NULL OR kullanilan_tutar IS NULL OR kullanilan_tutar <= limit_tutari",
            name="kullanim_limiti_asmaz",
        ),
        tablo(YasamDongusu.APPEND_ONLY, "Ek hesap limit ve kullanim goruntusu"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    ek_hesap_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("ek_hesap.id"), index=True, info=pii(Pii.P0)
    )
    kaynak_kayit_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kaynak_kayit.id"), info=pii(Pii.P0)
    )
    gozlem_zamani: Mapped[datetime] = mapped_column(ZAMAN, info=pii(Pii.P0))
    kaynak_sistemi: Mapped[str] = mapped_column(String(50), info=pii(Pii.P0))
    limit_tutari: Mapped[Decimal | None] = mapped_column(PARA, info=pii(Pii.P2))
    kullanilan_tutar: Mapped[Decimal | None] = mapped_column(PARA, info=pii(Pii.P2))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))


Index("ix_hesap_ekstresi_donem", HesapEkstresi.banka_hesabi_id, HesapEkstresi.donem_baslangici)
Index(
    "ix_hesap_bakiye_gozlem",
    HesapBakiyeGoruntusu.banka_hesabi_id,
    HesapBakiyeGoruntusu.gozlem_zamani.desc(),
)
