import re
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from akilli_kasa.domain.models import Hesap, Islem, IslemKaynagi, Kategori, KaynakKayit
from akilli_kasa.normalizasyon import metin_normalize

KATEGORI_AGACI = {
    "GIDER": {
        "Sağlık": ("Eczane ve ilaç", "Doktor ve hastane", "Sağlık ürünleri"),
        "Yeme ve içme": ("Restoran ve kafe", "Market", "Yemek siparişi"),
        "Faturalar": ("Elektrik", "Su", "Doğalgaz", "İnternet", "Telefon"),
        "Ulaşım": (
            "Akaryakıt",
            "Taksi",
            "Toplu taşıma",
            "Uçak ve otobüs",
            "Otopark",
            "Araç kiralama",
        ),
        "Konut": ("Kira", "Aidat", "Bakım ve onarım"),
        "Alışveriş": (
            "Giyim",
            "Ev ve yaşam",
            "Elektronik",
            "Kişisel bakım",
            "Online alışveriş",
            "Diğer alışveriş",
        ),
        "Eğlence": ("Etkinlik", "Dijital abonelik", "Hobi"),
        "Eğitim": ("Kurs", "Kitap ve kırtasiye"),
        "Finansal giderler": ("Banka komisyonu", "Faiz", "Vergi ve harç"),
        "Sigorta": ("Sağlık sigortası", "Araç sigortası", "Diğer sigorta"),
        "Kredi kartı": ("Gelecek dönem taksitleri",),
        "Kredi": ("Kredi taksiti", "Kredi faizi"),
        "Diğer": ("Kişisel transfer ve destek", "Diğer gider"),
    },
    "GELIR": {
        "Gelirler": ("Maaş", "Prim", "Ek gelir", "Satış", "Hediye", "Diğer gelir"),
    },
    "IADE": {"Düzeltmeler": ("Harcama iadesi",)},
    "TRANSFER": {
        "Finansal hareketler": (
            "Kart ödemesi",
            "Hesaplar arası transfer",
            "Borç ödemesi",
            "Nakit çekim",
            "Yatırım ve birikim",
        )
    },
    "RAPOR_DISI": {"Rapor dışı": ("Bakiye bildirimi", "Bilgi kaydı")},
}


@dataclass(frozen=True)
class KategoriKarari:
    tur: str
    ust: str
    alt: str
    raporlama_disi: bool = False


