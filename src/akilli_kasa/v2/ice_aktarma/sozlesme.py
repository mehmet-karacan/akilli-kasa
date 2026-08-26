"""Ice aktarma arayuz sozlesmeleri (import sozlesmesi bolum 3).

Bu modul PLATFORMUN TIPLI CIKTI SOZLESMESIDIR. Kuruma ozel parser'lar
(Faz D) bu protokolleri uygular; platform onlarin ic yapisini bilmez.

Zorunlu davranislar (kural P-01..P-13) her uygulayici icin baglayicidir;
sozlesme testleri bunlari dogrular.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from akilli_kasa.v2.ice_aktarma.cikarici import MetinKaynagi, SayfaMetni
from akilli_kasa.v2.ice_aktarma.karantina import DogrulamaSonucu, Ihlal


@dataclass(frozen=True, slots=True)
class BelgeSiniflandirmaSonucu:
    """`BelgeDedektoru` ciktisi."""

    belge_ailesi: str
    kurum_kodu: str | None
    guven: Decimal
    dedektor_adi: str
    dedektor_surumu: str
    ice_aktarma_politikasi: str
    donem_baslangici: date | None = None
    donem_bitisi: date | None = None


@dataclass(frozen=True, slots=True)
class HamSatir:
    """Parser'in urettigi tek ham satir.

    Kural P-08 geregi her satir SAYFA, KONUM ve ALAN BAZLI HAM KANIT
    tasir. `kaynak_kayit` bu alanlardan dogrudan doldurulur.

    `islem_zamani` ve `islem_tarihi` AYRIDIR: belgede saat yoksa
    `islem_zamani` `None` kalir ve saat UYDURULMAZ (kural P-13, B-15).
    """

    sira_no: int
    ham_metin: str
    kayit_turu: str
    metin_kaynagi: MetinKaynagi
    sayfa_no: int | None = None
    konum_kaniti: dict[str, Any] | None = None
    ham_alanlar: dict[str, Any] = field(default_factory=dict)
    cikarim_guveni: Decimal | None = None
    ocr_guveni: Decimal | None = None
    islem_tarihi: date | None = None
    islem_zamani: datetime | None = None
    tutar: Decimal | None = None
    para_birimi: str | None = None
    aciklama: str | None = None
    bolum_baglami: dict[str, Any] | None = None

    def __post_init__(self) -> None:
        if self.sira_no < 1:
            raise ValueError("sira_no 1'den kucuk olamaz")
        if self.islem_zamani is not None and self.islem_tarihi is None:
            raise ValueError("Zamanli satir tarih tasimak zorundadir (kural P-13)")
        if self.metin_kaynagi is MetinKaynagi.OCR and self.ocr_guveni is None:
            raise ValueError("OCR kaydi guven tasimak zorundadir (kural P-06)")
        if self.tutar is not None and self.para_birimi is None:
            raise ValueError("Tutarli satir para birimi tasimak zorundadir (kural N-07)")


@dataclass(frozen=True, slots=True)
class ParseSonucu:
    """Bir parser kosusunun tam sonucu."""

    satirlar: tuple[HamSatir, ...] = field(default=())
    ihlaller: tuple[Ihlal, ...] = field(default=())
    #: Belge ozetinden okunan, satir disi degerler (ekstre ozeti gibi).
    ozet_alanlari: dict[str, Any] = field(default_factory=dict)

    @property
    def gecerli(self) -> bool:
        return not self.ihlaller


@dataclass(frozen=True, slots=True)
class UrunCozumu:
    """`UrunCozumleyici` ciktisi."""

    finansal_urun_id: int | None
    yontem: str
    guven: Decimal
    onay_gerekli_mi: bool = False


@dataclass(frozen=True, slots=True)
class KisiCozumu:
    """`KisiCozumleyici` ciktisi.

    Kisi cozumlemesi ilk importta MANUEL ONAY KAPILIDIR (dogrulama V-B2);
    otomatik ad benzerligiyle kisi birlestirilmez.
    """

    kisi_id: int | None
    yontem: str
    guven: Decimal
    onay_gerekli_mi: bool = True


@dataclass(frozen=True, slots=True)
class MutabakatAdayiSonucu:
    """`MutabakatMotoru` ciktisi."""

    sol_sira_no: int
    sag_sira_no: int
    aday_turu: str
    skor: Decimal
    gerekce: str


@runtime_checkable
class BelgeDedektoru(Protocol):
    """Belge ailesini ve kurumu belirler.

    Dosya adi TEK BASINA urun veya donem kimligi DEGILDIR; siniflandirma
    belge iceriginden dogrulanir.
    """

    ad: str
    surum: str

    def siniflandir(
        self, yol: Path, sayfalar: list[SayfaMetni]
    ) -> BelgeSiniflandirmaSonucu | Ihlal: ...


@runtime_checkable
class BelgeParseri(Protocol):
    """Sayfa metninden ham satir ve alan cikarir.

    Uygulayici HICBIR KOSULDA veritabanina yazmaz, commit etmez veya
    DELETE/UPDATE calistirmaz (kurallar P-11, P-12). Islem sinirini
    yalniz `ImportOrkestratoru` yonetir.
    """

    ad: str
    surum: str
    #: Bu parser'in urettigi satirlarin ait oldugu belge ailesi.
    belge_ailesi: str

    def parse(self, yol: Path, sayfalar: list[SayfaMetni]) -> ParseSonucu: ...


@runtime_checkable
class BelgeValidatoru(Protocol):
    """Aile bazli zorunlu invariantlari dogrular.

    Kural P-05: regex sonucu bu katmandan gecmeden domain kaydi
    URETEMEZ.
    """

    ad: str
    surum: str
    kod: str

    def dogrula(self, sonuc: ParseSonucu) -> DogrulamaSonucu: ...


@runtime_checkable
class UrunCozumleyici(Protocol):
    """Kaynak kaydi finansal urune baglar."""

    ad: str
    surum: str

    def coz(self, satir: HamSatir, baglam: dict[str, Any]) -> UrunCozumu: ...


@runtime_checkable
class KisiCozumleyici(Protocol):
    """Kaynak kaydi kisiye baglar."""

    ad: str
    surum: str

    def coz(self, satir: HamSatir, baglam: dict[str, Any]) -> KisiCozumu: ...


@runtime_checkable
class MutabakatMotoru(Protocol):
    """Kanitlar arasi eslesme adaylari uretir.

    Ilk importta OTOMATIK ONAY KAPALIDIR (risk R-05); motor yalniz aday
    uretir, karar vermez.
    """

    ad: str
    surum: str

    def adaylari_uret(self, sol: ParseSonucu, sag: ParseSonucu) -> list[MutabakatAdayiSonucu]: ...
