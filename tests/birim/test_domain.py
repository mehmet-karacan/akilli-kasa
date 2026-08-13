from datetime import UTC, datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.domain.models import Hesap, Islem, IslemTuru, KaynakDosya
from akilli_kasa.domain.services import IslemGirdisi, kategori_parent_dogrula


def test_transfer_hesaplari_farkli_olmali() -> None:
    with pytest.raises(ValidationError):
        IslemGirdisi(
            tur=IslemTuru.TRANSFER, tutar=Decimal("10.00"), kaynak_hesap_id=1, hedef_hesap_id=1
        )


def test_kategori_dongusu_reddedilir() -> None:
    with pytest.raises(ValueError):
        kategori_parent_dogrula(4, 5, {2, 4})


def test_decimal_round_trip_ve_unique_hash(tmp_path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'domain.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        hesap = Hesap(ad="Ornek", tur="banka", para_birimi="TRY")
        session.add(hesap)
        session.flush()
        islem = Islem(
            tur="GIDER",
            islem_zamani=datetime.now(UTC),
            tutar=Decimal("12.34"),
            para_birimi="TRY",
            aciklama="Sentetik",
            kaynak_hesap_id=hesap.id,
        )
        session.add(islem)
        session.commit()
        assert session.get(Islem, islem.id).tutar == Decimal("12.34")
        session.add_all(
            [
                KaynakDosya(
                    sha256="a" * 64,
                    orijinal_ad="a",
                    saklanan_yol="a",
                    kaynak_turu="test",
                    boyut_bayt=1,
                ),
                KaynakDosya(
                    sha256="a" * 64,
                    orijinal_ad="b",
                    saklanan_yol="b",
                    kaynak_turu="test",
                    boyut_bayt=1,
                ),
            ]
        )
        with pytest.raises(IntegrityError):
            session.commit()
