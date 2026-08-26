"""Kart ekstresi parser'lari (import sozlesmesi 5.2, karar K-06).

Bu modulun cekirdegi BOLUM BAGLAMI DURUM MAKINESIDIR (bulgu B-12):
kart bolum basligi bir sonraki basliga kadar BUTUN hareket satirlarina
tasinir. Boylece her `kart_ekstresi_satiri` dogrudan `kart_id` tasir ve
"bu hareket hangi ek karttan geldi?" sorusu cevaplanabilir.

Kart bilinmiyorsa satir ATILMAZ: `kart_sonu` `None` kalir ve satir
`KART_BELIRSIZ` kalite durumuyla kart hesabina bagli kalir (karar K-06).

Iki kurum iki farkli bicim kullanir:

- Halkbank: kart numarasi IKI SATIRA BOLUNUR. Baslik satiri
  'KART NO :1234-56##-' ile biter, son dort SONRAKI satirdadir.
  Tek satirlik eslesme son dordu hic goremez.
- Is Bankasi: 'SANAL KART NO: 1234 **** **** 9012 AD' tek satirdir ve
  kart FORMUNU (SANAL/EK) da bildirir.

Ayrica Is Bankasi kart belgelerinde tutar SONUNDA isaret tasir
('476.99-'); bastaki eksi arayan desen bu satirlarda yonu kaybeder.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from typing import Final

from akilli_kasa.v2.ice_aktarma.cikarici import MetinKaynagi, SayfaMetni
from akilli_kasa.v2.ice_aktarma.desen_registry import desen_al
from akilli_kasa.v2.ice_aktarma.karantina import Ihlal, KarantinaKodu
from akilli_kasa.v2.ice_aktarma.normalizer import TutarBicimi, tutar_normalize
from akilli_kasa.v2.ice_aktarma.sozlesme import HamSatir, ParseSonucu

#: `kart_ekstresi_satiri.kart_cozumleme_yontemi` degerleri.
BOLUM_BAGLAMI: Final[str] = "BOLUM_BAGLAMI"
TEK_KART: Final[str] = "TEK_KART"
COZULEMEDI: Final[str] = "COZULEMEDI"

#: `kart_ekstresi_satiri.kalite_durumu` degerleri.
KALITE_TAM: Final[str] = "TAM"
KALITE_KART_BELIRSIZ: Final[str] = "KART_BELIRSIZ"

#: Kart formu degerleri.
FIZIKSEL: Final[str] = "FIZIKSEL"
SANAL: Final[str] = "SANAL"

#: Hamil turu degerleri.
ASIL: Final[str] = "ASIL"
EK: Final[str] = "EK"


@dataclass(frozen=True, slots=True)
class KartBaglami:
    """Bir bolum basligindan cozulen kart baglami.

    Tam kart numarasi TUTULMAZ; yalniz son dort ve ham baglam kaniti.
    """

    kart_sonu: str | None
    kart_formu: str = FIZIKSEL
    hamil_turu: str = ASIL
    hamil_adi_var_mi: bool = False
    ham_baglam: str = ""

    @property
    def cozuldu_mu(self) -> bool:
        return self.kart_sonu is not None


def _son_dort_bul(metin: str) -> str | None:
    """Birlestirilmis kart metninden son dort rakami cikar.

    Maskeli kart numarasinin SONUNDAKI dort rakam alinir; aradaki
    maskeleme karakterleri ve ayiricilar atlanir.
    """

    gruplar: list[str] = re.findall(r"\d{4}", metin)
    if len(gruplar) < 2:
        # Tek dort rakamli grup varsa bu ON EKTIR (BIN), son dort DEGIL.
        # Son dort bilinmiyorsa kart cozulmemis sayilir.
        return None
    return gruplar[-1]


def isbank_baglami_coz(satir: str) -> KartBaglami | None:
    """Is Bankasi tek satirlik kart bolum basligini coz."""

    eslesme = desen_al("ISBANK_CARD_SECTION").desen.match(satir)
    if eslesme is None:
        return None
    gruplar = eslesme.groupdict()
    form_ham = (gruplar.get("form") or "").upper()
    return KartBaglami(
        kart_sonu=_son_dort_bul(gruplar.get("kart") or ""),
        kart_formu=SANAL if form_ham == "SANAL" else FIZIKSEL,
        hamil_turu=EK if form_ham == "EK" else ASIL,
        hamil_adi_var_mi=bool(gruplar.get("hamil")),
        ham_baglam=satir.strip(),
    )


def halkbank_baglami_coz(satir: str, devam_satiri: str | None) -> KartBaglami | None:
    """Halkbank iki satirlik kart bolum basligini coz.

    Son dort DEVAM SATIRINDADIR; devam satiri verilmezse kart cozulemez.
    """

    eslesme = desen_al("HB_CARD_SECTION").desen.match(satir)
    if eslesme is None:
        return None

    kart_metni = eslesme.group("kart") or ""
    ham = satir.strip()

    if devam_satiri is not None:
        devam = desen_al("KART_DEVAM_SATIRI").desen.match(devam_satiri)
        if devam is not None:
            kart_metni = f"{kart_metni}{devam.group('devam')}"
            ham = f"{ham} {devam_satiri.strip()}"

    return KartBaglami(
        kart_sonu=_son_dort_bul(kart_metni),
        ham_baglam=ham,
    )


@dataclass(frozen=True, slots=True)
class KartHareketi:
    """Bolum baglamiyla iliskilendirilmis hareket satiri."""

    sira_no: int
    sayfa_no: int
    islem_tarihi: date
    tutar: Decimal
    yon: str
    aciklama: str
    ham_metin: str
    baglam: KartBaglami | None
    taksit_sirasi: int | None = None
    toplam_taksit: int | None = None
    tutar_adaylari: tuple[str, ...] = field(default=())


#: Ondalik ayiricisi bicime gore degisen tutar deseni.
_EN_TUTAR = re.compile(r"(?<![\d.,])-?\d{1,3}(?:,\d{3})*\.\d{2}(?![\d.,])")
_TR_TUTAR = re.compile(r"(?<![\d.,])-?\d{1,3}(?:\.\d{3})*,\d{2}(?![\d.,])")


class TutarKolonu(StrEnum):
    """Satirdaki hangi sayi kolonunun PARA oldugu."""

    ILK = "ILK"
    SON = "SON"


#: Para OLMAYAN, sayi tasiyan kolon basliklari (sadakat programlari).
#:
#: Bunlar bir tutar gibi bicimlenir ('0.00', '1.32') ama TL DEGILDIR.
#: Kolon secimi yapilmazsa parser bu puanlari tutar sanir.
_PUAN_KOLONU = re.compile(r"(?i)parafpara|maxipuan|bonus\s*puan|\bmil\b|\bpuan\b")

#: Para tasiyan kolon basligi.
_TUTAR_KOLONU = re.compile(r"(?i)tutar")


def tutar_kolonunu_kanitla(satirlar: list[str]) -> TutarKolonu:
    """Hangi sayi kolonunun TL tutari oldugunu BELGENIN BASLIGINDAN kanitla.

    **Olculen gercek durum: Halkbank kart ekstresi satirlarinin sonunda
    ParafPara puani vardir.** Basligi soyle yazar:

        IslemTarihi Aciklama TUTAR(TL)KALANBORC(TL) /TAKSIT ParafPara

    Satirdaki son sayi alinirsa tutar degil PUAN okunur; olculen sonuc
    Halkbank kart satirlarinin %90'inda tutarin 0.00 cikmasidir. Is
    Bankasi ekstresinde boyle bir kolon yoktur ve tutar sondadir.

    Karar belgenin kendi baslik satirina dayanir: tutar basligi puan
    basligindan ONCE geliyorsa para ILK sayidir. Baslik bulunamazsa
    onceki kanitlanmis davranis (SON) korunur; TAHMIN URETILMEZ.
    """

    for satir in satirlar:
        puan = _PUAN_KOLONU.search(satir)
        if puan is None:
            continue
        tutar = _TUTAR_KOLONU.search(satir)
        if tutar is not None and tutar.start() < puan.start():
            return TutarKolonu.ILK
    return TutarKolonu.SON


#: Halkbank ekstresinde tutardan hemen ONCE gelen alacak isareti.
#:
#: Halkbank sayiyi isaretsiz yazar; alacak satirlarini tutardan once
#: bir '+' ile isaretler ("Hesaptan Odeme - Tesekkur Ederiz + 2,970.00").
_ONEK_ALACAK = re.compile(r"\+\s*$")


def _onek_alacak_mi(kalan: str, konum: int) -> bool:
    """Tutardan hemen onceki metinde alacak isareti var mi?"""

    return bool(_ONEK_ALACAK.search(kalan[max(0, konum - 4) : konum]))


#: Sadakat programi degeri bildiren, TL TUTARI TASIMAYAN satir.
#:
#: "TAKSIDE POS-MAXIPUAN ILAVE:0,35 0,35" satirinda TUTAR kolonu
#: BOSTUR; iki sayi da puandir. Ilki aciklamaya iki nokta ile
#: baglidir, ikincisi MAXIMIL kolonudur.
_PUAN_DEGERI = re.compile(r"(?i)(?:maxipuan|maximil|mil|parafpara|puan)[^0-9]{0,14}:\s*$")

#: Turkce noktali/noktasiz I ciftini ASCII'ye katlayan tablo.
#:
#: Belgede "MAXIMIL" degil "MAXİMİL" yazar. Python'un `re.IGNORECASE`
#: kurali 'İ' ile 'I'yi ESLESTIRMEZ; katlama yapilmazsa desen hicbir
#: Is Bankasi satirini yakalamaz.
_I_KATLAMA = str.maketrans("İıIi", "IiIi")


def puan_satiri_mi(kalan: str, konum: int) -> bool:
    """Secilen sayi TL tutari degil, sadakat programi degeri mi?

    Olculen kanit: iki Is Bankasi ekstresinde satir-ozet farki tam
    olarak bu satirlarin toplamidir (0,95 = 0,35+0,60 ve
    2,58 = 0,45+0,75+0,50+0,50+0,38). Satirlar TL harcamasi sayilirsa
    ekstre mutabakati bu kadar sapiyor.
    """

    return bool(_PUAN_DEGERI.search(kalan[:konum].translate(_I_KATLAMA)))


def aciklamayi_ayikla(kalan: str, tutar_konumu: int) -> str:
    """Satir kalanindan TUTAR KOLONLARINI at, aciklamayi birak.

    Kart satirinin kalani hem isyeri adini hem de tutar kolonlarini
    tasir. Ham kalan oldugu gibi aciklama yapilirsa kullaniciya
    "APPLE.COM/BILL APPLE.COM/BIL IE 719,99 1,44" gorunur; oysa
    719,99 zaten tutar alaninda, 1,44 ise puandir.

    Kesme noktasi secilen tutarin konumudur: tutar kolonlari her iki
    bankada da aciklamadan SONRA gelir. Kesince aciklama bosaliyorsa
    ham kalan korunur; bos bir aciklama, kirli olandan kotudur.
    """

    ayiklanmis = kalan[:tutar_konumu].strip(" -\t")
    return ayiklanmis or kalan.strip()


def _tutari_coz(
    kalan: str, bicim: TutarBicimi, kolon: TutarKolonu = TutarKolonu.SON
) -> tuple[Decimal, str, list[str], int] | None:
    """Satirdan tutar ve EKONOMIK YONU coz.

    Bicim ve kolon BELGEDEN KANITLANMIS olarak gelir; satir icerigine
    bakilarak tahmin EDILMEZ (kural N-03).

    **Donen `yon` KART SAHIBININ bakis acisidir**, belgenin bakiye
    isareti degil: '-' harcama (borc artar), '+' alacak (borc azalir:
    odeme, iade, iptal).

    Bu ayrim zorunludur cunku **ayni bankanin iki belgesi zit isaret
    gelenegi kullanir** ve olculen gercek durum sudur:

    - Ekstrede tutar isaretsizdir ve ALACAK satirlari isaretlenir:
      Halkbank tutardan once '+' koyar, Is Bankasi sayiyi negatif
      yazar ('-100,00' bir iadedir).
    - Donem ici hareketlerde ise sonek isareti kullanilir ve orada
      '-' NORMAL HARCAMADIR ('476.99-'), '+' hesaptan aktarimdir.

    Yani duz bir "eksi ise gider" kurali belgelerin yarisinda ters
    sonuc verir. Kanit: bes Halkbank ekstresinin BESINDE de '+'
    isaretli satirlarin toplami belgenin bildirdigi "Donemsel Alacak
    Kayitlari" degerine kurusu kurusuna esittir.
    """

    secim = 0 if kolon is TutarKolonu.ILK else -1

    sonekli = list(desen_al("SONEK_ISARETLI_TUTAR").desen.finditer(kalan))
    if sonekli:
        secilen = sonekli[secim]
        adaylar = [eslesme.group(0) for eslesme in sonekli]
        sonuc = tutar_normalize(secilen.group("tutar"), bicim)
        if sonuc.deger is not None:
            # Donem ici geleneginde sonek isareti dogrudan yondur.
            return abs(sonuc.deger), secilen.group("yon"), adaylar, secilen.start()

    desen = _EN_TUTAR if bicim is TutarBicimi.INGILIZCE else _TR_TUTAR
    standart = list(desen.finditer(kalan))
    if standart:
        adaylar = [eslesme.group(0) for eslesme in standart]
        secilen = standart[secim]
        if puan_satiri_mi(kalan, secilen.start()):
            # Satir TL tutari tasimiyor; puan degeri para SAYILMAZ.
            return None
        sonuc = tutar_normalize(secilen.group(0), bicim)
        if sonuc.deger is not None:
            alacak = sonuc.deger < 0 or _onek_alacak_mi(kalan, secilen.start())
            return abs(sonuc.deger), "+" if alacak else "-", adaylar, secilen.start()

    return None


def _para_adayi_sayisi(metin: str, desen: re.Pattern[str]) -> int:
    """Metindeki PARA adaylarini say; sadakat degerlerini sayma.

    Olculen gercek durum: bir Is Bankasi donem ici belgesinde neredeyse
    her satir iki puan degeri ("MAXIMIL:0,52 MAXIPUAN:0,02") ve tek bir
    TL tutari ("103.24-") tasir. Puanlar da sayilirsa Turkce bicim ikiye
    bir onde gorunur, bicim kaniti TERSINE doner ve parser butun
    tutarlarin yerine puan okur.
    """

    return sum(1 for eslesme in desen.finditer(metin) if not puan_satiri_mi(metin, eslesme.start()))


def bicimi_kanitla(satirlar: list[str]) -> TutarBicimi:
    """Belgenin tutar bicimini KANITLA (kural N-03).

    **Olculen gercek durum: ayni banka farkli belge ailelerinde farkli
    sayi bicimi kullaniyor.** Halkbank hesap ekstresinde Turkce
    ('1.250,00'), kart ekstresinde Ingilizce ('1,250.00') yaziyor.
    Bicim kuruma gore sabitlenirse kart satirlarinda hicbir tutar
    bulunamaz.

    Karar BELGE DUZEYINDE ve KANITA DAYALI verilir: hangi bicim daha cok
    satirda tutar uretiyorsa o secilir. Bu, satir bazinda locale tahmini
    DEGILDIR; sonuc kanit olarak raporlanir.
    """

    metin = "\n".join(satirlar)
    return (
        TutarBicimi.INGILIZCE
        if _para_adayi_sayisi(metin, _EN_TUTAR) > _para_adayi_sayisi(metin, _TR_TUTAR)
        else TutarBicimi.TURKCE
    )


def ana_karti_coz(sayfalar: list[SayfaMetni]) -> KartBaglami | None:
    """Belge basligindaki ANA KART numarasini coz.

    Bolum basliklarindan ONCEKI satirlar ana karta aittir. Ana kart
    belgenin basliginda bildirilir; bolum basligi olarak yazilmaz.
    """

    desen = re.compile(r"(?i)kart\s*numaras[iı]\s*:?\s*(?P<kart>[\d*Xx\s-]{8,})")
    for sayfa in sayfalar:
        eslesme = desen.search(sayfa.metin)
        if eslesme is None:
            continue
        son_dort = _son_dort_bul(eslesme.group("kart"))
        if son_dort is not None:
            return KartBaglami(
                kart_sonu=son_dort,
                ham_baglam=eslesme.group(0).strip(),
            )
    return None


def _taksit_coz(kalan: str) -> tuple[int | None, int | None]:
    eslesme = desen_al("INSTALLMENT").desen.search(kalan)
    if eslesme is None:
        return None, None
    gruplar = eslesme.groupdict()
    sira = gruplar.get("sira") or gruplar.get("sira2")
    toplam = gruplar.get("toplam") or gruplar.get("toplam2")
    if sira and toplam:
        return int(sira), int(toplam)
    return None, None


#: Kart ekstresi ozet etiketleri -> canonical ozet anahtari.
#:
#: Iki banka ayni bilgiyi farkli adlandirir; etiketler burada tek yerde
#: toplanir. Bir etiket bulunamazsa ilgili deger None kalir ve
#: TURETILMEZ.
KART_OZET_ETIKETLERI: tuple[tuple[str, str], ...] = (
    ("hesap_kesim_tarihi", r"Hesap\s*Kesim\s*Tarihi"),
    ("son_odeme_tarihi", r"Son\s*[OÖ]deme\s*Tarihi"),
    ("donem_borcu", r"Hesap\s*[OÖ]zeti\s*Borcu|Hesap\s*Bakiyesi"),
    ("asgari_odeme", r"[OÖ]denmesi\s*Gereken\s*Asgari\s*Tutar|Asgari\s*[OÖ]deme\s*Tutar[iı]"),
    (
        "onceki_donem_borcu",
        # Iki banka ayni degeri farkli yerde yazar: Halkbank ozet
        # bolumunde, Is Bankasi hareket tablosunun ilk satirinda.
        r"Bir\s*[OÖ]nceki\s*D[oö]nem\s*(?:\n\s*)?Ekstre\s*Borcu"
        r"|B[Iİ]R\s*[OÖ]NCEK[Iİ]\s*HESAP\s*[OÖ]ZET[Iİ]\s*BAK[Iİ]YEN[Iİ]Z",
    ),
    ("donem_ici_borc", r"D[oö]nem\s*[Iİ]çi\s*Bor[cç]\s*Tutar[iı]"),
    ("donemsel_alacak", r"D[oö]nemsel\s*Alacak\s*(?:\n\s*)?Kay[iı]tlar[iı]"),
    ("toplam_ucret_vergi", r"Toplam\s*Faiz,\s*[UÜ]cret,\s*(?:\n\s*)?Vergiler"),
    ("kalan_borc", r"Kalan\s*Hesap\s*[OÖ]zeti\s*Borcu"),
)

#: Bir onceki donemin hesap kesim tarihi.
#:
#: Kart ekstresi donem ARALIGINI bildirmez, yalnizca kesim tarihini
#: bildirir. Halkbank onceki kesim tarihini onceki donem borcunun
#: yanina parantez icinde yazar:
#:
#:     Bir Onceki Donem
#:     (30/01/2026) Ekstre Borcu 1,285.91
#:
#: Bu, donem baslangicini TURETMENIN tek belge ici yoludur; yoksa
#: baslangic bir onceki ekstreden ya da hic bilinemez.
_ONCEKI_KESIM = re.compile(
    r"(?i)Bir\s*[OÖ]nceki\s*D[oö]nem\s*(?:\n\s*)?\((?P<tarih>\d{2}[./]\d{2}[./]\d{4})\)"
)


def onceki_kesim_tarihi(belge_metni: str) -> str | None:
    """Onceki donemin kesim tarihini coz. Yoksa None; TAHMIN EDILMEZ."""

    eslesme = _ONCEKI_KESIM.search(belge_metni)
    return eslesme.group("tarih") if eslesme else None


#: Etiketten sonra gelen ilk tutar. Araya para birimi ve '*' girebilir.
_OZET_DEGER = r"\s*:?\s*[^0-9\-]{0,12}(-?[\d.,]+[.,]\d{2})"

#: Etiketten sonra gelen tarih. Tutar deseniyle AYNI OLAMAZ: '25.07.2026'
#: tutar desenine '25.07' olarak da uyar ve tarih kirpilir.
_OZET_TARIH = r"\s*:?\s*(\d{2}[./]\d{2}[./]\d{4})"


def kart_ozetini_coz(belge_metni: str, bicim: TutarBicimi) -> dict[str, object]:
    """Kart ekstresinin OZET bolumunu coz.

    Bu degerler satirlardan turetilemez (asgari odeme, son odeme
    tarihi) ve ayni zamanda parser'i dogrulayan mutabakat girdisidir:
    olculen gercek durumda bes Halkbank ekstresinin besinde de

        onceki donem borcu + donem ici borc - donemsel alacak
            + toplam ucret/vergi = hesap bakiyesi

    kimligi kurusu kurusuna saglanir. `kimlik_dogrulandi` bu kontrolun
    sonucudur; kontrol yapilamiyorsa None kalir ve BASARILI SAYILMAZ.
    """

    ozet: dict[str, object] = {}
    for anahtar, etiket in KART_OZET_ETIKETLERI:
        tarih_mi = anahtar.endswith("_tarihi")
        # Etiket bir alternasyon icerebilir; gruplanmazsa '|' butun
        # desene yayilir ve deger grubu bos doner.
        kuyruk = _OZET_TARIH if tarih_mi else _OZET_DEGER
        eslesme = re.search(f"(?:{etiket}){kuyruk}", belge_metni, re.IGNORECASE)
        if eslesme is None:
            ozet[anahtar] = None
            continue
        if tarih_mi:
            ozet[anahtar] = eslesme.group(1)
            continue
        sonuc = tutar_normalize(eslesme.group(1), bicim)
        ozet[anahtar] = str(sonuc.deger) if sonuc.deger is not None else None

    ozet["onceki_kesim_tarihi"] = onceki_kesim_tarihi(belge_metni)
    ozet["kimlik_dogrulandi"] = _kimligi_dogrula(ozet)
    return ozet


def _kimligi_dogrula(ozet: dict[str, object]) -> bool | None:
    """Ekstre ozet kimligini dogrula. Eksik veri BASARI SAYILMAZ."""

    gerekli = ("onceki_donem_borcu", "donem_ici_borc", "donemsel_alacak", "donem_borcu")
    if any(ozet.get(ad) is None for ad in gerekli):
        return None
    onceki = Decimal(str(ozet["onceki_donem_borcu"]))
    donem_ici = Decimal(str(ozet["donem_ici_borc"]))
    alacak = Decimal(str(ozet["donemsel_alacak"]))
    borc = Decimal(str(ozet["donem_borcu"]))
    ucret = Decimal(str(ozet["toplam_ucret_vergi"] or "0"))
    return onceki + donem_ici - alacak + ucret == borc


def satir_ozet_mutabakati(
    hareketler: list[KartHareketi], ozet: dict[str, object]
) -> dict[str, object]:
    """Satirlardan hesaplanan bakiyeyi belgenin bildirdigiyle karsilastir.

    Bu, yon cozumlemesinin GERCEK VERIDE dogrulanmasidir:

        onceki donem borcu + Σ(harcama) - Σ(alacak) = donem borcu

    Yon yanlis cozumlenirse iki toplam yer degistirir ve fark
    aciga cikar. Kalan fark GIZLENMEZ; `fark` alaninda raporlanir ve
    mutabakat motoru bunu bir kanit olarak kullanir.

    **Ucret, faiz ve vergi kalemleri AYRICA EKLENMEZ.** Belge bunlari
    ayri bir toplamda ("Toplam Faiz, Ucret, Vergiler") bildirir ama ayni
    tutar hareket satiri olarak da yazilir. Olculen kanit: ucret bildiren
    tek Halkbank ekstresinde satir toplami 14.510,09'dur ve bu, belgenin
    bildirdigi donem ici borc (14.348,86) ile ucret toplaminin (161,23)
    tam olarak kendisidir. Ucret ikinci kez eklenirse fark, kurusu
    kurusuna ucret kadar cikar.
    """

    onceki = ozet.get("onceki_donem_borcu")
    borc = ozet.get("donem_borcu")
    if onceki is None or borc is None:
        return {"satir_ozet_mutabakati": None, "satir_ozet_farki": None}

    harcama = sum((h.tutar for h in hareketler if h.yon == "-"), Decimal(0))
    alacak = sum((h.tutar for h in hareketler if h.yon == "+"), Decimal(0))
    hesaplanan = Decimal(str(onceki)) + harcama - alacak
    fark = hesaplanan - Decimal(str(borc))
    return {
        "satir_ozet_mutabakati": fark == 0,
        "satir_ozet_farki": str(fark),
        "satir_harcama_toplami": str(harcama),
        "satir_alacak_toplami": str(alacak),
    }


class KartEkstresiPdfParserTemeli:
    """Kart ekstresi parser'lari icin ortak govde."""

    ad = "KartEkstresiPdfParserTemeli"
    surum = "3.0"
    belge_ailesi = "KART_EKSTRESI_PDF"
    kurum_deseni = "HALKBANK_ACCOUNT_DETECTOR"
    #: Bolum basligi cok satirli mi (Halkbank) yoksa tek satirli mi (Is Bankasi)?
    cok_satirli_bolum = True

    def _bolumu_coz(self, satir: str, devam: str | None) -> KartBaglami | None:
        if self.cok_satirli_bolum:
            return halkbank_baglami_coz(satir, devam)
        return isbank_baglami_coz(satir)

    #: Bir hareketin devami en fazla kac satira tasabilir?
    #:
    #: Sinir yoksa tutarsiz bir satir sayfa altbilgisini ya da bir
    #: sonraki bolumu yutar.
    azami_devam_satiri = 2

    def _kalani_tamamla(
        self,
        duz: list[tuple[int, str]],
        indeks: int,
        kalan: str,
        bicim: TutarBicimi,
        kolon: TutarKolonu,
    ) -> str:
        """Sonraki satira TASAN hareketin devamini birlestir.

        **Olculen gercek durum: Halkbank kart ekstresinde hareketlerin
        cogu iki satira yayilir.** Isyeri adi uzunsa tutar bir sonraki
        satira duser:

            01/02/2026 BAUHAUS INS.MALZ.EV GER -
            ANKARA 245.00  0.00

        Devam satiri birlestirilmezse bu hareket tutarsiz gorunur ve
        SESSIZCE DUSER. Olculen etki: bes Halkbank ekstresinde 41
        hareketin yalnizca 15'i okunuyordu ve odeme satirlarinin '+'
        isareti devam satirinda kaldigi icin alacak toplami sifir
        cikiyordu.

        Birlestirme yalnizca satirda HENUZ TUTAR YOKSA yapilir; tutari
        olan bir satirin ardina devam eklenirse ikinci bir tutar girer
        ve kolon secimi bozulur.
        """

        if _tutari_coz(kalan, bicim, kolon) is not None:
            return kalan

        satir_deseni = desen_al("KART_ROW_START").desen
        for adim in range(1, self.azami_devam_satiri + 1):
            if indeks + adim >= len(duz):
                break
            sonraki = duz[indeks + adim][1]
            if satir_deseni.match(sonraki) or self._bolumu_coz(sonraki, None) is not None:
                break
            kalan = f"{kalan} {sonraki.strip()}".strip()
            if _tutari_coz(kalan, bicim, kolon) is not None:
                break
        return kalan

    def _hareketleri_topla(  # noqa: C901
        self, sayfalar: list[SayfaMetni]
    ) -> tuple[list[KartHareketi], TutarBicimi]:
        """Bolum baglamini TASIYARAK hareketleri topla (bulgu B-12).

        Aktif kart baglami bir sonraki bolum basligina kadar butun
        satirlara uygulanir.
        """

        satir_deseni = desen_al("KART_ROW_START").desen
        hareketler: list[KartHareketi] = []
        # Bolum basliklarindan ONCEKI satirlar ANA KARTA aittir.
        aktif_baglam: KartBaglami | None = ana_karti_coz(sayfalar)
        sira = 0

        duz: list[tuple[int, str]] = [
            (sayfa.sayfa_no, satir) for sayfa in sayfalar for satir in sayfa.satirlar
        ]
        bicim = bicimi_kanitla([satir for _, satir in duz])
        kolon = tutar_kolonunu_kanitla([satir for _, satir in duz])

        for indeks, (sayfa_no, ham) in enumerate(duz):
            devam = duz[indeks + 1][1] if indeks + 1 < len(duz) else None
            yeni_baglam = self._bolumu_coz(ham, devam)
            if yeni_baglam is not None:
                # Bolum basligi: baglam DEGISIR ve sonraki satirlara tasinir.
                aktif_baglam = yeni_baglam
                continue

            eslesme = satir_deseni.match(ham)
            if eslesme is None:
                continue

            gruplar = eslesme.groupdict()
            try:
                islem_tarihi = date(int(gruplar["yil"]), int(gruplar["ay"]), int(gruplar["gun"]))
            except ValueError:
                continue

            kalan = self._kalani_tamamla(duz, indeks, gruplar.get("kalan") or "", bicim, kolon)
            cozum = _tutari_coz(kalan, bicim, kolon)
            if cozum is None:
                continue
            tutar, yon, adaylar, tutar_konumu = cozum
            taksit_sirasi, toplam_taksit = _taksit_coz(kalan)

            sira += 1
            hareketler.append(
                KartHareketi(
                    sira_no=sira,
                    sayfa_no=sayfa_no,
                    islem_tarihi=islem_tarihi,
                    tutar=tutar,
                    yon=yon,
                    aciklama=aciklamayi_ayikla(kalan, tutar_konumu),
                    ham_metin=ham,
                    baglam=aktif_baglam,
                    taksit_sirasi=taksit_sirasi,
                    toplam_taksit=toplam_taksit,
                    tutar_adaylari=tuple(adaylar),
                )
            )
        return hareketler, bicim

    def parse(self, yol: Path, sayfalar: list[SayfaMetni]) -> ParseSonucu:
        """Kart ekstresini cozumle. HICBIR VERITABANI ISLEMI YAPMAZ."""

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
        if not desen_al(self.kurum_deseni).desen.search(tam_metin):
            return ParseSonucu(
                ihlaller=(
                    Ihlal(
                        kod=KarantinaKodu.BELGE_AILESI_BELIRSIZ,
                        mesaj="Kurum capasi belgede bulunamadi",
                    ),
                )
            )

        hareketler, bicim = self._hareketleri_topla(sayfalar)
        ozet = kart_ozetini_coz(tam_metin, bicim)
        if not hareketler:
            return ParseSonucu(
                ihlaller=(
                    Ihlal(
                        kod=KarantinaKodu.BELGE_AILESI_BELIRSIZ,
                        mesaj="Kart hareketi bulunamadi",
                    ),
                )
            )

        # Belgede tek bir kart baglami varsa butun satirlara TEK_KART
        # yontemiyle uygulanabilir.
        baglamlar = {
            hareket.baglam.kart_sonu
            for hareket in hareketler
            if hareket.baglam and hareket.baglam.cozuldu_mu
        }
        tek_kart = len(baglamlar) == 1

        satirlar: list[HamSatir] = []
        belirsiz = 0

        for hareket in hareketler:
            baglam = hareket.baglam
            if baglam is not None and baglam.cozuldu_mu:
                kart_sonu = baglam.kart_sonu
                yontem = TEK_KART if tek_kart else BOLUM_BAGLAMI
                kalite = KALITE_TAM
            else:
                # Kart bilinmiyorsa satir ATILMAZ (karar K-06).
                kart_sonu = None
                yontem = COZULEMEDI
                kalite = KALITE_KART_BELIRSIZ
                belirsiz += 1

            satirlar.append(
                HamSatir(
                    sira_no=hareket.sira_no,
                    ham_metin=hareket.ham_metin,
                    kayit_turu="KART_EKSTRESI_SATIRI",
                    metin_kaynagi=MetinKaynagi.METIN_KATMANI,
                    sayfa_no=hareket.sayfa_no,
                    konum_kaniti={"satir_ordinali": hareket.sira_no},
                    ham_alanlar={
                        "yon": hareket.yon,
                        "tutar_adaylari": list(hareket.tutar_adaylari),
                        "taksit_sirasi": hareket.taksit_sirasi,
                        "toplam_taksit": hareket.toplam_taksit,
                        "kart_cozumleme_yontemi": yontem,
                        "kalite_durumu": kalite,
                        "aciklama_ham": hareket.aciklama,
                    },
                    islem_tarihi=hareket.islem_tarihi,
                    tutar=hareket.tutar,
                    para_birimi="TRY",
                    aciklama=hareket.aciklama,
                    bolum_baglami=(
                        {
                            "kart_sonu": kart_sonu,
                            "kart_formu": baglam.kart_formu,
                            "hamil_turu": baglam.hamil_turu,
                            "ham_baglam": baglam.ham_baglam,
                        }
                        if baglam is not None
                        else None
                    ),
                )
            )

        return ParseSonucu(
            satirlar=tuple(satirlar),
            ozet_alanlari={
                **ozet,
                **satir_ozet_mutabakati(hareketler, ozet),
                "hareket_sayisi": len(satirlar),
                "kart_baglami_sayisi": len(baglamlar),
                "kart_belirsiz_satir": belirsiz,
                "tutar_bicimi": bicim.value,
                "sayfa_sayisi": len(sayfalar),
            },
        )


