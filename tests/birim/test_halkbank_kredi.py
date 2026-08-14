from datetime import datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.domain.models import Kredi
from akilli_kasa.kredi.halkbank import HalkbankKrediOzeti, HalkbankKrediOzetiServisi


def test_halkbank_kredi_ozeti_tekrar_aktarilmaz(tmp_path) -> None:
    kaynak = tmp_path / "sentetik.jpg"
    kaynak.write_bytes(b"sentetik")
    ozet = HalkbankKrediOzeti(
        referans_sonu="9999",
        acilis_tarihi=datetime(2026, 1, 1),
        bitis_tarihi=datetime(2027, 1, 1),
        kredi_tutari=Decimal("10000"),
        kalan_toplam_borc=Decimal("9000"),
        kapama_tutari=Decimal("8000"),
        faiz_orani=Decimal("3.50"),
        toplam_taksit=12,
        kalan_taksit=11,
        taksit_tutari=Decimal("1000"),
        sonraki_taksit_tarihi=datetime(2026, 2, 1),
        blokeli_tutar=Decimal("500"),
        bloke_cozulme_tarihi=datetime(2026, 3, 1),
    )
    engine = engine_olustur(f"sqlite:///{tmp_path / 'kredi.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        servis = HalkbankKrediOzetiServisi()
        _, ilk = servis.ice_aktar(session, ozet, [kaynak])
        _, ikinci = servis.ice_aktar(session, ozet, [kaynak])

        assert ilk is True and ikinci is False
        assert session.scalar(select(func.count()).select_from(Kredi)) == 1
