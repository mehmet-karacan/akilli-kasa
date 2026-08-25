#!/usr/bin/env python3
"""PostgreSQL migration/app/readonly rollerini en az yetkiyle kur ve dogrula."""

from __future__ import annotations

import argparse
import os
from dataclasses import dataclass
from typing import Any

import psycopg
from psycopg import sql
from sqlalchemy.engine import URL, make_url

APP_INSERT_TABLES = (
    "banka_hesabi",
    "denetim_olayi",
    "finansal_urun",
    "finansal_urun_sahibi",
    "islem",
    "islem_ayagi",
    "islem_karsi_tarafi",
    "islem_kategori_atamasi",
    "islem_kaynagi",
    "karsi_taraf",
    "kategori_tanimi",
    "kaynak_dosya",
    "kaynak_isleme",
    "kaynak_kayit",
    "kisi_borc_degerleme_goruntusu",
    "kisi_borc_iliskisi",
    "kisi_borc_kullandirimi",
    "kisi_borc_odeme_olayi",
    "mutabakat_karari",
    "plan_kalemi",
)
APP_UPDATE_TABLES = ("kaynak_dosya", "kaynak_isleme", "kisi_borc_iliskisi")


@dataclass(frozen=True)
class RolBaglantisi:
    rol: str
    parola: str
    db: str


def _tek_satir(cursor: psycopg.Cursor[tuple[Any, ...]]) -> tuple[Any, ...]:
    satir = cursor.fetchone()
    if satir is None:
        raise SystemExit("PostgreSQL rol sorgusu sonuc dondurmedi")
    return satir


def _url(anahtar: str) -> URL:
    deger = os.getenv(anahtar)
    if not deger:
        raise SystemExit(f"Eksik ortam degiskeni: {anahtar}")
    sonuc = make_url(deger)
    if sonuc.get_backend_name() != "postgresql" or not sonuc.username or not sonuc.database:
        raise SystemExit(f"Gecersiz PostgreSQL URL profili: {anahtar}")
    return sonuc


def _baglan(
    url: URL, *, kullanici: str | None = None, parola: str | None = None
) -> psycopg.Connection[tuple[Any, ...]]:
    sslmode = url.query.get("sslmode", "prefer")
    if isinstance(sslmode, tuple):
        sslmode = sslmode[0]
    return psycopg.connect(
        host=url.host,
        port=url.port,
        dbname=url.database,
        user=kullanici or url.username,
        password=parola if parola is not None else url.password,
        sslmode=sslmode,
        autocommit=True,
    )


def _rolleri_oku() -> tuple[URL, tuple[RolBaglantisi, ...]]:
    admin = _url("AKILLI_KASA_DB_URL")
    assert admin.database is not None
    roller: list[RolBaglantisi] = []
    for anahtar, beklenen in (
        ("AKILLI_KASA_MIGRATION_DB_URL", "akilli_kasa_migration"),
        ("AKILLI_KASA_APP_DB_URL", "akilli_kasa_app"),
        ("AKILLI_KASA_READONLY_DB_URL", "akilli_kasa_readonly"),
    ):
        url = _url(anahtar)
        if url.username != beklenen or url.database != admin.database or not url.password:
            raise SystemExit(f"Rol URL sozlesmesi gecersiz: {anahtar}")
        assert url.database is not None
        roller.append(RolBaglantisi(url.username, url.password, url.database))
    return admin, tuple(roller)


def _rolu_kur(cursor: psycopg.Cursor[tuple[Any, ...]], rol: RolBaglantisi) -> None:
    cursor.execute("SELECT EXISTS(SELECT 1 FROM pg_roles WHERE rolname=%s)", (rol.rol,))
    varsa = _tek_satir(cursor)[0]
    if not varsa:
        cursor.execute(
            sql.SQL(
                "CREATE ROLE {} LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT"
            ).format(sql.Identifier(rol.rol), sql.Literal(rol.parola))
        )
    else:
        cursor.execute(
            sql.SQL(
                "ALTER ROLE {} WITH LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT"
            ).format(sql.Identifier(rol.rol), sql.Literal(rol.parola))
        )


