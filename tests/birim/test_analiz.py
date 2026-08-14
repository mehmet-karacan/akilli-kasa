from datetime import datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from akilli_kasa.analiz.service import aylik_ozet, dashboard_ozeti, finans_ozeti
from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.domain.models import Islem


def test_transfer_ozeti_bozmaz(tmp_path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'a.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        s.add_all(
            [
                Islem(
                    tur="GELIR",
                    islem_zamani=datetime(2026, 1, 1),
                    tutar=Decimal("100"),
                    aciklama="Sentetik",
                ),
                Islem(
                    tur="GIDER",
                    islem_zamani=datetime(2026, 1, 2),
                    tutar=Decimal("30"),
                    aciklama="Sentetik",
                ),
                Islem(
                    tur="TRANSFER",
                    islem_zamani=datetime(2026, 1, 3),
                    tutar=Decimal("50"),
                    aciklama="Sentetik",
                ),
            ]
        )
        s.commit()
        assert finans_ozeti(s) == {
            "gelir": Decimal("100.00"),
            "gider": Decimal("30.00"),
            "net": Decimal("70.00"),
        }
        assert aylik_ozet(s)[0] == {
            "donem": "2026-01",
            "gelir": Decimal("100.00"),
            "gider": Decimal("30.00"),
            "net": Decimal("70.00"),
        }
        dashboard = dashboard_ozeti(s)
        assert dashboard["ozet"]["islem_sayisi"] == 2
        assert dashboard["ozet"]["bekleyen_aday_sayisi"] == 0
        assert dashboard["gider_kategorileri"] == [
            {"kategori": "Kategorisiz", "tutar": Decimal("30.00"), "islem_sayisi": 1}
        ]
        assert dashboard["gelir_kategorileri"][0]["tutar"] == Decimal("100.00")
        assert [x["tur"] for x in dashboard["son_islemler"]] == ["GIDER", "GELIR"]
