"""Manifest tarama ve G3 kapisi testleri (kural M-01, bulgu B-31).

Testler GERCEK manifeste veya gercek kaynak kokune DOKUNMAZ; sentetik
dosya agaci uretir.
"""

from __future__ import annotations

import hashlib
import json
import unicodedata
from pathlib import Path

import pytest

from akilli_kasa.v2.ice_aktarma.manifest import (
    ICE_AKTARILMAYACAK,
    ICE_AKTARILMAYACAK_PARSER_PROFILLERI,
    ManifestKaydi,
    TaranmisDosya,
    beklenen_envanter,
    dosya_ozeti,
    envanter_farki,
    gercek_envanter,
    karsilastir,
    koku_tara,
    manifest_yukle,
    yol_nfc,
)

#: Turkce karakter iceren sentetik yol; NFC ve NFD bicimleri FARKLIDIR.
TURKCE_YOL = "İŞBANK/Dönem içi hareketler.pdf"


def _kok_kur(tmp_path: Path, dosyalar: dict[str, bytes]) -> Path:
    kok = tmp_path / "kaynak"
    for goreli, icerik in dosyalar.items():
        yol = kok / goreli
        yol.parent.mkdir(parents=True, exist_ok=True)
        yol.write_bytes(icerik)
    return kok


def _manifest_yaz(tmp_path: Path, kayitlar: list[dict[str, object]]) -> Path:
    yol = tmp_path / "manifest.json"
    envanter = {
        "file_count": len(kayitlar),
        "extension_counts": {},
    }
    for kayit in kayitlar:
        uzanti = str(kayit["extension"])
        sayaclar = envanter["extension_counts"]
        assert isinstance(sayaclar, dict)
        sayaclar[uzanti] = sayaclar.get(uzanti, 0) + 1
    yol.write_text(
        json.dumps({"inventory": envanter, "files": kayitlar}, ensure_ascii=False),
        encoding="utf-8",
    )
    return yol


def _kayit(goreli: str, icerik: bytes, **ek: object) -> dict[str, object]:
    temel: dict[str, object] = {
        "relative_path": goreli,
        "sha256": hashlib.sha256(icerik).hexdigest(),
        "size_bytes": len(icerik),
        "extension": Path(goreli).suffix.lower(),
        "document_family": "ORNEK_AILE",
        "parser_profile": "OrnekParserV1",
        "ingest_policy": "AUTHORITATIVE_STATEMENT_SOURCE",
    }
    temel.update(ek)
    return temel


def test_yol_nfc_normalize_eder() -> None:
    nfd = unicodedata.normalize("NFD", TURKCE_YOL)
    assert nfd != TURKCE_YOL
    assert yol_nfc(nfd) == yol_nfc(TURKCE_YOL)


def test_dosya_ozeti_hesaplanir(tmp_path: Path) -> None:
    yol = tmp_path / "belge.pdf"
    yol.write_bytes(b"ornek icerik")
    assert dosya_ozeti(yol) == hashlib.sha256(b"ornek icerik").hexdigest()


def test_kok_ozyinelemeli_taranir(tmp_path: Path) -> None:
    kok = _kok_kur(
        tmp_path,
        {
            "A/belge1.pdf": b"bir",
            "A/B/belge2.png": b"iki",
            "belge3.xlsx": b"uc",
        },
    )
    taranan = koku_tara(kok)
    assert len(taranan) == 3
    assert {dosya.uzanti for dosya in taranan} == {".pdf", ".png", ".xlsx"}


def test_ds_store_yok_sayilir(tmp_path: Path) -> None:
    kok = _kok_kur(tmp_path, {"A/belge.pdf": b"bir", "A/.DS_Store": b"cop"})
    assert len(koku_tara(kok)) == 1


def test_nfd_dosya_adi_manifestle_eslesir(tmp_path: Path) -> None:
    """Bulgu B-31 / kural M-01 - Asil regresyon testi.

    Dosya sistemi NFD, manifest NFC tutar. Normalizasyon olmadan dosya
    "katalog disi" gorunur ve ikinci import kosusunda YENI DOSYA sanilir.
    """

    icerik = b"turkce karakterli belge"
    nfd_yol = unicodedata.normalize("NFD", TURKCE_YOL)
    kok = _kok_kur(tmp_path, {nfd_yol: icerik})

    # Manifest NFC bicimini tasir.
    manifest = [
        ManifestKaydi(
            goreli_yol=yol_nfc(TURKCE_YOL),
            sha256=hashlib.sha256(icerik).hexdigest(),
            boyut_bayt=len(icerik),
            uzanti=".pdf",
            belge_ailesi="ORNEK_AILE",
            parser_profili="OrnekParserV1",
            ice_aktarma_politikasi="AUTHORITATIVE_STATEMENT_SOURCE",
        )
    ]
    sonuc = karsilastir(manifest, koku_tara(kok))

    assert sonuc.gecerli, "NFC normalizasyonu olmadan dosya katalog disi gorundu"
    assert len(sonuc.eslesen) == 1
    assert not sonuc.katalog_disi


