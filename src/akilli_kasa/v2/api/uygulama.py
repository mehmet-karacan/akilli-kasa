"""V2 FastAPI uygulamasi (API sozlesmesi kural A-01).

**Butun uclar `/api/v2` onekiyle yasar.** Legacy uclar (`/hesaplar`,
`/islemler`, ...) bu uygulamada BULUNMAZ; V2 onlarin uzerine yama
degil, ayri bir yuzeydir.

Uygulama neredeyse tamamen SALT OKUNURDUR: canonical veri yazma yolu
import ve projeksiyon betikleridir ve onlar denetlenen, idempotent,
kanit yazan akislardir.

Tek istisna mutabakat KARAR ucudur ve bu bir kacak degil mimarinin
geregidir: otomatik onay ilk importta kapalidir (risk R-05) ve onay bir
INSAN kararidir. Her karar bir `denetim_olayi` uretir.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, FastAPI

from akilli_kasa.v2.api.hatalar import ApiHatasi, api_hatasi_isleyici
from akilli_kasa.v2.api.statik import TazeStatik
from akilli_kasa.v2.api.uclar import (
    bordrolar,
    dashboard,
    hareketler,
    kart_hareketleri,
    kartlar,
    kaynaklar,
    kisi_borclari,
    krediler,
    mutabakat,
    odemeler,
    urunler,
)

#: API yuzey oneki.
ONEK = "/api/v2"

#: Moduler arayuz klasoru.
ARAYUZ_KLASORU = Path("arayuz_v2")


def v2_rotalari() -> tuple[APIRouter, ...]:
    """V2 API router'lari; TEK KAYNAK.

    Hem bagimsiz V2 uygulamasi hem de legacy'ye eklenen onizleme
    yuzeyi bu listeyi kullanir. Iki yerde ayri liste tutulursa biri
    sessizce eksik kalir ve fark ancak kullanici bir ucu bulamayinca
    ortaya cikar.
    """

    return (
        bordrolar.router,
        dashboard.router,
        hareketler.router,
        kart_hareketleri.router,
        kartlar.router,
        kaynaklar.router,
        kisi_borclari.router,
        krediler.router,
        mutabakat.router,
        odemeler.router,
        urunler.router,
    )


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
    for router in v2_rotalari():
        uygulama.include_router(router, prefix=ONEK)
    if ARAYUZ_KLASORU.is_dir():
        # Arayuz KOK'e baglanir ve API yollarindan SONRA gelir; aksi
        # halde statik dosya sunucusu /api/v2 isteklerini de yutar.
        uygulama.mount("/", TazeStatik(directory=ARAYUZ_KLASORU, html=True), name="arayuz")
    return uygulama


app = v2_uygulamasi_olustur()
