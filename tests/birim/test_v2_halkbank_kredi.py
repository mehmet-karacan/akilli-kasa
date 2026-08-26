"""Halkbank kredi odeme plani parser testleri (import sozlesmesi 5.3).

Butun fixture'lar SENTETIKTIR; gercek kredi dosyasina dokunulmaz.
"""

from __future__ import annotations

import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from akilli_kasa.v2.ice_aktarma.karantina import KarantinaKodu
from akilli_kasa.v2.ice_aktarma.sozlesme import ParseSonucu
from akilli_kasa.v2.ice_aktarma.validator import TaksitSirasiTutarli
from akilli_kasa.v2.parserlar.halkbank_kredi import (
    HalkbankKrediOdemePlaniXlsxParserV2,
    KrediPlanOzeti,
    PlanTaksiti,
    aritmetigi_dogrula,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fixtures import uretici  # noqa: E402

OZET_BASLIK = [
    "Hesap No",
    "Kredi Tutari",
    "Kalan Taksit Toplami",
    "Kalan Taksit Adedi",
    "Krediye Ait Faiz Orani",
    "Toplam Taksit Adedi",
    "Kredi Kullandirim Tarihi",
    "Kredi Kapama Bakiyesi",
]
PLAN_BASLIK = [
    "Taksit No",
    "Taksit Tarihi",
    "Taksit Tutari",
    "Faiz+Vergi+Fon",
    "Toplam Taksit Tutari",
    "Kalan Anapara Borc Bakiye",
]


def _plan_dosyasi(
    tmp_path: Path,
    *,
    taksitler: list[list[str]] | None = None,
    kalan_adet: str = "2",
    toplam_adet: str = "3",
    kalan_toplam: str = "2.000,00",
) -> Path:
    """Sentetik kredi plani XLSX uret.

    Varsayilan: 3 taksitlik kredide 2 taksit kalmis (sira 2 ve 3).
    """

    satirlar = taksitler or [
        ["2", "10.04.2026", "1.000,00", "300,00", "700,00", "700,00"],
        ["3", "10.05.2026", "1.000,00", "300,00", "700,00", "0,00"],
    ]
    icerik = [
        ["ORNEK BANKA KREDI ODEME PLANI", "", "", "", "", "", "", ""],
        OZET_BASLIK,
        [
            "0000 AA000000",
            "3.000,00",
            kalan_toplam,
            kalan_adet,
            "3,49 %",
            toplam_adet,
            "10.03.2026",
            "1.900,00",
        ],
        ["", "", "", "", "", "", "", ""],
        PLAN_BASLIK,
        *satirlar,
    ]
    return uretici.sentetik_xlsx(tmp_path / "plan.xlsx", icerik)


def _taksit(sira: int, gun: int, brut: str, finans: str, anapara: str, kalan: str) -> PlanTaksiti:
    return PlanTaksiti(
        sira=sira,
        vade=date(2026, 4, gun),
        brut_taksit=Decimal(brut),
        kalan_anapara=Decimal(kalan),
        finansman_maliyeti=Decimal(finans),
        anapara=Decimal(anapara),
    )


# --- Uctan uca parse -------------------------------------------------------


def test_gecerli_plan_cozumlenir(tmp_path: Path) -> None:
    sonuc = HalkbankKrediOdemePlaniXlsxParserV2().parse(_plan_dosyasi(tmp_path), [])
    assert sonuc.gecerli, [i.mesaj for i in sonuc.ihlaller]
    assert len(sonuc.satirlar) == 2
    assert sonuc.ozet_alanlari["toplam_taksit"] == 3
    assert sonuc.ozet_alanlari["kalan_taksit"] == 2


def test_taksit_sirasi_orijinal_plandan_gelir(tmp_path: Path) -> None:
    """Belge KALAN plandir; `Taksit No` orijinal siradir.

    Odenmis taksitler listede yer almaz; sira 1'den baslamayabilir.
    """

    sonuc = HalkbankKrediOdemePlaniXlsxParserV2().parse(_plan_dosyasi(tmp_path), [])
    siralar = [satir.ham_alanlar["taksit_sirasi"] for satir in sonuc.satirlar]
    assert siralar == [2, 3]


def test_toplam_taksit_orijinal_toplami_tasir(tmp_path: Path) -> None:
    """`toplam_taksit` kalan satir sayisi DEGIL, orijinal toplamdir.

    Aksi halde sira 3 / toplam 2 gorunur ve TaksitSirasiTutarli
    validator'i gecerli satiri reddeder.
    """

    sonuc = HalkbankKrediOdemePlaniXlsxParserV2().parse(_plan_dosyasi(tmp_path), [])
    alanlar = sonuc.satirlar[-1].ham_alanlar
    assert alanlar["toplam_taksit"] == 3
    assert alanlar["kalan_taksit"] == 2
    assert TaksitSirasiTutarli().dogrula(sonuc).gecerli


def test_ayrismamis_bilesen_icin_sifir_yazilmaz(tmp_path: Path) -> None:
    """Bulgu B-18 - Ayrismamis bilesen icin SATIR YAZILMAZ.

    Legacy kod faiz/kkdf/bsmv alanlarina 0 yaziyordu; 0 "bilinmiyor"
    degil "sifir tutar" demektir ve rapor katmanini yaniltir.
    """

    sonuc = HalkbankKrediOdemePlaniXlsxParserV2().parse(_plan_dosyasi(tmp_path), [])
    bilesenler = sonuc.satirlar[0].ham_alanlar["bilesenler"]
    assert set(bilesenler) == {"ANAPARA", "FINANSMAN_MALIYETI"}
    assert "FAIZ" not in bilesenler
    assert "KKDF" not in bilesenler
    assert "BSMV" not in bilesenler


def test_uretilen_satirlar_para_birimi_tasir(tmp_path: Path) -> None:
    sonuc = HalkbankKrediOdemePlaniXlsxParserV2().parse(_plan_dosyasi(tmp_path), [])
    assert all(satir.para_birimi == "TRY" for satir in sonuc.satirlar)


def test_baslik_seti_eksikse_karantina(tmp_path: Path) -> None:
    """Kural X-03 - Zorunlu baslik yoksa plan uretilmez."""

    yol = uretici.sentetik_xlsx(tmp_path / "plan.xlsx", [["Alakasiz", "Baslik"]])
    sonuc = HalkbankKrediOdemePlaniXlsxParserV2().parse(yol, [])
    assert not sonuc.gecerli
    assert sonuc.ihlaller[0].kod is KarantinaKodu.BELGE_AILESI_BELIRSIZ


# --- Aritmetik invariantlar ------------------------------------------------


def test_ik1_brut_bilesen_toplamina_esit_olmali() -> None:
    """I-K1 - brut taksit ~= finansman maliyeti + anapara."""

    ihlaller = aritmetigi_dogrula(
        [_taksit(1, 10, "1000.00", "300.00", "500.00", "0.00")],
        KrediPlanOzeti(kalan_taksit=1),
    )
    assert any("I-K1" in ihlal.mesaj for ihlal in ihlaller)


def test_ik1_toleransi_kurus_duzeyinde() -> None:
    ihlaller = aritmetigi_dogrula(
        [_taksit(1, 10, "1000.00", "300.00", "700.01", "0.00")],
        KrediPlanOzeti(kalan_taksit=1),
    )
    assert not any("I-K1" in ihlal.mesaj for ihlal in ihlaller)


def test_ik2_kalan_anapara_artamaz() -> None:
    ihlaller = aritmetigi_dogrula(
        [
            _taksit(1, 10, "1000.00", "300.00", "700.00", "500.00"),
            _taksit(2, 11, "1000.00", "300.00", "700.00", "900.00"),
        ],
        KrediPlanOzeti(kalan_taksit=2),
    )
    assert any("I-K2" in ihlal.mesaj for ihlal in ihlaller)


def test_ik3_son_kalan_anapara_sifir_olmali() -> None:
    ihlaller = aritmetigi_dogrula(
        [_taksit(1, 10, "1000.00", "300.00", "700.00", "250.00")],
        KrediPlanOzeti(kalan_taksit=1),
    )
    assert any("I-K3" in ihlal.mesaj for ihlal in ihlaller)


def test_ik4_kalan_adetle_karsilastirilir() -> None:
    """I-K4 - Karsilastirma KALAN adetle yapilir, toplamla degil.

    Toplamla karsilastirilsaydi her kismen odenmis kredi yanlis yere
    karantinaya giderdi.
    """

    taksitler = [
        _taksit(2, 10, "1000.00", "300.00", "700.00", "700.00"),
        _taksit(3, 11, "1000.00", "300.00", "700.00", "0.00"),
    ]
    ozet = KrediPlanOzeti(toplam_taksit=3, kalan_taksit=2)
    assert not aritmetigi_dogrula(taksitler, ozet)


def test_ik4_kalan_adet_uyusmazsa_ihlal() -> None:
    taksitler = [_taksit(1, 10, "1000.00", "300.00", "700.00", "0.00")]
    ihlaller = aritmetigi_dogrula(taksitler, KrediPlanOzeti(kalan_taksit=5))
    assert any("kalan taksit adediyle" in ihlal.mesaj for ihlal in ihlaller)


def test_kalan_adet_toplami_asamaz() -> None:
    taksitler = [_taksit(1, 10, "1000.00", "300.00", "700.00", "0.00")]
    ihlaller = aritmetigi_dogrula(taksitler, KrediPlanOzeti(toplam_taksit=1, kalan_taksit=1))
    assert not any("asiyor" in ihlal.mesaj for ihlal in ihlaller)

    ihlaller = aritmetigi_dogrula(
        taksitler, KrediPlanOzeti(toplam_taksit=1, kalan_taksit=1, kalan_toplam_borc=None)
    )
    assert not ihlaller


def test_taksit_sirasi_toplami_asamaz() -> None:
    taksitler = [_taksit(9, 10, "1000.00", "300.00", "700.00", "0.00")]
    ihlaller = aritmetigi_dogrula(taksitler, KrediPlanOzeti(toplam_taksit=3, kalan_taksit=1))
    assert any("Taksit sirasi" in ihlal.mesaj for ihlal in ihlaller)


def test_ik5_kalan_borc_ozetle_tutarli_olmali() -> None:
    taksitler = [
        _taksit(1, 10, "1000.00", "300.00", "700.00", "700.00"),
        _taksit(2, 11, "1000.00", "300.00", "700.00", "0.00"),
    ]
    ihlaller = aritmetigi_dogrula(
        taksitler, KrediPlanOzeti(kalan_taksit=2, kalan_toplam_borc=Decimal("5000.00"))
    )
    assert any("I-K5" in ihlal.mesaj for ihlal in ihlaller)


def test_ik6_tarihler_kesin_artan_olmali() -> None:
    taksitler = [
        _taksit(1, 11, "1000.00", "300.00", "700.00", "700.00"),
        _taksit(2, 10, "1000.00", "300.00", "700.00", "0.00"),
    ]
    ihlaller = aritmetigi_dogrula(taksitler, KrediPlanOzeti(kalan_taksit=2))
    assert any("I-K6" in ihlal.mesaj for ihlal in ihlaller)


def test_bos_plan_reddedilir() -> None:
    ihlaller = aritmetigi_dogrula([], KrediPlanOzeti())
    assert ihlaller
    assert ihlaller[0].kod is KarantinaKodu.TAKSIT_ARITMETIGI_TUTARSIZ


def test_ayrismamis_bilesen_ik1_ihlali_uretmez() -> None:
    """Dogrulama V-L7 - Ayrismamis maliyet UYDURULARAK BOLUNMEZ.

    Tek bilesen varsa I-K1 kontrolu ATLANIR; eksik bilesen ihlal degildir.
    """

    taksit = PlanTaksiti(
        sira=1,
        vade=date(2026, 4, 10),
        brut_taksit=Decimal("1000.00"),
        kalan_anapara=Decimal("0.00"),
        finansman_maliyeti=Decimal("1000.00"),
        anapara=None,
    )
    ihlaller = aritmetigi_dogrula([taksit], KrediPlanOzeti(kalan_taksit=1))
    assert not any("I-K1" in ihlal.mesaj for ihlal in ihlaller)


def test_aritmetik_ihlalinde_plan_uretilmez(tmp_path: Path) -> None:
    """Dogrulama V-L3..V-L6 - Ihlal halinde plan YAZILMAZ."""

    bozuk = [
        ["2", "10.04.2026", "1.000,00", "300,00", "700,00", "700,00"],
        ["3", "10.05.2026", "1.000,00", "300,00", "700,00", "250,00"],
    ]
    yol = _plan_dosyasi(tmp_path, taksitler=bozuk)
    sonuc = HalkbankKrediOdemePlaniXlsxParserV2().parse(yol, [])
    assert not sonuc.gecerli
    assert sonuc.satirlar == ()


def test_okunamayan_tarih_karantina_uretir(tmp_path: Path) -> None:
    bozuk = [["2", "32.13.2026", "1.000,00", "300,00", "700,00", "0,00"]]
    yol = _plan_dosyasi(tmp_path, taksitler=bozuk, kalan_adet="1", kalan_toplam="1.000,00")
    sonuc = HalkbankKrediOdemePlaniXlsxParserV2().parse(yol, [])
    assert not sonuc.gecerli
    assert any(i.kod is KarantinaKodu.TARIH_GECERSIZ for i in sonuc.ihlaller)


def test_parser_veritabanina_dokunmaz() -> None:
    """Kurallar P-11, P-12 - Parser commit veya DELETE calistirmaz."""

    import inspect

    from akilli_kasa.v2.parserlar import halkbank_kredi

    kaynak = inspect.getsource(halkbank_kredi)
    for yasak in (".commit(", ".delete(", "session", "engine"):
        assert yasak not in kaynak, f"Parser veritabani islemi iceriyor: {yasak}"


def test_parse_sonucu_tipi_dogru(tmp_path: Path) -> None:
    sonuc = HalkbankKrediOdemePlaniXlsxParserV2().parse(_plan_dosyasi(tmp_path), [])
    assert isinstance(sonuc, ParseSonucu)


@pytest.mark.parametrize("alan", ["ad", "surum", "belge_ailesi"])
def test_parser_kimlik_alanlarini_tasir(alan: str) -> None:
    assert getattr(HalkbankKrediOdemePlaniXlsxParserV2, alan)
