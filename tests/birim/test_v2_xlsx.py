"""XLSX tablo cikarimi testleri (kurallar X-01..X-04, bulgu B-17).

Butun fixture'lar SENTETIKTIR.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

from akilli_kasa.v2.ice_aktarma.karantina import Ihlal, KarantinaKodu
from akilli_kasa.v2.ice_aktarma.xlsx import (
    Hucre,
    Tablo,
    hucreleri_oku,
    tabloyu_coz,
    tarih_serisi_coz,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fixtures import uretici  # noqa: E402

PLAN_BASLIKLARI = ("Taksit No", "Taksit Tarihi", "Taksit Tutari", "Kalan Anapara")

PLAN_SATIRLARI = [
    ["ORNEK BANKA KREDI ODEME PLANI", "", "", ""],
    ["", "", "", ""],
    ["Taksit No", "Taksit Tarihi", "Taksit Tutari", "Kalan Anapara"],
    ["1", "10.04.2026", "3.200,00", "97.000,00"],
    ["2", "10.05.2026", "3.200,00", "94.000,00"],
]


def test_sayfa_yolu_iliskiden_cozulur(tmp_path: Path) -> None:
    """X-01 - Sabit `sheet.xml` varsayimi YOKTUR.

    Standart ureticiler `sheet1.xml` yazar; legacy okuyucu bu dosyayi
    acamazdi.
    """

    yol = uretici.sentetik_xlsx(tmp_path / "plan.xlsx", PLAN_SATIRLARI, sayfa_adi="sheet1.xml")
    satirlar = hucreleri_oku(yol)
    assert satirlar, "sheet1.xml okunamadi"


def test_alternatif_sayfa_adi_da_okunur(tmp_path: Path) -> None:
    yol = uretici.sentetik_xlsx(tmp_path / "plan.xlsx", PLAN_SATIRLARI, sayfa_adi="sheet.xml")
    assert hucreleri_oku(yol)


def test_iliski_yoksa_yedek_yol_kullanilir(tmp_path: Path) -> None:
    """Iliski cozulemezse bilinen yollara DUSULUR; bu bir fallback'tir."""

    yol = uretici.sentetik_xlsx(
        tmp_path / "plan.xlsx", PLAN_SATIRLARI, sayfa_adi="sheet3.xml", iliski_yaz=False
    )
    assert hucreleri_oku(yol)


def test_kolonlar_baslik_metninden_indekslenir(tmp_path: Path) -> None:
    """X-02 - Kolon HARFI ile adresleme YOK."""

    yol = uretici.sentetik_xlsx(tmp_path / "plan.xlsx", PLAN_SATIRLARI)
    tablo = tabloyu_coz(yol, PLAN_BASLIKLARI)
    assert isinstance(tablo, Tablo)
    assert len(tablo.satirlar) == 2

    ilk = tablo.satirlar[0]
    assert ilk.deger("Taksit No") == "1"
    assert ilk.deger("Taksit Tarihi") == "10.04.2026"
    assert ilk.deger("Kalan Anapara") == "97.000,00"


def test_araya_kolon_eklenmesi_eslesmeyi_bozmaz(tmp_path: Path) -> None:
    """B-17'nin somut riski: banka araya kolon eklerse harf adresi kayar.

    Basliga gore indeksleme bundan ETKILENMEZ.
    """

    kaydirilmis = [
        ["ORNEK BANKA KREDI ODEME PLANI", "", "", "", ""],
        ["", "", "", "", ""],
        ["Taksit No", "Yeni Kolon", "Taksit Tarihi", "Taksit Tutari", "Kalan Anapara"],
        ["1", "X", "10.04.2026", "3.200,00", "97.000,00"],
    ]
    yol = uretici.sentetik_xlsx(tmp_path / "plan.xlsx", kaydirilmis)
    tablo = tabloyu_coz(yol, PLAN_BASLIKLARI)
    assert isinstance(tablo, Tablo)
    assert tablo.satirlar[0].deger("Taksit Tarihi") == "10.04.2026"
    assert tablo.satirlar[0].deger("Kalan Anapara") == "97.000,00"


def test_bos_hucre_degeri_kaydirmaz(tmp_path: Path) -> None:
    """Bos hucre varken kolon harfiyle okuma degeri yanlis baslikla eslerdi."""

    bosluklu = [
        ["Taksit No", "Taksit Tarihi", "Taksit Tutari", "Kalan Anapara"],
        ["1", "", "3.200,00", "97.000,00"],
    ]
    yol = uretici.sentetik_xlsx(tmp_path / "plan.xlsx", bosluklu)
    tablo = tabloyu_coz(yol, PLAN_BASLIKLARI)
    assert isinstance(tablo, Tablo)
    satir = tablo.satirlar[0]
    assert satir.deger("Taksit Tarihi") is None
    assert satir.deger("Taksit Tutari") == "3.200,00"


def test_zorunlu_baslik_eksikse_tablo_uretilmez(tmp_path: Path) -> None:
    """X-03 - Eksik baslik seti `BELGE_AILESI_BELIRSIZ` uretir."""

    yol = uretici.sentetik_xlsx(tmp_path / "plan.xlsx", PLAN_SATIRLARI)
    sonuc = tabloyu_coz(yol, ("Olmayan Baslik", "Baska Olmayan"))
    assert isinstance(sonuc, Ihlal)
    assert sonuc.kod is KarantinaKodu.BELGE_AILESI_BELIRSIZ


def test_bozuk_dosya_karantina_uretir(tmp_path: Path) -> None:
    """Bozuk arsiv `KAYNAK_DOSYA_BOZUK` uretir; istisna sizmaz."""

    yol = tmp_path / "bozuk.xlsx"
    yol.write_bytes(b"bu bir zip degil")
    sonuc = tabloyu_coz(yol, PLAN_BASLIKLARI)
    assert isinstance(sonuc, Ihlal)
    assert sonuc.kod is KarantinaKodu.KAYNAK_DOSYA_BOZUK


def test_baslik_turkce_buyuk_kucuk_harften_etkilenmez(tmp_path: Path) -> None:
    yol = uretici.sentetik_xlsx(tmp_path / "plan.xlsx", PLAN_SATIRLARI)
    tablo = tabloyu_coz(yol, PLAN_BASLIKLARI)
    assert isinstance(tablo, Tablo)
    assert tablo.satirlar[0].deger("TAKSIT NO") == "1"


@pytest.mark.parametrize(
    ("seri", "beklenen"),
    [("46122", date(2026, 4, 10)), ("1", date(1899, 12, 31))],
)
def test_tarih_serisi_cozulur(seri: str, beklenen: date) -> None:
    """X-04 - Excel tarih serisi epoch'a gore cevrilir."""

    assert tarih_serisi_coz(Hucre("B", 4, seri, "n")) == beklenen


@pytest.mark.parametrize("ham", ["0", "-5", "metin", "", "99999999"])
def test_gecersiz_tarih_serisi_none_doner(ham: str) -> None:
    assert tarih_serisi_coz(Hucre("B", 4, ham, "n")) is None


def test_metin_hucresi_tarih_serisi_olarak_cozulmez() -> None:
    """X-04 - Hucre TURU dogrulanir; metin serisi olarak yorumlanmaz."""

    assert tarih_serisi_coz(Hucre("B", 4, "46122", "inlineStr")) is None
