#!/usr/bin/env python3
"""Gercek cloud PostgreSQL'i secret yazmadan TLS, sema ve rol acisindan denetler."""

from __future__ import annotations

import os
from typing import Any

import psycopg
from sqlalchemy.engine import URL

from akilli_kasa.operasyon.cloud import CloudSozlesmesi, cloud_sozlesmesini_dogrula

EXPECTED_HEAD = "e2f4a6b8c901"


def _zorunlu(anahtar: str) -> str:
    deger = os.getenv(anahtar)
    if not deger:
        raise SystemExit(f"Eksik cloud secret/ayar: {anahtar}")
    return deger


def _baglan(url: URL) -> psycopg.Connection[tuple[Any, ...]]:
    return psycopg.connect(
        host=url.host,
        port=url.port,
        dbname=url.database,
        user=url.username,
        password=url.password,
        sslmode="require",
        connect_timeout=10,
        autocommit=True,
    )


def _tek(cursor: psycopg.Cursor[tuple[Any, ...]]) -> tuple[Any, ...]:
    satir = cursor.fetchone()
    if satir is None:
        raise SystemExit("Cloud prova sorgusu sonuc dondurmedi")
    return satir


def _sozlesme() -> CloudSozlesmesi:
    return cloud_sozlesmesini_dogrula(
        migration_db_url=_zorunlu("AKILLI_KASA_CLOUD_MIGRATION_DB_URL"),
        app_db_url=_zorunlu("AKILLI_KASA_CLOUD_APP_DB_URL"),
        readonly_db_url=_zorunlu("AKILLI_KASA_CLOUD_READONLY_DB_URL"),
        access_issuer=_zorunlu("AKILLI_KASA_ACCESS_ISSUER"),
        access_audience=_zorunlu("AKILLI_KASA_ACCESS_AUDIENCE"),
        access_jwks_url=_zorunlu("AKILLI_KASA_ACCESS_JWKS_URL"),
    )


def main() -> int:
    sozlesme = _sozlesme()
    for ad, url in (
        ("migration", sozlesme.migration_url),
        ("app", sozlesme.app_url),
        ("readonly", sozlesme.readonly_url),
    ):
        with _baglan(url) as connection, connection.cursor() as cursor:
            cursor.execute(
                "SELECT current_user, COALESCE((SELECT ssl FROM pg_stat_ssl "
                "WHERE pid=pg_backend_pid()), false)"
            )
            kullanici, tls = _tek(cursor)
            if kullanici != url.username or not tls:
                raise SystemExit(f"Cloud {ad} rol/TLS kontrati basarisiz")
            cursor.execute("SELECT version_num FROM alembic_version")
            if _tek(cursor)[0] != EXPECTED_HEAD:
                raise SystemExit(f"Cloud {ad} migration head uyusmuyor")

    with _baglan(sozlesme.app_url) as connection, connection.cursor() as cursor:
        cursor.execute("SELECT has_schema_privilege(current_user, 'public', 'CREATE')")
        if _tek(cursor)[0]:
            raise SystemExit("Cloud app rolu DDL yapabiliyor")
        cursor.execute("SELECT has_table_privilege(current_user, 'denetim_olayi', 'UPDATE')")
        if _tek(cursor)[0]:
            raise SystemExit("Cloud app rolu denetim kaydini guncelleyebiliyor")
    with _baglan(sozlesme.readonly_url) as connection, connection.cursor() as cursor:
        cursor.execute("SELECT has_table_privilege(current_user, 'islem', 'SELECT')")
        if not _tek(cursor)[0]:
            raise SystemExit("Cloud readonly rolu okuyamiyor")
        cursor.execute("SELECT has_table_privilege(current_user, 'islem', 'INSERT')")
        if _tek(cursor)[0]:
            raise SystemExit("Cloud readonly rolu yazabiliyor")
    print("Cloud PostgreSQL prova kontrati basarili: TLS/head/roller/Access ayarlari")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
