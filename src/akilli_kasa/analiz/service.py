from decimal import Decimal

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from akilli_kasa.domain.models import Hesap, Islem, IslemKaynagi, Kategori, KaynakKayit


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
    iade = session.scalar(
        select(func.coalesce(func.sum(Islem.tutar), 0)).where(
            Islem.tur == "IADE", Islem.raporlama_disi.is_(False)
        )
    )
    net_gider = max(Decimal("0"), Decimal(gider) - Decimal(iade))
    return {
        "gelir": Decimal(gelir),
        "gider": net_gider,
        "iade": Decimal(iade),
        "net": Decimal(gelir) - net_gider,
    }


def kategori_ozeti(session: Session, tur: str = "GIDER") -> list[dict]:
    """Kategori atanmamis islemleri de gorunur tutarak buyukten kucuge ozetle."""

    kategori = func.coalesce(Kategori.ad, "Kategorisiz")
    satirlar = session.execute(
        select(kategori, func.sum(Islem.tutar), func.count(Islem.id))
        .select_from(Islem)
        .outerjoin(Kategori, Islem.kategori_id == Kategori.id)
        .where(Islem.tur == tur, Islem.raporlama_disi.is_(False))
        .group_by(kategori)
        .order_by(func.sum(Islem.tutar).desc())
    ).all()
    sonuc = [
        {"kategori": ad, "tutar": Decimal(tutar), "islem_sayisi": adet}
        for ad, tutar, adet in satirlar
    ]
    if tur == "GIDER":
        iade_tutari, iade_adedi = session.execute(
            select(func.coalesce(func.sum(Islem.tutar), 0), func.count(Islem.id)).where(
                Islem.tur == "IADE", Islem.raporlama_disi.is_(False)
            )
        ).one()
        if iade_tutari:
            sonuc.append(
                {
                    "kategori": "İade düşümü",
                    "tutar": -Decimal(iade_tutari),
                    "islem_sayisi": iade_adedi,
                }
            )
    return sonuc


def aylik_ozet(session: Session) -> list[dict]:
    """Transferleri dislayarak gelir ve giderleri ay bazinda hesapla."""

    donem = func.strftime("%Y-%m", Islem.islem_zamani)
    satirlar = session.execute(
        select(
            donem.label("donem"),
            func.sum(case((Islem.tur == "GELIR", Islem.tutar), else_=0)).label("gelir"),
            func.sum(
                case(
                    (Islem.tur == "GIDER", Islem.tutar),
                    (Islem.tur == "IADE", -Islem.tutar),
                    else_=0,
                )
            ).label("gider"),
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


def hesap_ozeti(session: Session) -> list[dict]:
    """Banka ve kart hesaplarinin onayli hareket ozetini dondur."""

    hesaplar = list(
        session.scalars(
            select(Hesap)
            .where(Hesap.tur.in_(("banka", "kredi_karti")))
            .order_by(Hesap.tur, Hesap.aktif.desc(), Hesap.id)
        )
    )
    sonuc = []
    for hesap in hesaplar:
        cikis = session.scalar(
            select(func.coalesce(func.sum(Islem.tutar), 0)).where(Islem.kaynak_hesap_id == hesap.id)
        )
        giris = session.scalar(
            select(func.coalesce(func.sum(Islem.tutar), 0)).where(Islem.hedef_hesap_id == hesap.id)
        )
        sonuc.append(
            {
                "id": hesap.id,
                "ad": hesap.ad,
                "tur": hesap.tur,
                "aktif": hesap.aktif,
                "para_birimi": hesap.para_birimi,
                "limit_tutari": hesap.limit_tutari,
                "aciklama": hesap.aciklama,
                "giris": Decimal(giris),
                "cikis": Decimal(cikis),
                "net_hareket": Decimal(giris) - Decimal(cikis),
            }
        )
    return sonuc


def dashboard_ozeti(session: Session, son_islem_limiti: int = 8) -> dict:
    """Salt-okunur ana panel icin gereken canonical veriyi tek cevapta dondur."""

    islemler = session.execute(
        select(Islem, Kategori.ad)
        .outerjoin(Kategori, Islem.kategori_id == Kategori.id)
        .where(Islem.raporlama_disi.is_(False), Islem.tur.in_(("GELIR", "GIDER", "IADE")))
        .order_by(Islem.islem_zamani.desc(), Islem.id.desc())
        .limit(son_islem_limiti)
    ).all()
    islem_sayisi = session.scalar(
        select(func.count(Islem.id)).where(
            Islem.raporlama_disi.is_(False), Islem.tur.in_(("GELIR", "GIDER", "IADE"))
        )
    )
    bagli_kayitlar = select(IslemKaynagi.kaynak_kayit_id)
    bekleyen_aday_sayisi = session.scalar(
        select(func.count(KaynakKayit.id)).where(
            KaynakKayit.tutar > 0, KaynakKayit.id.not_in(bagli_kayitlar)
        )
    )
    return {
        "ozet": {
            **finans_ozeti(session),
            "islem_sayisi": islem_sayisi or 0,
            "bekleyen_aday_sayisi": bekleyen_aday_sayisi or 0,
        },
        "aylar": aylik_ozet(session),
        "gider_kategorileri": kategori_ozeti(session, "GIDER"),
        "gelir_kategorileri": kategori_ozeti(session, "GELIR"),
        "hesaplar": hesap_ozeti(session),
        "son_islemler": [
            {
                "id": islem.id,
                "tur": islem.tur,
                "islem_zamani": islem.islem_zamani,
                "tutar": islem.tutar,
                "para_birimi": islem.para_birimi,
                "aciklama": islem.aciklama,
                "kategori": kategori_ad or "Kategorisiz",
            }
            for islem, kategori_ad in islemler
        ],
    }
