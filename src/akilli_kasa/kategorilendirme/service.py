import re
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from akilli_kasa.domain.models import Hesap, Islem, IslemKaynagi, Kategori, KaynakKayit
from akilli_kasa.normalizasyon import metin_normalize

KATEGORI_AGACI = {
    "GIDER": {
        "Sağlık": ("Eczane ve ilaç", "Doktor ve hastane", "Sağlık ürünleri"),
        "Yeme ve içme": ("Restoran ve kafe", "Market", "Yemek siparişi"),
        "Faturalar": ("Elektrik", "Su", "Doğalgaz", "İnternet", "Telefon"),
        "Ulaşım": ("Akaryakıt", "Taksi", "Toplu taşıma", "Uçak ve otobüs", "Otopark"),
        "Konut": ("Kira", "Aidat", "Bakım ve onarım"),
        "Alışveriş": ("Giyim", "Ev ve yaşam", "Elektronik", "Kişisel bakım"),
        "Eğlence": ("Etkinlik", "Dijital abonelik", "Hobi"),
        "Eğitim": ("Kurs", "Kitap ve kırtasiye"),
        "Finansal giderler": ("Banka komisyonu", "Faiz", "Vergi ve harç"),
        "Sigorta": ("Sağlık sigortası", "Araç sigortası", "Diğer sigorta"),
        "Kredi kartı": ("Gelecek dönem taksitleri",),
        "Kredi": ("Kredi taksiti", "Kredi faizi"),
        "Diğer": ("Diğer gider",),
    },
    "GELIR": {
        "Gelirler": ("Maaş", "Prim", "Ek gelir", "Satış", "Hediye", "Diğer gelir"),
    },
    "IADE": {"Düzeltmeler": ("Harcama iadesi",)},
    "TRANSFER": {"Finansal hareketler": ("Kart ödemesi", "Hesaplar arası transfer")},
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
        ("kart odeme", "kredi karti odeme", "ek kart odeme"),
        KategoriKarari("TRANSFER", "Finansal hareketler", "Kart ödemesi"),
    ),
    (("eczane", "ilac", "medikal"), KategoriKarari("GIDER", "Sağlık", "Eczane ve ilaç")),
    (
        ("doktor", "hastane", "muayene", "klinik"),
        KategoriKarari("GIDER", "Sağlık", "Doktor ve hastane"),
    ),
    (("saglik", "vitamin"), KategoriKarari("GIDER", "Sağlık", "Sağlık ürünleri")),
    (("anadolu sigorta", "sigorta"), KategoriKarari("GIDER", "Sigorta", "Diğer sigorta")),
    (
        ("yemek siparis", "yemeksepeti", "getir yemek"),
        KategoriKarari("GIDER", "Yeme ve içme", "Yemek siparişi"),
    ),
    (("iade", "iptal"), KategoriKarari("IADE", "Düzeltmeler", "Harcama iadesi")),
    (
        ("kafe", "cafe", "kahve", "starbucks", "restoran", "restaurant", "yemek", "icecek"),
        KategoriKarari("GIDER", "Yeme ve içme", "Restoran ve kafe"),
    ),
    (
        ("market", "migros", "carrefour", "a101", "bim", "sok market"),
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
    (("metro", "otobus", "ulasim kart"), KategoriKarari("GIDER", "Ulaşım", "Toplu taşıma")),
    (
        ("ucak", "havayolu", "thy", "pegasus", "otobus bileti"),
        KategoriKarari("GIDER", "Ulaşım", "Uçak ve otobüs"),
    ),
    (("otopark", "park ucreti"), KategoriKarari("GIDER", "Ulaşım", "Otopark")),
    (("aidat",), KategoriKarari("GIDER", "Konut", "Aidat")),
    (("tamir", "bakim", "servis"), KategoriKarari("GIDER", "Konut", "Bakım ve onarım")),
    (("giyim", "ayakkabi", "magaza"), KategoriKarari("GIDER", "Alışveriş", "Giyim")),
    (
        ("elektronik", "bilgisayar", "telefon alimi"),
        KategoriKarari("GIDER", "Alışveriş", "Elektronik"),
    ),
    (
        ("kozmetik", "kisisel bakim", "kuafor"),
        KategoriKarari("GIDER", "Alışveriş", "Kişisel bakım"),
    ),
    (
        ("netflix", "spotify", "youtube premium", "abonelik"),
        KategoriKarari("GIDER", "Eğlence", "Dijital abonelik"),
    ),
    (("sinema", "konser", "etkinlik"), KategoriKarari("GIDER", "Eğlence", "Etkinlik")),
    (("kitap", "kirtasiye"), KategoriKarari("GIDER", "Eğitim", "Kitap ve kırtasiye")),
    (("kurs", "egitim"), KategoriKarari("GIDER", "Eğitim", "Kurs")),
    (("komisyon", "islem ucreti"), KategoriKarari("GIDER", "Finansal giderler", "Banka komisyonu")),
    (("faiz",), KategoriKarari("GIDER", "Finansal giderler", "Faiz")),
    (
        ("vergi", "harc ucreti", "harc odemesi"),
        KategoriKarari("GIDER", "Finansal giderler", "Vergi ve harç"),
    ),
)


def _arama_metni(metin: str) -> str:
    return metin_normalize(metin).translate(str.maketrans("çğıöşü", "cgiosu"))


def kategori_karari(aciklama: str, tur: str) -> KategoriKarari:
    metin = _arama_metni(aciklama)
    if tur == "IADE" or any(x in metin for x in ("iade", "iptal")):
        return KategoriKarari("IADE", "Düzeltmeler", "Harcama iadesi")
    if tur == "GELIR":
        if any(x in metin for x in ("maas", "ucret odemesi", "ucret yatirmasi")):
            return KategoriKarari("GELIR", "Gelirler", "Maaş")
        if "prim" in metin:
            return KategoriKarari("GELIR", "Gelirler", "Prim")
        return KategoriKarari("TRANSFER", "Finansal hareketler", "Hesaplar arası transfer")
    bankadan_mi = "bank tan" in metin or "banktan" in metin
    bankaya_mi = "bankasina" in metin or "bankaya" in metin
    if "eft" in metin and bankadan_mi and bankaya_mi:
        return KategoriKarari("TRANSFER", "Finansal hareketler", "Hesaplar arası transfer")
    if tur == "GIDER" and re.search(r"\bkira\b", metin):
        return KategoriKarari("GIDER", "Konut", "Kira")
    for desenler, karar in KURALLAR:
        if any(_arama_metni(desen) in metin for desen in desenler):
            return karar
    if tur == "TRANSFER":
        return KategoriKarari("TRANSFER", "Finansal hareketler", "Hesaplar arası transfer")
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
    karar = kategori_karari(islem.aciklama, islem.tur)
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
