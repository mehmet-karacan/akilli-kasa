"""V2 declarative taban sinifi, yasam dongusu ve PII sozlesmesi.

Her V2 tablosu `__table_args__` icinde bir yasam dongusu sinifi,
her kolon `info` icinde bir PII sinifi bildirmek ZORUNDADIR.
Sozlesme testleri bu bildirimleri dogrular (G1.6, G1.9, G1.10).

V2 ayri bir VERITABANINDA yasar, ayri semada degil (gecis plani bolum 1.2):
ayri sema `search_path` uzerinden legacy tabloya yazma riskini birakir,
ayri veritabani bu riski baglanti seviyesinde keser.
"""

import uuid as uuid_lib
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import ForeignKey, MetaData, Uuid, func
from sqlalchemy.orm import DeclarativeBase, Mapped, declared_attr, mapped_column

from akilli_kasa.v2.tipler import KIMLIK, ZAMAN

ADLANDIRMA_SOZLESMESI = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class YasamDongusu(StrEnum):
    """Tablo yasam dongusu sinifi (V2_HEDEF_VERI_MODELI bolum 1.4)."""

    IMMUTABLE = "IMMUTABLE"
    APPEND_ONLY = "APPEND_ONLY"
    DURUM_GECISLI = "DURUM_GECISLI"
    KATALOG = "KATALOG"
    MUTABLE = "MUTABLE"


class Pii(StrEnum):
    """Kolon gizlilik sinifi (V2_HEDEF_VERI_MODELI bolum 1.5)."""

    P0 = "P0"
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"


def tablo(yasam_dongusu: YasamDongusu, aciklama: str) -> dict[str, Any]:
    """`__table_args__` sozluk parcasi uret.

    Her tablo yasam dongusu sinifini ve amacini bildirmek zorundadir.

    Deger DUZ METIN olarak saklanir: Alembic autogenerate `info` sozlugunu
    migration dosyasina `repr()` ile yazar ve enum uyesi gecerli Python
    uretmez. `YasamDongusu` bir `StrEnum` oldugu icin karsilastirmalar
    (`t.info["yasam_dongusu"] == YasamDongusu.MUTABLE`) yine calisir.
    """

    return {"info": {"yasam_dongusu": yasam_dongusu.value, "aciklama": aciklama}}


def pii(sinif: Pii) -> dict[str, Any]:
    """Kolon `info` sozlugu uret. Deger duz metindir (bkz. `tablo`)."""

    return {"pii": sinif.value}


class Base(DeclarativeBase):
    """V2 metadata'si. Legacy `akilli_kasa.db.base.Base` ile paylasilmaz."""

    metadata = MetaData(naming_convention=ADLANDIRMA_SOZLESMESI)


class OlusturmaAuditMixin:
    """Yalniz olusturma audit'i tasiyan tablolar icin (IMMUTABLE / APPEND_ONLY)."""

    @declared_attr
    def uuid(cls) -> Mapped[uuid_lib.UUID]:
        return mapped_column(Uuid, default=uuid_lib.uuid4, unique=True, info=pii(Pii.P0))

    @declared_attr
    def olusturulma_zamani(cls) -> Mapped[datetime]:
        return mapped_column(ZAMAN, server_default=func.current_timestamp(), info=pii(Pii.P0))

    @declared_attr
    def olusturan_kullanici_id(cls) -> Mapped[int]:
        return mapped_column(
            KIMLIK,
            ForeignKey("kullanici.id", use_alter=True),
            info=pii(Pii.P0),
        )


class TamAuditMixin(OlusturmaAuditMixin):
    """Guncellenebilir tablolar icin tam audit blogu."""

    @declared_attr
    def guncellenme_zamani(cls) -> Mapped[datetime | None]:
        return mapped_column(ZAMAN, info=pii(Pii.P0))

    @declared_attr
    def guncelleyen_kullanici_id(cls) -> Mapped[int | None]:
        return mapped_column(
            KIMLIK,
            ForeignKey("kullanici.id", use_alter=True),
            info=pii(Pii.P0),
        )

    @declared_attr
    def versiyon_no(cls) -> Mapped[int]:
        return mapped_column(default=1, info=pii(Pii.P0))