class HalkbankKartEkstresiPdfParserV2(KartEkstresiPdfParserTemeli):
    """Halkbank kart ekstresi parser'i. Bolum basligi IKI SATIRLIDIR."""

    ad = "HalkbankKartEkstresiPdfParserV2"
    surum = "3.0"
    kurum_deseni = "HALKBANK_ACCOUNT_DETECTOR"
    cok_satirli_bolum = True


class IsbankKartEkstresiPdfParserV2(KartEkstresiPdfParserTemeli):
    """Is Bankasi kart ekstresi parser'i. Bolum basligi TEK SATIRLIDIR."""

    ad = "IsbankKartEkstresiPdfParserV2"
    surum = "3.0"
    kurum_deseni = "ISBANK_ACCOUNT_DETECTOR"
    cok_satirli_bolum = False


class IsbankKartDonemIciPdfParserV2(IsbankKartEkstresiPdfParserV2):
    """Is Bankasi donem ici hareketler parser'i.

    Kesilmemis donemin kanididir. Urettigi islemler `GECICI_DONEM_ICI`
    kaynak niteligiyle isaretlenir; sonraki ekstre geldiginde mutabakat
    adayi uretilir ve ekstre OTORITE olur (dogrulama V-K6).
    """

    ad = "IsbankKartDonemIciPdfParserV2"
    surum = "3.0"
    belge_ailesi = "KART_DONEM_ICI_HAREKETLER_PDF"
