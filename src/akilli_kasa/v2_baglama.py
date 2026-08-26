"""V2 yuzeyinin legacy uygulamaya baglanmasi.

**Bu bir CUTOVER DEGILDIR (G9).** Legacy runtime oldugu gibi kalir ve
kok yolda (`/`) calismaya devam eder; V2 yalnizca `/v2` altina eklenir.
Amac, cutover kararindan ONCE V2'yi gercek ortamda GORULEBILIR kilmak.

Baglama BASARISIZ OLABILIR ve bu legacy'yi DUSURMEZ. V2 veritabani
tanimli degilse ya da import edilemiyorsa yuzey eklenmez, neden loglanir
ve legacy calismaya devam eder. Bir onizleme yuzeyinin, calisan
sistemi durdurma yetkisi yoktur.

Gizlilik: V2 yuzeyinin dis erisimi legacy ile AYNI kapinin arkasindadir
(Cloudflare Access, tek e-posta). Uygulama `127.0.0.1` disina baglanmaz;
bu modul o durusu DEGISTIRMEZ.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

from fastapi import FastAPI

#: V2 arayuz klasoru.
ARAYUZ_KLASORU = Path("arayuz_v2")

#: V2 arayuzunun baglandigi yol.
ONEK = "/v2"

#: V2 baglanti dizesinin ortam degiskeni.
DB_ANAHTARI = "AKILLI_KASA_V2_DB_URL"

#: Ortamda yoksa okunacak yerel dosya.
YEREL_ENV = Path(".env.v2.local")

gunlukcu = logging.getLogger(__name__)


def _v2_ortamini_hazirla() -> bool:
    """V2 baglanti degiskenlerini ortama yukle.

    Servis legacy `.env.postgres.local` ile baslatilir ve V2
    degiskenlerini TASIMAZ. Mevcut ortam degerleri KORUNUR; dosya
    yalnizca eksigi tamamlar.
    """

    if os.environ.get(DB_ANAHTARI):
        return True
    if not YEREL_ENV.is_file():
        return False
    for ham in YEREL_ENV.read_text(encoding="utf-8").splitlines():
        satir = ham.strip()
        if not satir or satir.startswith("#"):
            continue
        anahtar, ayirac, deger = satir.partition("=")
        if ayirac and anahtar and anahtar not in os.environ:
            os.environ[anahtar] = deger
    return bool(os.environ.get(DB_ANAHTARI))


def v2_yuzeyini_bagla(uygulama: FastAPI) -> str:
    """V2 API ve arayuzunu `/v2` altina bagla; durumu dondur.

    **Legacy statik dosya sunucusundan ONCE cagrilmalidir**: legacy
    `/` yoluna baglanir ve kendisinden sonra eklenen hicbir yol
    gorunmez.
    """

    if not _v2_ortamini_hazirla():
        durum = f"V2 yuzeyi baglanmadi: {DB_ANAHTARI} tanimli degil"
        gunlukcu.warning(durum)
        return durum

    try:
        from akilli_kasa.v2.api.hatalar import ApiHatasi, api_hatasi_isleyici
        from akilli_kasa.v2.api.statik import TazeStatik
        from akilli_kasa.v2.api.uygulama import ONEK as API_ONEKI
        from akilli_kasa.v2.api.uygulama import v2_rotalari
    except Exception as hata:  # noqa: BLE001 - onizleme legacy'yi dusurmez
        durum = f"V2 yuzeyi baglanmadi: {type(hata).__name__}"
        gunlukcu.warning(durum)
        return durum

    # Router'lar DOGRUDAN dahil edilir; hazir bir uygulamanin rotalarini
    # kopyalamak surume bagimlidir (FastAPI dahil edilen router'lari
    # sarmalayici nesnelerde tutabilir ve yol filtresi bos doner).
    for router in v2_rotalari():
        uygulama.include_router(router, prefix=API_ONEKI)
    # Hata sozlesmesi (kural A-10) legacy uygulamada da gecerli olmali;
    # aksi halde V2 uclari legacy'nin varsayilan hata bicimini doner.
    uygulama.add_exception_handler(ApiHatasi, api_hatasi_isleyici)

    if ARAYUZ_KLASORU.is_dir():
        uygulama.mount(
            ONEK,
            TazeStatik(directory=ARAYUZ_KLASORU, html=True),
            name="arayuz_v2",
        )
        return f"V2 yuzeyi baglandi: {ONEK} (arayuz) + /api/v2 (API)"
    return "V2 API baglandi; arayuz klasoru bulunamadi"
