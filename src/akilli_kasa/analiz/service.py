from decimal import Decimal

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from akilli_kasa.domain.models import Hesap, Islem, IslemKaynagi, Kategori, KaynakKayit

GORUNMEYEN_HESAPLAR = {"Diğer banka hesabı", "Kredi kartı", "Genel hesap"}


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
            .where(
                Hesap.tur.in_(("banka", "kredi_karti")),
                Hesap.ad.not_in(GORUNMEYEN_HESAPLAR),
            )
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


def son_hareketler(session: Session, limit: int = 10) -> list[dict]:
    """Canonical islemleri hesap bazli arti/eksi defter ayaklarina acar."""

    hesaplar = {x.id: x for x in session.scalars(select(Hesap))}
    satirlar = session.execute(
        select(Islem, Kategori.ad)
        .outerjoin(Kategori, Islem.kategori_id == Kategori.id)
        .where(Islem.raporlama_disi.is_(False))
        .order_by(Islem.islem_zamani.desc(), Islem.id.desc())
        .limit(limit)
    ).all()
    hareketler = []

    def hesap_adi(hesap_id: int | None) -> str | None:
        hesap = hesaplar.get(hesap_id)
        if hesap is None:
            return None
        if hesap.tur != "gecis":
            return hesap.ad
        return (
            "Kart ödeme hesabı" if "kart" in hesap.ad.casefold() else "Kaynak hesap belirtilmemiş"
        )

    def ayak_ekle(islem: Islem, kategori: str, yon: str, hesap_id: int | None) -> None:
        karsi_id = islem.hedef_hesap_id if yon == "CIKIS" else islem.kaynak_hesap_id
        hareketler.append(
            {
                "islem_id": islem.id,
                "islem_zamani": islem.islem_zamani,
                "islem_turu": islem.tur,
                "yon": yon,
                "tutar": islem.tutar,
                "para_birimi": islem.para_birimi,
                "aciklama": islem.aciklama,
                "kategori": kategori,
                "hesap": hesap_adi(hesap_id) or "Hesap bilgisi yok",
                "karsi_hesap": hesap_adi(karsi_id),
            }
        )

    for islem, kategori_ad in satirlar:
        kategori = kategori_ad or ("Transfer" if islem.tur == "TRANSFER" else "Kategorisiz")
        if islem.tur == "TRANSFER":
            ayak_ekle(islem, kategori, "CIKIS", islem.kaynak_hesap_id)
            ayak_ekle(islem, kategori, "GIRIS", islem.hedef_hesap_id)
        elif islem.tur == "GIDER":
            ayak_ekle(islem, kategori, "CIKIS", islem.kaynak_hesap_id)
        else:
            ayak_ekle(islem, kategori, "GIRIS", islem.hedef_hesap_id)
    return hareketler[:limit]


def dashboard_ozeti(session: Session, son_islem_limiti: int = 10) -> dict:
    """Salt-okunur ana panel icin gereken canonical veriyi tek cevapta dondur."""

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
        "son_hareketler": son_hareketler(session, son_islem_limiti),
    }
