from decimal import Decimal

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from akilli_kasa.domain.models import Islem, Kategori


def finans_ozeti(session: Session) -> dict[str, Decimal]:
    gelir = session.scalar(
        select(func.coalesce(func.sum(Islem.tutar), 0)).where(
            Islem.tur == "GELIR", Islem.raporlama_disi.is_(False)
        )
    )
    gider = session.scalar(
        select(func.coalesce(func.sum(Islem.tutar), 0)).where(
            Islem.tur == "GIDER", Islem.raporlama_disi.is_(False)
        )
    )
    return {
        "gelir": Decimal(gelir),
        "gider": Decimal(gider),
        "net": Decimal(gelir) - Decimal(gider),
    }


def kategori_ozeti(session: Session) -> list[dict]:
    satirlar = session.execute(
        select(Kategori.ad, func.sum(Islem.tutar))
        .join(Islem, Islem.kategori_id == Kategori.id)
        .where(Islem.tur == "GIDER", Islem.raporlama_disi.is_(False))
        .group_by(Kategori.id, Kategori.ad)
    ).all()
    return [{"kategori": ad, "tutar": tutar} for ad, tutar in satirlar]


def aylik_ozet(session: Session) -> list[dict]:
    """Transferleri dislayarak gelir ve giderleri ay bazinda hesapla."""

    donem = func.strftime("%Y-%m", Islem.islem_zamani)
    satirlar = session.execute(
        select(
            donem.label("donem"),
            func.sum(case((Islem.tur == "GELIR", Islem.tutar), else_=0)).label("gelir"),
            func.sum(case((Islem.tur == "GIDER", Islem.tutar), else_=0)).label("gider"),
        )
        .where(Islem.raporlama_disi.is_(False))
        .group_by(donem)
        .order_by(donem.desc())
        .limit(12)
    ).all()
    return [
        {
            "donem": donem,
            "gelir": Decimal(gelir),
            "gider": Decimal(gider),
            "net": Decimal(gelir) - Decimal(gider),
        }
        for donem, gelir, gider in satirlar
    ]
