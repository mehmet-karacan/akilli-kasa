"""D11 - Snapshot ve rapor.

Snapshot kurallari (dogrulama V-S1..V-S5):

- `gozlem_zamani` (observation time) ZORUNLUDUR.
- Snapshot canonical islem URETMEZ.
- Toplu finansal durum goruntusu yalnizca reconciliation check'tir.
- Eski snapshot yeni snapshot tarafindan UPDATE EDILMEZ; append-only kalir.
- Snapshot ile turetilmis toplam arasindaki fark bir HATA DEGIL, olculen
  ve raporlanan bir mutabakat farkidir.
"""

from datetime import datetime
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
from akilli_kasa.v2.tipler import KIMLIK, PARA, PARA_BIRIMI, ZAMAN


class BorcGoruntusu(Base, OlusturmaAuditMixin):
    """Belirli anda toplam borc goruntusu."""

    __tablename__ = "borc_goruntusu"
    __table_args__ = (
        UniqueConstraint("gozlem_zamani", "kaynak_sistemi", name="uq_borc_goruntusu_kaniti"),
        CheckConstraint("toplam_borc >= 0", name="toplam_borc_negatif_degil"),
        tablo(YasamDongusu.APPEND_ONLY, "Belirli anda toplam borc goruntusu"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    gozlem_zamani: Mapped[datetime] = mapped_column(ZAMAN, index=True, info=pii(Pii.P0))
    kaynak_sistemi: Mapped[str] = mapped_column(String(50), info=pii(Pii.P0))
    toplam_borc: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))


class BorcGoruntusuKalemi(Base, OlusturmaAuditMixin):
    """Borc goruntusunun urun bazli kirilimi."""

    __tablename__ = "borc_goruntusu_kalemi"
    __table_args__ = (
        UniqueConstraint("borc_goruntusu_id", "finansal_urun_id", name="uq_borc_kalemi_urun"),
        CheckConstraint("borc_tutari >= 0", name="borc_tutari_negatif_degil"),
        tablo(YasamDongusu.IMMUTABLE, "Borc goruntusunun urun bazli kirilimi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    borc_goruntusu_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("borc_goruntusu.id"), index=True, info=pii(Pii.P0)
    )
    finansal_urun_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("finansal_urun.id"), index=True, info=pii(Pii.P0)
    )
    borc_tutari: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))


class BorcGoruntusuKaynagi(Base, OlusturmaAuditMixin):
    """Borc goruntusunun dayandigi kanitlar."""

    __tablename__ = "borc_goruntusu_kaynagi"
    __table_args__ = (
        UniqueConstraint("borc_goruntusu_id", "kaynak_dosya_id", name="uq_borc_goruntusu_kaynagi"),
        tablo(YasamDongusu.IMMUTABLE, "Borc goruntusunun dayandigi kanitlar"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    borc_goruntusu_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("borc_goruntusu.id"), index=True, info=pii(Pii.P0)
    )
    kaynak_dosya_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kaynak_dosya.id"), index=True, info=pii(Pii.P0)
    )


class NetVarlikGoruntusu(Base, OlusturmaAuditMixin):
    """Varlik/borc/net anlik goruntusu.

    `toplam_varlik - toplam_borc ~= net_varlik` kimligi validator
    tarafindan dogrulanir (I-S6). Bu goruntu canonical islem URETMEZ;
    yalnizca reconciliation check'tir.
    """

    __tablename__ = "net_varlik_goruntusu"
    __table_args__ = (
        UniqueConstraint("gozlem_zamani", "kaynak_sistemi", name="uq_net_varlik_kaniti"),
        CheckConstraint("toplam_varlik >= 0", name="toplam_varlik_negatif_degil"),
        CheckConstraint("toplam_borc >= 0", name="toplam_borc_negatif_degil"),
        tablo(YasamDongusu.APPEND_ONLY, "Varlik/borc/net anlik goruntusu"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kaynak_kayit_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kaynak_kayit.id"), info=pii(Pii.P0)
    )
    gozlem_zamani: Mapped[datetime] = mapped_column(ZAMAN, index=True, info=pii(Pii.P0))
    kaynak_sistemi: Mapped[str] = mapped_column(String(50), info=pii(Pii.P0))
    toplam_varlik: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))
    toplam_borc: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))
    net_varlik: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))


class NetVarlikGoruntusuKalemi(Base, OlusturmaAuditMixin):
    """Net varlik goruntusunun kirilimi."""

    __tablename__ = "net_varlik_goruntusu_kalemi"
    __table_args__ = (
        UniqueConstraint("net_varlik_goruntusu_id", "kalem_kodu", name="uq_net_varlik_kalemi"),
        CheckConstraint("kalem_turu IN ('VARLIK', 'BORC')", name="kalem_turu_gecerli"),
        CheckConstraint("trim(kalem_kodu) <> ''", name="kalem_kodu_bos_degil"),
        tablo(YasamDongusu.IMMUTABLE, "Net varlik goruntusunun kirilimi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    net_varlik_goruntusu_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("net_varlik_goruntusu.id"), index=True, info=pii(Pii.P0)
    )
    finansal_urun_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("finansal_urun.id"), info=pii(Pii.P0)
    )
    kalem_kodu: Mapped[str] = mapped_column(String(60), info=pii(Pii.P1))
    kalem_turu: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    tutar: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))
    aciklama: Mapped[str | None] = mapped_column(Text, info=pii(Pii.P2))


Index("ix_borc_goruntusu_gozlem", BorcGoruntusu.gozlem_zamani.desc())
Index("ix_net_varlik_gozlem", NetVarlikGoruntusu.gozlem_zamani.desc())
