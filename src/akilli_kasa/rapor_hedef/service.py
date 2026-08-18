from datetime import datetime
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.orm import Session

from akilli_kasa.analiz.service import RAPOR_BASLANGICI


def _date_range(year: int, month: int | None = None) -> tuple[datetime, datetime]:
    if year < RAPOR_BASLANGICI.year:
        raise ValueError("Raporlama 01.01.2026 tarihinde baslar")
    if month is not None and not 1 <= month <= 12:
        raise ValueError("Ay 1 ile 12 arasinda olmalidir")
    if month is not None:
        start = datetime(year, month, 1)
        end = datetime(year + (month == 12), 1 if month == 12 else month + 1, 1)
        return start, end
    return datetime(year, 1, 1), datetime(year + 1, 1, 1)


def finans_ozeti(session: Session, year: int = 2026, month: int | None = None) -> dict:
    start, end = _date_range(year, month)
    rows = session.execute(
        text(
            "SELECT tur, COALESCE(SUM(tutar), 0) AS toplam FROM rapor_islem_v "
            "WHERE raporlama_disi=false AND islem_zamani>=:start AND islem_zamani<:end "
            "GROUP BY tur"
        ),
        {"start": start, "end": end},
    )
    totals = {str(row.tur): Decimal(row.toplam) for row in rows}
    income = totals.get("GELIR", Decimal("0"))
    refund = totals.get("IADE", Decimal("0"))
    expense = max(Decimal("0"), totals.get("GIDER", Decimal("0")) - refund)
    return {"gelir": income, "gider": expense, "iade": refund, "net": income - expense}


def kategori_ozeti(
    session: Session, transaction_type: str = "GIDER", year: int = 2026, month: int | None = None
) -> list[dict]:
    where_month = " AND ay=:month" if month is not None else ""
    rows = session.execute(
        text(
            "SELECT kategori_adi, SUM(tutar) AS toplam, SUM(islem_sayisi) AS adet "
            "FROM rapor_kategori_ozeti_v WHERE yil=:year AND tur=:transaction_type"
            f"{where_month} GROUP BY kategori_adi ORDER BY toplam DESC"
        ),
        {"year": year, "month": month, "transaction_type": transaction_type},
    )
    result = [
        {"kategori": str(row.kategori_adi), "tutar": Decimal(row.toplam), "islem_sayisi": row.adet}
        for row in rows
    ]
    if transaction_type == "GIDER":
        refund = session.execute(
            text(
                "SELECT COALESCE(SUM(tutar), 0) AS toplam, "
                "COALESCE(SUM(islem_sayisi), 0) AS adet FROM rapor_kategori_ozeti_v "
                "WHERE yil=:year AND tur='IADE'" + where_month
            ),
            {"year": year, "month": month},
        ).one()
        if refund.toplam:
            result.append(
                {
                    "kategori": "İade düşümü",
                    "tutar": -Decimal(refund.toplam),
                    "islem_sayisi": refund.adet,
                }
            )
    return result


def aylik_ozet(session: Session, year: int = 2026, month: int | None = None) -> list[dict]:
    where_month = " AND ay=:month" if month is not None else ""
    rows = session.execute(
        text(
            "SELECT ay, gelir, gider FROM rapor_aylik_nakit_v WHERE yil=:year"
            f"{where_month} ORDER BY ay DESC LIMIT 12"
        ),
        {"year": year, "month": month},
    )
    return [
        {
            "donem": f"{year}-{int(row.ay):02d}",
            "gelir": Decimal(row.gelir),
            "gider": Decimal(row.gider),
            "net": Decimal(row.gelir) - Decimal(row.gider),
        }
        for row in rows
    ]


def borc_ozeti(session: Session) -> dict:
    rows = list(
        session.execute(
            text(
                "SELECT kurum_adi, kalem_turu, tutar, kesim_zamani, aciklama "
                "FROM rapor_guncel_borc_kalemi_v ORDER BY kurum_adi, kalem_turu, kalem_id"
            )
        )
    )
    type_labels = {"KART_BORCU": "KREDI_KARTI", "KREDI": "KREDI", "EK_HESAP": "EK_HESAP"}
    institutions: dict[str, Decimal] = {}
    items: list[dict] = []
    for row in rows:
        institution = str(row.kurum_adi)
        amount = Decimal(row.tutar)
        institutions[institution] = institutions.get(institution, Decimal("0")) + amount
        items.append(
            {
                "banka": institution,
                "tur": type_labels.get(str(row.kalem_turu), str(row.kalem_turu)),
                "tutar": amount,
                "durum_tarihi": row.kesim_zamani,
                "aciklama": row.aciklama,
            }
        )
    return {
        "toplam": sum((item["tutar"] for item in items), Decimal("0")),
        "kurumlar": [{"banka": name, "tutar": amount} for name, amount in institutions.items()],
        "kalemler": items,
    }


def rapor_kontrati(session: Session, year: int = 2026, month: int | None = None) -> dict:
    return {
        "finans": finans_ozeti(session, year, month),
        "aylar": aylik_ozet(session, year, month),
        "gider_kategorileri": kategori_ozeti(session, "GIDER", year, month),
        "gelir_kategorileri": kategori_ozeti(session, "GELIR", year, month),
        "borclar": borc_ozeti(session),
    }
