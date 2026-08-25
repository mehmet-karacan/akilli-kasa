#!/usr/bin/env python3
"""V2 yedeginin RESTORE EDILEBILIRLIGINI kanitla (gecis plani G0).

Kabul kriteri: "Yedek aldim" yeterli DEGILDIR; restore edilebildigi
kanitlanmis yedek gereklidir. Test edilmemis yedek, yedek sayilmaz.

Akis:
    1. V2 veritabaninin custom-format dump'i alinir.
    2. Ayri ve gecici bir restore veritabani olusturulur.
    3. Dump bu gecici veritabanina geri yuklenir.
    4. Tablo, tetikleyici ve katalog satir sayilari KARSILASTIRILIR.
    5. Gecici veritabani dusurulur.

Kaynak V2 veritabanina ve legacy veritabanina HICBIR YAZMA yapilmaz.
`pg_dump`/`pg_restore` yerelde bulunmadigi icin PostgreSQL container'i
uzerinden calistirilir.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import uuid
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url

from akilli_kasa.v2 import metadata  # noqa: F401
from akilli_kasa.v2.seed import beklenen_satir_sayilari
from akilli_kasa.v2.yapilandirma import v2_ayarlarini_al

VARSAYILAN_CONTAINER = "akilli-kasa-postgres"
LEGACY_ENV = Path(__file__).resolve().parents[1] / ".env.postgres.local"
DUMP_YOLU = "/tmp/akilli_kasa_v2_dogrulama.dump"

#: Bu script asla bu veritabanlarina yazamaz veya bunlari dusuremez.
KORUNAN_VERITABANLARI = frozenset(
    {
        "akilli_kasa_runtime_pilot",
        "akilli_kasa_contract_test",
        "akilli_kasa_v2",
        "postgres",
        "template0",
        "template1",
    }
)


def _yonetici_url(yol: Path) -> URL:
    """Gecici veritabani yasam dongusu icin superuser baglantisini cozumle.

    V2 migration rolu bilerek CREATEDB TASIMAZ (G1.16); gecici restore
    veritabanini olusturup dusurmek bir operator islemidir.
    """

    if not yol.is_file():
        raise SystemExit(f"Yonetici baglantisi icin env dosyasi bulunamadi: {yol}")
    for ham in yol.read_text(encoding="utf-8").splitlines():
        satir = ham.strip()
        if satir.startswith("AKILLI_KASA_DB_URL="):
            return make_url(satir.split("=", 1)[1])
    raise SystemExit("AKILLI_KASA_DB_URL bulunamadi")


def _container_calistir(container: str, komut: list[str], parola: str) -> None:
    sonuc = subprocess.run(
        ["docker", "exec", "-e", f"PGPASSWORD={parola}", container, *komut],
        capture_output=True,
        text=True,
        check=False,
    )
    if sonuc.returncode != 0:
        ozet = (sonuc.stderr or sonuc.stdout).strip().splitlines()
        raise SystemExit(f"Komut basarisiz ({komut[0]}): {ozet[-1] if ozet else '?'}")


def _olcumler(url: URL) -> dict[str, int]:
    """Bir veritabaninin sema ve katalog olcumlerini dondur."""

    engine = create_engine(url)
    try:
        with engine.connect() as baglanti:
            olcum = {
                "tablo": baglanti.execute(
                    text(
                        "SELECT count(*) FROM information_schema.tables "
                        "WHERE table_schema = 'public' AND table_type = 'BASE TABLE'"
                    )
                ).scalar_one(),
                "tetikleyici": baglanti.execute(
                    text("SELECT count(*) FROM pg_trigger WHERE NOT tgisinternal")
                ).scalar_one(),
                "check_kisiti": baglanti.execute(
                    text(
                        "SELECT count(*) FROM information_schema.table_constraints "
                        "WHERE constraint_schema = 'public' AND constraint_type = 'CHECK' "
                        "AND constraint_name LIKE 'ck_%'"
                    )
                ).scalar_one(),
                "foreign_key": baglanti.execute(
                    text(
                        "SELECT count(*) FROM information_schema.table_constraints "
                        "WHERE constraint_schema = 'public' AND constraint_type = 'FOREIGN KEY'"
                    )
                ).scalar_one(),
            }
            for katalog in sorted(beklenen_satir_sayilari()):
                olcum[f"katalog:{katalog}"] = baglanti.execute(
                    text(f"SELECT count(*) FROM {katalog}")  # noqa: S608 - sabit katalog adi
                ).scalar_one()
        return olcum
    finally:
        engine.dispose()


def dogrula(container: str, kaynak_url: URL, yonetici_url: URL) -> int:
    parola = kaynak_url.password or ""
    kullanici = kaynak_url.username or ""
    kaynak_db = kaynak_url.database or ""
    if not kaynak_db:
        raise SystemExit("Kaynak veritabani adi cozulemedi")

    yonetici_parola = yonetici_url.password or ""
    yonetici_kullanici = yonetici_url.username or ""

    restore_db = f"akilli_kasa_v2_restore_{uuid.uuid4().hex[:10]}"
    if restore_db in KORUNAN_VERITABANLARI:  # pragma: no cover - uuid cakismasi
        raise SystemExit("Gecici veritabani adi korunan listeyle cakisti")

    print(f"1. Dump aliniyor: {kaynak_db}")
    _container_calistir(
        container,
        ["pg_dump", "-U", kullanici, "-d", kaynak_db, "-Fc", "-f", DUMP_YOLU],
        parola,
    )

    print(f"2. Gecici restore veritabani olusturuluyor: {restore_db}")
    _container_calistir(
        container,
        ["createdb", "-U", yonetici_kullanici, "-O", kullanici, restore_db],
        yonetici_parola,
    )

    try:
        print("3. Dump geri yukleniyor")
        _container_calistir(
            container,
            ["pg_restore", "-U", kullanici, "-d", restore_db, "--no-owner", DUMP_YOLU],
            parola,
        )

        print("4. Olcumler karsilastiriliyor")
        kaynak = _olcumler(kaynak_url)
        geri = _olcumler(kaynak_url.set(database=restore_db))

        hatali = False
        for anahtar in sorted(kaynak):
            beklenen, gercek = kaynak[anahtar], geri.get(anahtar, -1)
            durum = "OK" if beklenen == gercek else "FARK"
            if beklenen != gercek:
                hatali = True
            print(f"   {anahtar}: kaynak={beklenen} restore={gercek} {durum}")

        print()
        if hatali:
            print("SONUC: RESTORE DOGRULANAMADI - fark var.")
            return 1
        print("SONUC: Yedek restore edilebilir; olcumler birebir esitlendi.")
        return 0
    finally:
        print(f"5. Gecici veritabani dusuruluyor: {restore_db}")
        _container_calistir(
            container, ["dropdb", "-U", yonetici_kullanici, restore_db], yonetici_parola
        )
        _container_calistir(container, ["rm", "-f", DUMP_YOLU], parola)


def main(argv: list[str] | None = None) -> int:
    ayristirici = argparse.ArgumentParser(description=__doc__)
    ayristirici.add_argument("--container", default=VARSAYILAN_CONTAINER)
    ayristirici.add_argument("--db-url", default=None)
    ayristirici.add_argument("--admin-env", type=Path, default=LEGACY_ENV)
    secenekler = ayristirici.parse_args(argv)
    db_url = secenekler.db_url or v2_ayarlarini_al().migration_baglantisi()
    return dogrula(secenekler.container, make_url(db_url), _yonetici_url(secenekler.admin_env))


if __name__ == "__main__":
    sys.exit(main())
