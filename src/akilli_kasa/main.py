import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from akilli_kasa.api.routes import router as api_router
from akilli_kasa.api.saglik import router as saglik_router
from akilli_kasa.config import ayarlari_al
from akilli_kasa.logging_config import logging_ayarla
from akilli_kasa.v2_baglama import v2_yuzeyini_bagla


def uygulama_olustur() -> FastAPI:
    """Bagimliliklari bir araya getirip FastAPI uygulamasini olustur."""

    ayarlar = ayarlari_al()
    if ayarlar.calisma_profili == "cloud_migration":
        raise RuntimeError("Cloud migration profili API sunucusu baslatamaz")
    logging_ayarla(ayarlar.log_seviyesi)
    uygulama = FastAPI(title=ayarlar.uygulama_adi, version=ayarlar.surum)
    uygulama.include_router(saglik_router, prefix="/api/v1")
    uygulama.include_router(api_router, prefix="/api/v1")
    # V2 onizleme yuzeyi. Legacy statik sunucusundan ONCE baglanir:
    # legacy `/` yoluna baglanir ve kendisinden sonra eklenen hicbir
    # yol gorunmez. Baglanamazsa legacy calismaya devam eder.
    logging.getLogger(__name__).info(v2_yuzeyini_bagla(uygulama))

    arayuz = Path("arayuz")
    if arayuz.exists():
        uygulama.mount("/", StaticFiles(directory=arayuz, html=True), name="arayuz")
    return uygulama


app = uygulama_olustur()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("akilli_kasa.main:app", host="127.0.0.1", port=8000)
