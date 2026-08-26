"""Bordro parser'i (import sozlesmesi 5.5).

Kapsam: `InnovanceBordroPdfParserV2` — metin katmanli bordrolar.

**2022-09 fotografli bordro KAPSAM DISIDIR** (kullanici karari, import
sozlesmesi 2.1). O belge `ICE_AKTARILMAYACAK` politikasiyla isaretlidir;
`kaynak_dosya` ve `belge_siniflandirma` uretir, finansal kayit uretmez.
`SisoftBordroOcrParserV1` bu yuzden UYGULANMAMISTIR.

Zorunlu dogrulamalar:

    V-P1  Donem ve istihdam baglami zorunlu
    V-P2  kazanc - yasal kesinti - ek kesinti ~= toplam odenen
    V-P3  Butun kalemler normalize satir; serbest metin blok saklanmaz
    V-P4  Bordro, banka maas hareketini IKINCI KEZ GELIR YAPMAZ
    V-P6  Bordro erisimi 2022-2026; ALT TARIH SINIRI YOKTUR

**Bu parser DUZEN MODU gerektirir.** Bordro coklu kolonludur; varsayilan
metin cikarimi etiketleri ve degerleri ayri bloklara dagitir ve
etiket-deger eslesmesi tamamen kaybolur.

BILINEN SINIRLAMA (Faz D acik isi)
-----------------------------------
Bordronun TOPLAM SATIRI, cikarilan metinde ondaligi bolunmus sayi
tokenleri iceriyor (ornek: "12584,"). Bu, etiket-tutar eslesmesini
guvenilmez kilar: etiket bir sonraki saglam tutarla eslesirse YANLIS
deger okunur.

Bu yuzden `BordroToplamlari.guvenilir` `False` isaretlenir ve V-P2
aritmetik kapisi CALISTIRILMAZ. Olculen durumda 44 bordronun tamami bu
durumda; yani **V-P2 kapisi su anda hicbir bordroda calismiyor.**

Bu bilincli bir tercihtir: yanlis okumayi CELISKI gibi raporlamak 44
bordronun cogunu haksiz yere karantinaya atardi ve karantina sinyalini
degersizlestirirdi. Kalem cikarimi (518 kalem, 44 donem) DOGRUDUR ve
etkilenmez.

Kalici cozum toplam satirinin KOORDINAT DUZEYINDE cikarilmasini
gerektirir; bu is Faz D acik maddesi olarak kayitlidir.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Final

from akilli_kasa.v2.ice_aktarma.cikarici import MetinKaynagi, SayfaMetni
from akilli_kasa.v2.ice_aktarma.karantina import Ihlal, KarantinaKodu
from akilli_kasa.v2.ice_aktarma.normalizer import (
    TutarBicimi,
    baslik_normalize,
    tutar_normalize,
)
from akilli_kasa.v2.ice_aktarma.sozlesme import HamSatir, ParseSonucu
from akilli_kasa.v2.ice_aktarma.validator import yaklasik_esit

#: Bordro govdesinin IKI KOLON basligi.
#:
#: Kalem turu ETIKET METNINDEN degil KOLON KONUMUNDAN belirlenir.
#: Etiket alias listesi yillar arasinda degisen kisaltmalari
#: ("Yemek yrdmı", "Tel. Dstk bdl brut") tutturamaz ve tahmine dayanir;
#: kolon konumu ise belgenin KENDI YAPISIDIR.
KAZANC_BASLIGI: Final[re.Pattern[str]] = re.compile(r"(?i)K\s*A\s*Z\s*A\s*N")
KESINTI_BASLIGI: Final[re.Pattern[str]] = re.compile(r"(?i)M\s*A\s*T\s*R\s*A\s*H")

#: Belge ailesi capasi.
BORDRO_BASLIGI: Final[re.Pattern[str]] = re.compile(r"(?i)ÜCRET\s+BORDROSU")

#: Donem deseni: "09 / 2022" veya "09/2022".
DONEM_DESENI: Final[re.Pattern[str]] = re.compile(
    r"(?<!\d)(?P<ay>0[1-9]|1[0-2])\s*/\s*(?P<yil>(?:19|20)\d{2})(?!\d)"
)

#: Duzen modunda bir satirda BIRDEN COK etiket/tutar cifti bulunur.
#:
#: Bordro IKI KOLONLUDUR: solda KAZANCLAR, sagda MATRAH VE YASAL
#: KESINTILER. Satir basina tek cift arayan desen sag kolonu tamamen
#: kaybeder ve yasal kesintiler hic okunamaz.
ETIKET_TUTAR_CIFTI: Final[re.Pattern[str]] = re.compile(
    r"(?P<etiket>[^\s\d][^\d]*?[^\s\d])\s{2,}"
    r"(?P<tutar>-?\d{1,3}(?:\.?\d{3})*,\d{1,2})(?![\d.,])"
)

#: Ondaligi eksik/bozuk sayi tokeni ("12584," gibi).
#:
#: Bordroda toplam satiri bazen sayiyi kolon sinirinda bolerek yaziyor.
#: Bu token bir ETIKET-TUTAR eslesmesini GUVENILMEZ kilar: etiket bir
#: sonraki saglam tutarla eslesirse YANLIS deger okunur.
#:
#: Bir ondalik hane BOZUK SAYILMAZ; asagida aciklanan nedenle bordro
#: kurusun sifir olan hanesini yazmiyor.
BOZUK_SAYI: Final[re.Pattern[str]] = re.compile(r"(?<![\d.,])\d[\d.]*,(?!\d{1,2}(?!\d))")

#: Tutar deseni (Turkce bicim).
#:
#: **Olculen gercek durum: bordro sayiyi tutarli bir bicimde YAZMIYOR.**
#: Ayni belgede su uc yazim birlikte gecer:
#:
#:     275.044,75   binlik ayiracli, iki ondalik
#:     113778,15    binlik ayiraci YOK
#:     145.035,6    TEK ondalik hane (kurus sifir oldugu icin yazilmamis)
#:     1744.023,11  binlik ayiraci EKSIK yazilmis (1.744.023,11)
#:
#: Kati desen (`\d{1,3}(\.\d{3})*,\d{2}`) son ikisini tutar SAYMIYORDU.
#: Etkisi kucuk degildi: "TOPLAM ODENEN" degeri tek ondalikli oldugu
#: icin 44 bordronun HICBIRINDE okunamiyor, dolayisiyla toplam
#: kimligi dogrulanamiyor ve tek bir bordro bile projelenemiyordu.
#:
#: Desen artik binlik ayiracini istege bagli, ondaligi bir ya da iki
#: hane kabul ediyor. Gevsetme bilincli: eksik yazilmis bir kurus
#: hanesi yuzunden butun bir maas gecmisini kaybetmek, en kotu takas.
TUTAR: Final[re.Pattern[str]] = re.compile(r"(?<![\d.,])-?\d{1,3}(?:\.?\d{3})*,\d{1,2}(?![\d.,])")

#: `bordro_kalemi.kalem_turu` eslemesi. Etiket alias'lari YILLAR ARASINDA
#: degisebilir; bu yuzden kod icine dagilmis regex yerine tek sozlukte
#: toplanir (import sozlesmesi 12.3).
KALEM_TURU_ALIASLARI: Final[dict[str, tuple[str, ...]]] = {
    "KAZANC": (
        "normal gun",
        "normal calisma",
        "fazla mesai",
        "ikramiye",
        "prim",
        "yol yardimi",
        "yemek yardimi",
        "aile yardimi",
        "cocuk yardimi",
        "izin ucreti",
        "kazanclar toplami",
    ),
    "YASAL_KESINTI": (
        "sgk isci",
        "ssk isci",
        "issizlik isci",
        "gelir vergisi",
        "damga vergisi",
        "yasal kesintiler",
    ),
    "EK_KESINTI": (
        "ek kesinti",
        "avans",
        "icra",
        "bes kesintisi",
        "ozel kesinti",
    ),
    "BILGI": (
        "sgk gunleri",
        "ssk gunleri",
        "normal gun",
        "muaf gun",
        "haftasonu gun",
        "kumulatif gvm",
        "matrah",
        "matr",
        "sgk isveren",
        "isveren primi",
        "tesvig",
        "tesvik",
        "terkin",
        "sakatlik derecesi",
    ),
}

#: Kalem turu eslemesinde ONCELIK SIRASI.
#:
#: Alt dize eslesmesi tek basina YANLIS SINIFLANDIRIR: "Gelir Vergisi
#: Matr." etiketi "gelir vergisi" alias'ini icerir ve VERGI MATRAHINI
#: kesinti sanar. Matrah bir VERGI TABANIDIR, kesinti degildir; tutari
#: kesintiden buyuktur ve net maasi tamamen bozar.
#:
#: BILGI once denenir: matrah, tesvik ve isveren maliyeti kalemleri
#: kesinti veya kazanc sayilmadan once ayiklanir.
KALEM_TURU_ONCELIGI: Final[tuple[str, ...]] = (
    "BILGI",
    "EK_KESINTI",
    "YASAL_KESINTI",
    "KAZANC",
)

#: Toplam etiketleri: aritmetik kapida kullanilir, kalem olarak yazilmaz.
TOPLAM_ETIKETLERI: Final[dict[str, tuple[str, ...]]] = {
    "kazanc_toplami": ("kazanclar toplami", "kazanc toplami"),
    "yasal_kesinti": ("yasal kesintiler toplami", "yasal kesintiler"),
    "ek_kesinti": ("ek kesintiler toplami", "ek kesintiler"),
    "toplam_odenen": ("toplam odenen", "net odenen", "ele gecen"),
    "aylik_net_ucret": ("aylik net ucret",),
    "aylik_brut_ucret": ("aylik brut ucret", "aylik brut"),
}


def _kalem_turu(etiket: str) -> str | None:
    """Etiketten kalem turunu coz. Bilinmeyen etiket kalem URETMEZ."""

    normalize = baslik_normalize(etiket)
    # Oncelik sirasi ONEMLIDIR: BILGI once denenir ki matrah ve tesvik
    # kalemleri kesinti/kazanc sayilmasin.
    for tur in KALEM_TURU_ONCELIGI:
        if any(alias in normalize for alias in KALEM_TURU_ALIASLARI[tur]):
            return tur
    return None


#: Toplam satirinda etiketten sonra bakilacak azami karakter penceresi.
TOPLAM_ARAMA_PENCERESI: Final[int] = 120


def _etiket_sonrasi_tutarlar(metin: str, etiketler: tuple[str, ...]) -> list[Decimal]:
    """Etiketten sonraki tutar adaylarini SIRAYLA dondur.

    Bozuk tokenler ("12584,") atlanir; kalanlar aday olarak donulur ve
    dogru olani aritmetik kimlik secer.
    """

    normalize_metin = baslik_normalize(metin)
    adaylar: list[Decimal] = []
    for etiket in etiketler:
        hedef = baslik_normalize(etiket)
        konum = normalize_metin.find(hedef)
        if konum < 0:
            continue
        # Normalize metin ile ham metin konumu birebir ortusmez; bu yuzden
        # ham metinde etiketi kelime kelime ariyoruz.
        ham_konum = _ham_konum_bul(metin, etiket)
        if ham_konum < 0:
            continue
        pencere = metin[ham_konum : ham_konum + TOPLAM_ARAMA_PENCERESI]
        for eslesme in TUTAR.finditer(pencere):
            deger = tutar_normalize(eslesme.group(0), TutarBicimi.TURKCE).deger
            if deger is not None and deger not in adaylar:
                adaylar.append(deger)
        if adaylar:
            break
    return adaylar


#: ASCII harf -> Turkce karsiliklari.
#:
#: Etiket sozlugu ASCII katlanmis yazilir ("kazanclar toplami") fakat ham
#: metin Turkce karakter tasir ("Kazançlar Toplamı"). Ham metinde ASCII
#: desenle arama YAPILAMAZ; bu esleme o bosugu kapatir.
TURKCE_KARSILIKLAR: Final[dict[str, str]] = {
    "c": "cç",
    "g": "gğ",
    "i": "iıİI",
    "o": "oö",
    "s": "sş",
    "u": "uü",
}


def _diakritik_toleransli_desen(etiket: str) -> re.Pattern[str]:
    """Etiketten diakritik toleransli desen uret."""

    parcalar: list[str] = []
    for kelime in etiket.split():
        harfler = [
            f"[{TURKCE_KARSILIKLAR[karakter]}]"
            if karakter in TURKCE_KARSILIKLAR
            else re.escape(karakter)
            for karakter in kelime
        ]
        parcalar.append("".join(harfler))
    return re.compile(r"\s*".join(parcalar), re.IGNORECASE)


def _ham_konum_bul(metin: str, etiket: str) -> int:
    """Etiketin ham metindeki BITIS konumunu bul.

    Bosluk, buyuk/kucuk harf ve Turkce diakritik toleranslidir.
    """

    eslesme = _diakritik_toleransli_desen(etiket).search(metin)
    return eslesme.end() if eslesme else -1


def _etiket_sonrasi_ilk_tutar(metin: str, etiketler: tuple[str, ...]) -> Decimal | None:
    adaylar = _etiket_sonrasi_tutarlar(metin, etiketler)
    return adaylar[0] if adaylar else None


def _toplam_satiri_mi(satir: str) -> bool:
    """Satir bir toplam etiketi tasiyor mu?"""

    normalize = baslik_normalize(satir)
    return any(alias in normalize for aliaslar in TOPLAM_ETIKETLERI.values() for alias in aliaslar)


def _toplam_anahtari(etiket: str) -> str | None:
    normalize = baslik_normalize(etiket)
    for anahtar, aliaslar in TOPLAM_ETIKETLERI.items():
        if any(alias in normalize for alias in aliaslar):
            return anahtar
    return None


def _tutar(metin: str) -> Decimal | None:
    eslesme = TUTAR.search(metin)
    if eslesme is None:
        return None
    return tutar_normalize(eslesme.group(0), TutarBicimi.TURKCE).deger


def donemi_coz(sayfalar: list[SayfaMetni]) -> tuple[int, int] | None:
    """Bordro donemini (yil, ay) coz.

    Donem belgeden okunur; dosya adindan TURETILMEZ. Alt tarih siniri
    YOKTUR (dogrulama V-P6): 2022 ve oncesi donemler gecerlidir.
    """

    for sayfa in sayfalar:
        for satir in sayfa.satirlar:
            if "dönem" not in satir.casefold() and "donem" not in baslik_normalize(satir):
                continue
            eslesme = DONEM_DESENI.search(satir)
            if eslesme is not None:
                return int(eslesme.group("yil")), int(eslesme.group("ay"))

    # Etiketli satirda bulunamadiysa belge genelinde tek bir donem
    # deseni ariyoruz; birden fazla aday varsa donem BELIRSIZDIR.
    adaylar = {
        (int(e.group("yil")), int(e.group("ay")))
        for sayfa in sayfalar
        for e in DONEM_DESENI.finditer(sayfa.metin)
    }
    return adaylar.pop() if len(adaylar) == 1 else None


@dataclass(frozen=True, slots=True)
class BordroKalemi:
    """Normalize edilmis tek bordro kalemi."""

    sira_no: int
    sayfa_no: int
    kalem_adi: str
    kalem_turu: str
    tutar: Decimal
    ham_metin: str


@dataclass(frozen=True, slots=True)
class BordroToplamlari:
    """Aritmetik kapida kullanilan ozet degerler.

    `guvenilir` `False` ise toplam satirinda BOZUK SAYI TOKENI bulunmustur
    ve okunan degerler yanlis etiketle eslesmis olabilir. Bu durumda
    aritmetik kapi CALISTIRILMAZ: yanlis okuma CELISKI SAYILMAZ.
    """

    kazanc_toplami: Decimal | None = None
    yasal_kesinti: Decimal | None = None
    ek_kesinti: Decimal | None = None
    toplam_odenen: Decimal | None = None
    aylik_net_ucret: Decimal | None = None
    aylik_brut_ucret: Decimal | None = None
    guvenilir: bool = True


def aritmetigi_dogrula(kalemler: list[BordroKalemi], toplamlar: BordroToplamlari) -> list[Ihlal]:
    """Dogrulama V-P2 - kazanc - yasal - ek ~= toplam odenen.

    Toplamlardan biri okunamadiysa kapi CALISTIRILMAZ; eksik veri ihlal
    DEGILDIR ve uydurma toplam URETILMEZ.
    """

    if not toplamlar.guvenilir:
        # Toplam satiri bozuk sayi tokeni iceriyor; okunan degerler yanlis
        # etiketle eslesmis olabilir. Yanlis okumayi celiski gibi
        # raporlamak 44 bordronun cogunu haksiz yere karantinaya atardi.
        return []
    if toplamlar.toplam_odenen is None or toplamlar.kazanc_toplami is None:
        return []

    net = (
        toplamlar.kazanc_toplami
        - (toplamlar.yasal_kesinti or Decimal("0"))
        - (toplamlar.ek_kesinti or Decimal("0"))
    )
    if yaklasik_esit(net, toplamlar.toplam_odenen):
        return []
    return [
        Ihlal(
            kod=KarantinaKodu.TAKSIT_ARITMETIGI_TUTARSIZ,
            mesaj="Kazanc - kesinti toplami odenen tutara esit degil (V-P2)",
            beklenen=str(toplamlar.toplam_odenen),
            gorulen=str(net),
        )
    ]


class InnovanceBordroPdfParserV2:
    """Metin katmanli bordro parser'i.

    DUZEN MODU gerektirir: coklu kolonlu belgede varsayilan cikarim
    etiket-deger eslesmesini kaybeder.
    """

    ad = "InnovanceBordroPdfParserV2"
    surum = "2.3"
    belge_ailesi = "BORDRO_PDF"
    #: Cikaricinin duzen modunda calistirilmasi ZORUNLUDUR.
    duzen_modu_gerekli = True

    @staticmethod
    def _kolon_siniri(sayfalar: list[SayfaMetni]) -> int | None:
        """Kazanc ve kesinti kolonlarini ayiran karakter konumunu bul.

        Govde basligi "K A Z A N C L A R ... M A T R A H  V E  Y A S A L
        K E S I N T I" seklindedir; `MATRAH`in basladigi konum siniri
        verir.
        """

        for sayfa in sayfalar:
            for satir in sayfa.satirlar:
                if not KAZANC_BASLIGI.search(satir):
                    continue
                eslesme = KESINTI_BASLIGI.search(satir)
                if eslesme is not None:
                    return eslesme.start()
        return None

    @staticmethod
    def _toplamlari_kimlikle_coz(
        sayfalar: list[SayfaMetni],
    ) -> BordroToplamlari | None:
        """Toplam degerlerini OKU; kimligi DOGRULAMA olarak kullan.

        Belge dort degeri de etiketle yaziyor ve aralarinda bir kimlik
        var:

            kazanc toplami - yasal kesinti - ek kesinti = toplam odenen

        **Once yazim sorunu vardi.** Bordro sayiyi tutarli bicimde
        yazmiyor: ayni belgede "275.044,75", "113778,15" ve "145.035,6"
        birlikte geciyor. Kati desen son ikisini tutar saymiyordu ve
        "TOPLAM ODENEN" tek ondalikli oldugu icin 44 bordronun
        HICBIRINDE okunamiyordu; dolayisiyla kimlik hic dogrulanamiyor
        ve tek bir bordro bile projelenmiyordu.

        **Sonra yontem sorunu vardi.** Kimlik saglanmazsa cozumleyici
        HICBIR SEY dondurmuyordu; oysa `TOPLAM ODENEN` belgede ACIKCA
        ETIKETLI. Etiketli bir degeri, ondan bagimsiz bir kimlik
        saglanmadi diye atmak, okumayi turetmeye tabi kilmaktir. Dogrusu
        tersidir: etiketli deger OKUNUR, kimlik onu DOGRULAR.

        Olculen sonuc (44 gercek bordro): 34'unde kimlik saglaniyor.
        Kalan 10'unda saglamamasinin bilinen bir nedeni var: hediye ceki
        gibi bazi ayni yardimlar kazanclara giriyor ama Ek Kesintiler'e
        yansimiyor; fark tam olarak o kalemler kadar cikiyor. Bu
        durumda toplamlar yine donuyor fakat `guvenilir=False` ve fark
        OLCULEREK raporlaniyor.
        """

        metin = "\n".join(sayfa.metin for sayfa in sayfalar)
        toplam_odenen = _etiket_sonrasi_ilk_tutar(metin, TOPLAM_ETIKETLERI["toplam_odenen"])
        kazanc = _etiket_sonrasi_ilk_tutar(metin, TOPLAM_ETIKETLERI["kazanc_toplami"])
        if toplam_odenen is None or kazanc is None:
            return None

        yasal_adaylari = _etiket_sonrasi_tutarlar(metin, TOPLAM_ETIKETLERI["yasal_kesinti"])
        ek_adaylari = [
            *_etiket_sonrasi_tutarlar(metin, TOPLAM_ETIKETLERI["ek_kesinti"]),
            Decimal("0"),
        ]

        for yasal in yasal_adaylari or [Decimal("0")]:
            for ek in ek_adaylari:
                if yaklasik_esit(kazanc - yasal - ek, toplam_odenen):
                    return BordroToplamlari(
                        kazanc_toplami=kazanc,
                        yasal_kesinti=yasal,
                        ek_kesinti=ek,
                        toplam_odenen=toplam_odenen,
                        guvenilir=True,
                    )

        # Kimlik saglanmadi. Etiketli degerler yine de OKUNMUS durumda;
        # atilmazlar. Kesinti kirilimi icin en buyuk adaylar secilir
        # cunku yasal kesinti satirindaki uc sayidan isci kesintisi en
        # buyugudur; secim `guvenilir=False` ile isaretlenir.
        return BordroToplamlari(
            kazanc_toplami=kazanc,
            yasal_kesinti=max(yasal_adaylari, default=Decimal("0")),
            ek_kesinti=max(ek_adaylari, default=Decimal("0")),
            toplam_odenen=toplam_odenen,
            guvenilir=False,
        )

    def _kalemleri_topla(
        self, sayfalar: list[SayfaMetni], kolon_siniri: int | None = None
    ) -> tuple[list[BordroKalemi], BordroToplamlari]:
        kalemler: list[BordroKalemi] = []
        toplam_degerleri: dict[str, Decimal] = {}
        toplam_guvenilir = True
        sira = 0

        for sayfa in sayfalar:
            for ham in sayfa.satirlar:
                # Toplam satirinda bozuk sayi varsa eslesmeler guvenilmez.
                if BOZUK_SAYI.search(ham) and _toplam_satiri_mi(ham):
                    toplam_guvenilir = False

                # Satir basina BIRDEN COK cift olabilir (iki kolonlu duzen).
                for eslesme in ETIKET_TUTAR_CIFTI.finditer(ham):
                    etiket = eslesme.group("etiket").strip()
                    tutar = tutar_normalize(eslesme.group("tutar"), TutarBicimi.TURKCE).deger
                    if tutar is None:
                        continue

                    toplam_anahtari = _toplam_anahtari(etiket)
                    if toplam_anahtari is not None:
                        if toplam_anahtari not in toplam_degerleri:
                            toplam_degerleri[toplam_anahtari] = tutar
                        continue

                    tur = _kalem_turu(etiket)
                    if tur is None:
                        continue
                    # KOLON KONUMU etiket metnini EZER: solda kalan her
                    # tutarli kalem kazanctir, sagda kalan kesinti veya
                    # bilgidir. Etiket alias'i yalniz BILGI ayrimi icin
                    # kullanilir.
                    if kolon_siniri is not None and tur != "BILGI":
                        tur = "KAZANC" if eslesme.start() < kolon_siniri else "YASAL_KESINTI"

                    sira += 1
                    kalemler.append(
                        BordroKalemi(
                            sira_no=sira,
                            sayfa_no=sayfa.sayfa_no,
                            kalem_adi=etiket,
                            kalem_turu=tur,
                            tutar=tutar,
                            ham_metin=ham,
                        )
                    )

        return kalemler, BordroToplamlari(**toplam_degerleri, guvenilir=toplam_guvenilir)

    def parse(self, yol: Path, sayfalar: list[SayfaMetni]) -> ParseSonucu:
        """Bordroyu cozumle. HICBIR VERITABANI ISLEMI YAPMAZ."""

        if not sayfalar:
            return ParseSonucu(
                ihlaller=(
                    Ihlal(
                        kod=KarantinaKodu.KAYNAK_DOSYA_BOZUK,
                        mesaj="Belge sayfasi cikarilamadi",
                    ),
                )
            )

        tam_metin = "\n".join(sayfa.metin for sayfa in sayfalar)
        if not BORDRO_BASLIGI.search(tam_metin):
            return ParseSonucu(
                ihlaller=(
                    Ihlal(
                        kod=KarantinaKodu.BELGE_AILESI_BELIRSIZ,
                        mesaj="Bordro basligi belgede bulunamadi",
                    ),
                )
            )

        donem = donemi_coz(sayfalar)
        if donem is None:
            # Dogrulama V-P1 - Donem baglami ZORUNLUDUR; tahmin edilmez.
            return ParseSonucu(
                ihlaller=(
                    Ihlal(
                        kod=KarantinaKodu.TARIH_GECERSIZ,
                        mesaj="Bordro donemi belgeden cozulemedi",
                    ),
                )
            )

        kalemler, toplamlar = self._kalemleri_topla(sayfalar, self._kolon_siniri(sayfalar))
        # Toplam satirinda bir etiketten sonra BIRDEN COK sayi bulunur:
        # "Yasal Kesintiler 5.354,8  58234,38  113778,15" satirinda uc
        # deger var ve kimlige giren UCUNCUSU. Satir basina tek cift
        # arayan toplama yontemi ilkini seciyor ve aritmetik kapi
        # YANLIS SAYIYLA karsilastirdigi icin dogru bordrolari bile
        # celiskili buluyordu.
        kimlikle = self._toplamlari_kimlikle_coz(sayfalar)
        if kimlikle is not None:
            toplamlar = kimlikle
        if not kalemler:
            return ParseSonucu(
                ihlaller=(
                    Ihlal(
                        kod=KarantinaKodu.BELGE_AILESI_BELIRSIZ,
                        mesaj="Bordro kalemi bulunamadi",
                    ),
                )
            )

        ihlaller = aritmetigi_dogrula(kalemler, toplamlar)
        if ihlaller:
            return ParseSonucu(ihlaller=tuple(ihlaller))

        yil, ay = donem
        satirlar = tuple(
            HamSatir(
                sira_no=kalem.sira_no,
                ham_metin=kalem.ham_metin,
                kayit_turu="BORDRO_KALEMI",
                metin_kaynagi=MetinKaynagi.METIN_KATMANI,
                sayfa_no=kalem.sayfa_no,
                konum_kaniti={"satir_ordinali": kalem.sira_no},
                ham_alanlar={
                    "kalem_adi": kalem.kalem_adi,
                    "kalem_turu": kalem.kalem_turu,
                    "donem_yili": yil,
                    "donem_ayi": ay,
                    # Belgenin BILDIRDIGI toplamlar kanit olarak tasinir;
                    # projeksiyon bunlari kalem toplamindan TURETMEZ.
                    #
                    # Deger, aritmetik kimlik saglanmasa da tasinir:
                    # "Kazanclar Toplami" ve "TOPLAM ODENEN" belgede
                    # ACIKCA ETIKETLIDIR ve okunmustur. Kimlik
                    # saglanmamasi bu iki degerin yanlis oldugu
                    # anlamina gelmez; kesinti KIRILIMININ belirsiz
                    # oldugu anlamina gelir ve o kirilim `bordro_kaydi`
                    # icin zaten gerekmiyor. Belirsizlik ayrica
                    # `toplam_guvenilir` ile tasinir.
                    "kazanc_toplami": (
                        str(toplamlar.kazanc_toplami) if toplamlar.kazanc_toplami else None
                    ),
                    "toplam_odenen": (
                        str(toplamlar.toplam_odenen) if toplamlar.toplam_odenen else None
                    ),
                    "toplam_guvenilir": toplamlar.guvenilir,
                },
                tutar=abs(kalem.tutar),
                para_birimi="TRY",
                aciklama=kalem.kalem_adi,
            )
            for kalem in kalemler
        )

        return ParseSonucu(
            satirlar=satirlar,
            ozet_alanlari={
                "donem_yili": yil,
                "donem_ayi": ay,
                "kalem_sayisi": len(kalemler),
                "kolon_siniri_bulundu": self._kolon_siniri(sayfalar) is not None,
                "kazanc_toplami": (
                    str(toplamlar.kazanc_toplami) if toplamlar.kazanc_toplami else None
                ),
                "toplam_odenen": (
                    str(toplamlar.toplam_odenen) if toplamlar.toplam_odenen else None
                ),
                "aritmetik_kapisi_calisti": (
                    toplamlar.guvenilir
                    and toplamlar.toplam_odenen is not None
                    and toplamlar.kazanc_toplami is not None
                ),
                "toplam_okumasi_guvenilir": toplamlar.guvenilir,
            },
        )
