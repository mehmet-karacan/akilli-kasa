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
        db_url="postgresql+psycopg://user:example_password@localhost/akilli_kasa?sslmode=require",
    )
    assert ayarlar.calisma_profili == "cloud"


@pytest.mark.parametrize(
    ("profil", "db_url"),
    [
        ("local", "postgresql+psycopg://localhost/akilli_kasa"),
        ("cloud", "sqlite:///veriler/akilli_kasa.db"),
    ],
)
def test_profil_ile_veritabani_uyusmalidir(profil: str, db_url: str) -> None:
    with pytest.raises(ValidationError):
        Ayarlar(_env_file=None, calisma_profili=profil, db_url=db_url)


def test_gecersiz_pool_degeri_reddedilir() -> None:
    with pytest.raises(ValidationError):
        Ayarlar(_env_file=None, db_pool_boyutu=0)
