"""V2 onizleme yuzeyinin legacy uygulamaya baglanmasi.

**Bu bir cutover DEGILDIR (G9).** Legacy kok yolda calismaya devam
eder; V2 yalnizca `/v2` altina eklenir. Testler iki seyi birden
korur: V2'nin gorunur oldugunu ve legacy'nin BOZULMADIGINI.
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI

from akilli_kasa.v2_baglama import (
    ARAYUZ_KLASORU,
    DB_ANAHTARI,
    ONEK,
    v2_yuzeyini_bagla,
)


def _yollar(uygulama: FastAPI) -> set[str]:
    """Uygulamanin YAYINLADIGI yollar.

    `app.routes` uzerinden yurumek bu FastAPI surumunde yaniltir:
    `include_router` ile eklenen rotalar sarmalayici nesnelerde durur
    ve `path` alanlari `None` doner. OpenAPI semasi uygulamanin kendi
    yuzey gorunumudur ve duzlestirilmistir.
    """

    return set(uygulama.openapi().get("paths", {}))


def _bagli_yollar(uygulama: FastAPI) -> list[str]:
    """Statik baglar dahil, EKLENME SIRASIYLA yollar."""

    return [str(getattr(rota, "path", "")) for rota in uygulama.routes]


def test_v2_baglanmadan_once_ana_uygulamada_v2_yolu_yoktur() -> None:
    uygulama = FastAPI()
    assert not any(yol.startswith("/api/v2") for yol in _yollar(uygulama))


def test_v2_api_rotalari_baglanir(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv(DB_ANAHTARI, "postgresql+psycopg://x:y@127.0.0.1:5432/z")
    uygulama = FastAPI()
    durum = v2_yuzeyini_bagla(uygulama)

    assert "baglandi" in durum
    yollar = _yollar(uygulama)
    for beklenen in (
        "/api/v2/dashboard",
        "/api/v2/hareketler",
        "/api/v2/finansal-urunler",
        "/api/v2/bordrolar",
        "/api/v2/yukumluluklar",
        "/api/v2/kartlar",
    ):
        assert beklenen in yollar, beklenen


def test_arayuz_v2_onekine_baglanir(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv(DB_ANAHTARI, "postgresql+psycopg://x:y@127.0.0.1:5432/z")
    uygulama = FastAPI()
    v2_yuzeyini_bagla(uygulama)

    if not ARAYUZ_KLASORU.is_dir():
        return
    assert ONEK in _bagli_yollar(uygulama)


def test_arayuz_dosyalari_dogrulanmadan_onbellekten_sunulmaz(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Bayat bir modul, HATA VERMEDEN yanlis ekrani gosterir.

    Gercekten oldu: yeni `index.html` yeni menu bagini gosterdi, ama
    onbellekten gelen eski `main.js` o yolu tanimadigi icin bilinmeyen
    rota varsayilan ekrana dustu. Kullanici bagi gordu, ekrani goremedi
    ve ortada hata yoktu.
    """

    from fastapi.testclient import TestClient

    monkeypatch.setenv(DB_ANAHTARI, "postgresql+psycopg://x:y@127.0.0.1:5432/z")
    uygulama = FastAPI()
    v2_yuzeyini_bagla(uygulama)

    if not ARAYUZ_KLASORU.is_dir():
        return
    with TestClient(uygulama) as istemci:
        cevap = istemci.get(f"{ONEK}/kod/main.js")

    assert cevap.status_code == 200
    assert cevap.headers["cache-control"] == "no-cache"
    # Dogrulama ucuz olmali; ETag olmadan `no-cache` her seferinde
    # dosyanin tamamini yeniden indirmek demektir.
    assert cevap.headers["etag"]


def test_v2_arayuzunun_kok_bagi_KOPYALANMAZ(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """V2 uygulamasi kendi arayuzunu koke baglar; o bag KOPYALANMAMALI.

    Kopyalansaydi ana uygulamada `/v2/` isteginden ONCE eslesir ve
    arayuz klasorunde "v2/" diye bir sey aradigi icin 404 donerdi.
    Gercekten oldu.
    """

    monkeypatch.setenv(DB_ANAHTARI, "postgresql+psycopg://x:y@127.0.0.1:5432/z")
    uygulama = FastAPI()
    v2_yuzeyini_bagla(uygulama)

    assert "/" not in _bagli_yollar(uygulama)


def test_v2_baglanmazsa_legacy_DUSMEZ(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Bir onizleme yuzeyinin calisan sistemi durdurma yetkisi yoktur."""

    monkeypatch.delenv(DB_ANAHTARI, raising=False)
    monkeypatch.chdir(Path(os.devnull).parent)  # `.env.v2.local` bulunamasin

    uygulama = FastAPI()
    durum = v2_yuzeyini_bagla(uygulama)

    assert "baglanmadi" in durum
    assert not any(yol.startswith("/api/v2") for yol in _yollar(uygulama))


def test_legacy_uygulamasi_v2_ile_birlikte_ayakta() -> None:
    """Legacy uclari ve kok arayuzu YERINDE kalir."""

    from akilli_kasa.main import uygulama_olustur

    uygulama = uygulama_olustur()
    yollar = _yollar(uygulama)
    assert "/api/v1/saglik" in yollar
    assert "/api/v2/dashboard" in yollar

    # Legacy statik sunucusu EN SONDA olmali; kendisinden sonra
    # eklenen hicbir yol gorunmez.
    bagli = _bagli_yollar(uygulama)
    if "/" in bagli:
        assert bagli[-1] == "/"
        assert bagli.index(ONEK) < bagli.index("/")
