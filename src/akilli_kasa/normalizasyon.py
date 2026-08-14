import re
import unicodedata
from dataclasses import dataclass


def metin_normalize(metin: str) -> str:
    metin = unicodedata.normalize("NFKC", metin).casefold().replace("\u0307", "")
    metin = re.sub(r"[^\w\s]", " ", metin)
    return " ".join(metin.split())


@dataclass(frozen=True)
class Alias:
    isyeri_id: int
    desen: str
    desen_turu: str
    oncelik: int = 100


def alias_eslestir(metin: str, aliaslar: list[Alias]) -> int | None:
    normalize = metin_normalize(metin)
    siralama = {"exact": 0, "contains": 1, "regex": 2}
    eslesen = []
    for alias in aliaslar:
        desen = metin_normalize(alias.desen) if alias.desen_turu != "regex" else alias.desen
        try:
            uygun = (
                (alias.desen_turu == "exact" and normalize == desen)
                or (alias.desen_turu == "contains" and desen in normalize)
                or (alias.desen_turu == "regex" and re.search(desen, normalize))
            )
        except re.error as exc:
            raise ValueError("Gecersiz alias regex'i") from exc
        if uygun:
            eslesen.append((siralama[alias.desen_turu], alias.oncelik, alias.isyeri_id))
    if not eslesen:
        return None
    eslesen.sort()
    en_iyi = eslesen[0][:2]
    adaylar = {x[2] for x in eslesen if x[:2] == en_iyi}
    if len(adaylar) != 1:
        raise ValueError("Belirsiz isyeri alias eslesmesi")
    return adaylar.pop()
