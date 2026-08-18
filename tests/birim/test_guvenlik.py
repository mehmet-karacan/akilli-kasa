import logging
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from starlette.requests import Request

from akilli_kasa.api import guvenlik as api_guvenlik
from akilli_kasa.api.guvenlik import ENDPOINT_YETKI_MATRISI
from akilli_kasa.api.routes import router
from akilli_kasa.guvenlik.access import (
    AccessDogrulamaHatasi,
    AccessTokenDogrulayici,
)
from akilli_kasa.guvenlik.denetim import DenetimOzetiHatasi, denetim_ozetini_dogrula
from akilli_kasa.guvenlik.yetkilendirme import (
    KullaniciBaglami,
    YetkilendirmeHatasi,
    yetkiyi_dogrula,
)
from akilli_kasa.logging_config import HassasVeriFiltresi
from akilli_kasa.operasyon.cloud import CloudSozlesmeHatasi, cloud_sozlesmesini_dogrula


class SabitAnahtarCozucu:
    def __init__(self, anahtar: object) -> None:
        self._anahtar = anahtar

    def anahtar(self, _token: str) -> object:
        return self._anahtar


def _token_uret(
    ozel_anahtar: object,
    *,
    issuer: str = "https://example.cloudflareaccess.com",
    audience: str = "ornek-audience",
    subject: str = "access-subject",
    sona_erme: datetime | None = None,
) -> str:
    simdi = datetime.now(UTC)
    return jwt.encode(
        {
            "iss": issuer,
            "aud": audience,
            "sub": subject,
            "email": "kullanici@example.test",
            "iat": simdi,
            "exp": sona_erme or simdi + timedelta(minutes=5),
        },
        ozel_anahtar,
        algorithm="RS256",
    )


def test_access_jwt_imza_issuer_audience_ve_sureyi_dogrular() -> None:
    ozel_anahtar = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    dogrulayici = AccessTokenDogrulayici(
        issuer="https://example.cloudflareaccess.com/",
        audience="ornek-audience",
        jwks_url="https://kullanilmaz.example.test/jwks",
        anahtar_cozucu=SabitAnahtarCozucu(ozel_anahtar.public_key()),
    )

    kimlik = dogrulayici.dogrula(_token_uret(ozel_anahtar))

    assert kimlik.issuer == "https://example.cloudflareaccess.com"
    assert kimlik.subject == "access-subject"
    assert kimlik.audience == "ornek-audience"
    assert kimlik.e_posta == "kullanici@example.test"

    for token in (
        _token_uret(ozel_anahtar, issuer="https://yanlis.example.test"),
        _token_uret(ozel_anahtar, audience="yanlis-audience"),
        _token_uret(ozel_anahtar, sona_erme=datetime.now(UTC) - timedelta(seconds=1)),
        "gecersiz-token",
    ):
        with pytest.raises(AccessDogrulamaHatasi):
            dogrulayici.dogrula(token)


def test_degistirilmis_imza_reddedilir() -> None:
    guvenilen = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    saldirgan = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    dogrulayici = AccessTokenDogrulayici(
        issuer="https://example.cloudflareaccess.com",
        audience="ornek-audience",
        jwks_url="https://kullanilmaz.example.test/jwks",
        anahtar_cozucu=SabitAnahtarCozucu(guvenilen.public_key()),
    )

    with pytest.raises(AccessDogrulamaHatasi):
        dogrulayici.dogrula(_token_uret(saldirgan))


def test_yetkilendirme_varsayilan_reddeder() -> None:
    baglam = KullaniciBaglami(
        kullanici_id=1,
        kullanici_uuid=uuid4(),
        yetkiler=frozenset({"RAPOR_GORUNTULE"}),
    )
    yetkiyi_dogrula(baglam, "RAPOR_GORUNTULE")
    with pytest.raises(YetkilendirmeHatasi):
        yetkiyi_dogrula(baglam, "BELGE_YUKLE")


def test_tum_api_endpointleri_yetki_matrisinde_tanimlidir() -> None:
    endpoint_adlari = {
        route.endpoint.__name__
        for route in router.routes
        if getattr(route, "endpoint", None) is not None
    }
    assert endpoint_adlari
    assert endpoint_adlari == ENDPOINT_YETKI_MATRISI.keys()


