from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from akilli_kasa.api.routes import router as api_router
from akilli_kasa.api.saglik import router as saglik_router
from akilli_kasa.config import ayarlari_al
from akilli_kasa.logging_config import logging_ayarla


def uygulama_olustur() -> FastAPI:
    """Bagimliliklari bir araya getirip FastAPI uygulamasini olustur."""

    ayarlar = ayarlari_al()
    if ayarlar.calisma_profili == "cloud_migration":
        raise RuntimeError("Cloud migration profili API sunucusu baslatamaz")
    logging_ayarla(ayarlar.log_seviyesi)
    uygulama = FastAPI(title=ayarlar.uygulama_adi, version=ayarlar.surum)
    uygulama.include_router(saglik_router, prefix="/api/v1")
    uygulama.include_router(api_router, prefix="/api/v1")
    arayuz = Path("arayuz")
    if arayuz.exists():
        uygulama.mount("/", StaticFiles(directory=arayuz, html=True), name="arayuz")
    return uygulama


app = uygulama_olustur()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("akilli_kasa.main:app", host="127.0.0.1", port=8000)
