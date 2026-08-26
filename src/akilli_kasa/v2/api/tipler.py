"""V2 API ortak tipleri (kurallar A-02, A-04, A-05).

Uc baglayici kural bu modulde tek yerde uygulanir:

- **A-02** Disariya `id` degil `uuid` verilir. Sayisal kimlik API
  yuzeyinde YOKTUR; sizarsa ic sira bilgisi de sizar.
- **A-04** Para degerleri STRING serialize edilir. JSON `float`
  kullanilirsa 0.1 + 0.2 sorunu para hesabina girer.
- **A-05** Zaman ISO 8601 + offset tasir. Saat bilinmiyorsa zaman alani
  `null` doner ve saat UYDURULMAZ (kural N-06).
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, PlainSerializer

#: Para: her zaman string. Iki ondalikli sabit bicim.
Para = Annotated[
    Decimal,
    PlainSerializer(lambda deger: f"{deger:.2f}", return_type=str, when_used="json"),
]

#: Oran: string; kurus yuvarlamasi UYGULANMAZ.
Oran = Annotated[
    Decimal,
    PlainSerializer(lambda deger: str(deger), return_type=str, when_used="json"),
]


class V2Sema(BaseModel):
    """Butun V2 cevap semalarinin temeli.

    ORM nesnesi dogrudan API cevabi YAPILMAZ (kural A-03); her uc kendi
    semasini tasir ve donen alanlar acikca yazilir.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")


class VeriTazeligi(V2Sema):
    """Listeleme cevaplarinin zorunlu tazelik blogu (kural A-09).

    Bir finans ekrani, verinin NE ZAMANA kadar guncel oldugunu
    soylemeden guven vermez. Acik mutabakat adayi ve belirsiz satir
    sayisi da buraya girer: kullanicinin gordugu toplamin ne kadarinin
    kesin oldugunu bilmesi gerekir.
    """

    son_import_zamani: datetime | None = None
    en_eski_kanit_tarihi: date | None = None
    en_yeni_kanit_tarihi: date | None = None
    acik_mutabakat_adayi: int = 0
    kart_belirsiz_satir: int = 0


class UrunOzeti(V2Sema):
    """Bir urunun cevaplarda gecen kisa gorunumu. GERCEK NUMARA TASIMAZ."""

    uuid: str
    gorunen_ad: str
    urun_turu: str


class Donem(V2Sema):
    """Kapali tarih araligi."""

    baslangic: date
    bitis: date
