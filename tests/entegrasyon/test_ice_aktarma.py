import zipfile

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.domain.models import KaynakKayit
from akilli_kasa.ice_aktarma.service import IceAktarmaServisi


def test_idempotent_ve_atomik_import(tmp_path) -> None:
    yol = tmp_path / "sentetik.zip"
    with zipfile.ZipFile(yol, "w") as z:
        z.writestr("chat.txt", "14.08.2026, 09:10 - Kisi A: Ornek Market 10 TL")
    engine = engine_olustur(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        servis = IceAktarmaServisi(session)
        _, ilk = servis.ice_aktar(yol)
        _, ikinci = servis.ice_aktar(yol)
        assert ilk is True and ikinci is False
        assert session.scalar(select(func.count()).select_from(KaynakKayit)) == 1


def test_bilinmeyen_tur_kayit_birakmaz(tmp_path) -> None:
    yol = tmp_path / "bilinmeyen.bin"
    yol.write_bytes(b"sentetik")
    engine = engine_olustur(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session, pytest.raises(ValueError):
        IceAktarmaServisi(session).ice_aktar(yol)
        assert session.scalar(select(func.count()).select_from(KaynakKayit)) == 0
