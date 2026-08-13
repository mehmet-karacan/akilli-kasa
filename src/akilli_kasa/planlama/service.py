from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.domain.models import Islem, PlanKalemi


def plan_durumu(session: Session, donem: str) -> list[dict]:
    planlar = session.scalars(
        select(PlanKalemi).where(PlanKalemi.donem == donem, PlanKalemi.aktif.is_(True))
    ).all()
    sonuc = []
    for plan in planlar:
        harcanan = session.scalar(
            select(func.coalesce(func.sum(Islem.tutar), 0)).where(
                Islem.tur == "GIDER",
                Islem.kategori_id == plan.kategori_id,
                func.strftime("%Y-%m", Islem.islem_zamani) == donem,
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
