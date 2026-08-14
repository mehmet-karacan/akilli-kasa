from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Ayarlar(BaseSettings):
    """Ortam degiskenlerinden okunan uygulama ayarlari."""

    model_config = SettingsConfigDict(env_prefix="AKILLI_KASA_", env_file=".env", extra="ignore")

    uygulama_adi: str = "Akilli Kasa"
    surum: str = "0.1.0"
    db_url: str = "sqlite:///veriler/akilli_kasa.db"
    log_seviyesi: str = "INFO"
    gelenler_dizini: Path = Path("veriler/gelenler")
    gelen_belge_ust_siniri: int = 25 * 1024 * 1024
    arsiv_dizini: Path = Path("veriler/arsiv")
    hatali_dizini: Path = Path("veriler/hatali")


@lru_cache
def ayarlari_al() -> Ayarlar:
    """Surec boyunca paylasilan ayarlari dondur."""

    return Ayarlar()