KURALLAR = (
    (
        ("guncel bakiye", "mevcut bakiye", "kullanilabilir bakiye"),
        KategoriKarari("RAPOR_DISI", "Rapor dışı", "Bakiye bildirimi", True),
    ),
    (
        ("puan yukleme", "hediye bankam"),
        KategoriKarari("RAPOR_DISI", "Rapor dışı", "Bilgi kaydı", True),
    ),
    (
        (
            "kart odeme",
            "kredi karti odeme",
            "ek kart odeme",
            "kre.kart borc odeme",
            "kredi kart borc odeme",
        ),
        KategoriKarari("TRANSFER", "Finansal hareketler", "Kart ödemesi"),
    ),
    (
        (
            "para cekme",
            "ortak pr ckm",
            "ortak nokta bnk",
            "qr para cekme",
            "atm qpc",
            "is bankasi nakit",
        ),
        KategoriKarari("TRANSFER", "Finansal hareketler", "Nakit çekim"),
    ),
    (
        (
            "anapara tahsilat",
            "kmh-anapara",
            "ek hesap borcu",
            "kredili mevduat anapara",
        ),
        KategoriKarari("TRANSFER", "Finansal hareketler", "Borç ödemesi"),
    ),
    (
        ("altin alimi", "katilimevim tasarruf", "tasarruf finansman"),
        KategoriKarari("TRANSFER", "Finansal hareketler", "Yatırım ve birikim"),
    ),
    (
        ("karttan aktarim",),
        KategoriKarari("TRANSFER", "Finansal hareketler", "Hesaplar arası transfer"),
    ),
    (("eczane", "ilac", "medikal"), KategoriKarari("GIDER", "Sağlık", "Eczane ve ilaç")),
    (
        ("doktor", "hastane", "muayene", "klinik"),
        KategoriKarari("GIDER", "Sağlık", "Doktor ve hastane"),
    ),
    (("saglik", "vitamin"), KategoriKarari("GIDER", "Sağlık", "Sağlık ürünleri")),
    (("anadolu sigorta", "sigorta"), KategoriKarari("GIDER", "Sigorta", "Diğer sigorta")),
    (
        ("yemek siparis", "yemeksepeti", "getir yemek", "getir perakende"),
        KategoriKarari("GIDER", "Yeme ve içme", "Yemek siparişi"),
    ),
    (("iade", "iptal"), KategoriKarari("IADE", "Düzeltmeler", "Harcama iadesi")),
    (
        (
            "kafe",
            "cafe",
            "kahve",
            "starbucks",
            "restoran",
            "restaurant",
            "yemek",
            "icecek",
            "pide",
            "lahmac",
            "kebap",
            "kofteci",
            "kasap",
            "fe ci et",
            "ece et",
            "doner",
            "corbaci",
            "kunefe",
            "pizza",
            "dominos",
            "dondurma",
            "unlu mamul",
            "cigerc",
            "mozart bistro",
        ),
        KategoriKarari("GIDER", "Yeme ve içme", "Restoran ve kafe"),
    ),
    (
        (
            "market",
            "migros",
            "carrefour",
            "a101",
            "bim",
            "sok ",
            "sok-",
            "13347 sincan",
            "imes gross",
            "file ayranci",
            "gida magaza",
        ),
        KategoriKarari("GIDER", "Yeme ve içme", "Market"),
    ),
    (("aski", "su faturasi"), KategoriKarari("GIDER", "Faturalar", "Su")),
    (("elektrik", "enerjisa", "edas"), KategoriKarari("GIDER", "Faturalar", "Elektrik")),
    (("dogalgaz", "igdas"), KategoriKarari("GIDER", "Faturalar", "Doğalgaz")),
    (("internet", "turknet"), KategoriKarari("GIDER", "Faturalar", "İnternet")),
    (
        ("telefon", "turkcell", "vodafone", "turk telekom"),
        KategoriKarari("GIDER", "Faturalar", "Telefon"),
    ),
    (("benzin", "motorin", "akaryakit", "petrol"), KategoriKarari("GIDER", "Ulaşım", "Akaryakıt")),
    (("taksi", "uber", "bitaksi"), KategoriKarari("GIDER", "Ulaşım", "Taksi")),
    (
        ("metro", "otobus", "ulasim kart", "ego kart", "toplu tasima ucreti"),
        KategoriKarari("GIDER", "Ulaşım", "Toplu taşıma"),
    ),
    (
        ("ucak", "havayolu", "thy", "pegasus", "otobus bileti", "ajet", "obilet"),
        KategoriKarari("GIDER", "Ulaşım", "Uçak ve otobüs"),
    ),
    (("otopark", "park ucreti"), KategoriKarari("GIDER", "Ulaşım", "Otopark")),
    (
        ("arac kiralama", "oto kiralama", "enterprise"),
        KategoriKarari("GIDER", "Ulaşım", "Araç kiralama"),
    ),
    (("aidat",), KategoriKarari("GIDER", "Konut", "Aidat")),
    (("tamir", "bakim", "servis"), KategoriKarari("GIDER", "Konut", "Bakım ve onarım")),
    (
        ("giyim", "ayakkabi", "magaza", "deichmann", "mavi jea", "gap gordion"),
        KategoriKarari("GIDER", "Alışveriş", "Giyim"),
    ),
    (
        ("bauhaus", "hali ucreti", "e bebek", "ebebek"),
        KategoriKarari("GIDER", "Alışveriş", "Ev ve yaşam"),
    ),
    (
        ("elektronik", "bilgisayar", "telefon alimi", "apple online store", "numas tekno"),
        KategoriKarari("GIDER", "Alışveriş", "Elektronik"),
    ),
    (
        ("amazon turkey", "trendyol", "e/ticaret", "e-ticaret"),
        KategoriKarari("GIDER", "Alışveriş", "Online alışveriş"),
    ),
    (
        ("kozmetik", "kisisel bakim", "kuafor"),
        KategoriKarari("GIDER", "Alışveriş", "Kişisel bakım"),
    ),
    (
        (
            "netflix",
            "spotify",
            "youtube premium",
            "abonelik",
            "apple.com/bill",
            "apple:",
            "hbomax",
            "capcut",
            "cloudflare",
            "chatgpt",
        ),
        KategoriKarari("GIDER", "Eğlence", "Dijital abonelik"),
    ),
    (("sinema", "konser", "etkinlik"), KategoriKarari("GIDER", "Eğlence", "Etkinlik")),
    (("passo kombi", "pubgmobile"), KategoriKarari("GIDER", "Eğlence", "Hobi")),
    (("kitap", "kirtasiye"), KategoriKarari("GIDER", "Eğitim", "Kitap ve kırtasiye")),
    (("kurs", "egitim"), KategoriKarari("GIDER", "Eğitim", "Kurs")),
    (
        ("komisyon", "islem ucreti", "mas.kom", "ortak nokta masraf"),
        KategoriKarari("GIDER", "Finansal giderler", "Banka komisyonu"),
    ),
    (("faiz",), KategoriKarari("GIDER", "Finansal giderler", "Faiz")),
    (
        ("vergi", "harc ucreti", "harc odemesi", " bsmv", " kkdf", "surucu belgesi"),
        KategoriKarari("GIDER", "Finansal giderler", "Vergi ve harç"),
    ),
    (
        ("anadolu hayat emeklilik", "hdi fiba emeklilik", "turkiye hayat ve emekli"),
        KategoriKarari("GIDER", "Sigorta", "Diğer sigorta"),
    ),
    (
        ("betul:", "harcligi"),
        KategoriKarari("GIDER", "Diğer", "Kişisel transfer ve destek"),
    ),
)


