"""Yerel PostgreSQL pilotunun legacy SQLite rapor semantigiyle golge okuma testi."""

import os
from collections import Counter
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from akilli_kasa.analiz.service import (
    banka_dosyalari,
    borc_ozeti,
    bordro_ozeti,
    dashboard_ozeti,
    finansal_urun_katalogu,
    hesap_ozeti,
    kategori_ozeti,
    son_hareketler,
)
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.domain.models import Islem

APP_DB_URL = os.getenv("AKILLI_KASA_APP_DB_URL")
SQLITE_SOURCE_URL = os.getenv("AKILLI_KASA_SQLITE_SOURCE_URL")
pytestmark = pytest.mark.skipif(
    not APP_DB_URL or not SQLITE_SOURCE_URL,
    reason="Yerel PostgreSQL pilot ve SQLite kaynak URL'leriyle golge okuma etkinlestirilmedi",
)


def _utc_iso(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat()


def _normallestirilmis_borc_ozeti(ozet: dict) -> dict:
    return {
        **ozet,
        "kalemler": [
            {**kalem, "durum_tarihi": _utc_iso(kalem["durum_tarihi"])} for kalem in ozet["kalemler"]
        ],
    }


def _tasinabilir_hesap_ozeti(ozet: list[dict]) -> list[dict]:
    return [
        {anahtar: deger for anahtar, deger in satir.items() if anahtar != "id"} for satir in ozet
    ]


def _tasinabilir_payload(ozet: dict) -> dict:
    def temizle(deger):
        if isinstance(deger, dict):
            return {
                anahtar: temizle(alt_deger)
                for anahtar, alt_deger in deger.items()
                if anahtar != "id" and not anahtar.endswith("_id")
            }
        if isinstance(deger, list):
            return [temizle(alt_deger) for alt_deger in deger]
        if isinstance(deger, (datetime, date)):
            return deger.date().isoformat() if isinstance(deger, datetime) else deger.isoformat()
        return deger

    return temizle(ozet)


def _hareket_imzalari(session: Session, rows: list[dict]) -> Counter[tuple[object, ...]]:
    uuid_by_id = dict(session.execute(select(Islem.id, Islem.uuid)).tuples().all())
    return Counter(
        (
            str(uuid_by_id[row["islem_id"]]),
            _utc_iso(row["islem_zamani"]),
            row["islem_turu"],
            row["yon"],
            Decimal(row["tutar"]),
            row["para_birimi"],
            row["aciklama"],
            row["kategori"],
        )
        for row in rows
    )


def test_postgresql_pilot_kategori_ve_hareket_semantigi_sqlite_ile_esit() -> None:
    assert APP_DB_URL is not None
    assert SQLITE_SOURCE_URL is not None
    source_engine = engine_olustur(SQLITE_SOURCE_URL)
    target_engine = engine_olustur(APP_DB_URL)
    try:
        with Session(source_engine) as source, Session(target_engine) as target:
            assert finansal_urun_katalogu(target) == finansal_urun_katalogu(source)

            hedef_borc = _normallestirilmis_borc_ozeti(borc_ozeti(target))
            kaynak_borc = _normallestirilmis_borc_ozeti(borc_ozeti(source))
            assert hedef_borc == kaynak_borc

            assert bordro_ozeti(target, 2026) == bordro_ozeti(source, 2026)
            for ay in range(1, 13):
                if bordro_ozeti(source, 2026, ay)["bordrolar"]:
                    assert bordro_ozeti(target, 2026, ay) == bordro_ozeti(source, 2026, ay)

            assert _tasinabilir_hesap_ozeti(hesap_ozeti(target, 2026)) == (
                _tasinabilir_hesap_ozeti(hesap_ozeti(source, 2026))
            )
            for ay in range(1, 13):
                assert _tasinabilir_hesap_ozeti(hesap_ozeti(target, 2026, ay)) == (
                    _tasinabilir_hesap_ozeti(hesap_ozeti(source, 2026, ay))
                )

            assert _tasinabilir_payload(banka_dosyalari(target, 2026)) == (
                _tasinabilir_payload(banka_dosyalari(source, 2026))
            )
            for ay in range(1, 13):
                assert _tasinabilir_payload(banka_dosyalari(target, 2026, ay)) == (
                    _tasinabilir_payload(banka_dosyalari(source, 2026, ay))
                )

            # kisi_borclari artik Kisisel Borclar ekranindan dogrudan PostgreSQL'e
            # yaziliyor; SQLite'a geri ETL edilmiyor, bu yuzden karsilastirma disi
            # birakilir (bkz. src/akilli_kasa/mutasyon/kisi_borcu.py).
            hedef_dashboard = _tasinabilir_payload(dashboard_ozeti(target, yil=2026))
            kaynak_dashboard = _tasinabilir_payload(dashboard_ozeti(source, yil=2026))
            hedef_dashboard.pop("kisi_borclari", None)
            kaynak_dashboard.pop("kisi_borclari", None)
            assert hedef_dashboard == kaynak_dashboard

            for tur in ("GIDER", "GELIR"):
                assert kategori_ozeti(target, tur, 2026) == kategori_ozeti(source, tur, 2026)

            filtreler: list[tuple[str | None, str | None]] = [
                (None, None),
                ("GELIR", None),
                ("GIDER", None),
                ("IADE", None),
                ("TRANSFER", None),
            ]
            kategori_adlari = {
                row["kategori"]
                for tur in ("GIDER", "GELIR")
                for row in kategori_ozeti(source, tur, 2026)
                if row["kategori"] != "İade düşümü"
            }
            filtreler.extend((None, kategori) for kategori in sorted(kategori_adlari))

            for tur, kategori in filtreler:
                source_rows = son_hareketler(
                    source, limit=2000, yil=2026, tur=tur, kategori=kategori
                )
                target_rows = son_hareketler(
                    target, limit=2000, yil=2026, tur=tur, kategori=kategori
                )
                assert _hareket_imzalari(target, target_rows) == _hareket_imzalari(
                    source, source_rows
                )
                assert all(row["hesap"] != "Hesap bilgisi yok" for row in target_rows)
                assert all(row.get("karsi_hesap") != "Hesap bilgisi yok" for row in target_rows)
    finally:
        source_engine.dispose()
        target_engine.dispose()
