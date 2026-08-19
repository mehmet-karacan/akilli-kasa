from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url


class Ayarlar(BaseSettings):
    """Ortam degiskenlerinden okunan uygulama ayarlari."""

    model_config = SettingsConfigDict(env_prefix="AKILLI_KASA_", env_file=".env", extra="ignore")

    uygulama_adi: str = "Akilli Kasa"
    surum: str = "0.1.0"
    calisma_profili: Literal["local", "postgres_pilot", "cloud_migration", "cloud"] = "local"
    db_url: str = "sqlite:///veriler/akilli_kasa.db"
    db_pool_boyutu: int = 5
    db_pool_tasma_siniri: int = 5
    db_pool_bekleme_saniyesi: int = 10
    db_baglanti_zaman_asimi_saniyesi: int = 10
    db_sorgu_zaman_asimi_ms: int = 15_000
    access_issuer: str | None = None
    access_audience: str | None = None
    access_jwks_url: str | None = None
    access_jwt_header: str = "Cf-Access-Jwt-Assertion"
    yerel_kullanici_adi: str = "local-owner"
    log_seviyesi: str = "INFO"
    gelenler_dizini: Path = Path("veriler/gelenler")
    gelen_belge_ust_siniri: int = 25 * 1024 * 1024
    arsiv_dizini: Path = Path("veriler/arsiv")
    hatali_dizini: Path = Path("veriler/hatali")

    @model_validator(mode="after")
    def veritabani_profilini_dogrula(self) -> "Ayarlar":
        sqlite = self.db_url.startswith("sqlite")
        postgresql = self.db_url.startswith("postgresql")
        if not sqlite and not postgresql:
            raise ValueError("Yalniz SQLite veya PostgreSQL veritabani desteklenir")
        if self.calisma_profili == "local" and not sqlite:
            raise ValueError("Local profil SQLite kullanmalidir")
        if self.calisma_profili == "postgres_pilot" and not postgresql:
            raise ValueError("PostgreSQL pilot profili PostgreSQL kullanmalidir")
        if self.calisma_profili == "cloud_migration" and not postgresql:
            raise ValueError("Cloud migration profili PostgreSQL kullanmalidir")
        if self.calisma_profili == "cloud" and not postgresql:
            raise ValueError("Cloud profil PostgreSQL kullanmalidir")
        if self.calisma_profili == "cloud" and not all(
            (self.access_issuer, self.access_audience, self.access_jwks_url)
        ):
            raise ValueError("Cloud profil Access issuer, audience ve JWKS adresi gerektirir")
        if self.calisma_profili in {"cloud", "cloud_migration"}:
            url = make_url(self.db_url)
            beklenen_rol = (
                "akilli_kasa_app" if self.calisma_profili == "cloud" else "akilli_kasa_migration"
            )
            if url.username != beklenen_rol or url.query.get("sslmode") not in {
                "require",
                "verify-full",
            }:
                raise ValueError("Cloud profili yalniz TLS zorunlu ayrik rolunu kullanmalidir")
        if self.db_pool_boyutu < 1 or self.db_pool_tasma_siniri < 0:
            raise ValueError("Veritabani pool degerleri gecersiz")
        if (
            min(
                self.db_pool_bekleme_saniyesi,
                self.db_baglanti_zaman_asimi_saniyesi,
                self.db_sorgu_zaman_asimi_ms,
            )
            < 1
        ):
            raise ValueError("Veritabani zaman asimlari pozitif olmalidir")
        return self


@lru_cache
def ayarlari_al() -> Ayarlar:
    """Surec boyunca paylasilan ayarlari dondur."""

    return Ayarlar()
