"""V2 hata sozlesmesi (kural A-10).

Serbest metin hata YOKTUR: her hata makine okunur bir `kod` tasir ve
kodlar KAPALI KUMEDENDIR. Arayuz koda gore davranir, mesaja gore degil;
mesaj yalniz insana gosterilir ve degisebilir.

`detay` icinde P2/P3 sinifi alan BULUNAMAZ (risk R-04): bir hata mesaji,
yetki kontrolunden gecmeden veri sizdiran en kolay yoldur.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field


class HataKodu(StrEnum):
    """Kapali hata kodu kumesi."""

    KAYNAK_BULUNAMADI = "KAYNAK_BULUNAMADI"
    URUN_BULUNAMADI = "URUN_BULUNAMADI"
    HAREKET_BULUNAMADI = "HAREKET_BULUNAMADI"
    KREDI_BULUNAMADI = "KREDI_BULUNAMADI"
    BORDRO_BULUNAMADI = "BORDRO_BULUNAMADI"
    IMPORT_BULUNAMADI = "IMPORT_BULUNAMADI"
    GECERSIZ_TARIH_ARALIGI = "GECERSIZ_TARIH_ARALIGI"
    GECERSIZ_IMLEC = "GECERSIZ_IMLEC"
    OZELLIK_KAPALI = "OZELLIK_KAPALI"
    GECERSIZ_KARAR = "GECERSIZ_KARAR"


class HataGovdesi(BaseModel):
    """Hata cevabinin govdesi."""

    kod: HataKodu
    mesaj: str
    detay: dict[str, Any] = Field(default_factory=dict)


class HataCevabi(BaseModel):
    """Butun hata cevaplarinin dis sarmalayicisi."""

    hata: HataGovdesi


class ApiHatasi(HTTPException):
    """Sozlesmeye uygun hata.

    `detay` icine maskeli olmayan hicbir deger konmaz; cagiran taraf
    bunu saglamakla yukumludur ve sozlesme testi bunu dogrular.
    """

    def __init__(
        self,
        kod: HataKodu,
        mesaj: str,
        *,
        durum_kodu: int = 404,
        detay: dict[str, Any] | None = None,
    ) -> None:
        self.kod = kod
        self.mesaj = mesaj
        self.detay = detay or {}
        super().__init__(status_code=durum_kodu, detail=mesaj)


async def api_hatasi_isleyici(_: Request, hata: Exception) -> JSONResponse:
    """`ApiHatasi`yi sozlesme bicimine cevir."""

    assert isinstance(hata, ApiHatasi)
    govde = HataCevabi(hata=HataGovdesi(kod=hata.kod, mesaj=hata.mesaj, detay=hata.detay))
    return JSONResponse(status_code=hata.status_code, content=govde.model_dump(mode="json"))
