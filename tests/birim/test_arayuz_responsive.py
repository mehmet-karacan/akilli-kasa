from pathlib import Path

ARAYUZ = Path(__file__).parents[2] / "arayuz" / "index.html"


def test_mobil_ana_gezinme_yatay_kaymaz() -> None:
    html = ARAYUZ.read_text(encoding="utf-8")

    assert "grid-template-columns:repeat(4,minmax(0,1fr));overflow:visible" in html
    assert ".nav-tab{min-width:0" in html
    assert 'data-nav="debts"' not in html


def test_mobil_grafik_sutunlari_daralabilir() -> None:
    html = ARAYUZ.read_text(encoding="utf-8")

    assert ".month-column{min-width:0;gap:1px}" in html
    assert ".bar{width:min(12px,42%)}" in html


def test_detay_akisi_ozet_filtre_liste_sirasindadir() -> None:
    html = ARAYUZ.read_text(encoding="utf-8")

    summary = html.index('id="detailSummary"')
    filters = html.index('class="detail-filters"')
    details = html.index('id="detailList"')
    assert summary < filters < details


def test_bordro_listesi_teknik_kaynak_metni_gostermez() -> None:
    html = ARAYUZ.read_text(encoding="utf-8")

    assert "Kaynak PDF’den yapılandırıldı" not in html
    assert 'id="benefits"' not in html
    assert 'id="payrollModal"' in html
