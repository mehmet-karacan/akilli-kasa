"""Karantina kodlari ve ihlal kaydi (import sozlesmesi bolum 6).

Serbest metin hata kodu YASAKTIR (kural P-07). Parser sonucu karantina
gerekcelerini yalniz bu kumeden makine okunur kodlarla verir.

Bu enum `belge_karantina_nedeni` seed katalogunun kod kumesiyle birebir
ayni olmalidir; sozlesme testi bunu dogrular.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class KarantinaKodu(StrEnum):
    """Import sozlesmesi bolum 6'daki ortak karantina sozlugu."""

    BELGE_AILESI_BELIRSIZ = "BELGE_AILESI_BELIRSIZ"
    URUN_REFERANSI_BELIRSIZ = "URUN_REFERANSI_BELIRSIZ"
    KISI_ESLESMESI_ONAY_GEREKLI = "KISI_ESLESMESI_ONAY_GEREKLI"
    OCR_GUVENI_DUSUK = "OCR_GUVENI_DUSUK"
    TARIH_GECERSIZ = "TARIH_GECERSIZ"
    PARA_BIRIMI_BELIRSIZ = "PARA_BIRIMI_BELIRSIZ"
    BIRDEN_FAZLA_TUTAR_BELIRSIZ = "BIRDEN_FAZLA_TUTAR_BELIRSIZ"
    BAKIYE_ZINCIRI_TUTARSIZ = "BAKIYE_ZINCIRI_TUTARSIZ"
    EKSTRE_OZETI_TUTARSIZ = "EKSTRE_OZETI_TUTARSIZ"
    TAKSIT_ARITMETIGI_TUTARSIZ = "TAKSIT_ARITMETIGI_TUTARSIZ"
    KAYNAK_DONEMI_CAKISIYOR = "KAYNAK_DONEMI_CAKISIYOR"
    KAYNAK_DOSYA_BOZUK = "KAYNAK_DOSYA_BOZUK"
    DESTEKLENMEYEN_ARSIV = "DESTEKLENMEYEN_ARSIV"
    FINANSAL_OLMAYAN_BELGE = "FINANSAL_OLMAYAN_BELGE"


@dataclass(frozen=True, slots=True)
class Ihlal:
    """Tekil dogrulama ihlali.

    `beklenen` ve `gorulen` alanlari P2 sinifidir ve LOGLANMAZ; yalnizca
    karantina kaydina yazilir (kural R-04).
    """

    kod: KarantinaKodu
    mesaj: str
    satir_no: int | None = None
    sayfa_no: int | None = None
    beklenen: str | None = None
    gorulen: str | None = None

    def loglanabilir_ozet(self) -> str:
        """Log icin guvenli ozet: kod, sayfa ve satir; deger YOK."""

        parcalar = [self.kod.value]
        if self.sayfa_no is not None:
            parcalar.append(f"sayfa={self.sayfa_no}")
        if self.satir_no is not None:
            parcalar.append(f"satir={self.satir_no}")
        return " ".join(parcalar)


@dataclass(frozen=True, slots=True)
class DogrulamaSonucu:
    """Bir validator kosusunun sonucu."""

    ihlaller: tuple[Ihlal, ...] = field(default=())

    @property
    def gecerli(self) -> bool:
        return not self.ihlaller

    def birlestir(self, digeri: DogrulamaSonucu) -> DogrulamaSonucu:
        return DogrulamaSonucu(self.ihlaller + digeri.ihlaller)

    @classmethod
    def basarili(cls) -> DogrulamaSonucu:
        return cls(())

    @classmethod
    def tek(cls, ihlal: Ihlal) -> DogrulamaSonucu:
        return cls((ihlal,))
