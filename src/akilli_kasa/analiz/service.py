from collections.abc import Iterable
from datetime import datetime
from decimal import Decimal

from sqlalchemy import bindparam, case, extract, func, select, text
from sqlalchemy.orm import Session

from akilli_kasa.domain.models import (
    BorcKalemi,
    Bordro,
    Hesap,
    Islem,
    IslemKaynagi,
    Kategori,
    KaynakDosya,
    KaynakKayit,
    Kredi,
    KrediTaksiti,
)
from akilli_kasa.kisi_borcu.service import kisi_borcu_ozetleri
from akilli_kasa.yan_hak.service import yan_hak_ozeti

GORUNMEYEN_HESAPLAR = {
    "Diğer banka hesabı",
    "Kredi kartı",
    "Genel hesap",
    "Halkbank vadesiz hesap",
}
RAPOR_BASLANGICI = datetime(2026, 1, 1)


def _yil_araligi(yil: int, ay: int | None = None) -> tuple[datetime, datetime]:
    if yil < RAPOR_BASLANGICI.year:
        raise ValueError("Raporlama 01.01.2026 tarihinde baslar")
    if ay is not None and not 1 <= ay <= 12:
        raise ValueError("Ay 1 ile 12 arasinda olmalidir")
    if ay is not None:
        baslangic = datetime(yil, ay, 1)
        bitis = datetime(yil + (ay == 12), 1 if ay == 12 else ay + 1, 1)
        return baslangic, bitis
    return datetime(yil, 1, 1), datetime(yil + 1, 1, 1)


def _banka_adi(hesap: Hesap) -> str:
    ad = hesap.ad.casefold()
    if "İş Bankası" in hesap.ad:
        return "İş Bankası"
    if "halkbank" in ad:
        return "Halkbank"
    return hesap.ad.split(" vadesiz", 1)[0].split(" kredi", 1)[0]


def finansal_urun_katalogu(session: Session) -> list[dict[str, object]]:
    """Gecis hesaplari haric salt-okunur ortak finansal urun katalogunu dondur."""

    turler = {"banka": "BANKA_HESABI", "kredi_karti": "KART_HESABI", "kredi": "KREDI"}
    return sorted(
        [
            {
                "ad": row.ad,
                "tur": turler[row.tur],
                "para_birimi": row.para_birimi,
                "durum": "AKTIF" if row.aktif else "KAPALI",
            }
            for row in session.scalars(
                select(Hesap).where(
                    Hesap.tur.in_(tuple(turler)), Hesap.ad.not_in(GORUNMEYEN_HESAPLAR)
                )
            )
        ],
        key=lambda item: (str(item["ad"]).casefold(), str(item["tur"])),
    )


def _aciklamadaki_karsi_banka(aciklama: str) -> str | None:
    """Transfer aciklamasindaki acik banka adini sunum etiketi olarak kullanir."""

    metin = aciklama.casefold()
    banka_kaliplari = (
        (("yapı ve kredi", "yapi ve kredi", "yapı kredi", "yapi kredi"), "Yapı Kredi"),
        (("garanti",), "Garanti BBVA"),
        (("ziraat",), "Ziraat Bankası"),
        (("vakıfbank", "vakifbank"), "VakıfBank"),
        (("akbank",), "Akbank"),
        (("qnb",), "QNB"),
        (("denizbank",), "DenizBank"),
    )
    return next(
        (banka for kaliplar, banka in banka_kaliplari if any(x in metin for x in kaliplar)),
        None,
    )


def borc_ozeti(session: Session) -> dict:
    """Yalniz aktif ve kaynakli guncel borc stoklarini bir kez toplar."""

    kalemler = list(
        session.scalars(
            select(BorcKalemi)
            .where(BorcKalemi.aktif.is_(True))
            .order_by(BorcKalemi.banka, BorcKalemi.tur, BorcKalemi.id)
        )
    )
    kurumlar: dict[str, Decimal] = {}
    for kalem in kalemler:
        kurumlar[kalem.banka] = kurumlar.get(kalem.banka, Decimal("0")) + kalem.tutar
    return {
        "toplam": sum((x.tutar for x in kalemler), Decimal("0")),
        "kurumlar": [{"banka": banka, "tutar": tutar} for banka, tutar in kurumlar.items()],
        "kalemler": [
            {
                "banka": x.banka,
                "tur": x.tur,
                "tutar": x.tutar,
                "durum_tarihi": x.durum_tarihi,
                "aciklama": x.aciklama,
            }
            for x in kalemler
        ],
    }