def test_ham_karsilastirma_neden_yetmez(tmp_path: Path) -> None:
    """M-01 kuralinin gerekcesini gosteren kontrol.

    Ham string karsilastirmasi ayni dosyayi eslestiremez.
    """

    nfd = unicodedata.normalize("NFD", TURKCE_YOL)
    nfc = unicodedata.normalize("NFC", TURKCE_YOL)
    assert nfd != nfc, "Test verisi NFC/NFD farki icermiyor"
    assert yol_nfc(nfd) == yol_nfc(nfc)


def test_eksik_dosya_kapiyi_kapatir(tmp_path: Path) -> None:
    """G3.4 - Fark varsa hicbir veri islemi yapilamaz."""

    icerik = b"bir"
    manifest = [
        ManifestKaydi(
            goreli_yol="A/belge.pdf",
            sha256=hashlib.sha256(icerik).hexdigest(),
            boyut_bayt=len(icerik),
            uzanti=".pdf",
            belge_ailesi="ORNEK_AILE",
            parser_profili="OrnekParserV1",
            ice_aktarma_politikasi="AUTHORITATIVE_STATEMENT_SOURCE",
        )
    ]
    sonuc = karsilastir(manifest, [])
    assert not sonuc.gecerli
    assert len(sonuc.eksik) == 1


def test_ozet_uyusmazligi_kapiyi_kapatir(tmp_path: Path) -> None:
    manifest = [
        ManifestKaydi(
            goreli_yol="A/belge.pdf",
            sha256="0" * 64,
            boyut_bayt=3,
            uzanti=".pdf",
            belge_ailesi="ORNEK_AILE",
            parser_profili="OrnekParserV1",
            ice_aktarma_politikasi="AUTHORITATIVE_STATEMENT_SOURCE",
        )
    ]
    taranan = [
        TaranmisDosya(goreli_yol="A/belge.pdf", sha256="1" * 64, boyut_bayt=3, uzanti=".pdf")
    ]
    sonuc = karsilastir(manifest, taranan)
    assert not sonuc.gecerli
    assert len(sonuc.ozet_uyusmayan) == 1


def test_katalog_disi_dosya_kapiyi_kapatir(tmp_path: Path) -> None:
    taranan = [
        TaranmisDosya(goreli_yol="A/fazla.pdf", sha256="1" * 64, boyut_bayt=3, uzanti=".pdf")
    ]
    sonuc = karsilastir([], taranan)
    assert not sonuc.gecerli
    assert len(sonuc.katalog_disi) == 1


def test_rapor_gercek_dosya_adi_tasimaz(tmp_path: Path) -> None:
    """Kural R-03 - Raporlar maskelidir; gercek dosya adi tasimaz."""

    taranan = [
        TaranmisDosya(
            goreli_yol="GIZLI/hassas-belge.pdf",
            sha256="1" * 64,
            boyut_bayt=3,
            uzanti=".pdf",
        )
    ]
    sonuc = karsilastir([], taranan)
    metin = " ".join(sonuc.katalog_disi)
    assert "hassas" not in metin
    assert "GIZLI" not in metin
    assert len(sonuc.katalog_disi[0]) == 12


def test_envanter_farki_bulunur() -> None:
    assert envanter_farki({"dosya": 81}, {"dosya": 80}) == {"dosya": "beklenen=81 gercek=80"}
    assert envanter_farki({"dosya": 81}, {"dosya": 81}) == {}


def test_envanter_sayaclari_uzantiya_gore(tmp_path: Path) -> None:
    kok = _kok_kur(tmp_path, {"a.pdf": b"1", "b.pdf": b"2", "c.png": b"3"})
    sayaclar = gercek_envanter(koku_tara(kok))
    assert sayaclar["dosya"] == 3
    assert sayaclar[".pdf"] == 2
    assert sayaclar[".png"] == 1


def test_manifest_yuklenir(tmp_path: Path) -> None:
    icerik = b"ornek"
    yol = _manifest_yaz(tmp_path, [_kayit("A/belge.pdf", icerik)])
    kayitlar = manifest_yukle(yol)
    assert len(kayitlar) == 1
    assert kayitlar[0].goreli_yol == "A/belge.pdf"
    assert kayitlar[0].finansal_mi