def test_denetim_ozeti_allowlist_ve_boyut_sinirini_uygular() -> None:
    assert denetim_ozetini_dogrula(
        "YETKI_REDDEDILDI",
        {
            "endpoint": "/api/v1/analiz/ozet",
            "http_metodu": "GET",
            "yetki_kodu": "RAPOR_GORUNTULE",
        },
    ) == {
        "endpoint": "/api/v1/analiz/ozet",
        "http_metodu": "GET",
        "yetki_kodu": "RAPOR_GORUNTULE",
    }
    for olay, ozet in (
        ("BILINMEYEN", {"durum": "X"}),
        ("YETKI_REDDEDILDI", {"token": "gizli"}),
        ("YETKI_REDDEDILDI", {"endpoint": "x" * 5000}),
    ):
        with pytest.raises(DenetimOzetiHatasi):
            denetim_ozetini_dogrula(olay, ozet)


def test_log_filtresi_secret_ve_tam_ibani_maskeler() -> None:
    kayit = logging.LogRecord(
        "test",
        logging.INFO,
        __file__,
        1,
        "url=postgresql+psycopg://user:secret@db/test token=abc iban=TR120006200000000000000001",
        (),
        None,
    )
    assert HassasVeriFiltresi().filter(kayit)
    mesaj = kayit.getMessage()
    assert "secret" not in mesaj
    assert "token=abc" not in mesaj
    assert "TR120006200000000000000001" not in mesaj
    assert "[REDACTED]" in mesaj


def test_cloud_sozlesmesi_tls_rol_ve_access_hedefini_dogrular() -> None:
    ortak = "db.example.neon.tech/kasa?sslmode=require"
    sozlesme = cloud_sozlesmesini_dogrula(
        migration_db_url=f"postgresql+psycopg://akilli_kasa_migration:pw@{ortak}",
        app_db_url=f"postgresql+psycopg://akilli_kasa_app:pw@{ortak}",
        readonly_db_url=f"postgresql+psycopg://akilli_kasa_readonly:pw@{ortak}",
        access_issuer="https://example.cloudflareaccess.com/",
        access_audience="audience",
        access_jwks_url="https://example.cloudflareaccess.com/cdn-cgi/access/certs",
    )
    assert sozlesme.access_issuer == "https://example.cloudflareaccess.com"

    with pytest.raises(CloudSozlesmeHatasi):
        cloud_sozlesmesini_dogrula(
            migration_db_url="postgresql+psycopg://akilli_kasa_migration:pw@127.0.0.1/db",
            app_db_url="postgresql+psycopg://akilli_kasa_app:pw@127.0.0.1/db",
            readonly_db_url="postgresql+psycopg://akilli_kasa_readonly:pw@127.0.0.1/db",
            access_issuer="http://example.cloudflareaccess.com",
            access_audience="",
            access_jwks_url="http://example.cloudflareaccess.com/certs",
        )


def test_cloud_api_access_assertion_olmadan_ve_bilinmeyen_endpointte_reddeder(
    monkeypatch,
) -> None:
    ayarlar = SimpleNamespace(
        calisma_profili="cloud",
        access_jwt_header="Cf-Access-Jwt-Assertion",
        access_issuer="https://example.cloudflareaccess.com",
        access_audience="audience",
        access_jwks_url="https://example.cloudflareaccess.com/certs",
    )
    monkeypatch.setattr(api_guvenlik, "ayarlari_al", lambda: ayarlar)

    def analiz_ozet() -> None:
        pass

    istek = Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/api/v1/analiz/ozet",
            "headers": [],
            "endpoint": analiz_ozet,
        }
    )
    with pytest.raises(HTTPException) as hata:
        api_guvenlik.erisim_zorunlu(istek, MagicMock())
    assert hata.value.status_code == 401

    def matris_disi() -> None:
        pass

    istek.scope["endpoint"] = matris_disi
    with pytest.raises(HTTPException) as hata:
        api_guvenlik.erisim_zorunlu(istek, MagicMock())
    assert hata.value.status_code == 403
