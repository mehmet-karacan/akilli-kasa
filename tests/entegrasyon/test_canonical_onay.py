from datetime import datetime
from decimal import Decimal

import pytest
from sqlalchemy.orm import Session

from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.domain.canonical import kaynaktan_islem_olustur
from akilli_kasa.domain.models import Hesap, KaynakDosya, KaynakKayit


def test_kaynaktan_bir_kez_islem_olusturulur(tmp_path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'c.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        dosya = KaynakDosya(
            sha256="c" * 64, orijinal_ad="x", saklanan_yol="x", kaynak_turu="metin", boyut_bayt=1
        )
        hesap = Hesap(ad="Sentetik", tur="banka")
        s.add_all([dosya, hesap])
        s.flush()
        kaynak = KaynakKayit(
            kaynak_dosya_id=dosya.id,
            sira_no=1,
            ham_metin="Sentetik",
            ham_veri={},
            tutar=Decimal("15.25"),
            aciklama="Sentetik",
            kayit_turu="METIN",
        )
        s.add(kaynak)
        s.commit()
        islem = kaynaktan_islem_olustur(
            s, kaynak, "GIDER", datetime(2026, 8, 14), kaynak_hesap_id=hesap.id
        )
        assert islem.tutar == Decimal("15.25")
        with pytest.raises(ValueError):
            kaynaktan_islem_olustur(
                s, kaynak, "GIDER", datetime(2026, 8, 14), kaynak_hesap_id=hesap.id
            )