def _arama_metni(metin: str) -> str:
    return metin_normalize(metin).translate(str.maketrans("çğıöşü", "cgiosu"))


def kategori_karari(
    aciklama: str, tur: str, kaynak_hesap_turu: str | None = None
) -> KategoriKarari:
    metin = _arama_metni(aciklama)
    if tur == "IADE" or any(x in metin for x in ("iade", "iptal")):
        return KategoriKarari("IADE", "Düzeltmeler", "Harcama iadesi")
    if tur == "GELIR":
        if any(x in metin for x in ("maas", "ucret odemesi", "ucret yatirmasi")):
            return KategoriKarari("GELIR", "Gelirler", "Maaş")
        if "prim" in metin:
            return KategoriKarari("GELIR", "Gelirler", "Prim")
        return KategoriKarari("TRANSFER", "Finansal hareketler", "Hesaplar arası transfer")
    if tur == "TRANSFER":
        if any(x in metin for x in ("kart odeme", "kart borc odeme", "kre.kart borc odeme")):
            return KategoriKarari("TRANSFER", "Finansal hareketler", "Kart ödemesi")
        if any(x in metin for x in ("para cekme", "ortak pr ckm", "qr para cekme")):
            return KategoriKarari("TRANSFER", "Finansal hareketler", "Nakit çekim")
        if any(x in metin for x in ("anapara tahsilat", "kmh-anapara", "ek hesap borcu")):
            return KategoriKarari("TRANSFER", "Finansal hareketler", "Borç ödemesi")
        if any(x in metin for x in ("altin alimi", "tasarruf finansman")):
            return KategoriKarari("TRANSFER", "Finansal hareketler", "Yatırım ve birikim")
        return KategoriKarari("TRANSFER", "Finansal hareketler", "Hesaplar arası transfer")
    bankadan_mi = "bank tan" in metin or "banktan" in metin
    bankaya_mi = "bankasina" in metin or "bankaya" in metin
    if "eft" in metin and bankadan_mi and bankaya_mi:
        return KategoriKarari("TRANSFER", "Finansal hareketler", "Hesaplar arası transfer")
    if (
        "hesaplar arasi transfer" in metin
        or re.search(r"giden fast.*gonderilen\s+mehmet karac\s*an", metin)
        or re.search(r"havale.*gonderilen\s+mehmet karac\s*an", metin)
        or metin.startswith("mehmet karacan ")
    ):
        return KategoriKarari("TRANSFER", "Finansal hareketler", "Hesaplar arası transfer")
    if tur == "GIDER" and re.search(r"\bkira\b", metin):
        return KategoriKarari("GIDER", "Konut", "Kira")
    for desenler, karar in KURALLAR:
        if any(_arama_metni(desen) in metin for desen in desenler):
            return karar
    if tur == "GIDER" and kaynak_hesap_turu == "kredi_karti":
        return KategoriKarari("GIDER", "Alışveriş", "Diğer alışveriş")
    if tur == "GIDER" and kaynak_hesap_turu == "banka":
        return KategoriKarari("GIDER", "Diğer", "Kişisel transfer ve destek")
    return KategoriKarari("GIDER", "Diğer", "Diğer gider")


