"""Import orkestratoru testleri (kurallar O-01..O-06, kapi G3).

Butun fixture'lar SENTETIKTIR; gercek kaynak kokune dokunulmaz.
"""

from __future__ import annotations

import hashlib
import sys
from decimal import Decimal
from pathlib import Path

import pytest

from akilli_kasa.v2.ice_aktarma.cikarici import MetinKaynagi, SayfaMetni
from akilli_kasa.v2.ice_aktarma.karantina import Ihlal, KarantinaKodu
from akilli_kasa.v2.ice_aktarma.manifest import (
    ManifestKarsilastirmasi,
    ManifestKaydi,
)
from akilli_kasa.v2.ice_aktarma.orkestrator import (
    AILE_SIRASI,
    DosyaSonucu,
    ImportOrkestratoru,
    ManifestKapisiKapali,
    ozet_hash_uret,
    rapor_metni,
)
from akilli_kasa.v2.ice_aktarma.registry import IceAktarmaRegistry
from akilli_kasa.v2.ice_aktarma.sozlesme import HamSatir, ParseSonucu
from akilli_kasa.v2.ice_aktarma.validator import SatirButunlugu

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fixtures import uretici  # noqa: E402

GECERLI_KARSILASTIRMA = ManifestKarsilastirmasi(eslesen=("aaaaaaaaaaaa",))

#: Metin katmani "dolu" sayilacak kadar uzun sentetik icerik. Kisa metin
#: sayfayi OCR'a dusurur ve testin amaci degisir.
UZUN_METIN = (
    "ORNEK BANKA HESAP EKSTRESI\nDonem: 01.03.2026 - 31.03.2026\n04.03.2026 ORNEK MARKET -250,00\n"
)


def _kayit(
    goreli_yol: str = "A/belge.pdf",
    *,
    politika: str = "AUTHORITATIVE_STATEMENT_SOURCE",
    parser_profili: str = "OrnekParserV1",
    belge_ailesi: str = "BANKA_HESAP_EKSTRESI_PDF",
    uzanti: str = ".pdf",
    validatorler: tuple[str, ...] = (),
) -> ManifestKaydi:
    return ManifestKaydi(
        goreli_yol=goreli_yol,
        sha256="0" * 64,
        boyut_bayt=10,
        uzanti=uzanti,
        belge_ailesi=belge_ailesi,
        parser_profili=parser_profili,
        ice_aktarma_politikasi=politika,
        validatorler=validatorler,
    )


class _SahteParser:
    """Sabit satir ureten test parser'i."""

    ad = "SahteParser"
    surum = "1.0"
    belge_ailesi = "BANKA_HESAP_EKSTRESI_PDF"

    def __init__(self, sonuc: ParseSonucu | None = None) -> None:
        self._sonuc = sonuc or ParseSonucu(
            (
                HamSatir(
                    sira_no=1,
                    ham_metin="ornek satir",
                    kayit_turu="SATIR",
                    metin_kaynagi=MetinKaynagi.METIN_KATMANI,
                    sayfa_no=1,
                    tutar=Decimal("250.00"),
                    para_birimi="TRY",
                ),
            )
        )
        self.cagri_sayisi = 0

    def parse(self, yol: Path, sayfalar: list[SayfaMetni]) -> ParseSonucu:
        self.cagri_sayisi += 1
        return self._sonuc


def _kok_kur(tmp_path: Path, dosyalar: dict[str, str]) -> Path:
    kok = tmp_path / "kaynak"
    for goreli, metin in dosyalar.items():
        yol = kok / goreli
        yol.parent.mkdir(parents=True, exist_ok=True)
        uretici.metin_katmanli_pdf(yol, [metin])
    return kok


def test_manifest_farki_kapiyi_kapatir(tmp_path: Path) -> None:
    """G3.4 - Fark varsa HICBIR veri islemi yapilamaz."""

    orkestrator = ImportOrkestratoru(kok=tmp_path, registry=IceAktarmaRegistry())
    bozuk = ManifestKarsilastirmasi(eksik=("aaaaaaaaaaaa",))
    with pytest.raises(ManifestKapisiKapali, match="G3.4"):
        orkestrator.dry_run([_kayit()], bozuk)


def test_finans_disi_belge_atlanir(tmp_path: Path) -> None:
    """Import sozlesmesi 2.2 - Finans disi belge canonical akista yer almaz."""

    kayit = _kayit(
        politika="NON_FINANCIAL_ARCHIVE",
        belge_ailesi="CALISMA_GOREV_LISTESI_XLS",
        uzanti=".xls",
    )
    orkestrator = ImportOrkestratoru(kok=tmp_path, registry=IceAktarmaRegistry())
    rapor = orkestrator.dry_run([kayit], GECERLI_KARSILASTIRMA)
    assert rapor.dosya_raporlari[0].sonuc is DosyaSonucu.ATLANDI
    assert rapor.atlanan_dosya == 1