def provision() -> None:
    admin, roller = _rolleri_oku()
    migration, app, readonly = roller
    with _baglan(admin) as connection, connection.cursor() as cursor:
        for rol in roller:
            _rolu_kur(cursor, rol)
            cursor.execute(
                sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                    sql.Identifier(rol.db), sql.Identifier(rol.rol)
                )
            )
        cursor.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        cursor.execute(
            sql.SQL("GRANT USAGE, CREATE ON SCHEMA public TO {}").format(
                sql.Identifier(migration.rol)
            )
        )
        for rol in (app, readonly):
            cursor.execute(
                sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(sql.Identifier(rol.rol))
            )
        cursor.execute(
            sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA public TO {}").format(
                sql.Identifier(app.rol)
            )
        )
        cursor.execute(
            sql.SQL("REVOKE INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public FROM {}").format(
                sql.Identifier(app.rol)
            )
        )
        cursor.execute(
            sql.SQL("REVOKE USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public FROM {}").format(
                sql.Identifier(app.rol)
            )
        )
        for table_name in APP_INSERT_TABLES:
            cursor.execute(
                sql.SQL("GRANT INSERT ON TABLE {} TO {}").format(
                    sql.Identifier(table_name), sql.Identifier(app.rol)
                )
            )
            cursor.execute("SELECT pg_get_serial_sequence(%s, 'id')", (f"public.{table_name}",))
            sequence_name = _tek_satir(cursor)[0]
            if sequence_name:
                schema_name, bare_sequence_name = sequence_name.split(".", maxsplit=1)
                cursor.execute(
                    sql.SQL("GRANT USAGE, SELECT ON SEQUENCE {} TO {}").format(
                        sql.Identifier(schema_name, bare_sequence_name), sql.Identifier(app.rol)
                    )
                )
        for table_name in APP_UPDATE_TABLES:
            cursor.execute(
                sql.SQL("GRANT UPDATE ON TABLE {} TO {}").format(
                    sql.Identifier(table_name), sql.Identifier(app.rol)
                )
            )
        cursor.execute(
            sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA public TO {}").format(
                sql.Identifier(readonly.rol)
            )
        )
        salt_okunur = (
            "denetim_olayi",
            "kredi_durum_goruntusu",
            "hesap_bakiye_goruntusu",
            "borc_goruntusu",
            "borc_goruntusu_kalemi",
            "borc_goruntusu_kaynagi",
        )
        for tablo in salt_okunur:
            cursor.execute(
                sql.SQL("REVOKE UPDATE, DELETE ON TABLE {} FROM {}").format(
                    sql.Identifier(tablo), sql.Identifier(app.rol)
                )
            )


def verify() -> None:
    admin, roller = _rolleri_oku()
    migration, app, readonly = roller
    for rol in roller:
        with _baglan(admin, kullanici=rol.rol, parola=rol.parola) as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT current_user")
                if _tek_satir(cursor)[0] != rol.rol:
                    raise SystemExit(f"Rol dogrudan login olamiyor: {rol.rol}")
    with _baglan(admin) as connection, connection.cursor() as cursor:
        for rol in roller:
            cursor.execute(
                "SELECT rolsuper, rolcreatedb, rolcreaterole FROM pg_roles WHERE rolname=%s",
                (rol.rol,),
            )
            if _tek_satir(cursor) != (False, False, False):
                raise SystemExit(f"Rol yuksek yetkili: {rol.rol}")
        kontroller = (
            ("migration_schema_create", migration.rol, "CREATE", True),
            ("app_schema_create", app.rol, "CREATE", False),
            ("readonly_schema_create", readonly.rol, "CREATE", False),
        )
        for ad, rol_adi, yetki, beklenen in kontroller:
            cursor.execute("SELECT has_schema_privilege(%s, 'public', %s)", (rol_adi, yetki))
            if _tek_satir(cursor)[0] is not beklenen:
                raise SystemExit(f"Rol kontrati basarisiz: {ad}")
        for tablo in ("denetim_olayi", "borc_goruntusu"):
            for yetki in ("UPDATE", "DELETE"):
                cursor.execute("SELECT has_table_privilege(%s, %s, %s)", (app.rol, tablo, yetki))
                if _tek_satir(cursor)[0]:
                    raise SystemExit(f"App append-only yetkisi hatali: {tablo}/{yetki}")
        for tablo in ("kisi", "kullanici", "rol", "yetki", "rol_yetki", "kullanici_rol"):
            for yetki in ("INSERT", "UPDATE", "DELETE"):
                cursor.execute("SELECT has_table_privilege(%s, %s, %s)", (app.rol, tablo, yetki))
                if _tek_satir(cursor)[0]:
                    raise SystemExit(f"App kimlik/yetki yazabiliyor: {tablo}/{yetki}")
        for tablo in APP_INSERT_TABLES:
            cursor.execute("SELECT has_table_privilege(%s, %s, 'INSERT')", (app.rol, tablo))
            if not _tek_satir(cursor)[0]:
                raise SystemExit(f"App gerekli INSERT yetkisine sahip degil: {tablo}")
        for tablo in APP_UPDATE_TABLES:
            cursor.execute("SELECT has_table_privilege(%s, %s, 'UPDATE')", (app.rol, tablo))
            if not _tek_satir(cursor)[0]:
                raise SystemExit(f"App gerekli UPDATE yetkisine sahip degil: {tablo}")
        cursor.execute("SELECT has_table_privilege(%s, 'islem', 'SELECT')", (readonly.rol,))
        if not _tek_satir(cursor)[0]:
            raise SystemExit("Readonly rol SELECT yetkisine sahip degil")
        cursor.execute("SELECT has_table_privilege(%s, 'islem', 'INSERT')", (readonly.rol,))
        if _tek_satir(cursor)[0]:
            raise SystemExit("Readonly rol yazma yetkisine sahip")
    print("PostgreSQL rol kontrati basarili: migration/app/readonly")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("provision", "verify", "provision-and-verify"))
    args = parser.parse_args()
    if args.command in {"provision", "provision-and-verify"}:
        provision()
    if args.command in {"verify", "provision-and-verify"}:
        verify()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