def kategori_agacini_olustur(session: Session) -> dict[tuple[str, str, str], Kategori]:
    mevcut = list(session.scalars(select(Kategori)))
    indeks = {(x.tur, x.ad, x.ust_kategori_id): x for x in mevcut}
    sonuc: dict[tuple[str, str, str], Kategori] = {}
    for tur, ustler in KATEGORI_AGACI.items():
        for sira, (ust_ad, altlar) in enumerate(ustler.items()):
            ust = indeks.get((tur, ust_ad, None))
            if ust is None:
                ust = Kategori(ad=ust_ad, tur=tur, sira=sira)
                session.add(ust)
                session.flush()
                indeks[(tur, ust_ad, None)] = ust
            for alt_sira, alt_ad in enumerate(altlar):
                alt = indeks.get((tur, alt_ad, ust.id))
                if alt is None:
                    alt = Kategori(ad=alt_ad, tur=tur, ust_kategori_id=ust.id, sira=alt_sira)
                    session.add(alt)
                    session.flush()
                    indeks[(tur, alt_ad, ust.id)] = alt
                sonuc[(tur, ust_ad, alt_ad)] = alt
    return sonuc


def _hesap_bul_veya_olustur(session: Session, ad: str, tur: str) -> Hesap:
    hesap = session.scalar(select(Hesap).where(Hesap.ad == ad))
    if hesap is None:
        hesap = Hesap(ad=ad, tur=tur)
        session.add(hesap)
        session.flush()
    return hesap


def islemi_kategorilendir(
    session: Session, islem: Islem, kategoriler: dict[tuple[str, str, str], Kategori] | None = None
) -> KategoriKarari:
    kategoriler = kategoriler or kategori_agacini_olustur(session)
    kaynak_hesap = session.get(Hesap, islem.kaynak_hesap_id) if islem.kaynak_hesap_id else None
    karar = kategori_karari(
        islem.aciklama,
        islem.tur,
        kaynak_hesap_turu=kaynak_hesap.tur if kaynak_hesap else None,
    )
    islem.kategori_id = kategoriler[(karar.tur, karar.ust, karar.alt)].id
    islem.raporlama_disi = karar.raporlama_disi
    if karar.tur == "IADE":
        islem.tur = "IADE"
    if karar.tur == "TRANSFER":
        if islem.kaynak_hesap_id is None:
            kaynak = _hesap_bul_veya_olustur(session, "Genel hesap", "diger")
            islem.kaynak_hesap_id = kaynak.id
        if islem.hedef_hesap_id is None:
            hedef_ad = "Kredi kartı" if karar.alt == "Kart ödemesi" else "Diğer banka hesabı"
            hedef_tur = "kredi_karti" if karar.alt == "Kart ödemesi" else "banka"
            hedef = _hesap_bul_veya_olustur(session, hedef_ad, hedef_tur)
            islem.hedef_hesap_id = hedef.id
        islem.tur = "TRANSFER"
    return karar


def kategorisiz_islemleri_siniflandir(session: Session) -> dict[str, int]:
    kategoriler = kategori_agacini_olustur(session)
    islemler = list(session.scalars(select(Islem).where(Islem.kategori_id.is_(None))))
    sonuc = {"kategorilendirilen": 0, "transfer": 0, "rapor_disi": 0}
    for islem in islemler:
        karar = islemi_kategorilendir(session, islem, kategoriler)
        sonuc["kategorilendirilen"] += 1
        if karar.tur == "TRANSFER":
            sonuc["transfer"] += 1
        if karar.raporlama_disi:
            sonuc["rapor_disi"] += 1
    session.commit()
    return sonuc


