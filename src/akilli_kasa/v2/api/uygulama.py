"""V2 FastAPI uygulamasi (API sozlesmesi kural A-01).

**Butun uclar `/api/v2` onekiyle yasar.** Legacy uclar (`/hesaplar`,
`/islemler`, ...) bu uygulamada BULUNMAZ; V2 onlarin uzerine yama
degil, ayri bir yuzeydir.

Uygulama SALT OKUNURDUR: hicbir uc veri yazmaz. Yazma yolu import ve
projeksiyon betikleridir ve onlar denetlenen, idempotent, kanit yazan
akislardir. API'nin yazma yetkisi olsaydi o zincir atlanabilirdi.
"""

from __future__ import annotations

from fastapi import FastAPI

from akilli_kasa.v2.api.hatalar import ApiHatasi, api_hatasi_isleyici
from akilli_kasa.v2.api.uclar import (
    dashboard,
    hareketler,
    kaynaklar,
    krediler,
    urunler,
)

#: API yuzey oneki.
ONEK = "/api/v2"


def v2_uygulamasi_olustur() -> FastAPI:
    """V2 API uygulamasini olustur."""

    uygulama = FastAPI(
        title="Akilli Kasa V2 API",
        version="2.0",
        description=(
            "Kanit temelli finans API'si. Butun uclar salt okunurdur; "
            "para degerleri string, kimlikler uuid'dir."
        ),
    )
    uygulama.add_exception_handler(ApiHatasi, api_hatasi_isleyici)
    uygulama.include_router(dashboard.router, prefix=ONEK)
    uygulama.include_router(hareketler.router, prefix=ONEK)
    uygulama.include_router(kaynaklar.router, prefix=ONEK)
    uygulama.include_router(krediler.router, prefix=ONEK)
    uygulama.include_router(urunler.router, prefix=ONEK)
    return uygulama


app = v2_uygulamasi_olustur()
