"""Dedektor, parser ve validator kayitlari (import sozlesmesi bolum 3).

Legacy `ParserRegistry` sabit sirali bir liste tutuyor ve secimi yalniz
DOSYA UZANTISINA gore yapiyordu. V2 registry'si secimi BELGE AILESINE
gore yapar; aile dedektorden gelir, uzantidan degil.

Kayit, manifestteki `parser_profile` degeriyle anahtarlanir; boylece
manifest ile kod arasindaki bag ADLA kurulur, sirayla degil.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from akilli_kasa.v2.ice_aktarma.sozlesme import (
    BelgeDedektoru,
    BelgeParseri,
    BelgeValidatoru,
)


class KayitHatasi(KeyError):
    """Istenen profil kayitli degil."""


@dataclass(slots=True)
class IceAktarmaRegistry:
    """Parser profili -> uygulama eslemesi.

    Faz D kuruma ozel parser'lari bu registry'ye kaydeder; platform
    onlarin ic yapisini bilmez.
    """

    dedektorler: dict[str, BelgeDedektoru] = field(default_factory=dict)
    parserlar: dict[str, BelgeParseri] = field(default_factory=dict)
    validatorler: dict[str, BelgeValidatoru] = field(default_factory=dict)

    def dedektor_kaydet(self, profil: str, dedektor: BelgeDedektoru) -> None:
        if profil in self.dedektorler:
            raise ValueError(f"Dedektor profili zaten kayitli: {profil}")
        self.dedektorler[profil] = dedektor

    def parser_kaydet(self, profil: str, parser: BelgeParseri) -> None:
        if profil in self.parserlar:
            raise ValueError(f"Parser profili zaten kayitli: {profil}")
        self.parserlar[profil] = parser

    def validator_kaydet(self, validator: BelgeValidatoru) -> None:
        if validator.kod in self.validatorler:
            raise ValueError(f"Validator kodu zaten kayitli: {validator.kod}")
        self.validatorler[validator.kod] = validator

    def dedektor_al(self, profil: str) -> BelgeDedektoru:
        try:
            return self.dedektorler[profil]
        except KeyError as hata:
            raise KayitHatasi(f"Dedektor profili kayitli degil: {profil}") from hata

    def parser_al(self, profil: str) -> BelgeParseri:
        try:
            return self.parserlar[profil]
        except KeyError as hata:
            raise KayitHatasi(f"Parser profili kayitli degil: {profil}") from hata

    def validator_al(self, kod: str) -> BelgeValidatoru:
        try:
            return self.validatorler[kod]
        except KeyError as hata:
            raise KayitHatasi(f"Validator kodu kayitli degil: {kod}") from hata

    def validatorleri_al(self, kodlar: tuple[str, ...]) -> list[BelgeValidatoru]:
        """Manifestin bildirdigi validator kodlarini coz.

        Bilinmeyen kod SESSIZCE ATLANMAZ; hata verilir. Aksi halde bir
        belge, bildirdigi dogrulamadan gecmeden ice aktarilabilirdi
        (kural P-05).
        """

        return [self.validator_al(kod) for kod in kodlar]

    def kayitli_parser_profilleri(self) -> tuple[str, ...]:
        return tuple(sorted(self.parserlar))

    def kayitli_validator_kodlari(self) -> tuple[str, ...]:
        return tuple(sorted(self.validatorler))


#: Surec genelinde paylasilan registry. Faz D bu ornege kayit yapar.
VARSAYILAN_REGISTRY = IceAktarmaRegistry()
