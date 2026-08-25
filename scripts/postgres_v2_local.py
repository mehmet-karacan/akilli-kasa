#!/usr/bin/env python3
"""V2 icin ayri yerel PostgreSQL veritabani ve rollerini kur.

Bu script YIKICI DEGILDIR:
- Var olan veritabanini DROP ETMEZ.
- Legacy veritabanina (`akilli_kasa_runtime_pilot`) DOKUNMAZ.
- Yalniz eksik veritabani/rol/grant'i olusturur; idempotenttir.

Gecis plani: belgeler/V2_GECIS_RESET_VE_GERI_DONUS_PLANI.md bolum 1.2, G1.16-G1.19
"""

from __future__ import annotations

import argparse
import secrets
import sys
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, Connection, make_url

ROOT = Path(__file__).resolve().parents[1]
LEGACY_ENV = ROOT / ".env.postgres.local"
V2_ENV = ROOT / ".env.v2.local"

V2_VERITABANI = "akilli_kasa_v2"
V2_TEST_VERITABANI = "akilli_kasa_v2_contract_test"
V2_MIGRATION_ROLU = "akilli_kasa_v2_migration"
V2_APP_ROLU = "akilli_kasa_v2_app"
V2_READONLY_ROLU = "akilli_kasa_v2_readonly"

#: Bu script asla bu veritabanlarina yazamaz.
KORUNAN_VERITABANLARI = frozenset(
    {"akilli_kasa_runtime_pilot", "akilli_kasa_contract_test", "postgres", "template0", "template1"}
)


def _env_oku(yol: Path) -> dict[str, str]:
    if not yol.is_file():
        raise SystemExit(f"Env dosyasi bulunamadi: {yol}")
    degerler: dict[str, str] = {}
    for ham in yol.read_text(encoding="utf-8").splitlines():
        satir = ham.strip()
        if not satir or satir.startswith("#"):
            continue
        anahtar, ayirac, deger = satir.partition("=")
        if not ayirac or not anahtar:
            raise SystemExit(f"Gecersiz env satiri: {anahtar or '<bos>'}")
        degerler[anahtar] = deger
    return degerler


def _yonetici_url(legacy_env: dict[str, str]) -> URL:
    """Legacy env'deki superuser baglantisindan yonetim URL'si turet."""

    ham = legacy_env.get("AKILLI_KASA_DB_URL")
    if not ham:
        raise SystemExit("AKILLI_KASA_DB_URL bulunamadi")
    return make_url(ham).set(database="postgres")


def _var_mi(baglanti: Connection, sorgu: str, deger: str) -> bool:
    return baglanti.execute(text(sorgu), {"ad": deger}).scalar() is not None


def _sql_metni(deger: str) -> str:
    """SQL metin sabiti olarak guvenli bicimde tirnakla.

    `CREATE ROLE ... PASSWORD` bind parametresi kabul etmez; parola
    literal olarak gomulmek zorundadir.
    """

    if "\x00" in deger:
        raise SystemExit("Parola null bayt iceremez")
    kacisli = deger.replace("'", "''")
    return f"'{kacisli}'"


def _rol_olustur(baglanti: Connection, rol: str, parola: str) -> bool:
    if _var_mi(baglanti, "SELECT 1 FROM pg_roles WHERE rolname = :ad", rol):
        return False
    baglanti.execute(text(f'CREATE ROLE "{rol}" LOGIN PASSWORD {_sql_metni(parola)}'))
    return True


def _veritabani_olustur(baglanti: Connection, ad: str, sahip: str) -> bool:
    if ad in KORUNAN_VERITABANLARI:
        raise SystemExit(f"Korunan veritabani hedeflenemez: {ad}")
    if _var_mi(baglanti, "SELECT 1 FROM pg_database WHERE datname = :ad", ad):
        return False
    baglanti.execute(text(f'CREATE DATABASE "{ad}" OWNER "{sahip}"'))
    return True


