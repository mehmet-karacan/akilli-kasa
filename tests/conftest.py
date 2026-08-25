"""Ortak test yapilandirmasi.

- Legacy hedef modelleri metadata'ya kaydeder.
- V2 sozlesme testleri icin PostgreSQL baglantisini saglar.

Gecis plani G1.15: **V2 PostgreSQL testleri ATLANMAZ.** Bugunku legacy
davranista dort PostgreSQL testinin tamami varsayilan kosuda atlaniyor
(bulgu B-03) ve "PostgreSQL gecisi dogrulandi" iddiasi calismayan testlere
dayaniyor. V2'de bu tekrarlanmaz: baglanti yoksa test ATLANMAZ, acik ve
eyleme donuk bir mesajla BASARISIZ olur.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from akilli_kasa.db import hedef_modeller  # noqa: F401

KOK = Path(__file__).resolve().parents[1]
V2_ENV = KOK / ".env.v2.local"
V2_TEST_URL_ANAHTARI = "AKILLI_KASA_V2_TEST_DB_URL"

V2_KURULUM_MESAJI = (
    f"{V2_TEST_URL_ANAHTARI} tanimli degil ve {V2_ENV.name} bulunamadi.\n"
    "V2 sozlesme testleri atlanamaz (gecis plani G1.15).\n"
    "Yerel ortami kurmak icin:\n"
    "    uv run python scripts/postgres_v2_local.py\n"
    "    uv run alembic -c alembic_v2.ini upgrade head"
)


def _v2_env_yukle() -> None:
    """`.env.v2.local` degerlerini ortama yukle; mevcut degerler korunur."""

    if not V2_ENV.is_file():
        return
    for ham in V2_ENV.read_text(encoding="utf-8").splitlines():
        satir = ham.strip()
        if not satir or satir.startswith("#"):
            continue
        anahtar, ayirac, deger = satir.partition("=")
        if ayirac and anahtar and anahtar not in os.environ:
            os.environ[anahtar] = deger


@pytest.fixture(scope="session")
def v2_test_url() -> str:
    """V2 sozlesme test veritabani baglantisi.

    Baglanti bulunamazsa test ATLANMAZ; acik bir hatayla basarisiz olur.
    """

    _v2_env_yukle()
    url = os.environ.get(V2_TEST_URL_ANAHTARI, "")
    assert url, V2_KURULUM_MESAJI
    return url
