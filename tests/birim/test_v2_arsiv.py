"""Arsiv guvenligi testleri (kurallar A-01..A-07, kabul kalemi S-06).

Saldiri senaryolari SENTETIK ZIP arsivleriyle kurulur; gercek arsivlere
dokunulmaz.
"""

from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

from akilli_kasa.v2.ice_aktarma.arsiv import (
    AZAMI_SIKISTIRMA_ORANI,
    AZAMI_UYE_SAYISI,
    ArsivManifesti,
    _yedi_zip_listesini_coz,
    arsiv_manifesti,
    uye_adi_guvenli_mi,
    zip_manifesti,
)
from akilli_kasa.v2.ice_aktarma.karantina import Ihlal, KarantinaKodu


def _zip_yaz(yol: Path, uyeler: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(yol, "w", zipfile.ZIP_DEFLATED) as arsiv:
        for ad, icerik in uyeler.items():
            arsiv.writestr(ad, icerik)
    return yol


@pytest.mark.parametrize(
    "ad",
    [
        "../disari.txt",
        "a/../../disari.txt",
        "/mutlak/yol.txt",
        "\\\\sunucu\\pay.txt",
        "C:/Windows/system32.txt",
        "",
    ],
)
def test_tehlikeli_uye_adi_reddedilir(ad: str) -> None:
    """A-02 - Path traversal, mutlak yol ve surucu harfi REDDEDILIR."""

    assert not uye_adi_guvenli_mi(ad)


@pytest.mark.parametrize("ad", ["belge.pdf", "A/B/belge.pdf", "Türkçe Ad/belge.pdf"])
def test_guvenli_uye_adi_kabul_edilir(ad: str) -> None:
    assert uye_adi_guvenli_mi(ad)


def test_path_traversal_iceren_arsiv_reddedilir(tmp_path: Path) -> None:
    """A-02 - Traversal iceren arsiv ACILMAZ."""

    yol = _zip_yaz(tmp_path / "kotucul.zip", {"../disari.txt": b"zararli"})
    sonuc = zip_manifesti(yol)
    assert isinstance(sonuc, Ihlal)
    assert sonuc.kod is KarantinaKodu.DESTEKLENMEYEN_ARSIV
    assert "traversal" in sonuc.mesaj.lower()


def test_symlink_uyesi_reddedilir(tmp_path: Path) -> None:
    """A-03 - Symlink uyeleri REDDEDILIR."""

    yol = tmp_path / "symlink.zip"
    with zipfile.ZipFile(yol, "w") as arsiv:
        bilgi = zipfile.ZipInfo("bag")
        # Ust 16 bit dosya modudur; 0o120000 symlink demektir.
        bilgi.external_attr = (0o120777 << 16) | 0o20
        arsiv.writestr(bilgi, "/etc/passwd")
    sonuc = zip_manifesti(yol)
    assert isinstance(sonuc, Ihlal)
    assert "symlink" in sonuc.mesaj.lower()


def test_uye_sayisi_siniri_uygulanir(tmp_path: Path) -> None:
    """A-04 - Uye sayisi siniri asilirsa arsiv acilmaz."""

    yol = tmp_path / "cok_uye.zip"
    with zipfile.ZipFile(yol, "w") as arsiv:
        for sira in range(AZAMI_UYE_SAYISI + 1):
            arsiv.writestr(f"d{sira}.txt", b"x")
    sonuc = zip_manifesti(yol)
    assert isinstance(sonuc, Ihlal)
    assert sonuc.kod is KarantinaKodu.DESTEKLENMEYEN_ARSIV


def test_arsiv_bombasi_reddedilir(tmp_path: Path) -> None:
    """A-05 - Sikistirma orani esigi asilirsa DESTEKLENMEYEN_ARSIV."""

    # Cok yuksek sikistirilabilir icerik: oran esigi kolayca asar.
    yol = _zip_yaz(tmp_path / "bomba.zip", {"bomba.txt": b"0" * 20_000_000})
    sonuc = zip_manifesti(yol)
    assert isinstance(sonuc, Ihlal)
    assert "bombasi" in sonuc.mesaj.lower()
    assert sonuc.beklenen == f"<= {AZAMI_SIKISTIRMA_ORANI}"


def test_normal_arsiv_envanterlenir(tmp_path: Path) -> None:
    """A-06 - Uyeler ACILMAZ; yalniz manifest cikarilir."""

    yol = _zip_yaz(
        tmp_path / "normal.zip",
        {"a/gorev.xls": b"icerik1", "a/liste.ods": b"icerik2", "b/not.txt": b"icerik3"},
    )
    sonuc = zip_manifesti(yol)
    assert isinstance(sonuc, ArsivManifesti)
    assert sonuc.uye_sayisi == 3
    assert sonuc.uzanti_sayaclari == {".xls": 1, ".ods": 1, ".txt": 1}


def test_uye_adlari_manifestte_maskelenir(tmp_path: Path) -> None:
    """A-07 - Uye adlari P3 sinifidir; acik metin tasinmaz."""

    yol = _zip_yaz(tmp_path / "gizli.zip", {"HASSAS_MUSTERI_LISTESI.xls": b"veri"})
    sonuc = zip_manifesti(yol)
    assert isinstance(sonuc, ArsivManifesti)
    ozet = sonuc.uyeler[0].ad_ozeti
    assert "HASSAS" not in ozet
    assert "MUSTERI" not in ozet
    assert len(ozet) == 12
    # Uzanti yapisal bilgidir ve korunur.
    assert sonuc.uyeler[0].uzanti == ".xls"


def test_bozuk_arsiv_istisna_sizdirmaz(tmp_path: Path) -> None:
    yol = tmp_path / "bozuk.zip"
    yol.write_bytes(b"bu bir zip degil")
    sonuc = zip_manifesti(yol)
    assert isinstance(sonuc, Ihlal)
    assert sonuc.kod is KarantinaKodu.KAYNAK_DOSYA_BOZUK


def test_desteklenmeyen_uzanti_reddedilir(tmp_path: Path) -> None:
    yol = tmp_path / "belge.7z"
    yol.write_bytes(b"veri")
    sonuc = arsiv_manifesti(yol)
    assert isinstance(sonuc, Ihlal)
    assert sonuc.kod is KarantinaKodu.DESTEKLENMEYEN_ARSIV


def test_yedi_zip_baslik_blogu_uye_sayilmaz() -> None:
    """`7z l -slt` ciktisinin ilk blogu ARSIVIN KENDI yoludur.

    Uye sanilirsa mutlak yol path traversal korumasini tetikler ve
    gecerli arsivler YANLIS YERE reddedilir.
    """

    cikti = (
        "Path = /Users/ornek/arsiv.rar\n"
        "Type = Rar5\n"
        "\n"
        "----------\n"
        "Path = belge.xls\n"
        "Size = 100\n"
        "Packed Size = 50\n"
        "Attributes = A\n"
        "\n"
    )
    uyeler = _yedi_zip_listesini_coz(cikti)
    assert len(uyeler) == 1
    assert uyeler[0][0] == "belge.xls"


def test_ayirici_yoksa_uye_uretilmez() -> None:
    assert _yedi_zip_listesini_coz("Path = /arsiv.rar\nType = Rar5\n") == []


def test_rar_araci_yoksa_karantina_uretilir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """7z bulunamazsa envanter cikarilmaz ve belge SESSIZCE BOS GECILMEZ."""

    from akilli_kasa.v2.ice_aktarma import arsiv

    monkeypatch.setattr(arsiv, "_yedi_zip_yolu", lambda: None)
    yol = tmp_path / "arsiv.rar"
    yol.write_bytes(b"Rar!")
    sonuc = arsiv.rar_manifesti(yol)
    assert isinstance(sonuc, Ihlal)
    assert sonuc.kod is KarantinaKodu.DESTEKLENMEYEN_ARSIV
    assert "7z" in sonuc.mesaj


def test_listelenemez_rar_karantina_uretir(tmp_path: Path) -> None:
    """Bozuk RAR istisna sizdirmadan karantinaya gider."""

    yol = tmp_path / "bozuk.rar"
    yol.write_bytes(b"bu bir rar degil")
    sonuc = arsiv_manifesti(yol)
    assert isinstance(sonuc, Ihlal)
    assert sonuc.kod is KarantinaKodu.KAYNAK_DOSYA_BOZUK


def test_arsiv_manifesti_zip_yonlendirir(tmp_path: Path) -> None:
    yol = _zip_yaz(tmp_path / "a.zip", {"belge.txt": b"veri"})
    sonuc = arsiv_manifesti(yol)
    assert isinstance(sonuc, ArsivManifesti)
    assert sonuc.uye_sayisi == 1


def test_yedi_zip_yolu_bulunur_veya_none() -> None:
    """Arac cozumlemesi ortam bagimlidir; her iki sonuc da gecerlidir."""

    from akilli_kasa.v2.ice_aktarma.arsiv import _yedi_zip_yolu

    yol = _yedi_zip_yolu()
    assert yol is None or Path(yol).is_file()


def test_dizin_uyeleri_sayilmaz(tmp_path: Path) -> None:
    yol = tmp_path / "dizinli.zip"
    with zipfile.ZipFile(yol, "w") as arsiv:
        arsiv.writestr("dizin/", b"")
        arsiv.writestr("dizin/belge.txt", b"veri")
    sonuc = zip_manifesti(yol)
    assert isinstance(sonuc, ArsivManifesti)
    assert sonuc.uye_sayisi == 1


def test_tekil_uye_boyut_siniri_uygulanir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A-04 - Tekil uye boyut siniri. Sinir dusurulerek test edilir."""

    from akilli_kasa.v2.ice_aktarma import arsiv

    monkeypatch.setattr(arsiv, "AZAMI_UYE_BAYTI", 10)
    yol = _zip_yaz(tmp_path / "buyuk.zip", {"buyuk.txt": b"x" * 100})
    sonuc = arsiv.zip_manifesti(yol)
    assert isinstance(sonuc, Ihlal)
    assert "Uye boyutu" in sonuc.mesaj


def test_toplam_acilim_boyut_siniri_uygulanir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A-04 - Toplam acilim boyutu siniri."""

    from akilli_kasa.v2.ice_aktarma import arsiv

    monkeypatch.setattr(arsiv, "AZAMI_TOPLAM_BAYT", 50)
    monkeypatch.setattr(arsiv, "AZAMI_SIKISTIRMA_ORANI", 10_000)
    yol = _zip_yaz(
        tmp_path / "toplam.zip",
        {f"d{sira}.txt": b"y" * 40 for sira in range(5)},
    )
    sonuc = arsiv.zip_manifesti(yol)
    assert isinstance(sonuc, Ihlal)
    assert "Toplam acilim" in sonuc.mesaj


def test_ayirici_sonrasi_eksik_blok_atlanir() -> None:
    """Son blok eksiksizse uye uretir; `Path` yoksa atlanir."""

    cikti = "----------\nSize = 100\nAttributes = A\n"
    assert _yedi_zip_listesini_coz(cikti) == []
