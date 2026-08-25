"""TCMB resmi doviz kuru onerisi - opsiyonel ve en iyi caba (best-effort).

Deger her zaman frontend'den acikca gelen tl_birim_kuru_fiyati ile yazilir; bu modul
yalniz kullaniciya bir baslangic degeri onerir, hicbir yazma islemini otomatik yapmaz.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from decimal import Decimal, InvalidOperation
from xml.etree import ElementTree

import httpx

TCMB_DESTEKLENEN_BIRIMLER = frozenset({"USD", "EUR"})


def _varsayilan_http_get(url: str) -> str:
    yanit = httpx.get(url, timeout=5.0)
    yanit.raise_for_status()
    return yanit.text


def tcmb_kur_al(
    birim_kodu: str,
    *,
    tarih: date | None = None,
    http_get: Callable[[str], str] = _varsayilan_http_get,
) -> dict[str, object] | None:
    """Verilen para birimi icin TCMB doviz alis kurunu getirir.

    Ag, parse veya hafta sonu/tatil (bulten yok) hatasinda sessizce None doner;
    cagiran taraf kullanicidan elle kur girmesini ister.
    """

    kod = birim_kodu.strip().upper()
    if kod not in TCMB_DESTEKLENEN_BIRIMLER:
        return None
    gun = tarih or date.today()
    url = f"https://www.tcmb.gov.tr/kurlar/{gun:%Y%m}/{gun:%d%m%Y}.xml"
    try:
        icerik = http_get(url)
        kok = ElementTree.fromstring(icerik)
        for eleman in kok.findall("Currency"):
            if eleman.get("Kod") != kod:
                continue
            metin = eleman.findtext("ForexBuying")
            if not metin or not metin.strip():
                return None
            kur = Decimal(metin.strip())
            return {"birim": kod, "kur": kur, "tarih": gun.isoformat(), "kaynak": "TCMB"}
    except (httpx.HTTPError, ElementTree.ParseError, InvalidOperation, ValueError):
        return None
    return None