def test_ice_aktarilmayacak_belge_atlanir(tmp_path: Path) -> None:
    """Kullanici karari: 2022-09 fotografli bordro kapsam disidir."""

    kayit = _kayit(
        politika="ICE_AKTARILMAYACAK",
        belge_ailesi="BORDRO_PDF",
        parser_profili="SisoftBordroOcrParserV1",
    )
    orkestrator = ImportOrkestratoru(kok=tmp_path, registry=IceAktarmaRegistry())
    rapor = orkestrator.dry_run([kayit], GECERLI_KARSILASTIRMA)
    assert rapor.dosya_raporlari[0].sonuc is DosyaSonucu.ATLANDI


def test_kayitli_parser_yoksa_gorunur_eksiklik_raporlanir(tmp_path: Path) -> None:
    """Parser eksikligi HATA DEGIL, kapsam raporunda gorunur bir eksikliktir."""

    orkestrator = ImportOrkestratoru(kok=tmp_path, registry=IceAktarmaRegistry())
    rapor = orkestrator.dry_run([_kayit()], GECERLI_KARSILASTIRMA)
    assert rapor.dosya_raporlari[0].sonuc is DosyaSonucu.PARSER_YOK
    assert rapor.parser_bekleyen == 1


def test_kayitli_parser_ile_dosya_islenir(tmp_path: Path) -> None:
    kok = _kok_kur(tmp_path, {"A/belge.pdf": "ORNEK BANKA EKSTRE\n04.03.2026 250,00"})
    registry = IceAktarmaRegistry()
    registry.parser_kaydet("OrnekParserV1", _SahteParser())  # type: ignore[arg-type]

    orkestrator = ImportOrkestratoru(kok=kok, registry=registry)
    rapor = orkestrator.dry_run([_kayit()], GECERLI_KARSILASTIRMA)

    assert rapor.dosya_raporlari[0].sonuc is DosyaSonucu.ISLENDI
    assert rapor.uretilen_kaynak_kayit == 1


def test_parser_ihlali_karantina_uretir(tmp_path: Path) -> None:
    """O-02 - Karantina da bir SONUCTUR; import durmaz."""

    kok = _kok_kur(tmp_path, {"A/belge.pdf": UZUN_METIN})
    bozuk = ParseSonucu(
        ihlaller=(Ihlal(kod=KarantinaKodu.TARIH_GECERSIZ, mesaj="tarih okunamadi"),)
    )
    registry = IceAktarmaRegistry()
    registry.parser_kaydet("OrnekParserV1", _SahteParser(bozuk))  # type: ignore[arg-type]

    orkestrator = ImportOrkestratoru(kok=kok, registry=registry)
    rapor = orkestrator.dry_run([_kayit()], GECERLI_KARSILASTIRMA)

    assert rapor.dosya_raporlari[0].sonuc is DosyaSonucu.KARANTINA
    assert rapor.ihlal_sayaclari() == {"TARIH_GECERSIZ": 1}


def test_validator_ihlali_karantina_uretir(tmp_path: Path) -> None:
    """Kural P-05 - Validator'dan gecmeyen sonuc kayit uretemez."""

    kok = _kok_kur(tmp_path, {"A/belge.pdf": UZUN_METIN})
    sayfasiz = ParseSonucu(
        (
            HamSatir(
                sira_no=1,
                ham_metin="sayfasiz satir",
                kayit_turu="SATIR",
                metin_kaynagi=MetinKaynagi.METIN_KATMANI,
                sayfa_no=None,
            ),
        )
    )
    registry = IceAktarmaRegistry()
    registry.parser_kaydet("OrnekParserV1", _SahteParser(sayfasiz))  # type: ignore[arg-type]
    registry.validator_kaydet(SatirButunlugu())  # type: ignore[arg-type]

    orkestrator = ImportOrkestratoru(kok=kok, registry=registry)
    rapor = orkestrator.dry_run([_kayit(validatorler=("satir_butunlugu",))], GECERLI_KARSILASTIRMA)
    assert rapor.dosya_raporlari[0].sonuc is DosyaSonucu.KARANTINA


def test_bilinmeyen_validator_kodu_karantina_uretir(tmp_path: Path) -> None:
    """Belge bildirdigi dogrulamadan gecmeden ice aktarilamaz (P-05)."""

    kok = _kok_kur(tmp_path, {"A/belge.pdf": UZUN_METIN})
    registry = IceAktarmaRegistry()
    registry.parser_kaydet("OrnekParserV1", _SahteParser())  # type: ignore[arg-type]

    orkestrator = ImportOrkestratoru(kok=kok, registry=registry)
    rapor = orkestrator.dry_run(
        [_kayit(validatorler=("olmayan_validator",))], GECERLI_KARSILASTIRMA
    )
    assert rapor.dosya_raporlari[0].sonuc is DosyaSonucu.KARANTINA


