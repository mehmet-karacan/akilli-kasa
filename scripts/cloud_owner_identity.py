#!/usr/bin/env python3
"""Cloud staging'de kasa sahibini Access subject'ine auditli ve idempotent baglar."""

from __future__ import annotations

import os
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.orm import Session

from akilli_kasa.db.session import engine_olustur
from akilli_kasa.guvenlik.bootstrap import SahipKimligiGirdisi, sahip_kimligini_bagla
from akilli_kasa.operasyon.cloud import cloud_sozlesmesini_dogrula


def _zorunlu(anahtar: str) -> str:
    deger = os.getenv(anahtar)
    if not deger:
        raise SystemExit(f"Eksik cloud secret/ayar: {anahtar}")
    return deger


def main() -> int:
    sozlesme = cloud_sozlesmesini_dogrula(
        migration_db_url=_zorunlu("AKILLI_KASA_CLOUD_MIGRATION_DB_URL"),
        app_db_url=_zorunlu("AKILLI_KASA_CLOUD_APP_DB_URL"),
        readonly_db_url=_zorunlu("AKILLI_KASA_CLOUD_READONLY_DB_URL"),
        access_issuer=_zorunlu("AKILLI_KASA_ACCESS_ISSUER"),
        access_audience=_zorunlu("AKILLI_KASA_ACCESS_AUDIENCE"),
        access_jwks_url=_zorunlu("AKILLI_KASA_ACCESS_JWKS_URL"),
    )
    engine = engine_olustur(sozlesme.migration_url.render_as_string(hide_password=False))
    try:
        with Session(engine) as session, session.begin():
            sonuc = sahip_kimligini_bagla(
                session,
                SahipKimligiGirdisi(
                    kisi_uuid=UUID(_zorunlu("AKILLI_KASA_OWNER_PERSON_UUID")),
                    kullanici_adi=_zorunlu("AKILLI_KASA_OWNER_USERNAME"),
                    gorunen_ad=_zorunlu("AKILLI_KASA_OWNER_DISPLAY_NAME"),
                    issuer=sozlesme.access_issuer,
                    subject=_zorunlu("AKILLI_KASA_ACCESS_SUBJECT"),
                    audience=sozlesme.access_audience,
                    e_posta=os.getenv("AKILLI_KASA_OWNER_EMAIL"),
                    baglanma_zamani=datetime.now(UTC),
                ),
            )
    finally:
        engine.dispose()
    print(
        "Cloud sahip kimligi tamamlandi: "
        f"kullanici={sonuc['kullanici']}, bag={sonuc['kimlik_bagi']}, "
        f"rol={sonuc['rol']}, denetim={sonuc['denetim']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
