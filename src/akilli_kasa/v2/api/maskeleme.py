"""API cikisinda kimlik maskeleme (kural A-06, risk R-04).

**Olculen gercek durum: banka hareket aciklamalari TAM KART NUMARASI
icerebiliyor.** Bir hesap ekstresi satiri soyle geliyor:

    -537,00 15.195,096587830090947373 Kredi Kart Odeme

Sondaki 16 hane, bakiye degerine yapisik yazilmis bir kart numarasidir.
Ham metin KANITTIR ve kaynak zincirinde oldugu gibi durmalidir; ama
API yuzeyinde tam kart numarasi DONMEZ.

Bu modul kararli bir sekilde FAZLA maskeler. Uzun bir rakam dizisi bir
fatura numarasi da olabilir ve maskelenmesi bilgi kaybidir; ama risk
simetrik degildir: kaybolan fatura numarasi ham kanitta durmaya devam
eder, sizan kart numarasi geri alinamaz.
"""

from __future__ import annotations

import re

#: Kart numarasi uzunlugundaki rakam dizisi.
#:
#: Alt sinir 13: en kisa gecerli kart numarasi 13 hanedir. Ust sinir
#: yok cunku bitisik yazilmis diziler daha uzun gorunebilir.
_UZUN_RAKAM = re.compile(r"\d{13,}")

#: Maskelenmis degerin sonunda birakilan hane sayisi.
SON_HANE = 4


def _maskele(eslesme: re.Match[str]) -> str:
    ham = eslesme.group(0)
    return f"{'*' * (len(ham) - SON_HANE)}{ham[-SON_HANE:]}"


def metni_maskele(metin: str | None) -> str | None:
    """Metindeki kart numarasi uzunlugundaki dizileri maskele."""

    if not metin:
        return metin
    return _UZUN_RAKAM.sub(_maskele, metin)
