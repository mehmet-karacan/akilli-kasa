"""Cursor tabanli sayfalama (kural A-08).

**Offset KULLANILMAZ.** Offset sayfalama, araya yeni satir girdiginde
sayfa sinirlarini kaydirir; kullanici bir hareketi hic gormeden
gecebilir ya da iki kez gorebilir. Finans defterinde bu kabul edilemez.

Imlec, siralama anahtarinin kendisidir ve opaktir: disariya `id`
sizdirmamak icin (kural A-02) base64 ile kodlanir. Kodlama gizlilik
saglamaz, YANLIS KULLANIMI ENGELLER; istemci imleci ayristirip ic
kimlik cikarmaya calisirsa sozlesme disina cikmis olur.
"""

from __future__ import annotations

import base64
import binascii
from dataclasses import dataclass

from akilli_kasa.v2.api.hatalar import ApiHatasi, HataKodu

#: Bir sayfada donen azami kayit.
AZAMI_LIMIT = 200

#: Varsayilan sayfa boyutu.
VARSAYILAN_LIMIT = 50


@dataclass(frozen=True, slots=True)
class Imlec:
    """Siralamanin kaldigi yer."""

    deger: int

    def kodla(self) -> str:
        return base64.urlsafe_b64encode(f"v2:{self.deger}".encode()).decode()


def imleci_coz(ham: str | None) -> Imlec | None:
    """Imleci coz. Bozuk imlec SESSIZCE yok sayilmaz."""

    if not ham:
        return None
    try:
        metin = base64.urlsafe_b64decode(ham.encode()).decode()
    except (binascii.Error, UnicodeDecodeError) as hata:
        raise ApiHatasi(
            HataKodu.GECERSIZ_IMLEC,
            "Sayfalama imleci cozulemedi.",
            durum_kodu=400,
        ) from hata
    onek, ayirac, deger = metin.partition(":")
    if onek != "v2" or not ayirac or not deger.isdigit():
        raise ApiHatasi(
            HataKodu.GECERSIZ_IMLEC,
            "Sayfalama imleci bu API surumune ait degil.",
            durum_kodu=400,
        )
    return Imlec(deger=int(deger))


def limiti_dogrula(limit: int) -> int:
    """Limiti sinirla. Sinirsiz sayfa istegi kabul EDILMEZ."""

    return max(1, min(limit, AZAMI_LIMIT))
