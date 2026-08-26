"""Ekran goruntusu snapshot parser testleri (import sozlesmesi 5.6).

Butun fixture'lar SENTETIKTIR.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from akilli_kasa.v2.ice_aktarma.cikarici import KelimeKutusu, MetinKaynagi, SayfaMetni
from akilli_kasa.v2.ice_aktarma.karantina import KarantinaKodu
from akilli_kasa.v2.parserlar.gorsel_snapshot import (
    HesapDurumGorselParserV1,
    SnapshotAlani,
    ZamanKaynagi,
    alanlari_oku,
    belgeden_tarih_coz,
    gozlem_zamani_coz,
)

BAGLAM_ZAMANI = datetime(2026, 8, 25, tzinfo=UTC)


def _kutu(metin: str, x0: int, y0: int) -> KelimeKutusu:
    return KelimeKutusu(metin, x0, y0, x0 + 90, y0 + 22, Decimal("95"))


def _sayfa(metin: str, kutular: tuple[KelimeKutusu, ...] = (), guven: str = "0.95") -> SayfaMetni:
    return SayfaMetni(
        sayfa_no=1,
        metin=metin,
        kaynak=MetinKaynagi.OCR,
        ocr_guveni=Decimal(guven),
        kelime_kutulari=kutular,
    )


# --- Gozlem zamani ----------------------------------------------------------


def test_belgedeki_tek_tarih_cozulur() -> None:
    assert belgeden_tarih_coz("Bakiye Bilgileri 04.03.2026") == date(2026, 3, 4)


def test_birden_fazla_tarih_belirsizdir() -> None:
    """Belirsiz gozlem tarihi TAHMIN EDILMEZ."""

    assert belgeden_tarih_coz("04.03.2026 ve 05.03.2026") is None


def test_gozlem_zamani_once_belgeden_gelir() -> None:
    gozlem = gozlem_zamani_coz("Bakiye 04.03.2026", BAGLAM_ZAMANI)
    assert gozlem is not None
    assert gozlem.kaynak is ZamanKaynagi.BELGEDEN
    assert gozlem.zaman.date() == date(2026, 3, 4)


def test_belgede_tarih_yoksa_ice_aktarma_baglami_kullanilir() -> None:
    """Gozlem zamani ekran goruntusu icin CEKIM OLAYINA ait bir olgudur.

    Belge disindan gelmesi mesrudur; kaynagi ACIKCA kaydedilir.
    """

    gozlem = gozlem_zamani_coz("Bakiye Bilgileri", BAGLAM_ZAMANI)
    assert gozlem is not None
    assert gozlem.kaynak is ZamanKaynagi.ICE_AKTARMA_BAGLAMI


def test_hicbir_zaman_kaynagi_yoksa_none_doner() -> None:
    """Kural V-S1 - Zaman yoksa snapshot URETILMEZ."""

    assert gozlem_zamani_coz("Bakiye Bilgileri", None) is None


def test_mtime_asla_kullanilmaz() -> None:
    """Bulgu B-15 - Dosya mtime'i kopyalama ile degisir; kullanilmaz."""

    import inspect

    from akilli_kasa.v2.parserlar import gorsel_snapshot

    kaynak = inspect.getsource(gorsel_snapshot)
    assert "st_mtime" not in kaynak
    assert "getmtime" not in kaynak


# --- Alan okuma -------------------------------------------------------------


def test_capanin_sagindaki_deger_okunur() -> None:
    kutular = (_kutu("Bakiye", 10, 100), _kutu("1.234,56", 200, 100))
    okunan, eksik = alanlari_oku(kutular, (SnapshotAlani("bakiye", ("Bakiye",)),))
    assert okunan["bakiye"] == Decimal("1234.56")
    assert not eksik


def test_capanin_altindaki_deger_okunur() -> None:
    """Ekran goruntulerinde deger cogu zaman etiketin ALTINDADIR.

    Yalniz saga bakan arama bu duzende hicbir deger bulamaz.
    """

    kutular = (_kutu("Hesap Bakiyesi", 10, 100), _kutu("1.234,56", 12, 150))
    okunan, eksik = alanlari_oku(kutular, (SnapshotAlani("bakiye", ("Hesap Bakiyesi",)),))
    assert okunan["bakiye"] == Decimal("1234.56")


def test_uzak_satir_deger_sayilmaz() -> None:
    kutular = (_kutu("Bakiye", 10, 100), _kutu("1.234,56", 12, 900))
    okunan, _ = alanlari_oku(kutular, (SnapshotAlani("bakiye", ("Bakiye",)),))
    assert "bakiye" not in okunan


def test_zorunlu_alan_bulunamazsa_raporlanir() -> None:
    """Kural G-03 - Kritik alan icin deger URETILMEZ."""

    okunan, eksik = alanlari_oku((), (SnapshotAlani("bakiye", ("Bakiye",), zorunlu=True),))
    assert not okunan
    assert eksik == ["bakiye"]