def diger_giderleri_yeniden_siniflandir(session: Session) -> dict[str, int]:
    """Yalniz Diger gider kayitlarini yeni aciklanabilir kurallarla dagitir."""

    kategoriler = kategori_agacini_olustur(session)
    diger_gider = session.scalar(
        select(Kategori).where(Kategori.tur == "GIDER", Kategori.ad == "Diğer gider")
    )
    if diger_gider is None:
        return {"incelenen": 0, "gider": 0, "transfer": 0, "rapor_disi": 0, "kalan": 0}
    islemler = list(
        session.scalars(
            select(Islem).where(
                Islem.kategori_id == diger_gider.id,
                Islem.raporlama_disi.is_(False),
                Islem.islem_zamani >= datetime(2026, 1, 1),
            )
        )
    )
    sonuc = {"incelenen": len(islemler), "gider": 0, "transfer": 0, "rapor_disi": 0, "kalan": 0}
    for islem in islemler:
        karar = islemi_kategorilendir(session, islem, kategoriler)
        if karar.raporlama_disi:
            sonuc["rapor_disi"] += 1
        elif karar.tur == "TRANSFER":
            sonuc["transfer"] += 1
        else:
            sonuc["gider"] += 1
        if islem.kategori_id == diger_gider.id:
            sonuc["kalan"] += 1
    session.commit()
    return sonuc


def transfer_kategorilerini_duzelt(session: Session) -> int:
    """Transferleri gider kategorilerinden ayirip transfer alt turlerine tasir."""

    kategoriler = kategori_agacini_olustur(session)
    islemler = list(
        session.scalars(
            select(Islem).where(
                Islem.tur == "TRANSFER",
                Islem.islem_zamani >= datetime(2026, 1, 1),
            )
        )
    )
    for islem in islemler:
        islemi_kategorilendir(session, islem, kategoriler)
    session.commit()
    return len(islemler)


def kisisel_transferleri_yeniden_degerlendir(session: Session) -> dict[str, int]:
    """Kisisel destek grubundaki acik dahili transferleri yeniden ayirir."""

    kategoriler = kategori_agacini_olustur(session)
    kisisel = session.scalar(
        select(Kategori).where(Kategori.tur == "GIDER", Kategori.ad == "Kişisel transfer ve destek")
    )
    if kisisel is None:
        return {"incelenen": 0, "transfere_alinan": 0}
    islemler = list(session.scalars(select(Islem).where(Islem.kategori_id == kisisel.id)))
    sayi = 0
    for islem in islemler:
        karar = kategori_karari(islem.aciklama, islem.tur, "banka")
        if karar.tur != "TRANSFER":
            continue
        islemi_kategorilendir(session, islem, kategoriler)
        sayi += 1
    session.commit()
    return {"incelenen": len(islemler), "transfere_alinan": sayi}


def tum_islemleri_yeniden_siniflandir(session: Session) -> dict[str, int]:
    """Onayli islemleri guncel finansal anlam ve kategori kurallariyla yeniler."""

    kategoriler = kategori_agacini_olustur(session)
    sonuc = {"gelir": 0, "gider": 0, "iade": 0, "transfer": 0, "rapor_disi": 0}
    islemler = list(session.scalars(select(Islem).order_by(Islem.id)))
    for islem in islemler:
        kaynak_turleri = set(
            session.scalars(
                select(KaynakKayit.kayit_turu)
                .join(IslemKaynagi, IslemKaynagi.kaynak_kayit_id == KaynakKayit.id)
                .where(IslemKaynagi.islem_id == islem.id)
            )
        )
        if kaynak_turleri & {"KART_IADESI", "KART_ALACAK_HAREKETI"}:
            temel_tur = "IADE"
        elif islem.tur == "IADE":
            temel_tur = "IADE"
        else:
            temel_tur = islem.tur
        islem.raporlama_disi = False
        islem.tur = temel_tur
        karar = islemi_kategorilendir(session, islem, kategoriler)
        sonuc["rapor_disi" if karar.raporlama_disi else karar.tur.casefold()] += 1
    session.commit()
    return sonuc
