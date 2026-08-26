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


def _tutari_coz(
    kalan: str, bicim: TutarBicimi, kolon: TutarKolonu = TutarKolonu.SON
) -> tuple[Decimal, str, list[str]] | None:
    """Satirdan tutar ve yonu coz.

    Bicim BELGEDEN KANITLANMIS olarak gelir; satir icerigine bakilarak
    tahmin EDILMEZ (kural N-03). `kolon` da ayni sekilde belgenin
    basligindan kanitlanir (bkz. `tutar_kolonunu_kanitla`).

    Isaret ONDE veya ARKADA olabilir: Is Bankasi kart belgeleri tutari
    '476.99-' seklinde sonek isaretiyle yazar.
    """

    secim = 0 if kolon is TutarKolonu.ILK else -1

    sonekli = list(desen_al("SONEK_ISARETLI_TUTAR").desen.finditer(kalan))
    if sonekli:
        secilen = sonekli[secim]
        adaylar = [eslesme.group(0) for eslesme in sonekli]
        sonuc = tutar_normalize(secilen.group("tutar"), bicim)
        if sonuc.deger is not None:
            return abs(sonuc.deger), secilen.group("yon"), adaylar

    desen = _EN_TUTAR if bicim is TutarBicimi.INGILIZCE else _TR_TUTAR
    standart = list(desen.finditer(kalan))
    if standart:
        adaylar = [eslesme.group(0) for eslesme in standart]
        sonuc = tutar_normalize(standart[secim].group(0), bicim)
        if sonuc.deger is not None:
            yon = "-" if sonuc.deger < 0 else "+"
            return abs(sonuc.deger), yon, adaylar

    return None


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
        if len(_EN_TUTAR.findall(metin)) > len(_TR_TUTAR.findall(metin))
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


class KartEkstresiPdfParserTemeli:
    """Kart ekstresi parser'lari icin ortak govde."""

    ad = "KartEkstresiPdfParserTemeli"
    surum = "2.1"
    belge_ailesi = "KART_EKSTRESI_PDF"
    kurum_deseni = "HALKBANK_ACCOUNT_DETECTOR"
    #: Bolum basligi cok satirli mi (Halkbank) yoksa tek satirli mi (Is Bankasi)?
    cok_satirli_bolum = True

    def _bolumu_coz(self, satir: str, devam: str | None) -> KartBaglami | None:
        if self.cok_satirli_bolum:
            return halkbank_baglami_coz(satir, devam)
        return isbank_baglami_coz(satir)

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

            kalan = gruplar.get("kalan") or ""
            cozum = _tutari_coz(kalan, bicim, kolon)
            if cozum is None:
                continue
            tutar, yon, adaylar = cozum
            taksit_sirasi, toplam_taksit = _taksit_coz(kalan)

            sira += 1
            hareketler.append(
                KartHareketi(
                    sira_no=sira,
                    sayfa_no=sayfa_no,
                    islem_tarihi=islem_tarihi,
                    tutar=tutar,
                    yon=yon,
                    aciklama=kalan.strip(),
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
    surum = "2.1"
    kurum_deseni = "HALKBANK_ACCOUNT_DETECTOR"
    cok_satirli_bolum = True


class IsbankKartEkstresiPdfParserV2(KartEkstresiPdfParserTemeli):
    """Is Bankasi kart ekstresi parser'i. Bolum basligi TEK SATIRLIDIR."""

    ad = "IsbankKartEkstresiPdfParserV2"
    surum = "2.1"
    kurum_deseni = "ISBANK_ACCOUNT_DETECTOR"
    cok_satirli_bolum = False


class IsbankKartDonemIciPdfParserV2(IsbankKartEkstresiPdfParserV2):
    """Is Bankasi donem ici hareketler parser'i.

    Kesilmemis donemin kanididir. Urettigi islemler `GECICI_DONEM_ICI`
    kaynak niteligiyle isaretlenir; sonraki ekstre geldiginde mutabakat
    adayi uretilir ve ekstre OTORITE olur (dogrulama V-K6).
    """

    ad = "IsbankKartDonemIciPdfParserV2"
    surum = "2.1"
    belge_ailesi = "KART_DONEM_ICI_HAREKETLER_PDF"