def _yetkileri_uygula(yonetici: URL, veritabani: str) -> None:
    """Migration rolu DDL, uygulama rolu yalniz DML alir (G1.16-G1.18)."""

    engine = create_engine(yonetici.set(database=veritabani), isolation_level="AUTOCOMMIT")
    with engine.connect() as baglanti:
        baglanti.execute(text("REVOKE ALL ON SCHEMA public FROM PUBLIC"))
        baglanti.execute(text(f'GRANT ALL ON SCHEMA public TO "{V2_MIGRATION_ROLU}"'))
        baglanti.execute(text(f'GRANT USAGE ON SCHEMA public TO "{V2_APP_ROLU}"'))
        baglanti.execute(text(f'GRANT USAGE ON SCHEMA public TO "{V2_READONLY_ROLU}"'))
        # Uygulama rolu DDL TASIMAZ; yalniz veri islemleri.
        baglanti.execute(
            text(
                f'ALTER DEFAULT PRIVILEGES FOR ROLE "{V2_MIGRATION_ROLU}" IN SCHEMA public '
                f'GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO "{V2_APP_ROLU}"'
            )
        )
        baglanti.execute(
            text(
                f'ALTER DEFAULT PRIVILEGES FOR ROLE "{V2_MIGRATION_ROLU}" IN SCHEMA public '
                f'GRANT SELECT ON TABLES TO "{V2_READONLY_ROLU}"'
            )
        )
        baglanti.execute(
            text(
                f'ALTER DEFAULT PRIVILEGES FOR ROLE "{V2_MIGRATION_ROLU}" IN SCHEMA public '
                f'GRANT USAGE, SELECT ON SEQUENCES TO "{V2_APP_ROLU}"'
            )
        )
    engine.dispose()


def _env_yaz(yol: Path, yonetici: URL, paralolar: dict[str, str]) -> None:
    if yol.exists():
        print(f"{yol.name} zaten var; uzerine yazilmadi.")
        return

    def _url(rol: str, veritabani: str) -> str:
        return yonetici.set(
            username=rol,
            password=paralolar[rol],
            database=veritabani,
        ).render_as_string(hide_password=False)

    satirlar = [
        "# V2 yerel baglanti ayarlari. Bu dosya .gitignore kapsamindadir.",
        f"AKILLI_KASA_V2_DB_URL={_url(V2_APP_ROLU, V2_VERITABANI)}",
        f"AKILLI_KASA_V2_MIGRATION_DB_URL={_url(V2_MIGRATION_ROLU, V2_VERITABANI)}",
        f"AKILLI_KASA_V2_TEST_DB_URL={_url(V2_MIGRATION_ROLU, V2_TEST_VERITABANI)}",
        f"AKILLI_KASA_V2_READONLY_DB_URL={_url(V2_READONLY_ROLU, V2_VERITABANI)}",
        "AKILLI_KASA_V2_HMAC_ANAHTAR_YOLU=",
        "AKILLI_KASA_V2_HMAC_ANAHTAR_SURUMU=1",
        "",
    ]
    yol.write_text("\n".join(satirlar), encoding="utf-8")
    yol.chmod(0o600)
    print(f"{yol.name} olusturuldu (0600).")


def kur(legacy_env_yolu: Path, v2_env_yolu: Path) -> int:
    yonetici = _yonetici_url(_env_oku(legacy_env_yolu))
    paralolar = {
        rol: secrets.token_urlsafe(24) for rol in (V2_MIGRATION_ROLU, V2_APP_ROLU, V2_READONLY_ROLU)
    }

    engine = create_engine(yonetici, isolation_level="AUTOCOMMIT")
    with engine.connect() as baglanti:
        for rol in (V2_MIGRATION_ROLU, V2_APP_ROLU, V2_READONLY_ROLU):
            yeni = _rol_olustur(baglanti, rol, paralolar[rol])
            print(f"rol {rol}: {'olusturuldu' if yeni else 'zaten var'}")
        for veritabani in (V2_VERITABANI, V2_TEST_VERITABANI):
            yeni = _veritabani_olustur(baglanti, veritabani, V2_MIGRATION_ROLU)
            print(f"veritabani {veritabani}: {'olusturuldu' if yeni else 'zaten var'}")
    engine.dispose()

    for veritabani in (V2_VERITABANI, V2_TEST_VERITABANI):
        _yetkileri_uygula(yonetici, veritabani)
        print(f"yetkiler uygulandi: {veritabani}")

    _env_yaz(v2_env_yolu, yonetici, paralolar)
    return 0


def main(argv: list[str] | None = None) -> int:
    ayristirici = argparse.ArgumentParser(description=__doc__)
    ayristirici.add_argument("--legacy-env", type=Path, default=LEGACY_ENV)
    ayristirici.add_argument("--v2-env", type=Path, default=V2_ENV)
    secenekler = ayristirici.parse_args(argv)
    return kur(secenekler.legacy_env, secenekler.v2_env)


if __name__ == "__main__":
    sys.exit(main())
