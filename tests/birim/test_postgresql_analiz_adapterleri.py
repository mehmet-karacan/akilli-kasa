from akilli_kasa.analiz.service import (
    _pg_ayak_etiketi,
    _pg_kanitli_urun_esleme,
    _pg_transfer_yonu,
)


def test_urun_adi_varsa_dogrudan_kullanilir() -> None:
    assert (
        _pg_ayak_etiketi("Sentetik banka", "VARLIK", "Sentetik aciklama", "Sentetik kategori")
        == "Sentetik banka"
    )
    assert _pg_ayak_etiketi("Sentetik kart", "BORC", "Sentetik aciklama", None) == "Sentetik kart"


def test_urunsuz_gider_gelir_etkisi_ayaginda_hesap_yok_donmez() -> None:
    assert _pg_ayak_etiketi(None, "GIDER_ETKISI", "Sentetik aciklama", None) is None
    assert _pg_ayak_etiketi(None, "GELIR_ETKISI", "Sentetik aciklama", None) is None


def test_urunsuz_harici_ayakta_aciklamadaki_banka_kullanilir() -> None:
    aciklama = "Sentetik transfer, Yapi ve Kredi Bankasi A.S."
    assert _pg_ayak_etiketi(None, "HARICI", aciklama, None) == "Yapı Kredi"


def test_urunsuz_harici_ayakta_kart_baglami_kanitlanirsa_kart_odeme_hesabi() -> None:
    assert _pg_ayak_etiketi(None, "HARICI", "Sentetik kart odemesi", None) == "Kart ödeme hesabı"
    assert (
        _pg_ayak_etiketi(None, "HARICI", "Sentetik aciklama", "Kart ödemesi") == "Kart ödeme hesabı"
    )


def test_urunsuz_harici_ayakta_baglam_yoksa_dis_transfer_karsi_hesabi() -> None:
    assert (
        _pg_ayak_etiketi(None, "HARICI", "Sentetik dis transfer aciklamasi", None)
        == "Dış transfer karşı hesabı"
    )


def test_borc_ayaginin_artis_azalis_yonu_transfer_kaynak_hedefini_belirlemez() -> None:
    assert _pg_transfer_yonu(1) == "CIKIS"
    assert _pg_transfer_yonu(2) == "GIRIS"


def test_urunsuz_ayakta_kanitli_urun_adi_harici_tahmininden_once_kullanilir() -> None:
    assert (
        _pg_ayak_etiketi(
            None, "HARICI", "Sentetik dis transfer aciklamasi", None, "Kanitli sentetik hesap"
        )
        == "Kanitli sentetik hesap"
    )


def test_mevcut_urun_bagi_kanitli_urun_adiyla_asla_ezilmez() -> None:
    assert (
        _pg_ayak_etiketi(
            "Sentetik banka", "VARLIK", "Sentetik aciklama", None, "Kanitli sentetik hesap"
        )
        == "Sentetik banka"
    )


def test_kanitli_urun_eslemesi_tekil_adayi_kabul_eder() -> None:
    adaylar = [(1, 1, "Sentetik hesap A")]
    assert _pg_kanitli_urun_esleme(adaylar) == {(1, 1): "Sentetik hesap A"}


def test_kanitli_urun_eslemesi_tekrar_eden_ayni_adayi_kabul_eder() -> None:
    adaylar = [(1, 1, "Sentetik hesap A"), (1, 1, "Sentetik hesap A")]
    assert _pg_kanitli_urun_esleme(adaylar) == {(1, 1): "Sentetik hesap A"}


def test_kanitli_urun_eslemesi_catisan_adaylari_sessizce_eler() -> None:
    adaylar = [(1, 1, "Sentetik hesap A"), (1, 1, "Sentetik hesap B"), (2, 2, "Sentetik hesap C")]
    assert _pg_kanitli_urun_esleme(adaylar) == {(2, 2): "Sentetik hesap C"}