def bordro_ozeti(session: Session, yil: int = 2026, ay: int | None = None) -> dict:
    """Secilen yilin bordrolarini belgeyi ikinci kez gelir yapmadan ozetler."""

    bordrolar = list(
        session.scalars(
            select(Bordro)
            .where(
                Bordro.donem >= (f"{yil}-{ay:02d}" if ay else f"{yil}-01"),
                Bordro.donem <= (f"{yil}-{ay:02d}" if ay else f"{yil}-12"),
            )
            .order_by(Bordro.donem.desc())
        )
    )
    return {
        "yil": yil,
        "toplam_odenen": sum((x.toplam_odenen for x in bordrolar), Decimal("0")),
        "toplam_kesinti": sum(
            (x.yasal_kesintiler + x.ek_kesintiler for x in bordrolar), Decimal("0")
        ),
        "bordrolar": [
            {
                "donem": x.donem,
                "isveren": x.isveren,
                "aylik_net_ucret": x.aylik_net_ucret,
                "aylik_brut_ucret": x.aylik_brut_ucret,
                "kazanc_toplami": x.kazanc_toplami,
                "yasal_kesintiler": x.yasal_kesintiler,
                "ek_kesintiler": x.ek_kesintiler,
                "toplam_odenen": x.toplam_odenen,
                "kalemler": {
                    key: value
                    for key, value in (x.kalemler or {}).items()
                    if isinstance(value, dict)
                },
            }
            for x in bordrolar
        ],
    }


def finans_ozeti(session: Session, yil: int = 2026, ay: int | None = None) -> dict[str, Decimal]:
    baslangic, bitis = _yil_araligi(yil, ay)
    gelir = session.scalar(
        select(func.coalesce(func.sum(Islem.tutar), 0)).where(
            Islem.tur == "GELIR",
            Islem.raporlama_disi.is_(False),
            Islem.islem_zamani >= baslangic,
            Islem.islem_zamani < bitis,
        )
    )
    gider = session.scalar(
        select(func.coalesce(func.sum(Islem.tutar), 0)).where(
            Islem.tur == "GIDER",
            Islem.raporlama_disi.is_(False),
            Islem.islem_zamani >= baslangic,
            Islem.islem_zamani < bitis,
        )
    )
    iade = session.scalar(
        select(func.coalesce(func.sum(Islem.tutar), 0)).where(
            Islem.tur == "IADE",
            Islem.raporlama_disi.is_(False),
            Islem.islem_zamani >= baslangic,
            Islem.islem_zamani < bitis,
        )
    )
    net_gider = max(Decimal("0"), Decimal(gider) - Decimal(iade))
    return {
        "gelir": Decimal(gelir),
        "gider": net_gider,
        "iade": Decimal(iade),
        "net": Decimal(gelir) - net_gider,
    }


