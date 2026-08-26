"""Faz D parser'larinin registry'ye kaydi.

Kayit `parser_profile` ADIYLA yapilir; manifest ile kod arasindaki bag
sirayla degil ADLA kurulur (import sozlesmesi bolum 3).

Finans disi arsiv aileleri (`CALISMA_GOREV_LISTESI_XLS`,
`CALISMA_ICAP_ARSIVI_RAR`) BURAYA KAYDEDILMEZ: onlar
`ice_aktarma_politikasi` uzerinden atlanir ve `arsiv.py` tarafindan
yalniz envanterlenir (import sozlesmesi 2.2).
"""

from __future__ import annotations

from datetime import datetime

from akilli_kasa.v2.ice_aktarma.registry import IceAktarmaRegistry
from akilli_kasa.v2.ice_aktarma.sozlesme import BelgeParseri
from akilli_kasa.v2.ice_aktarma.validator import (
    OcrGuvenEsigi,
    SatirButunlugu,
    TaksitSirasiTutarli,
    TutarParaBirimiButunlugu,
)
from akilli_kasa.v2.parserlar.bordro import InnovanceBordroPdfParserV2
from akilli_kasa.v2.parserlar.gorsel_snapshot import (
    FinansalDurumGorselParserV1,
    HesapDurumGorselParserV1,
    KartDurumGorselParserV1,
    KrediDurumGorselParserV1,
)
from akilli_kasa.v2.parserlar.gorsel_tablo import (
    IsbankKartTaksitGorselParserV1,
    KisiBorcuGorselParserV1,
)
from akilli_kasa.v2.parserlar.halkbank_kredi import HalkbankKrediOdemePlaniXlsxParserV2
from akilli_kasa.v2.parserlar.hesap_ekstresi import (
    HalkbankHesapEkstresiPdfParserV2,
    IsbankHesapEkstresiPdfParserV2,
)
from akilli_kasa.v2.parserlar.kart_ekstresi import (
    HalkbankKartEkstresiPdfParserV2,
    IsbankKartDonemIciPdfParserV2,
    IsbankKartEkstresiPdfParserV2,
)
from akilli_kasa.v2.parserlar.ucret_bildirimi import (
    PrimOzelOdulBildirimParserV2,
    UcretArtisiBildirimParserV2,
)
from akilli_kasa.v2.parserlar.validator_kaydi import validatorleri_kaydet


def parserlari_kaydet(
    registry: IceAktarmaRegistry, ice_aktarma_zamani: datetime | None = None
) -> None:
    """Butun Faz D parser'larini ve ortak validator'lari kaydet.

    `ice_aktarma_zamani` ekran goruntusu snapshot'larinda belge tarih
    tasimadiginda gozlem zamani olarak kullanilir ve kaynagi
    `ICE_AKTARMA_BAGLAMI` olarak kaydedilir.
    """

    for validator in (
        SatirButunlugu(),
        TutarParaBirimiButunlugu(),
        OcrGuvenEsigi(),
        TaksitSirasiTutarli(),
    ):
        if validator.kod not in registry.validatorler:
            registry.validator_kaydet(validator)

    # Manifestin bildirdigi 52 kodun tamami kaydedilir; hicbiri sessizce
    # gecmez (kural P-05).
    validatorleri_kaydet(registry)

    parserlar: dict[str, BelgeParseri] = {
        "HalkbankHesapEkstresiPdfParserV2": HalkbankHesapEkstresiPdfParserV2(),
        "IsbankHesapEkstresiPdfParserV2": IsbankHesapEkstresiPdfParserV2(),
        "HalkbankKartEkstresiPdfParserV2": HalkbankKartEkstresiPdfParserV2(),
        "IsbankKartEkstresiPdfParserV2": IsbankKartEkstresiPdfParserV2(),
        "IsbankKartDonemIciPdfParserV2": IsbankKartDonemIciPdfParserV2(),
        "HalkbankKrediOdemePlaniXlsxParserV2": HalkbankKrediOdemePlaniXlsxParserV2(),
        "InnovanceBordroPdfParserV2": InnovanceBordroPdfParserV2(),
        "UcretArtisiBildirimParserV2": UcretArtisiBildirimParserV2(),
        "PrimOzelOdulBildirimParserV2": PrimOzelOdulBildirimParserV2(),
        "HalkbankHesapDurumGorselParserV1": HesapDurumGorselParserV1(ice_aktarma_zamani),
        "IsbankHesapDurumGorselParserV1": HesapDurumGorselParserV1(ice_aktarma_zamani),
        "HalkbankKartDurumGorselParserV1": KartDurumGorselParserV1(ice_aktarma_zamani),
        "IsbankKrediDurumGorselParserV1": KrediDurumGorselParserV1(ice_aktarma_zamani),
        "IsbankFinansalDurumGorselParserV1": FinansalDurumGorselParserV1(ice_aktarma_zamani),
        "IsbankKartTaksitGorselParserV1": IsbankKartTaksitGorselParserV1(),
        "KisiBorcuGorselParserV1": KisiBorcuGorselParserV1(),
    }

    for profil, parser in parserlar.items():
        if profil not in registry.parserlar:
            registry.parser_kaydet(profil, parser)


def kayitli_profiller() -> tuple[str, ...]:
    """Kayitli parser profillerini dondur (sozlesme testi icin)."""

    gecici = IceAktarmaRegistry()
    parserlari_kaydet(gecici)
    return gecici.kayitli_parser_profilleri()
