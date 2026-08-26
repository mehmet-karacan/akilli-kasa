"""Kurum, urun ve referans cozumlemesi (import sozlesmesi bolum 2).

Baglayici kurallar:

- Dosya adi TEK BASINA urun kimligi DEGILDIR; belge iceriginden dogrulanir.
- Tam IBAN, kart, hesap ve kredi referansi ACIK METIN SAKLANMAZ.
  Sunum icin `son_dort`, eslestirme icin `referans_hmac` uretilir (K-09).
- Ham deger yalniz BELLEKTE yasar ve HMAC uretimi icin kullanilir (R-02).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal
from typing import Final

from akilli_kasa.v2.gizli_anahtar import Baglam, hmac_uret, son_dort
from akilli_kasa.v2.ice_aktarma.desen_registry import desen_al
from akilli_kasa.v2.ice_aktarma.normalizer import baslik_normalize
from akilli_kasa.v2.ice_aktarma.validator import iban_mod97_gecerli

#: Belge metninden kurum tespiti icin capa ifadeleri.
#: Dosya adi DEGIL, BELGE ICERIGI otoritedir.
KURUM_CAPALARI: Final[dict[str, tuple[str, ...]]] = {
    "HALKBANK": ("halkbank", "t halk bankasi", "turkiye halk bankasi"),
    "ISBANK": ("is bankasi", "turkiye is bankasi", "isbank", "maximum"),
}

#: `finansal_urun_referansi.referans_turu` kapali kumesi.
REFERANS_TURLERI: Final[frozenset[str]] = frozenset(
    {"HESAP_SONU", "KART_SONU", "KREDI_SONU", "IBAN_SONU", "DIGER_MASKELI"}
)


@dataclass(frozen=True, slots=True)
class ReferansKaniti:
    """Maskeli referans ve anahtarli cozumleme anahtari.

    Tam referans BU NESNEDE DE TUTULMAZ; yalniz maskeli deger ve HMAC.
    """

    referans_turu: str
    referans_sonu: str
    referans_hmac: str
    hmac_anahtar_surumu: int
    kaynak_sistemi: str

    def __post_init__(self) -> None:
        if self.referans_turu not in REFERANS_TURLERI:
            raise ValueError(f"Gecersiz referans turu: {self.referans_turu}")
        if not re.fullmatch(r"\d{4}", self.referans_sonu):
            raise ValueError("referans_sonu dort rakam olmalidir")
        if len(self.referans_hmac) != 64:
            raise ValueError("referans_hmac 64 karakter olmalidir")


def kurum_tespit_et(belge_metni: str) -> str | None:
    """Belge metninden kurum kodunu tespit et.

    Dosya adi kullanilmaz; yalniz belge icerigi otoritedir.
    """

    normalize = baslik_normalize(belge_metni)
    for kurum_kodu, capalar in KURUM_CAPALARI.items():
        if any(baslik_normalize(capa) in normalize for capa in capalar):
            return kurum_kodu
    return None


def referans_kaniti_uret(
    ham_referans: str,
    referans_turu: str,
    kaynak_sistemi: str,
    *,
    baglam: str = Baglam.URUN_REFERANSI,
    anahtar_surumu: int = 1,
    anahtar: bytes | None = None,
) -> ReferansKaniti:
    """Ham referanstan maskeli kanit uret.

    `ham_referans` bu fonksiyondan SONRA hicbir yere yazilmaz.
    """

    return ReferansKaniti(
        referans_turu=referans_turu,
        referans_sonu=son_dort(ham_referans),
        referans_hmac=hmac_uret(baglam, ham_referans, anahtar),
        hmac_anahtar_surumu=anahtar_surumu,
        kaynak_sistemi=kaynak_sistemi,
    )


def iban_kaniti_uret(
    ham_iban: str,
    kaynak_sistemi: str,
    *,
    anahtar: bytes | None = None,
    anahtar_surumu: int = 1,
) -> ReferansKaniti | None:
    """IBAN'dan kanit uret; mod-97 gecmezse `None` doner (dogrulama V-H1).

    Gecersiz IBAN icin urun cozumlemesi YAPILMAZ; cagiran
    `URUN_REFERANSI_BELIRSIZ` karantinasi acar.
    """

    if not iban_mod97_gecerli(ham_iban):
        return None
    return referans_kaniti_uret(
        ham_iban,
        "IBAN_SONU",
        kaynak_sistemi,
        anahtar=anahtar,
        anahtar_surumu=anahtar_surumu,
    )


def metinden_iban_cikar(metin: str) -> list[str]:
    """Metindeki tam IBAN adaylarini bul.

    Donen degerler HAM'dir ve yalniz kanit uretimi icin kullanilir;
    loglanmaz (kural R-03).
    """

    return [eslesme.group(0) for eslesme in desen_al("IBAN_FULL").desen.finditer(metin)]


def metinden_kart_sonu_cikar(metin: str) -> list[str]:
    """Etiket baglamiyla kart son dortlerini bul.

    Baglamsiz rakam dizisi KABUL EDILMEZ: bir ekstrede gecen herhangi
    dort rakam kart numarasi sanilamaz.
    """

    sonuclar: list[str] = []
    for desen_anahtari in ("CARD_MASKED", "CARD_LAST4_CONTEXT"):
        for eslesme in desen_al(desen_anahtari).desen.finditer(metin):
            deger = eslesme.groupdict().get("son_dort")
            if deger and deger not in sonuclar:
                sonuclar.append(deger)
    return sonuclar


def kart_kaniti_uret(
    ham_kart_sonu: str,
    kaynak_sistemi: str,
    *,
    anahtar: bytes | None = None,
    anahtar_surumu: int = 1,
) -> ReferansKaniti:
    """Kart son dordunden kanit uret.

    Kart numarasinin TAMAMI belgede bulunmaz (maskelidir); bu yuzden HMAC
    girdisi son dorttur ve KART_REFERANSI baglamiyla ayrilir.
    """

    return referans_kaniti_uret(
        ham_kart_sonu,
        "KART_SONU",
        kaynak_sistemi,
        baglam=Baglam.KART_REFERANSI,
        anahtar=anahtar,
        anahtar_surumu=anahtar_surumu,
    )


@dataclass(frozen=True, slots=True)
class UrunCozumSonucu:
    """Bir belgenin hangi urune cozuldugu."""

    kanitlar: tuple[ReferansKaniti, ...]
    kurum_kodu: str | None
    guven: Decimal

    @property
    def cozuldu_mu(self) -> bool:
        return bool(self.kanitlar) and self.kurum_kodu is not None


def belgeden_urun_coz(
    belge_metni: str,
    kaynak_sistemi: str,
    *,
    anahtar: bytes | None = None,
    anahtar_surumu: int = 1,
) -> UrunCozumSonucu:
    """Belge metninden kurum ve urun referans kanitlarini cikar.

    Kanit bulunamazsa `cozuldu_mu` `False` doner; cagiran
    `URUN_REFERANSI_BELIRSIZ` karantinasi acar. Urun TAHMIN EDILMEZ.
    """

    kurum_kodu = kurum_tespit_et(belge_metni)
    kanitlar: list[ReferansKaniti] = []

    for ham_iban in metinden_iban_cikar(belge_metni):
        kanit = iban_kaniti_uret(
            ham_iban, kaynak_sistemi, anahtar=anahtar, anahtar_surumu=anahtar_surumu
        )
        if kanit is not None:
            kanitlar.append(kanit)

    for kart_sonu in metinden_kart_sonu_cikar(belge_metni):
        kanitlar.append(
            kart_kaniti_uret(
                kart_sonu, kaynak_sistemi, anahtar=anahtar, anahtar_surumu=anahtar_surumu
            )
        )

    # Guven: kurum ve en az bir kanit varsa yuksek, biri eksikse dusuk.
    if kurum_kodu and kanitlar:
        guven = Decimal("0.95")
    elif kanitlar or kurum_kodu:
        guven = Decimal("0.50")
    else:
        guven = Decimal("0.00")

    return UrunCozumSonucu(kanitlar=tuple(kanitlar), kurum_kodu=kurum_kodu, guven=guven)
