"""V2 calisma ayarlari.

Legacy `akilli_kasa.config.Ayarlar` local profilde SQLite'a zorlar.
V2 yalniz PostgreSQL hedefler (karar K-01); bu yuzden ayri ayar sinifi
kullanir ve legacy profil dogrulamasindan etkilenmez.
"""

from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url


class V2Ayarlar(BaseSettings):
    """`AKILLI_KASA_V2_` onekli ortam degiskenlerinden okunur."""

    model_config = SettingsConfigDict(env_prefix="AKILLI_KASA_V2_", env_file=".env", extra="ignore")

    #: Uygulama runtime baglantisi. DDL yetkisi TASIMAZ (G1.16).
    db_url: str = ""
    #: Migration baglantisi. Runtime'da KULLANILMAZ (G1.17).
    migration_db_url: str = ""
    #: Sozlesme testleri icin gecici veritabani.
    test_db_url: str = ""
    #: HMAC anahtarinin yerel dosya yolu. Anahtarin kendisi ORTAMA YAZILMAZ (R-02).
    hmac_anahtar_yolu: str = ""
    hmac_anahtar_surumu: int = 1

    db_pool_boyutu: int = 5
    db_pool_tasma_siniri: int = 5
    db_pool_bekleme_saniyesi: int = 10
    db_baglanti_zaman_asimi_saniyesi: int = 10
    db_sorgu_zaman_asimi_ms: int = 15_000

    @model_validator(mode="after")
    def baglantilari_dogrula(self) -> "V2Ayarlar":
        for alan, deger in (
            ("db_url", self.db_url),
            ("migration_db_url", self.migration_db_url),
            ("test_db_url", self.test_db_url),
        ):
            if not deger:
                continue
            if not deger.startswith("postgresql"):
                raise ValueError(f"V2 yalniz PostgreSQL kullanir; {alan} gecersiz")
        if self.db_url and self.migration_db_url:
            uygulama = make_url(self.db_url)
            migration = make_url(self.migration_db_url)
            if uygulama.username == migration.username:
                raise ValueError("V2 uygulama ve migration rolleri ayri olmalidir")
        if self.hmac_anahtar_surumu < 1:
            raise ValueError("HMAC anahtar surumu pozitif olmalidir")
        return self

    def uygulama_baglantisi(self) -> str:
        """Runtime icin kullanilacak baglanti dizesini dondur.

        Migration baglantisina DUSMEZ: API'nin DDL yetkisi tasimasi icin
        hicbir neden yoktur (G1.16, G1.17) ve sessiz bir geri dusus, o
        ayrimi hicbir uyari vermeden ortadan kaldirirdi.
        """

        if not self.db_url:
            raise ValueError(
                "V2 uygulama baglantisi tanimli degil "
                "(AKILLI_KASA_V2_DB_URL). Migration baglantisi KULLANILMAZ."
            )
        return self.db_url

    def migration_baglantisi(self) -> str:
        """Migration icin kullanilacak baglanti dizesini dondur."""

        if self.migration_db_url:
            return self.migration_db_url
        if self.db_url:
            return self.db_url
        raise ValueError("V2 veritabani baglantisi tanimli degil")


@lru_cache
def v2_ayarlarini_al() -> V2Ayarlar:
    """Surec boyunca paylasilan V2 ayarlarini dondur."""

    return V2Ayarlar()
