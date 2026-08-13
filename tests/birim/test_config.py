from akilli_kasa.config import Ayarlar


def test_varsayilan_ayarlar() -> None:
    ayarlar = Ayarlar(_env_file=None)
    assert ayarlar.uygulama_adi == "Akilli Kasa"
    assert ayarlar.db_url == "sqlite:///veriler/akilli_kasa.db"
