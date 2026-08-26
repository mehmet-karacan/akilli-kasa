"""V2 arayuzunun statik dosya sunumu.

Statik dosyalar `Cache-Control` basligi OLMADAN sunuldugunda tarayici
ve araya giren vekil (Cloudflare) `.js` uzantisini kendi varsayilaniyla
onbellege alir ve yeniden dogrulamadan sunabilir. Sonuc, yayindaki en
kotu bicimiyle goruldu: yeni `index.html` yeni menuyu gosteriyor ama
onbellekten gelen eski `main.js` o yolu TANIMIYOR ve bilinmeyen rota
varsayilan ekrana dusuyor. Kullanici bagi goruyor, ekrani goremiyor ve
ortada hata da yok.

`no-cache` onbelleklemeyi kapatmaz; her kullanimdan once DOGRULAMA
zorunlu kilar. ETag zaten uretildigi icin degismeyen dosya 304 ile
biter.
"""

from __future__ import annotations

from typing import Any

from fastapi.staticfiles import StaticFiles
from starlette.responses import Response


class TazeStatik(StaticFiles):
    """Statik dosyalari ETag ile dogrulatarak sunan `StaticFiles`."""

    def file_response(self, *args: Any, **kwargs: Any) -> Response:
        cevap = super().file_response(*args, **kwargs)
        cevap.headers["cache-control"] = "no-cache"
        return cevap