def kategori_ozeti(
    session: Session, tur: str = "GIDER", yil: int = 2026, ay: int | None = None
) -> list[dict]:
    """Kategori atanmamis islemleri de gorunur tutarak buyukten kucuge ozetle."""

    if session.get_bind().dialect.name == "postgresql":
        from akilli_kasa.rapor_hedef.service import kategori_ozeti as rapor_kategori_ozeti

        return rapor_kategori_ozeti(session, transaction_type=tur, year=yil, month=ay)

    baslangic, bitis = _yil_araligi(yil, ay)
    kategori = func.coalesce(Kategori.ad, "Kategorisiz")
    satirlar = session.execute(
        select(kategori, func.sum(Islem.tutar), func.count(Islem.id))
        .select_from(Islem)
        .outerjoin(Kategori, Islem.kategori_id == Kategori.id)
        .where(
            Islem.tur == tur,
            Islem.raporlama_disi.is_(False),
            Islem.islem_zamani >= baslangic,
            Islem.islem_zamani < bitis,
        )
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
                Islem.tur == "IADE",
                Islem.raporlama_disi.is_(False),
                Islem.islem_zamani >= baslangic,
                Islem.islem_zamani < bitis,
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


def aylik_ozet(session: Session, yil: int = 2026, ay: int | None = None) -> list[dict]:
    """Transferleri dislayarak gelir ve giderleri ay bazinda hesapla."""

    baslangic, bitis = _yil_araligi(yil, ay)
    donem_yili = extract("year", Islem.islem_zamani)
    donem_ayi = extract("month", Islem.islem_zamani)
    satirlar = session.execute(
        select(
            donem_yili.label("yil"),
            donem_ayi.label("ay"),
            func.sum(case((Islem.tur == "GELIR", Islem.tutar), else_=0)).label("gelir"),
            func.sum(
                case(
                    (Islem.tur == "GIDER", Islem.tutar),
                    (Islem.tur == "IADE", -Islem.tutar),
                    else_=0,
                )
            ).label("gider"),
        )
        .where(
            Islem.raporlama_disi.is_(False),
            Islem.islem_zamani >= baslangic,
            Islem.islem_zamani < bitis,
        )
        .group_by(donem_yili, donem_ayi)
        .order_by(donem_yili.desc(), donem_ayi.desc())
        .limit(12)
    ).all()
    return [
        {
            "donem": f"{int(donem_yili):04d}-{int(donem_ayi):02d}",
            "gelir": Decimal(gelir),
            "gider": Decimal(gider),
            "net": Decimal(gelir) - Decimal(gider),
        }
        for donem_yili, donem_ayi, gelir, gider in satirlar
    ]


def hesap_ozeti(session: Session, yil: int = 2026, ay: int | None = None) -> list[dict]:
    """Banka ve kart hesaplarinin onayli hareket ozetini dondur."""

    baslangic, bitis = _yil_araligi(yil, ay)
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
            select(func.coalesce(func.sum(Islem.tutar), 0)).where(
                Islem.kaynak_hesap_id == hesap.id,
                Islem.islem_zamani >= baslangic,
                Islem.islem_zamani < bitis,
            )
        )
        giris = session.scalar(
            select(func.coalesce(func.sum(Islem.tutar), 0)).where(
                Islem.hedef_hesap_id == hesap.id,
                Islem.islem_zamani >= baslangic,
                Islem.islem_zamani < bitis,
            )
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


def _pg_ayak_etiketi(
    urun_adi: str | None,
    ayak_turu: str,
    aciklama: str,
    kategori_adi: str | None,
    kanitli_urun_adi: str | None = None,
) -> str | None:
    """Urun bagli ayakta urun adini, yoksa ekstre kanitini, yoksa HARICI tahminini kullanir."""

    if urun_adi is not None:
        return urun_adi
    if kanitli_urun_adi is not None:
        return kanitli_urun_adi
    if ayak_turu != "HARICI":
        return None
    banka = _aciklamadaki_karsi_banka(aciklama)
    if banka:
        return banka
    metin = f"{kategori_adi or ''} {aciklama}".casefold()
    return "Kart ödeme hesabı" if "kart" in metin else "Dış transfer karşı hesabı"


def _pg_transfer_yonu(sira_no: int) -> str:
    """ETL ayak sirasi kaynak/hedef yonunun degismez sozlesmesidir."""

    return "CIKIS" if sira_no == 1 else "GIRIS"


def _pg_kanitli_urun_esleme(
    aday_satirlari: Iterable[tuple[int, int, str]],
) -> dict[tuple[int, int], str]:
    """Ayni (islem_id, sira_no) icin cakisan farkli urun adaylarini sessizce eler."""

    adaylar: dict[tuple[int, int], set[str]] = {}
    for islem_id, sira_no, urun_adi in aday_satirlari:
        adaylar.setdefault((islem_id, sira_no), set()).add(urun_adi)
    return {
        anahtar: next(iter(urun_adlari))
        for anahtar, urun_adlari in adaylar.items()
        if len(urun_adlari) == 1
    }


def _pg_kanitli_ayak_urunleri(
    session: Session, islem_idler: list[int]
) -> dict[tuple[int, int], str]:
    """Urunsuz islem_ayagi satirlari icin ekstre/kart odemesi kanitindan urun adi cikarir."""

    if not islem_idler:
        return {}
    satirlar = session.execute(
        text(
            "SELECT ik.islem_id AS islem_id, "
            "CASE WHEN hes.yon='BORC' THEN 1 ELSE 2 END AS sira_no, "
            "fu.ad AS urun_adi "
            "FROM islem_kaynagi ik "
            "JOIN hesap_ekstresi_satiri hes ON hes.kaynak_kayit_id=ik.kaynak_kayit_id "
            "JOIN hesap_ekstresi he ON he.id=hes.hesap_ekstresi_id "
            "JOIN banka_hesabi bh ON bh.id=he.banka_hesabi_id "
            "JOIN finansal_urun fu ON fu.id=bh.finansal_urun_id "
            "WHERE ik.islem_id IN :islem_idler "
            "UNION ALL "
            "SELECT ik.islem_id AS islem_id, "
            "CASE WHEN kes.satir_turu IN ('IADE', 'IPTAL', 'ODEME') THEN 2 ELSE 1 END AS sira_no, "
            "fu.ad AS urun_adi "
            "FROM islem_kaynagi ik "
            "JOIN kart_ekstresi_satiri kes ON kes.kaynak_kayit_id=ik.kaynak_kayit_id "
            "JOIN kart_ekstresi ke ON ke.id=kes.kart_ekstresi_id "
            "JOIN kart_hesabi kh ON kh.id=ke.kart_hesabi_id "
            "JOIN finansal_urun fu ON fu.id=kh.finansal_urun_id "
            "WHERE ik.islem_id IN :islem_idler "
            "UNION ALL "
            "SELECT kho.islem_id AS islem_id, 2 AS sira_no, fu.ad AS urun_adi "
            "FROM kart_hesabi_odemesi kho "
            "JOIN kart_hesabi kh ON kh.id=kho.kart_hesabi_id "
            "JOIN finansal_urun fu ON fu.id=kh.finansal_urun_id "
            "WHERE kho.islem_id IN :islem_idler"
        ).bindparams(bindparam("islem_idler", expanding=True)),
        {"islem_idler": islem_idler},
    ).all()
    return _pg_kanitli_urun_esleme((row.islem_id, row.sira_no, row.urun_adi) for row in satirlar)


def _son_hareketler_postgresql(
    session: Session,
    limit: int,
    yil: int,
    ay: int | None,
    tur: str | None,
    kategori: str | None,
) -> list[dict]:
    """Normalize rapor_islem_v + islem_ayagi + finansal_urun uzerinden legacy sunumu uretir."""

    baslangic, bitis = _yil_araligi(yil, ay)
    kosullar = ["raporlama_disi=false", "islem_zamani>=:baslangic", "islem_zamani<:bitis"]
    parametreler: dict[str, object] = {"baslangic": baslangic, "bitis": bitis, "limit": limit}
    if tur == "GELIR":
        kosullar.append("tur='GELIR'")
    elif tur == "GIDER":
        kosullar.append("tur IN ('GIDER', 'IADE')")
    elif tur in {"IADE", "TRANSFER"}:
        kosullar.append("tur=:tur")
        parametreler["tur"] = tur
    if kategori:
        kosullar.append("kategori_adi=:kategori")
        parametreler["kategori"] = kategori

    islemler = session.execute(
        text(
            "SELECT islem_id, islem_zamani, tur, tutar, para_birimi, aciklama, kategori_adi "
            "FROM rapor_islem_v WHERE " + " AND ".join(kosullar) + " "
            "ORDER BY islem_zamani DESC, islem_id DESC LIMIT :limit"
        ),
        parametreler,
    ).all()
    if not islemler:
        return []

    ayak_satirlari = session.execute(
        text(
            "SELECT a.islem_id, a.sira_no, a.ayak_turu, a.yon, a.finansal_urun_id, "
            "u.ad AS urun_adi FROM islem_ayagi a "
            "LEFT JOIN finansal_urun u ON u.id=a.finansal_urun_id "
            "WHERE a.islem_id IN :islem_idler ORDER BY a.islem_id, a.sira_no"
        ).bindparams(bindparam("islem_idler", expanding=True)),
        {"islem_idler": [islem.islem_id for islem in islemler]},
    ).all()
    ayaklar_by_islem: dict[int, list] = {}
    for ayak in ayak_satirlari:
        ayaklar_by_islem.setdefault(ayak.islem_id, []).append(ayak)

    urunsuz_ayak_var = any(ayak.finansal_urun_id is None for ayak in ayak_satirlari)
    kanitli_urunler = (
        _pg_kanitli_ayak_urunleri(session, [islem.islem_id for islem in islemler])
        if urunsuz_ayak_var
        else {}
    )

    hareketler = []
    for islem in islemler:
        kategori_ad = islem.kategori_adi or (
            "Transfer" if islem.tur == "TRANSFER" else "Kategorisiz"
        )
        ayaklar = ayaklar_by_islem.get(islem.islem_id, [])
        temel = {
            "islem_id": islem.islem_id,
            "islem_zamani": islem.islem_zamani,
            "islem_turu": islem.tur,
            "tutar": islem.tutar,
            "para_birimi": islem.para_birimi,
            "aciklama": islem.aciklama,
            "kategori": kategori_ad,
        }
        if islem.tur == "TRANSFER":
            etiketler = {
                ayak.sira_no: _pg_ayak_etiketi(
                    ayak.urun_adi,
                    ayak.ayak_turu,
                    islem.aciklama,
                    islem.kategori_adi,
                    kanitli_urunler.get((islem.islem_id, ayak.sira_no)),
                )
                for ayak in ayaklar
            }
            for ayak in ayaklar:
                karsi = next((v for k, v in etiketler.items() if k != ayak.sira_no), None)
                hareketler.append(
                    {
                        **temel,
                        # ETL sozlesmesinde 1. ayak kaynak, 2. ayak hedeftir. BORC
                        # ayaginda kaynak/hedef yonu ARTIS/AZALIS'tan turetilemez.
                        "yon": _pg_transfer_yonu(ayak.sira_no),
                        "hesap": etiketler[ayak.sira_no] or "Hesap bilgisi yok",
                        "karsi_hesap": karsi,
                    }
                )
        else:
            urunlu_ayak = next((a for a in ayaklar if a.finansal_urun_id is not None), None)
            hesap_adi = (
                urunlu_ayak.urun_adi
                if urunlu_ayak
                else next(
                    (
                        kanitli_urunler[(islem.islem_id, ayak.sira_no)]
                        for ayak in ayaklar
                        if (islem.islem_id, ayak.sira_no) in kanitli_urunler
                    ),
                    None,
                )
            )
            if hesap_adi is None:
                hesap_adi = _pg_ayak_etiketi(
                    None,
                    "HARICI",
                    islem.aciklama,
                    islem.kategori_adi,
                )
            hareketler.append(
                {
                    **temel,
                    "yon": "CIKIS" if islem.tur == "GIDER" else "GIRIS",
                    "hesap": hesap_adi or "Hesap bilgisi yok",
                    "karsi_hesap": None,
                }
            )
    return hareketler[:limit]


def son_hareketler(
    session: Session,
    limit: int = 10,
    yil: int = 2026,
    ay: int | None = None,
    tur: str | None = None,
    kategori: str | None = None,
) -> list[dict]:
    """Canonical islemleri hesap bazli arti/eksi defter ayaklarina acar."""

    if session.get_bind().dialect.name == "postgresql":
        return _son_hareketler_postgresql(session, limit, yil, ay, tur, kategori)

    baslangic, bitis = _yil_araligi(yil, ay)
    hesaplar = {x.id: x for x in session.scalars(select(Hesap))}
    sorgu = (
        select(Islem, Kategori.ad)
        .outerjoin(Kategori, Islem.kategori_id == Kategori.id)
        .where(
            Islem.raporlama_disi.is_(False),
            Islem.islem_zamani >= baslangic,
            Islem.islem_zamani < bitis,
        )
        .order_by(Islem.islem_zamani.desc(), Islem.id.desc())
    )
    if tur == "GELIR":
        sorgu = sorgu.where(Islem.tur == "GELIR")
    elif tur == "GIDER":
        sorgu = sorgu.where(Islem.tur.in_(("GIDER", "IADE")))
    elif tur in {"IADE", "TRANSFER"}:
        sorgu = sorgu.where(Islem.tur == tur)
    if kategori:
        sorgu = sorgu.where(Kategori.ad == kategori)
    satirlar = session.execute(sorgu.limit(limit)).all()
    hareketler = []

    def hesap_adi(hesap_id: int | None, islem: Islem) -> str | None:
        hesap = hesaplar.get(hesap_id)
        if hesap is None:
            return None
        if hesap.tur != "gecis" and hesap.ad != "Diğer banka hesabı":
            return hesap.ad
        banka = _aciklamadaki_karsi_banka(islem.aciklama)
        if banka:
            return banka
        return "Kart ödeme hesabı" if "kart" in hesap.ad.casefold() else "Dış transfer karşı hesabı"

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
                "hesap": hesap_adi(hesap_id, islem) or "Hesap bilgisi yok",
                "karsi_hesap": hesap_adi(karsi_id, islem),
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


def banka_dosyalari(session: Session, yil: int = 2026, ay: int | None = None) -> dict:
    """Secilen yildaki banka, hesap, kart ve kredi ozetlerini kurum bazinda toplar."""

    baslangic, bitis = _yil_araligi(yil, ay)
    hesaplar = list(
        session.scalars(
            select(Hesap)
            .where(
                Hesap.tur.in_(("banka", "kredi_karti", "kredi")),
                Hesap.ad.not_in(GORUNMEYEN_HESAPLAR),
            )
            .order_by(Hesap.id)
        )
    )
    kategoriler = {x.id: x.ad for x in session.scalars(select(Kategori))}
    islemler = list(
        session.scalars(
            select(Islem).where(
                Islem.raporlama_disi.is_(False),
                Islem.islem_zamani >= baslangic,
                Islem.islem_zamani < bitis,
            )
        )
    )
    krediler = {x.hesap_id: x for x in session.scalars(select(Kredi))}
    kurumlar: dict[str, dict] = {}

    for hesap in hesaplar:
        banka = _banka_adi(hesap)
        kurum = kurumlar.setdefault(
            banka,
            {
                "banka": banka,
                "giris": Decimal("0"),
                "cikis": Decimal("0"),
                "transfer": Decimal("0"),
                "hesaplar": [],
                "kartlar": [],
                "krediler": [],
                "_hesap_ids": set(),
            },
        )
        ilgili = [
            x for x in islemler if x.kaynak_hesap_id == hesap.id or x.hedef_hesap_id == hesap.id
        ]
        giris = sum((x.tutar for x in ilgili if x.hedef_hesap_id == hesap.id), Decimal("0"))
        cikis = sum((x.tutar for x in ilgili if x.kaynak_hesap_id == hesap.id), Decimal("0"))
        ortak = {
            "id": hesap.id,
            "ad": hesap.ad,
            "aktif": hesap.aktif,
            "aciklama": hesap.aciklama,
            "giris": giris,
            "cikis": cikis,
            "net_hareket": giris - cikis,
            "islem_sayisi": len(ilgili),
        }
        kurum["_hesap_ids"].add(hesap.id)

        if hesap.tur == "banka":
            kurum["hesaplar"].append(ortak)
        elif hesap.tur == "kredi_karti":
            giderler = [x for x in ilgili if x.tur == "GIDER" and x.kaynak_hesap_id == hesap.id]
            finansman = {"faiz": Decimal("0"), "vergi_komisyon": Decimal("0")}
            harcama = Decimal("0")
            for islem in giderler:
                etiket = f"{kategoriler.get(islem.kategori_id, '')} {islem.aciklama}".casefold()
                if "faiz" in etiket:
                    finansman["faiz"] += islem.tutar
                elif any(x in etiket for x in ("vergi", "kkdf", "bsmv", "komisyon")):
                    finansman["vergi_komisyon"] += islem.tutar
                else:
                    harcama += islem.tutar
            odeme = sum(
                (x.tutar for x in ilgili if x.tur == "TRANSFER" and x.hedef_hesap_id == hesap.id),
                Decimal("0"),
            )
            iade = sum(
                (x.tutar for x in ilgili if x.tur == "IADE" and x.hedef_hesap_id == hesap.id),
                Decimal("0"),
            )
            kurum["kartlar"].append(
                {
                    **ortak,
                    "limit_tutari": hesap.limit_tutari,
                    "harcama": harcama,
                    "odeme": odeme,
                    "iade": iade,
                    **finansman,
                    "donem_farki": odeme
                    + iade
                    - harcama
                    - finansman["faiz"]
                    - finansman["vergi_komisyon"],
                }
            )
        elif kredi := krediler.get(hesap.id):
            finansman_maliyeti = session.scalar(
                select(func.coalesce(func.sum(KrediTaksiti.finansman_maliyeti), 0)).where(
                    KrediTaksiti.kredi_id == kredi.id,
                    KrediTaksiti.durum == "BEKLIYOR",
                )
            )
            kurum["krediler"].append(
                {
                    **ortak,
                    "kredi_tutari": kredi.kredi_tutari,
                    "kalan_toplam_borc": kredi.kalan_toplam_borc,
                    "faiz_orani": kredi.faiz_orani,
                    "taksit_tutari": kredi.taksit_tutari,
                    "odenen_taksit": kredi.odenen_taksit,
                    "toplam_taksit": kredi.toplam_taksit,
                    "sonraki_taksit_tarihi": kredi.sonraki_taksit_tarihi,
                    "kalan_finansman_maliyeti": Decimal(finansman_maliyeti),
                }
            )

    for kurum in kurumlar.values():
        hesap_ids = kurum.pop("_hesap_ids")
        for islem in islemler:
            kaynak_ic = islem.kaynak_hesap_id in hesap_ids
            hedef_ic = islem.hedef_hesap_id in hesap_ids
            if kaynak_ic and not hedef_ic:
                kurum["cikis"] += islem.tutar
            if hedef_ic and not kaynak_ic:
                kurum["giris"] += islem.tutar
            if islem.tur == "TRANSFER" and (kaynak_ic or hedef_ic):
                kurum["transfer"] += islem.tutar

    return {
        "yil": yil,
        "en_erken_tarih": RAPOR_BASLANGICI.date().isoformat(),
        "kurumlar": list(kurumlar.values()),
    }


def dashboard_ozeti(
    session: Session, son_islem_limiti: int = 10, yil: int = 2026, ay: int | None = None
) -> dict:
    """Salt-okunur ana panel icin gereken canonical veriyi tek cevapta dondur."""

    baslangic, bitis = _yil_araligi(yil, ay)
    islem_sayisi = session.scalar(
        select(func.count(Islem.id)).where(
            Islem.raporlama_disi.is_(False),
            Islem.tur.in_(("GELIR", "GIDER", "IADE")),
            Islem.islem_zamani >= baslangic,
            Islem.islem_zamani < bitis,
        )
    )
    bagli_kayitlar = select(IslemKaynagi.kaynak_kayit_id)
    bekleyen_aday_sayisi = session.scalar(
        select(func.count(KaynakKayit.id)).where(
            KaynakKayit.tutar > 0,
            KaynakKayit.id.not_in(bagli_kayitlar),
            KaynakKayit.islem_zamani >= baslangic,
            KaynakKayit.islem_zamani < bitis,
        )
    )
    karantina_dosya_sayisi = session.scalar(
        select(func.count(KaynakDosya.id)).where(
            KaynakDosya.durum == "KARANTINA",
            KaynakDosya.olusturulma_zamani >= baslangic,
            KaynakDosya.olusturulma_zamani < bitis,
        )
    )
    return {
        "yil": yil,
        "ay": ay,
        "ozet": {
            **finans_ozeti(session, yil, ay),
            "islem_sayisi": islem_sayisi or 0,
            "bekleyen_aday_sayisi": bekleyen_aday_sayisi or 0,
            "karantina_dosya_sayisi": karantina_dosya_sayisi or 0,
        },
        "aylar": aylik_ozet(session, yil, ay),
        "gider_kategorileri": kategori_ozeti(session, "GIDER", yil, ay),
        "gelir_kategorileri": kategori_ozeti(session, "GELIR", yil, ay),
        "hesaplar": hesap_ozeti(session, yil, ay),
        "banka_dosyalari": banka_dosyalari(session, yil, ay),
        "son_hareketler": son_hareketler(session, son_islem_limiti, yil, ay),
        "yan_haklar": yan_hak_ozeti(session, baslangic, bitis),
        "borclar": borc_ozeti(session),
        "kisi_borclari": kisi_borcu_ozetleri(session),
        "bordrolar": bordro_ozeti(session, yil, ay),
    }
