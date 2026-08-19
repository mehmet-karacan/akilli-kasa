from decimal import Decimal

from sqlalchemy import extract, func, select, text
from sqlalchemy.orm import Session

from akilli_kasa.domain.models import Islem, PlanKalemi


def plan_durumu(session: Session, donem: str) -> list[dict]:
    if session.get_bind().dialect.name == "postgresql":
        return _normalize_plan_durumu(session, donem)
    planlar = session.scalars(
        select(PlanKalemi).where(PlanKalemi.donem == donem, PlanKalemi.aktif.is_(True))
    ).all()
    sonuc = []
    if not planlar:
        return sonuc
    donem_yili, donem_ayi = (int(parca) for parca in donem.split("-"))
    for plan in planlar:
        harcanan = session.scalar(
            select(func.coalesce(func.sum(Islem.tutar), 0)).where(
                Islem.tur == "GIDER",
                Islem.kategori_id == plan.kategori_id,
                extract("year", Islem.islem_zamani) == donem_yili,
                extract("month", Islem.islem_zamani) == donem_ayi,
            )
        )
        harcanan = Decimal(harcanan)
        sonuc.append(
            {
                "id": plan.id,
                "ad": plan.ad,
                "hedef_tutar": plan.hedef_tutar,
                "harcanan": harcanan,
                "kalan": plan.hedef_tutar - harcanan,
            }
        )
    return sonuc


def _normalize_plan_durumu(session: Session, donem: str) -> list[dict]:
    donem_yili, donem_ayi = (int(parca) for parca in donem.split("-"))
    planlar = session.scalars(
        select(PlanKalemi).where(PlanKalemi.donem == donem, PlanKalemi.aktif.is_(True))
    ).all()
    sonuc: list[dict] = []
    for plan in planlar:
        harcanan = Decimal("0")
        if plan.kategori_tanimi_id is not None:
            harcanan = Decimal(
                session.execute(
                    text(
                        "SELECT COALESCE(SUM(tutar), 0) FROM rapor_kategori_ozeti_v "
                        "WHERE yil=:yil AND ay=:ay AND tur='GIDER' "
                        "AND kategori_tanimi_id=:kategori_id"
                    ),
                    {
                        "yil": donem_yili,
                        "ay": donem_ayi,
                        "kategori_id": plan.kategori_tanimi_id,
                    },
                ).scalar_one()
            )
        sonuc.append(
            {
                "id": plan.id,
                "ad": plan.ad,
                "hedef_tutar": plan.hedef_tutar,
                "harcanan": harcanan,
                "kalan": plan.hedef_tutar - harcanan,
            }
        )
    return sonuc