def test_para_birimi_soneki_temizlenir() -> None:
    kutular = (_kutu("Bakiye", 10, 100), _kutu("1.234,56 TL", 200, 100))
    okunan, _ = alanlari_oku(kutular, (SnapshotAlani("bakiye", ("Bakiye",)),))
    assert okunan["bakiye"] == Decimal("1234.56")


# --- Uctan uca parse --------------------------------------------------------


def test_snapshot_cozumlenir() -> None:
    kutular = (
        _kutu("Hesap Bakiyesi", 10, 100),
        _kutu("1.234,56", 12, 150),
    )
    sayfa = _sayfa("Bakiye Bilgileri\nHesap Bakiyesi\n1.234,56 TL\n", kutular)
    sonuc = HesapDurumGorselParserV1(BAGLAM_ZAMANI).parse(Path("o.png"), [sayfa])

    assert sonuc.gecerli, [i.mesaj for i in sonuc.ihlaller]
    assert sonuc.ozet_alanlari["okunan_alan_sayisi"] >= 1


def test_snapshot_canonical_islem_uretmez() -> None:
    """Kural V-S2 - Snapshot canonical islem URETMEZ."""

    kutular = (_kutu("Hesap Bakiyesi", 10, 100), _kutu("1.234,56", 12, 150))
    sayfa = _sayfa("Bakiye Bilgileri\nHesap Bakiyesi\n", kutular)
    sonuc = HesapDurumGorselParserV1(BAGLAM_ZAMANI).parse(Path("o.png"), [sayfa])
    satir = sonuc.satirlar[0]
    assert satir.ham_alanlar["canonical_islem_uretmez"] is True
    assert satir.tutar is None, "Snapshot satiri tutar tasimamalidir"


def test_gozlem_zamani_kaynagi_kaydedilir() -> None:
    kutular = (_kutu("Hesap Bakiyesi", 10, 100), _kutu("1.234,56", 12, 150))
    sayfa = _sayfa("Bakiye Bilgileri\n", kutular)
    sonuc = HesapDurumGorselParserV1(BAGLAM_ZAMANI).parse(Path("o.png"), [sayfa])
    assert (
        sonuc.satirlar[0].ham_alanlar["gozlem_zamani_kaynagi"]
        == ZamanKaynagi.ICE_AKTARMA_BAGLAMI.value
    )


def test_ocr_satiri_guven_tasir() -> None:
    """Kural P-06 - OCR kaydi guven tasimak zorundadir."""

    kutular = (_kutu("Hesap Bakiyesi", 10, 100), _kutu("1.234,56", 12, 150))
    sayfa = _sayfa("Bakiye Bilgileri\n", kutular)
    sonuc = HesapDurumGorselParserV1(BAGLAM_ZAMANI).parse(Path("o.png"), [sayfa])
    assert sonuc.satirlar[0].ocr_guveni is not None


def test_dusuk_ocr_guveni_snapshot_uretmez() -> None:
    """Kural G-03 - Esik altindaki OCR guveni karantinaya gider."""

    sayfa = _sayfa("Bakiye Bilgileri\n", (), guven="0.30")
    sonuc = HesapDurumGorselParserV1(BAGLAM_ZAMANI).parse(Path("o.png"), [sayfa])
    assert not sonuc.gecerli
    assert sonuc.ihlaller[0].kod is KarantinaKodu.OCR_GUVENI_DUSUK


def test_aile_capasi_yoksa_karantina() -> None:
    sayfa = _sayfa("Alakasiz Ekran\n")
    sonuc = HesapDurumGorselParserV1(BAGLAM_ZAMANI).parse(Path("o.png"), [sayfa])
    assert not sonuc.gecerli
    assert sonuc.ihlaller[0].kod is KarantinaKodu.BELGE_AILESI_BELIRSIZ


def test_zaman_kaynagi_yoksa_karantina() -> None:
    sayfa = _sayfa("Bakiye Bilgileri\n")
    sonuc = HesapDurumGorselParserV1(None).parse(Path("o.png"), [sayfa])
    assert not sonuc.gecerli
    assert sonuc.ihlaller[0].kod is KarantinaKodu.TARIH_GECERSIZ


def test_bos_sayfa_karantina_uretir() -> None:
    sonuc = HesapDurumGorselParserV1(BAGLAM_ZAMANI).parse(Path("o.png"), [])
    assert sonuc.ihlaller[0].kod is KarantinaKodu.KAYNAK_DOSYA_BOZUK


def test_parser_veritabanina_dokunmaz() -> None:
    import inspect

    from akilli_kasa.v2.parserlar import gorsel_snapshot

    kaynak = inspect.getsource(gorsel_snapshot)
    for yasak in (".commit(", ".delete(", "session", "engine"):
        assert yasak not in kaynak


@pytest.mark.parametrize("alan", ["ad", "surum", "belge_ailesi"])
def test_parser_kimlik_alanlarini_tasir(alan: str) -> None:
    assert getattr(HesapDurumGorselParserV1, alan)
