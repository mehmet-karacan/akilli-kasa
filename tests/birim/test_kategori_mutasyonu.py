from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from akilli_kasa.db import hedef_modeller  # noqa: F401
from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.kimlik.models import Kullanici
from akilli_kasa.mutabakat_hedef.models import KategoriTanimi
from akilli_kasa.mutasyon.kategori import kategori_olustur, kategorileri_listele


def test_kategori_mutasyonu_normalize_katalogu_yazar_ve_tekrari_reddeder(
    tmp_path: Path,
) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'kategori.db'}")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as session:
            creator = Kullanici(
                id=100,
                kullanici_adi="local-owner",
                gorunen_ad="Yerel Kasa Sahibi",
                kullanici_turu="SISTEM",
                durum="AKTIF",
                olusturan_kullanici_id=100,
            )
            session.add(creator)
            session.flush()

            first = kategori_olustur(
                session,
                ad="  Evcil Hayvan  ",
                tur="gider",
                olusturan_kullanici_id=creator.id,
            )
            second = kategori_olustur(
                session,
                ad="Ek Gelir",
                tur="gelir",
                olusturan_kullanici_id=creator.id,
            )
            session.commit()

            assert first["ad"] == "Evcil Hayvan"
            assert first["tur"] == "GIDER"
            assert second["tur"] == "GELIR"
            assert {row["ad"] for row in kategorileri_listele(session)} == {
                "Evcil Hayvan",
                "Ek Gelir",
            }
            stored = session.scalar(
                select(KategoriTanimi).where(KategoriTanimi.ad == "Evcil Hayvan")
            )
            assert stored is not None
            assert stored.kategori_kodu == "OZEL_GIDER_EVCIL_HAYVAN"
            assert stored.olusturan_kullanici_id == creator.id

            with pytest.raises(ValueError, match="zaten mevcut"):
                kategori_olustur(
                    session,
                    ad="evcil hayvan",
                    tur="GIDER",
                    olusturan_kullanici_id=creator.id,
                )
            with pytest.raises(ValueError, match="bos olamaz"):
                kategori_olustur(
                    session,
                    ad="   ",
                    tur="GIDER",
                    olusturan_kullanici_id=creator.id,
                )
            with pytest.raises(ValueError, match="gecersiz"):
                kategori_olustur(
                    session,
                    ad="Ornek",
                    tur="BILINMEYEN",
                    olusturan_kullanici_id=creator.id,
                )
            collision = kategori_olustur(
                session,
                ad="Ek-Gelir",
                tur="GELIR",
                olusturan_kullanici_id=creator.id,
            )
            collision_row = session.get(KategoriTanimi, collision["id"])
            assert collision_row is not None
            assert collision_row.kategori_kodu == "OZEL_GELIR_EK_GELIR_2"
    finally:
        engine.dispose()