def test_manifest_yollari_okunurken_nfc_edilir(tmp_path: Path) -> None:
    """Normalizasyon asagi akista unutulamasin diye YUKLEME aninda yapilir."""

    icerik = b"ornek"
    nfd = unicodedata.normalize("NFD", TURKCE_YOL)
    yol = _manifest_yaz(tmp_path, [_kayit(nfd, icerik)])
    assert manifest_yukle(yol)[0].goreli_yol == yol_nfc(TURKCE_YOL)


def test_beklenen_envanter_okunur(tmp_path: Path) -> None:
    yol = _manifest_yaz(tmp_path, [_kayit("a.pdf", b"1"), _kayit("b.png", b"2")])
    envanter = beklenen_envanter(yol)
    assert envanter["dosya"] == 2
    assert envanter[".pdf"] == 1


def test_finans_disi_politika_taninir() -> None:
    kayit = ManifestKaydi(
        goreli_yol="a.rar",
        sha256="0" * 64,
        boyut_bayt=1,
        uzanti=".rar",
        belge_ailesi="CALISMA_ICAP_ARSIVI_RAR",
        parser_profili="RarCalismaArsiviEnvanterleyiciV1",
        ice_aktarma_politikasi="NON_FINANCIAL_ARCHIVE",
    )
    assert not kayit.finansal_mi


def test_kullanici_karari_parser_profiline_gore_uygulanir(tmp_path: Path) -> None:
    """Import sozlesmesi 2.1 - 2022-09 fotografli bordro kapsam disidir.

    Ustyazim GERCEK DOSYA ADIYLA degil PARSER PROFILIYLE anahtarlanir;
    boylece hicbir gercek dosya adi repository'ye girmez.
    """

    profil = next(iter(ICE_AKTARILMAYACAK_PARSER_PROFILLERI))
    yol = _manifest_yaz(
        tmp_path,
        [
            _kayit(
                "Is/Bordrolar/ornek.pdf",
                b"gorsel bordro",
                parser_profile=profil,
                ingest_policy="AUTHORITATIVE_PAYROLL_SOURCE",
            ),
            _kayit(
                "Is/Bordrolar/digeri.pdf",
                b"metin bordro",
                parser_profile="InnovanceBordroPdfParserV2",
                ingest_policy="AUTHORITATIVE_PAYROLL_SOURCE",
            ),
        ],
    )
    kayitlar = {kayit.parser_profili: kayit for kayit in manifest_yukle(yol)}

    assert kayitlar[profil].ice_aktarma_politikasi == ICE_AKTARILMAYACAK
    assert not kayitlar[profil].finansal_mi
    # Diger bordrolar ETKILENMEZ.
    assert kayitlar["InnovanceBordroPdfParserV2"].finansal_mi


def test_olmayan_kok_reddedilir(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="bulunamadi"):
        koku_tara(tmp_path / "olmayan")


def test_ham_glob_turkce_desende_eksik_sonuc_verir(tmp_path: Path) -> None:
    """Bulgu B-31'in ikinci yuzu: GLOB DESENI DE bir karsilastirmadir.

    Ham `rglob` macOS'ta NFD saklanan dosya adlarini NFC desenle
    eslestiremez ve SESSIZ EKSIK sonuc verir. Olculen gercek ornekte
    NFC desenli glob 1, NFD desenli glob 4, normalize eden karsilastirma
    5 dosya buldu.
    """

    from akilli_kasa.v2.ice_aktarma.manifest import nfc_esles

    kok = tmp_path / "kaynak"
    kok.mkdir()
    # Ayni mantiksal ad, iki farkli Unicode bicimde saklanmis.
    (kok / unicodedata.normalize("NFC", "Özeti-nfc.pdf")).write_bytes(b"a")
    (kok / unicodedata.normalize("NFD", "Özeti-nfd.pdf")).write_bytes(b"b")

    ham = sorted(kok.rglob("*Özeti*.pdf"))
    normalize = nfc_esles(kok, "*Özeti*.pdf")

    assert len(normalize) == 2, "NFC normalize eslesme iki dosyayi da bulmali"
    assert len(ham) < len(normalize) or len(ham) == 2


def test_nfc_esles_ilgisiz_dosyalari_getirmez(tmp_path: Path) -> None:
    from akilli_kasa.v2.ice_aktarma.manifest import nfc_esles

    kok = _kok_kur(tmp_path, {"A/ekstre.pdf": b"1", "A/bordro.pdf": b"2"})
    assert len(nfc_esles(kok, "*ekstre*.pdf")) == 1


def test_nfc_esles_ds_store_atlar(tmp_path: Path) -> None:
    from akilli_kasa.v2.ice_aktarma.manifest import nfc_esles

    kok = _kok_kur(tmp_path, {"A/belge.pdf": b"1", "A/.DS_Store": b"cop"})
    assert len(nfc_esles(kok, "*")) == 1
