"""V2 API bagimliliklari.

API oturumu UYGULAMA rolunu kullanir, migration rolunu degil: uclarin
sema degistirebilmesi icin hicbir neden yoktur ve yetki, konvansiyonla
degil BAGLANTIYLA sinirlanir (karar K-10).
"""

from __future__ import annotations

from collections.abc import Generator
from functools import lru_cache

from sqlalchemy import Engine
from sqlalchemy.orm import Session

from akilli_kasa.v2.oturum import v2_engine_olustur, v2_oturum_fabrikasi
from akilli_kasa.v2.yapilandirma import v2_ayarlarini_al


@lru_cache(maxsize=1)
def api_motoru() -> Engine:
    """API icin tek engine; baglanti havuzu paylasilir."""

    ayarlar = v2_ayarlarini_al()
    return v2_engine_olustur(ayarlar.uygulama_baglantisi())


def v2_oturumu() -> Generator[Session, None, None]:
    """Istek basina oturum. Uc HICBIR SEY COMMIT ETMEZ (salt okunur)."""

    fabrika = v2_oturum_fabrikasi(api_motoru())
    with fabrika() as oturum:
        yield oturum


def yazma_oturumu() -> Generator[Session, None, None]:
    """Yazma yapan uclar icin oturum.

    Salt okunur oturumdan AYRI bir bagimlilik olarak durur; boylece
    hangi uclarin yazdigi kodda GORUNUR olur ve bir okuma ucuna yanlislikla
    yazma eklendiginde bu, gozden kacan bir ayrinti degil acik bir
    imza degisikligi olur.
    """

    fabrika = v2_oturum_fabrikasi(api_motoru())
    with fabrika() as oturum:
        yield oturum
