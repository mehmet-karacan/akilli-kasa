"""V2 moduler arayuz sozlesme testleri (API sozlesmesi bolum 6 ve 7).

Bunlar BAGLAYICI KABUL KRITERIDIR (karar K-11), iyilestirme onerisi
degildir. Legacy arayuz tek dosyaydi: 525 satir ve en uzun satiri
4068 karakter (bulgu B-27); bu testler o durumun tekrarlanmasini
onler.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ARAYUZ = Path(__file__).resolve().parents[2] / "arayuz_v2"
INDEX = ARAYUZ / "index.html"

#: Kural F-02 - Bir dosya 400 satiri asmaz.
AZAMI_SATIR = 400

#: Kural F-03 - Bir satir 120 karakteri asmaz.
AZAMI_SATIR_UZUNLUGU = 120


def _kod_metni(yol: Path) -> str:
    """Dosyanin YORUMSUZ metnini dondur.

    Ham metinde arama yapmak yanlis pozitif uretir: bir kuraldan
    kacinmayi ANLATAN yorum, o kurali ihlal ediyormus gibi gorunur.
    Ornegin "`outline: none` tek basina kullanilmaz" aciklamasi, tam da
    yasakladigi diziyi icerir.
    """

    metin = yol.read_text(encoding="utf-8")
    metin = re.sub(r"/\*.*?\*/", "", metin, flags=re.DOTALL)
    metin = re.sub(r"^\s*//.*$", "", metin, flags=re.MULTILINE)
    return metin


def _kaynak_dosyalari() -> list[Path]:
    return sorted(
        yol for yol in ARAYUZ.rglob("*") if yol.is_file() and yol.suffix in {".js", ".css", ".html"}
    )


def test_beklenen_klasor_yapisi_vardir() -> None:
    """Bolum 6 - Tek dosyalik arayuz yerine moduler yapi."""

    for klasor in ("stil", "kod/api", "kod/durum", "kod/bilesen", "kod/ekran", "kod/yardimci"):
        assert (ARAYUZ / klasor).is_dir(), klasor


@pytest.mark.parametrize("yol", _kaynak_dosyalari(), ids=lambda yol: yol.name)
def test_dosya_satir_limiti(yol: Path) -> None:
    """Kural F-02."""

    satirlar = yol.read_text(encoding="utf-8").splitlines()
    assert len(satirlar) <= AZAMI_SATIR, f"{yol.name}: {len(satirlar)} satir"


@pytest.mark.parametrize("yol", _kaynak_dosyalari(), ids=lambda yol: yol.name)
def test_satir_uzunlugu_limiti(yol: Path) -> None:
    """Kural F-03."""

    uzunlar = [
        (sira, len(satir))
        for sira, satir in enumerate(yol.read_text(encoding="utf-8").splitlines(), 1)
        if len(satir) > AZAMI_SATIR_UZUNLUGU
    ]
    assert not uzunlar, f"{yol.name}: {uzunlar}"


def test_native_es_module_kullanilir() -> None:
    """Kural F-01 - Bundle araci zorunlu degildir (risk R-03)."""

    html = INDEX.read_text(encoding="utf-8")
    assert 'type="module"' in html
    for yol in ARAYUZ.rglob("*.js"):
        assert "require(" not in _kod_metni(yol), yol.name


def test_form_alanlarinin_label_bagi_vardir() -> None:
    """E-08 - Etiketsiz alan, ekran okuyucuda ADSIZ bir kutudur."""

    for yol in (ARAYUZ / "kod" / "ekran").rglob("*.js"):
        metin = _kod_metni(yol)
        if 'createElement("input")' not in metin:
            continue
        assert "htmlFor" in metin, yol.name
        assert 'createElement("label")' in metin, yol.name


def test_yazan_uclar_ayri_fonksiyondan_gecer() -> None:
    """Arayuz kodunda "burasi yaziyor" GORUNUR olmali."""

    istemci = _kod_metni(ARAYUZ / "kod" / "api" / "istemci.js")
    assert "export async function gonder" in istemci
    assert 'method: "POST"' in istemci
    # POST yalniz istemci.js icinde kurulur.
    for yol in ARAYUZ.rglob("*.js"):
        if yol.name == "istemci.js":
            continue
        assert 'method: "POST"' not in _kod_metni(yol), yol.name


def test_bilesen_ve_ekran_dogrudan_fetch_yapmaz() -> None:
    """Kural F-04 - Yalniz api/istemci.js fetch yapar.

    Dagilmis fetch cagrilari, hata sozlesmesinin bir ekranda
    uygulanip digerinde atlanmasina yol acar.
    """

    izinli = ARAYUZ / "kod" / "api" / "istemci.js"
    for yol in ARAYUZ.rglob("*.js"):
        if yol == izinli:
            continue
        assert "fetch(" not in _kod_metni(yol), yol.name


def test_innerhtml_kullanilmaz() -> None:
    """Kural F-05 - Guvenilmeyen metin DOM'a innerHTML ile yazilmaz.

    Aciklama alanlari banka belgelerinden gelir ve isyeri adi her turlu
    karakteri icerebilir.
    """

    for yol in ARAYUZ.rglob("*.js"):
        metin = _kod_metni(yol)
        assert "innerHTML" not in metin, yol.name
        assert "insertAdjacentHTML" not in metin, yol.name


def test_para_bicimleme_tek_yerdedir() -> None:
    """Kural F-06."""

    bicimleme = ARAYUZ / "kod" / "yardimci" / "bicimleme.js"
    assert "export function paraBicimle" in bicimleme.read_text(encoding="utf-8")
    for yol in ARAYUZ.rglob("*.js"):
        if yol == bicimleme:
            continue
        metin = _kod_metni(yol)
        assert "toLocaleString" not in metin, yol.name
        assert "toFixed" not in metin, yol.name


def test_para_degeri_sayiya_cevrilmez() -> None:
    """Kural A-04 karsiligi.

    API para degerlerini string doner. `Number`'a cevrilirse cift
    duyarlikli kayan nokta kurus hesabini sessizce bozar.
    """

    bicimleme = _kod_metni(ARAYUZ / "kod" / "yardimci" / "bicimleme.js")
    assert "parseFloat" not in bicimleme
    assert "Number(" not in bicimleme.replace("Number.isNaN", "")


class TestResponsive:
    def test_kirilim_noktalari_tanimlidir(self) -> None:
        """RS-01 - <=640px mobil, >1024px masaustu."""

        duzen = (ARAYUZ / "stil" / "duzen.css").read_text(encoding="utf-8")
        assert "max-width: 640px" in duzen
        assert "min-width: 1025px" in duzen

    def test_genis_tablo_kendi_konteynerinde_kayar(self) -> None:
        """RS-02 - Mobilde sayfa yatay kaymaz."""

        duzen = (ARAYUZ / "stil" / "duzen.css").read_text(encoding="utf-8")
        assert ".tablo-kabi" in duzen
        assert "overflow-x: auto" in duzen

    def test_hareket_tablosu_mobilde_kart_duzenine_gecer(self) -> None:
        """RS-03."""

        duzen = (ARAYUZ / "stil" / "duzen.css").read_text(encoding="utf-8")
        mobil = duzen[duzen.index("max-width: 640px") :]
        assert ".hareket-tablosu thead" in mobil
        assert "display: none" in mobil

    def test_dokunma_hedefi_yeterince_buyuktur(self) -> None:
        """RS-04 - En az 44x44 px."""

        bilesen = (ARAYUZ / "stil" / "bilesen.css").read_text(encoding="utf-8")
        assert "min-height: 44px" in bilesen


class TestErisilebilirlik:
    def test_sayfa_dili_turkce_isaretlenir(self) -> None:
        """E-10."""

        assert '<html lang="tr">' in INDEX.read_text(encoding="utf-8")

    def test_odak_gostergesi_gorunurdur(self) -> None:
        """E-02 - `outline: none` tek basina kullanilmaz."""

        temel = _kod_metni(ARAYUZ / "stil" / "temel.css")
        assert ":focus-visible" in temel
        assert "outline: 3px solid" in temel
        assert "outline: none" not in temel

    def test_modal_odagi_tetikleyene_geri_verir(self) -> None:
        """E-03 - Odak geri donmezse klavye kullanicisi yerini kaybeder."""

        erisim = (ARAYUZ / "kod" / "yardimci" / "erisilebilirlik.js").read_text(encoding="utf-8")
        assert "tetikleyen.focus()" in erisim
        assert 'modal.addEventListener("keydown", tuzak)' in erisim

    def test_dinamik_guncelleme_aria_live_ile_duyurulur(self) -> None:
        """E-07."""

        html = INDEX.read_text(encoding="utf-8")
        assert 'aria-live="polite"' in html
        assert 'id="duyuru"' in html

    def test_tablolarda_th_scope_ve_caption_vardir(self) -> None:
        """E-06."""

        tablo = (ARAYUZ / "kod" / "bilesen" / "hareket-tablosu.js").read_text(encoding="utf-8")
        assert 'hucre.scope = "col"' in tablo
        assert 'document.createElement("caption")' in tablo

    def test_anlam_yalniz_renkle_tasinmaz(self) -> None:
        """E-05 - Rozet METIN de tasir."""

        rozet = (ARAYUZ / "kod" / "bilesen" / "kalite-rozeti.js").read_text(encoding="utf-8")
        assert "rozet.textContent = metin" in rozet

    def test_hareket_azaltma_tercihi_desteklenir(self) -> None:
        """E-09."""

        temel = (ARAYUZ / "stil" / "temel.css").read_text(encoding="utf-8")
        assert "prefers-reduced-motion" in temel

    def test_ana_icerige_atlama_bagi_vardir(self) -> None:
        """E-01."""

        html = INDEX.read_text(encoding="utf-8")
        assert 'class="atlama-bagi"' in html
        assert 'href="#ana"' in html


class TestKlavyeKisayollari:
    def test_git_kisayollari_tanimlidir(self) -> None:
        """Bolum 7.3 - `g` sonra `g`/`h`/`u`."""

        main = (ARAYUZ / "kod" / "main.js").read_text(encoding="utf-8")
        assert "GIT_KISAYOLLARI" in main
        for harf in ("g:", "h:", "u:"):
            assert harf in main

    def test_kisayol_form_alanlarinda_calismaz(self) -> None:
        """Kullanici bir alana yazi yazarken kisayol tetiklenmemeli."""

        main = (ARAYUZ / "kod" / "main.js").read_text(encoding="utf-8")
        assert 'hedef.tagName === "INPUT"' in main


def _arayuz_uc_yollari() -> set[str]:
    """`api/uclar.js` icinde tanimli /api/v2 yollari.

    Sablon degiskenleri `{}` ile duzlestirilir; boylece JS tarafindaki
    `${encodeURIComponent(uuid)}` ile OpenAPI tarafindaki `{uuid}` ayni
    yol olarak karsilastirilabilir.
    """

    metin = (ARAYUZ / "kod" / "api" / "uclar.js").read_text(encoding="utf-8")
    metin = metin.replace("${TABAN}", "")
    metin = re.sub(r"\$\{encodeURIComponent\([^)]*\)\}", "{}", metin)
    bulunanlar = re.finditer(r"[\"'`](/[^\"'`]*)[\"'`]", metin)
    return {"/api/v2" + eslesme.group(1) for eslesme in bulunanlar}


def test_her_api_ucunun_arayuz_tanimi_vardir(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """API'de olup arayuzde TANIMSIZ kalan uc, kullaniciya hic ulasmaz.

    Kisi borcu uclari tam olarak boyle bir donem gecirdi: uclar yazildi,
    arayuz tarafi yoktu ve eksiklik ancak elle bakinca goruldu. Bu test
    o boslugu bir sonraki seferde kapiya cevirir.
    """

    from fastapi import FastAPI

    from akilli_kasa.v2_baglama import DB_ANAHTARI, v2_yuzeyini_bagla

    monkeypatch.setenv(DB_ANAHTARI, "postgresql+psycopg://x:y@127.0.0.1:5432/z")
    uygulama = FastAPI()
    v2_yuzeyini_bagla(uygulama)

    tanimli = _arayuz_uc_yollari()
    eksik = sorted(
        yol
        for yol in uygulama.openapi().get("paths", {})
        if re.sub(r"\{[^}]*\}", "{}", yol) not in tanimli
    )
    assert not eksik, f"arayuzde tanimsiz uclar: {eksik}"


def test_gezinme_bagi_yonlendirmede_karsiligi_olan_yola_gider() -> None:
    """Menude gorunen ama yonlendirilmeyen bag, bos ekran demektir."""

    main = (ARAYUZ / "kod" / "main.js").read_text(encoding="utf-8")
    html = INDEX.read_text(encoding="utf-8")
    baglar = re.findall(r'class="gezinme-bagi" href="(#/[^"]+)"', html)
    assert baglar
    for bag in baglar:
        assert bag in main, bag


def test_her_ekran_dosyasi_main_tarafindan_yuklenir() -> None:
    """Yuklenmeyen ekran dosyasi olu koddur; kullanici onu goremez."""

    main = (ARAYUZ / "kod" / "main.js").read_text(encoding="utf-8")
    for yol in sorted((ARAYUZ / "kod" / "ekran").glob("*.js")):
        assert f'./ekran/{yol.name}"' in main, yol.name


TEMA = ARAYUZ / "stil" / "tema.css"

#: WCAG AA: normal boyutlu metin icin en az 4.5:1.
AA_ESIGI = 4.5

#: Olculecek on plan / arka plan token ciftleri.
KONTRAST_CIFTLERI = [
    ("--metin", "--yuzey"),
    ("--metin", "--zemin"),
    ("--ikincil-metin", "--yuzey"),
    ("--ikincil-metin", "--zemin"),
    ("--mavi", "--yuzey"),
    ("--mavi", "--mavi-yumusak"),
    ("--yesil", "--yuzey"),
    ("--yesil", "--yesil-yumusak"),
    ("--mercan", "--yuzey"),
    ("--mercan", "--mercan-yumusak"),
    ("--altin", "--yuzey"),
    ("--mor", "--yuzey"),
    ("--uyari-metin", "--uyari-zemin"),
    ("--bilgi-metin", "--bilgi-zemin"),
    ("--vurgu-metin", "--vurgu"),
]


def _tema_paletleri() -> dict[str, dict[str, str]]:
    """Acik ve koyu paletleri, `var()` referanslari cozulmus halde dondur."""

    metin = re.sub(r"/\*.*?\*/", "", TEMA.read_text(encoding="utf-8"), flags=re.DOTALL)
    acik: dict[str, str] = {}
    koyu: dict[str, str] = {}
    for secici, govde in re.findall(r"([^{}]*)\{([^{}]*)\}", metin):
        token_lar = dict(re.findall(r"(--[a-z-]+):\s*([^;]+);", govde))
        if 'data-theme="dark"' in secici or ":root:not" in secici:
            koyu.update(token_lar)
        elif secici.strip() == ":root":
            acik.update(token_lar)
    # Koyu palet acik paletin uzerine biner; ezilmeyen token miras alinir.
    return {"acik": _var_coz(acik), "koyu": _var_coz({**acik, **koyu})}


def _var_coz(palet: dict[str, str]) -> dict[str, str]:
    cozulmus: dict[str, str] = {}
    for ad, ham in palet.items():
        deger = ham.strip()
        gorulen: set[str] = set()
        while deger.startswith("var(") and deger not in gorulen:
            gorulen.add(deger)
            deger = palet.get(deger[4:-1].strip(), deger).strip()
        cozulmus[ad] = deger
    return cozulmus


def _bagil_parlaklik(renk: str) -> float:
    ham = renk.lstrip("#")
    kanallar = []
    for basla in (0, 2, 4):
        deger = int(ham[basla : basla + 2], 16) / 255
        kanallar.append(deger / 12.92 if deger <= 0.03928 else ((deger + 0.055) / 1.055) ** 2.4)
    return 0.2126 * kanallar[0] + 0.7152 * kanallar[1] + 0.0722 * kanallar[2]


def _kontrast(on: str, arka: str) -> float:
    a, b = _bagil_parlaklik(on), _bagil_parlaklik(arka)
    return (max(a, b) + 0.05) / (min(a, b) + 0.05)


@pytest.mark.parametrize("tema", ["acik", "koyu"])
def test_tema_token_ciftleri_AA_saglar(tema: str) -> None:
    """E-04 - Kontrast IDDIA edilmez, OLCULUR.

    V1'in paleti tasinirken acik temada bes ton AA'yi saglamiyordu ve
    hepsi kucuk puntolu metinde kullaniliyordu. Guzel gorunen bir renk,
    tabloda okunmayan bir renk olabilir.
    """

    palet = _tema_paletleri()[tema]
    dusukler = []
    for on_ad, arka_ad in KONTRAST_CIFTLERI:
        on, arka = palet.get(on_ad, ""), palet.get(arka_ad, "")
        assert on.startswith("#") and arka.startswith("#"), f"{tema}: {on_ad}/{arka_ad}"
        oran = _kontrast(on, arka)
        if oran < AA_ESIGI:
            dusukler.append(f"{on_ad} {on} / {arka_ad} {arka} = {oran:.2f}")
    assert not dusukler, f"{tema} temada AA saglamayan ciftler: {dusukler}"
