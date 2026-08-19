from datetime import datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.domain.models import Islem, Kategori, PlanKalemi
from akilli_kasa.planlama.service import plan_durumu


def test_aylik_plan_kalani(tmp_path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'p.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        kategori = Kategori(ad="Sentetik", tur="GIDER")
        s.add(kategori)
        s.flush()
        s.add(
            PlanKalemi(
                ad="Aylik", donem="2026-08", hedef_tutar=Decimal("100"), kategori_id=kategori.id
            )
        )
        s.add(
            Islem(
                tur="GIDER",
                islem_zamani=datetime(2026, 8, 10),
                tutar=Decimal("25"),
                aciklama="Sentetik",
                kategori_id=kategori.id,
            )
        )
        s.commit()
        assert plan_durumu(s, "2026-08")[0]["kalan"] == Decimal("75.00")


def test_plan_durumu_farkli_yildaki_ayni_ayi_karistirmaz(tmp_path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'plan-yil-siniri.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        kategori = Kategori(ad="Sentetik", tur="GIDER")
        s.add(kategori)
        s.flush()
        s.add(
            PlanKalemi(
                ad="Aylik", donem="2026-08", hedef_tutar=Decimal("100"), kategori_id=kategori.id
            )
        )
        s.add_all(
            [
                Islem(
                    tur="GIDER",
                    islem_zamani=datetime(2025, 8, 10),
                    tutar=Decimal("999"),
                    aciklama="Eski yil ayni ay",
                    kategori_id=kategori.id,
                ),
                Islem(
                    tur="GIDER",
                    islem_zamani=datetime(2026, 8, 10),
                    tutar=Decimal("25"),
                    aciklama="Dogru donem",
                    kategori_id=kategori.id,
                ),
            ]
        )
        s.commit()
        assert plan_durumu(s, "2026-08")[0]["harcanan"] == Decimal("25.00")
