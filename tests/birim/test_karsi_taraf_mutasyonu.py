from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from akilli_kasa.db import hedef_modeller  # noqa: F401
from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.kimlik.models import Kullanici
from akilli_kasa.mutabakat_hedef.models import KarsiTaraf
from akilli_kasa.mutasyon.karsi_taraf import isyeri_olustur, isyerlerini_listele


def test_isyeri_mutasyonu_normalize_karsi_tarafi_yazar_ve_tekrari_reddeder(
    tmp_path: Path,
) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'karsi-taraf.db'}")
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
            result = isyeri_olustur(
                session,
                ad="  Ornek Magaza  ",
                olusturan_kullanici_id=creator.id,
            )
            session.commit()

            assert result["ad"] == "Ornek Magaza"
            assert [row["ad"] for row in isyerlerini_listele(session)] == ["Ornek Magaza"]
            stored = session.scalar(select(KarsiTaraf).where(KarsiTaraf.ad == "Ornek Magaza"))
            assert stored is not None
            assert stored.karsi_taraf_turu == "ISYERI"
            assert stored.olusturan_kullanici_id == creator.id

            with pytest.raises(ValueError, match="zaten mevcut"):
                isyeri_olustur(
                    session,
                    ad="ornek magaza",
                    olusturan_kullanici_id=creator.id,
                )
            with pytest.raises(ValueError, match="bos olamaz"):
                isyeri_olustur(
                    session,
                    ad="   ",
                    olusturan_kullanici_id=creator.id,
                )
    finally:
        engine.dispose()
