from dataclasses import dataclass
from urllib.parse import urlparse

from sqlalchemy.engine import URL, make_url


class CloudSozlesmeHatasi(ValueError):
    """Cloud baglanti veya Access ayari guvenli sozlesmeye uymadiginda uretilir."""


@dataclass(frozen=True)
class CloudSozlesmesi:
    migration_url: URL
    app_url: URL
    readonly_url: URL
    access_issuer: str
    access_audience: str
    access_jwks_url: str


def _postgres_url(deger: str, *, beklenen_kullanici: str) -> URL:
    url = make_url(deger)
    if url.get_backend_name() != "postgresql":
        raise CloudSozlesmeHatasi("Cloud veritabani PostgreSQL olmali")
    if url.username != beklenen_kullanici or not url.password or not url.host or not url.database:
        raise CloudSozlesmeHatasi("Cloud rol URL kimligi eksik veya uyumsuz")
    if url.host.casefold() in {"localhost", "127.0.0.1", "::1"}:
        raise CloudSozlesmeHatasi("Cloud prova yerel PostgreSQL adresiyle calistirilamaz")
    sslmode = url.query.get("sslmode")
    if sslmode not in {"require", "verify-full"}:
        raise CloudSozlesmeHatasi("Cloud PostgreSQL TLS zorunlu olmali")
    return url


def cloud_sozlesmesini_dogrula(
    *,
    migration_db_url: str,
    app_db_url: str,
    readonly_db_url: str,
    access_issuer: str,
    access_audience: str,
    access_jwks_url: str,
) -> CloudSozlesmesi:
    migration = _postgres_url(migration_db_url, beklenen_kullanici="akilli_kasa_migration")
    app = _postgres_url(app_db_url, beklenen_kullanici="akilli_kasa_app")
    readonly = _postgres_url(readonly_db_url, beklenen_kullanici="akilli_kasa_readonly")
    baglanti_hedefleri = {(url.host, url.port, url.database) for url in (migration, app, readonly)}
    if len(baglanti_hedefleri) != 1:
        raise CloudSozlesmeHatasi("Cloud rol URL'leri ayni veritabanini gostermeli")

    issuer = access_issuer.rstrip("/")
    issuer_url = urlparse(issuer)
    jwks_url = urlparse(access_jwks_url)
    if (
        issuer_url.scheme != "https"
        or not issuer_url.hostname
        or jwks_url.scheme != "https"
        or jwks_url.hostname != issuer_url.hostname
        or not access_audience.strip()
    ):
        raise CloudSozlesmeHatasi("Access issuer, audience veya JWKS sozlesmesi gecersiz")
    return CloudSozlesmesi(
        migration_url=migration,
        app_url=app,
        readonly_url=readonly,
        access_issuer=issuer,
        access_audience=access_audience,
        access_jwks_url=access_jwks_url,
    )