def test_bozuk_belge_istisna_sizdirmaz(tmp_path: Path) -> None:
    kok = tmp_path / "kaynak"
    (kok / "A").mkdir(parents=True)
    (kok / "A" / "belge.pdf").write_bytes(b"bu bir pdf degil")

    registry = IceAktarmaRegistry()
    registry.parser_kaydet("OrnekParserV1", _SahteParser())  # type: ignore[arg-type]

    orkestrator = ImportOrkestratoru(kok=kok, registry=registry)
    rapor = orkestrator.dry_run([_kayit()], GECERLI_KARSILASTIRMA)

    assert rapor.dosya_raporlari[0].sonuc is DosyaSonucu.KARANTINA
    assert rapor.ihlal_sayaclari() == {"KAYNAK_DOSYA_BOZUK": 1}


def test_isleme_sirasi_deterministiktir(tmp_path: Path) -> None:
    """O-03 - Urun ve referans kanitlari once islenir."""

    kayitlar = [
        _kayit("z.pdf", belge_ailesi="BORDRO_PDF"),
        _kayit("a.pdf", belge_ailesi="BANKA_HESAP_EKSTRESI_PDF"),
        _kayit("m.pdf", belge_ailesi="KART_EKSTRESI_PDF"),
    ]
    orkestrator = ImportOrkestratoru(kok=tmp_path, registry=IceAktarmaRegistry())
    rapor = orkestrator.dry_run(kayitlar, GECERLI_KARSILASTIRMA)

    aileler = [rapor.belge_ailesi for rapor in rapor.dosya_raporlari]
    assert aileler == [
        "BANKA_HESAP_EKSTRESI_PDF",
        "KART_EKSTRESI_PDF",
        "BORDRO_PDF",
    ]


def test_isleme_sirasi_iki_kosuda_ayni(tmp_path: Path) -> None:
    kayitlar = [
        _kayit("b.pdf", belge_ailesi="KART_EKSTRESI_PDF"),
        _kayit("a.pdf", belge_ailesi="KART_EKSTRESI_PDF"),
    ]
    orkestrator = ImportOrkestratoru(kok=tmp_path, registry=IceAktarmaRegistry())
    ilk = [
        r.yol_ozeti for r in orkestrator.dry_run(kayitlar, GECERLI_KARSILASTIRMA).dosya_raporlari
    ]
    ikinci = [
        r.yol_ozeti for r in orkestrator.dry_run(kayitlar, GECERLI_KARSILASTIRMA).dosya_raporlari
    ]
    assert ilk == ikinci


def test_bilinmeyen_aile_sona_alinir(tmp_path: Path) -> None:
    kayitlar = [
        _kayit("a.pdf", belge_ailesi="BILINMEYEN_AILE"),
        _kayit("b.pdf", belge_ailesi="BANKA_HESAP_EKSTRESI_PDF"),
    ]
    orkestrator = ImportOrkestratoru(kok=tmp_path, registry=IceAktarmaRegistry())
    rapor = orkestrator.dry_run(kayitlar, GECERLI_KARSILASTIRMA)
    assert rapor.dosya_raporlari[-1].belge_ailesi == "BILINMEYEN_AILE"


def test_aile_sirasi_bilinen_aileleri_kapsar() -> None:
    """Sira listesi manifestteki butun finansal aileleri tanimalidir."""

    beklenen = {
        "BANKA_HESAP_EKSTRESI_PDF",
        "KART_EKSTRESI_PDF",
        "KREDI_ODEME_PLANI_XLSX",
        "BORDRO_PDF",
        "KISI_BORCU_GORSEL_KANITI",
    }
    assert beklenen <= set(AILE_SIRASI)


def test_ozet_hash_deterministiktir() -> None:
    """Idempotency katman 3 - Ayni sonuc AYNI ozeti uretir."""

    sonuc = _SahteParser()._sonuc
    assert ozet_hash_uret(sonuc) == ozet_hash_uret(sonuc)


def test_farkli_sonuc_farkli_ozet_uretir() -> None:
    a = _SahteParser()._sonuc
    b = ParseSonucu(
        (
            HamSatir(
                sira_no=1,
                ham_metin="BASKA satir",
                kayit_turu="SATIR",
                metin_kaynagi=MetinKaynagi.METIN_KATMANI,
                sayfa_no=1,
            ),
        )
    )
    assert ozet_hash_uret(a) != ozet_hash_uret(b)


