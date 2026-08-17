from pathlib import Path

ARAYUZ = Path(__file__).parents[2] / "arayuz" / "index.html"


def test_mobil_ana_gezinme_yatay_kaymaz() -> None:
    html = ARAYUZ.read_text(encoding="utf-8")

    assert "grid-template-columns:repeat(5,minmax(0,1fr));overflow:visible" in html
    assert ".nav-tab{min-width:0" in html
    assert "font:700 13px/1.15 var(--body)" in html
    assert "font-size:10px;line-height:1.15;white-space:normal" in html
    assert 'data-nav="debts"' not in html
    assert "Karantinada" in html
    assert "FINANSAL_ADAY_TARIHI_EKSIK" in html
    assert 'id="openQuarantine"' in html


def test_mobil_grafik_sutunlari_daralabilir() -> None:
    html = ARAYUZ.read_text(encoding="utf-8")

    assert ".month-column{min-width:0;gap:1px}" in html
    assert ".bar{width:min(12px,42%)}" in html


def test_mobil_form_alanlari_ios_yakinlastirmasini_tetiklemez() -> None:
    html = ARAYUZ.read_text(encoding="utf-8")

    assert (
        ".period-field input,.period-field select,.filter-field input,.filter-field "
        "select{width:100%;min-width:0;font-size:16px}"
    ) in html


def test_detay_akisi_ortak_filtre_ozet_liste_sirasindadir() -> None:
    html = ARAYUZ.read_text(encoding="utf-8")

    title = html.index('id="detailTitle"')
    filters = html.index('id="detailFilterGroup"')
    summary = html.index('id="detailSummary"')
    details = html.index('id="detailList"')
    assert title < filters < summary < details
    assert html.count('id="detailSearch"') == 1


def test_bordro_listesi_teknik_kaynak_metni_gostermez() -> None:
    html = ARAYUZ.read_text(encoding="utf-8")

    assert "Kaynak PDF’den yapılandırıldı" not in html
    assert 'id="benefits"' not in html
    assert 'id="payrollModal"' in html


def test_ust_cubukta_gorunur_guncel_rozeti_yoktur() -> None:
    html = ARAYUZ.read_text(encoding="utf-8")

    assert 'class="live" id="status"' not in html
    assert 'class="sr-only" id="status" role="status" aria-live="polite"' in html


def test_belge_yukleme_ana_gezinmede_acikca_adlandirilmistir() -> None:
    html = ARAYUZ.read_text(encoding="utf-8")

    assert 'data-nav="incoming">Belge Yükle</button>' in html


def test_mobil_detay_listesi_karti_kullanilabilir_yukseklige_uzanir() -> None:
    html = ARAYUZ.read_text(encoding="utf-8")

    assert ".detail-view>.panel{display:flex;flex-direction:column}" in html
    assert ".detail-view>.panel .detail-list{height:min(620px,70vh);max-height:none}" in html
    assert "height:clamp(430px,62dvh,620px)" in html
    assert ".shell{padding-bottom:calc(20px + env(safe-area-inset-bottom))}" in html
