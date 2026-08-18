import pytest
from pydantic import ValidationError

from akilli_kasa.config import Ayarlar


def test_varsayilan_ayarlar() -> None:
    ayarlar = Ayarlar(_env_file=None)
    assert ayarlar.uygulama_adi == "Akilli Kasa"
    assert ayarlar.calisma_profili == "local"
    assert ayarlar.db_url == "sqlite:///veriler/akilli_kasa.db"
    assert ayarlar.db_pool_boyutu == 5
    assert ayarlar.db_sorgu_zaman_asimi_ms == 15_000


def test_cloud_profili_postgresql_kullanir() -> None:
    ayarlar = Ayarlar(
        _env_file=None,
        calisma_profili="cloud",
        db_url="postgresql+psycopg://akilli_kasa_app:example_password@db.example.test/akilli_kasa?sslmode=require",
        access_issuer="https://example.cloudflareaccess.com",
        access_audience="ornek-audience",
        access_jwks_url="https://example.cloudflareaccess.com/cdn-cgi/access/certs",
    )
    assert ayarlar.calisma_profili == "cloud"


def test_cloud_profili_access_sozlesmesi_olmadan_acilmaz() -> None:
    with pytest.raises(ValidationError):
        Ayarlar(
            _env_file=None,
            calisma_profili="cloud",
            db_url="postgresql+psycopg://user:example_password@localhost/akilli_kasa",
        )


@pytest.mark.parametrize(
    ("profil", "db_url"),
    [
        ("local", "postgresql+psycopg://localhost/akilli_kasa"),
        ("postgres_pilot", "sqlite:///veriler/akilli_kasa.db"),
        ("cloud_migration", "sqlite:///veriler/akilli_kasa.db"),
        ("cloud", "sqlite:///veriler/akilli_kasa.db"),
    ],
)
def test_profil_ile_veritabani_uyusmalidir(profil: str, db_url: str) -> None:
    with pytest.raises(ValidationError):
        Ayarlar(_env_file=None, calisma_profili=profil, db_url=db_url)


def test_gecersiz_pool_degeri_reddedilir() -> None:
    with pytest.raises(ValidationError):
        Ayarlar(_env_file=None, db_pool_boyutu=0)


def test_cloud_migration_profili_ayri_tls_rolunu_kullanir() -> None:
    ayarlar = Ayarlar(
        _env_file=None,
        calisma_profili="cloud_migration",
        db_url="postgresql+psycopg://akilli_kasa_migration:pw@db.example.test/kasa?sslmode=require",
    )
    assert ayarlar.calisma_profili == "cloud_migration"


def test_cloud_migration_profili_api_baslatamaz(monkeypatch) -> None:
    monkeypatch.setenv("AKILLI_KASA_CALISMA_PROFILI", "cloud_migration")
    monkeypatch.setenv(
        "AKILLI_KASA_DB_URL",
        "postgresql+psycopg://akilli_kasa_migration:pw@db.example.test/kasa?sslmode=require",
    )
    from akilli_kasa.config import ayarlari_al
    from akilli_kasa.main import uygulama_olustur

    ayarlari_al.cache_clear()
    try:
        with pytest.raises(RuntimeError, match="API sunucusu"):
            uygulama_olustur()
    finally:
        ayarlari_al.cache_clear()