def test_bos_sonuc_ozeti_sabittir() -> None:
    assert ozet_hash_uret(ParseSonucu()) == hashlib.sha256().hexdigest()


def test_rapor_gercek_dosya_adi_tasimaz(tmp_path: Path) -> None:
    """Kural R-03 - Kapsam raporu maskelidir."""

    kayit = _kayit("GIZLI/hassas-belge.pdf")
    orkestrator = ImportOrkestratoru(kok=tmp_path, registry=IceAktarmaRegistry())
    metin = rapor_metni(orkestrator.dry_run([kayit], GECERLI_KARSILASTIRMA))
    assert "hassas" not in metin
    assert "GIZLI" not in metin


def test_rapor_dry_run_isaretini_tasir(tmp_path: Path) -> None:
    orkestrator = ImportOrkestratoru(kok=tmp_path, registry=IceAktarmaRegistry())
    metin = rapor_metni(orkestrator.dry_run([_kayit()], GECERLI_KARSILASTIRMA))
    assert "DRY-RUN" in metin
    assert "yazma yok" in metin


def test_bozuk_arsiv_finans_disi_belgede_karantina_uretir(tmp_path: Path) -> None:
    """Finans disi arsiv bile envanterlenemezse karantinaya gider."""

    kok = tmp_path / "kaynak"
    kok.mkdir()
    (kok / "arsiv.rar").write_bytes(b"bu bir rar degil")

    kayit = _kayit(
        "arsiv.rar",
        politika="NON_FINANCIAL_ARCHIVE",
        belge_ailesi="CALISMA_ICAP_ARSIVI_RAR",
        uzanti=".rar",
        parser_profili="RarCalismaArsiviEnvanterleyiciV1",
    )
    orkestrator = ImportOrkestratoru(kok=kok, registry=IceAktarmaRegistry())
    rapor = orkestrator.dry_run([kayit], GECERLI_KARSILASTIRMA)

    assert rapor.dosya_raporlari[0].sonuc is DosyaSonucu.KARANTINA
    assert rapor.karantina_dosya == 1


def test_gecerli_arsiv_atlanir(tmp_path: Path) -> None:
    """Envanterlenebilen finans disi arsiv ATLANDI olarak raporlanir."""

    import zipfile

    kok = tmp_path / "kaynak"
    kok.mkdir()
    with zipfile.ZipFile(kok / "arsiv.zip", "w") as arsiv:
        arsiv.writestr("gorev.xls", b"veri")

    kayit = _kayit(
        "arsiv.zip",
        politika="NON_FINANCIAL_ARCHIVE",
        belge_ailesi="CALISMA_ICAP_ARSIVI_RAR",
        uzanti=".zip",
        parser_profili="RarCalismaArsiviEnvanterleyiciV1",
    )
    orkestrator = ImportOrkestratoru(kok=kok, registry=IceAktarmaRegistry())
    rapor = orkestrator.dry_run([kayit], GECERLI_KARSILASTIRMA)
    assert rapor.dosya_raporlari[0].sonuc is DosyaSonucu.ATLANDI


def test_desteklenmeyen_uzanti_cikarici_bulamaz(tmp_path: Path) -> None:
    """Cikaricisi olmayan tur icin parser bos sayfa listesiyle cagrilir."""

    kok = tmp_path / "kaynak"
    kok.mkdir()
    (kok / "plan.xlsx").write_bytes(b"veri")

    parser = _SahteParser()
    registry = IceAktarmaRegistry()
    registry.parser_kaydet("XlsxParserV1", parser)  # type: ignore[arg-type]

    kayit = _kayit(
        "plan.xlsx",
        uzanti=".xlsx",
        belge_ailesi="KREDI_ODEME_PLANI_XLSX",
        parser_profili="XlsxParserV1",
    )
    orkestrator = ImportOrkestratoru(kok=kok, registry=registry)
    rapor = orkestrator.dry_run([kayit], GECERLI_KARSILASTIRMA)

    assert parser.cagri_sayisi == 1
    assert rapor.dosya_raporlari[0].sonuc is DosyaSonucu.ISLENDI


def test_kapsam_raporu_sayaclari_tutarli(tmp_path: Path) -> None:
    kayitlar = [
        _kayit("a.pdf"),
        _kayit("b.xls", politika="NON_FINANCIAL_ARCHIVE", uzanti=".xls"),
    ]
    orkestrator = ImportOrkestratoru(kok=tmp_path, registry=IceAktarmaRegistry())
    rapor = orkestrator.dry_run(kayitlar, GECERLI_KARSILASTIRMA)
    ozet = rapor.ozet()
    assert ozet["manifest_dosya_sayisi"] == 2
    assert ozet["atlanan_dosya"] + ozet["parser_bekleyen"] == 2
    assert rapor.zaten_var == 0
