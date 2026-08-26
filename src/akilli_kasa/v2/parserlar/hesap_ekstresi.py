"""Banka hesap ekstresi parser'lari (import sozlesmesi 5.1).

Zorunlu dogrulamalar:

    V-H1  IBAN mod-97
    V-H2  Urun referans tutarliligi
    V-H3  acilis + hareketler = kapanis  (tolerans 0.01)
    V-H4  Varsa her satir sonrasi bakiye zinciri
    V-H5  Ek hesap limiti/bakiyesi ISLEM DEGILDIR -> yalniz snapshot
    V-H6  Kendi hesaplari arasi transfer CIFT SAYILMAZ

**Tutar kolonu semantigi VARSAYILMAZ, KANITLANIR.** Belgede satir basina
birden cok tutar bulunur ve hangisinin hareket, hangisinin yurutulen
bakiye oldugu belgeye gore degisir. Parser adaylari dener ve BAKIYE
ZINCIRINI saglayan yerlesimi secer; hicbiri saglamazsa zincir dogrulamasi
yapilmaz ve satir sonrasi bakiye NULL kalir (hesaplanmaz).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime, time
from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from typing import Final

from akilli_kasa.v2.ice_aktarma.cikarici import MetinKaynagi, SayfaMetni
from akilli_kasa.v2.ice_aktarma.desen_registry import desen_al
from akilli_kasa.v2.ice_aktarma.karantina import Ihlal, KarantinaKodu
from akilli_kasa.v2.ice_aktarma.normalizer import (
    TutarBicimi,
    baslik_normalize,
    tutar_normalize,
)
from akilli_kasa.v2.ice_aktarma.sozlesme import HamSatir, ParseSonucu
from akilli_kasa.v2.ice_aktarma.validator import yaklasik_esit

#: Bakiye zinciri dogrulamasinda kabul edilen tolerans.
ZINCIR_TOLERANSI: Final[Decimal] = Decimal("0.01")

#: Ek hesap limiti/bakiyesi ISLEM URETMEZ; bu etiketler snapshot'a gider.
SNAPSHOT_ETIKETLERI: Final[tuple[str, ...]] = (
    "ek hesap limiti",
    "kredili mevduat limiti",
    "kullanilabilir bakiye",
    "bloke tutari",
)


@dataclass(frozen=True, slots=True)
class EkstreBasligi:
    """Belge basligindan okunan alanlar."""

    alanlar: dict[str, str] = field(default_factory=dict)

    def deger(self, *etiketler: str) -> str | None:
        """Verilen etiketlerden ilk eslesen degeri dondur."""

        for etiket in etiketler:
            deger = self.alanlar.get(baslik_normalize(etiket))
            if deger:
                return deger
        return None


@dataclass(frozen=True, slots=True)
class HareketSatiri:
    """Cozumlenmis tek hareket satiri."""

    sira_no: int
    sayfa_no: int
    islem_tarihi: date
    islem_saati: time | None
    tutar: Decimal
    satir_sonrasi_bakiye: Decimal | None
    aciklama: str
    ham_metin: str
    tutar_adaylari: tuple[Decimal, ...]


def basligi_coz(sayfa_metni: str) -> EkstreBasligi:
    """Belge basligindaki `Etiket : Deger` satirlarini coz."""

    alanlar: dict[str, str] = {}
    for eslesme in desen_al("ETIKETLI_ALAN").desen.finditer(sayfa_metni):
        etiket = baslik_normalize(eslesme.group("etiket"))
        deger = eslesme.group("deger").strip()
        if etiket and deger and etiket not in alanlar:
            alanlar[etiket] = deger
    return EkstreBasligi(alanlar)


#: Donem araligini bildiren metin. Iki banka ayni bilgiyi farkli
#: etiketle yazar: Halkbank "Donemi", Is Bankasi "Tarih Araligi".
#: Aradaki saat bilgisi (Is Bankasi) yok sayilir; donem GUN bazlidir.
_DONEM_ARALIGI = re.compile(
    r"(?i)(?:d[oö]nemi|tarih\s*aral[iı][gğ][iı])\s*:?\s*"
    r"(?P<bas>\d{2}[./]\d{2}[./]\d{4})(?:\s+\d{2}:\d{2})?\s*-\s*"
    r"(?P<bit>\d{2}[./]\d{2}[./]\d{4})"
)


def _tarihi_coz(ham: str) -> date | None:
    """`gg.aa.yyyy` ya da `gg/aa/yyyy` tarihini coz. TAHMIN URETMEZ."""

    parcalar = re.split(r"[./]", ham)
    if len(parcalar) != 3:
        return None
    try:
        return date(int(parcalar[2]), int(parcalar[1]), int(parcalar[0]))
    except ValueError:
        return None


def donem_araligini_coz(belge_metni: str) -> tuple[date | None, date | None]:
    """Belgenin bildirdigi donem araligini coz.

    Donem DOSYA ADINDAN ya da hareket tarihlerinin en kucugu/en
    buyugunden TURETILMEZ: hareketsiz bir gun araligin basinda ya da
    sonunda olabilir ve turetilen donem belgeninkinden dar cikar.
    """

    eslesme = _DONEM_ARALIGI.search(belge_metni)
    if eslesme is None:
        return None, None
    return _tarihi_coz(eslesme.group("bas")), _tarihi_coz(eslesme.group("bit"))


def _tutarlari_bul(metin: str) -> list[Decimal]:
    """Satirdaki tam ondalikli tutar adaylarini sirayla dondur."""

    adaylar: list[Decimal] = []
    for eslesme in desen_al("SATIR_TUTARI").desen.finditer(metin):
        sonuc = tutar_normalize(eslesme.group(0), TutarBicimi.TURKCE)
        if sonuc.deger is not None:
            adaylar.append(sonuc.deger)
    return adaylar


class ZincirYonu(StrEnum):
    """Ekstre satirlarinin kronolojik sirasi.

    Ekstreler her iki yonde de gelebilir: Halkbank ARTAN, Is Bankasi
    AZALAN sirada yazar. Yon varsayilamaz, KANITLANIR.
    """

    ARTAN = "ARTAN"
    AZALAN = "AZALAN"


@dataclass(frozen=True, slots=True)
class BakiyeYerlesimi:
    """Kanitlanmis tutar/bakiye kolon yerlesimi."""

    tutar_indeksi: int
    bakiye_indeksi: int
    yon: ZincirYonu
    dogrulanan_gecis: int
    degerlendirilen_gecis: int

    @property
    def oran(self) -> float:
        if not self.degerlendirilen_gecis:
            return 0.0
        return self.dogrulanan_gecis / self.degerlendirilen_gecis


#: Yerlesimin kanitlanmis sayilmasi icin gereken en az dogrulama orani.
YERLESIM_ESIGI: Final[float] = 0.80

#: Yerlesimin kanitlanmis sayilmasi icin gereken en az gecis sayisi.
ASGARI_GECIS: Final[int] = 5


def _yerlesimi_puanla(
    satirlar: list[HareketSatiri],
    tutar_indeksi: int,
    bakiye_indeksi: int,
    yon: ZincirYonu,
) -> tuple[int, int]:
    """Bir yerlesimin kac gecisi dogruladigini say.

    Yalniz IKI SATIRDA DA gerekli adaylar bulunan gecisler degerlendirilir;
    eksik veri zinciri CURUTMEZ, yalniz kanit saglamaz.
    """

    dogrulanan = degerlendirilen = 0
    for onceki, sonraki in zip(satirlar, satirlar[1:], strict=False):
        gerekli = max(tutar_indeksi, bakiye_indeksi)
        if len(onceki.tutar_adaylari) <= gerekli or len(sonraki.tutar_adaylari) <= gerekli:
            continue
        degerlendirilen += 1
        if yon is ZincirYonu.ARTAN:
            beklenen = onceki.tutar_adaylari[bakiye_indeksi] + sonraki.tutar_adaylari[tutar_indeksi]
            gercek = sonraki.tutar_adaylari[bakiye_indeksi]
        else:
            beklenen = sonraki.tutar_adaylari[bakiye_indeksi] + onceki.tutar_adaylari[tutar_indeksi]
            gercek = onceki.tutar_adaylari[bakiye_indeksi]
        if yaklasik_esit(beklenen, gercek, ZINCIR_TOLERANSI):
            dogrulanan += 1
    return dogrulanan, degerlendirilen


def yerlesimi_kanitla(satirlar: list[HareketSatiri]) -> BakiyeYerlesimi | None:
    """Bakiye zincirini saglayan yerlesimi ve yonu KANITLA.

    Semantik varsayilmaz: hangi kolonun hareket, hangisinin yurutulen
    bakiye oldugu ve satirlarin hangi yonde siralandigi, zinciri saglayan
    yerlesim aranarak bulunur.

    Hicbir yerlesim esigi gecemezse `None` doner; bu durumda satir sonrasi
    bakiye HESAPLANMAZ ve NULL kalir (dogrulama V-H4).
    """

    if len(satirlar) < 2:
        return None

    azami = max((len(satir.tutar_adaylari) for satir in satirlar), default=0)
    en_iyi: BakiyeYerlesimi | None = None

    for tutar_indeksi in range(min(azami, 4)):
        for bakiye_indeksi in range(min(azami, 4)):
            if tutar_indeksi == bakiye_indeksi:
                continue
            for yon in ZincirYonu:
                dogrulanan, degerlendirilen = _yerlesimi_puanla(
                    satirlar, tutar_indeksi, bakiye_indeksi, yon
                )
                aday = BakiyeYerlesimi(
                    tutar_indeksi=tutar_indeksi,
                    bakiye_indeksi=bakiye_indeksi,
                    yon=yon,
                    dogrulanan_gecis=dogrulanan,
                    degerlendirilen_gecis=degerlendirilen,
                )
                if aday.dogrulanan_gecis < ASGARI_GECIS or aday.oran < YERLESIM_ESIGI:
                    continue
                if en_iyi is None or aday.dogrulanan_gecis > en_iyi.dogrulanan_gecis:
                    en_iyi = aday

    return en_iyi


#: Zincir celiskisinin belgeyi karantinaya atacagi oran.
#:
#: **Olculen gercek durum: 173 hareketlik bir Is Bankasi ekstresinde 5
#: satir zincirle celisiyor ve butun belge karantinaya atiliyordu.**
#: 168 saglam hareket, %3'luk bir tutarsizlik yuzunden kayboluyordu.
#:
#: Birkac celiski gercek dunyaya aittir: ayni gun icindeki siralama,
#: duzeltme kaydi, bankanin kendi ara toplami. Cok sayida celiski ise
#: baska bir sey soyler -- kolon yerlesimi yanlis kanitlanmistir ve
#: okunan sayilar sanildigi sey degildir.
#:
#: Bu yuzden karantina karari SAYIYA degil ORANA baglidir. Esigin
#: altinda kalan celiskiler satir duzeyinde isaretlenir; belge islenir.
ZINCIR_KARANTINA_ORANI: Final[float] = 0.20


def zincir_ihlali_satirlari(ihlaller: list[Ihlal]) -> set[int]:
    """Zincirle celisen satir numaralarini dondur."""

    return {ihlal.satir_no for ihlal in ihlaller if ihlal.satir_no is not None}


def zinciri_dogrula(satirlar: list[HareketSatiri], yerlesim: BakiyeYerlesimi) -> list[Ihlal]:
    """Kanitlanmis yerlesim altinda zinciri satir satir dogrula (V-H4).

    Yalniz IKI SATIRDA DA veri bulunan gecisler denetlenir: eksik veri
    ihlal DEGILDIR, celisen veri ihlaldir.
    """

    ihlaller: list[Ihlal] = []
    gerekli = max(yerlesim.tutar_indeksi, yerlesim.bakiye_indeksi)

    for onceki, sonraki in zip(satirlar, satirlar[1:], strict=False):
        if len(onceki.tutar_adaylari) <= gerekli or len(sonraki.tutar_adaylari) <= gerekli:
            continue
        if yerlesim.yon is ZincirYonu.ARTAN:
            beklenen = (
                onceki.tutar_adaylari[yerlesim.bakiye_indeksi]
                + sonraki.tutar_adaylari[yerlesim.tutar_indeksi]
            )
            gercek = sonraki.tutar_adaylari[yerlesim.bakiye_indeksi]
            hedef = sonraki
        else:
            beklenen = (
                sonraki.tutar_adaylari[yerlesim.bakiye_indeksi]
                + onceki.tutar_adaylari[yerlesim.tutar_indeksi]
            )
            gercek = onceki.tutar_adaylari[yerlesim.bakiye_indeksi]
            hedef = onceki
        if not yaklasik_esit(beklenen, gercek, ZINCIR_TOLERANSI):
            ihlaller.append(
                Ihlal(
                    kod=KarantinaKodu.BAKIYE_ZINCIRI_TUTARSIZ,
                    mesaj="Satir sonrasi bakiye zinciri tutmuyor",
                    satir_no=hedef.sira_no,
                    sayfa_no=hedef.sayfa_no,
                    beklenen=str(beklenen),
                    gorulen=str(gercek),
                )
            )
    return ihlaller


class HesapEkstresiPdfParserTemeli:
    """Hesap ekstresi parser'lari icin ortak govde."""

    ad = "HesapEkstresiPdfParserTemeli"
    surum = "2.2"
    belge_ailesi = "BANKA_HESAP_EKSTRESI_PDF"
    #: Hareket satiri desen anahtari; alt sinif belirler.
    satir_deseni = "HB_ROW_START"
    #: Kurum capa deseni.
    kurum_deseni = "HALKBANK_ACCOUNT_DETECTOR"

    def _hareketleri_topla(self, sayfalar: list[SayfaMetni]) -> list[HareketSatiri]:
        """Tarih baslangicli satirlari topla; aciklama bloklarini birlestir."""

        desen = desen_al(self.satir_deseni).desen
        satirlar: list[HareketSatiri] = []
        sira = 0

        for sayfa in sayfalar:
            for ham in sayfa.satirlar:
                eslesme = desen.match(ham)
                if eslesme is None:
                    # Tarih baslangicli olmayan satir, onceki hareketin
                    # aciklama devamidir; ham metinde korunur.
                    if satirlar and ham.strip():
                        onceki = satirlar[-1]
                        satirlar[-1] = HareketSatiri(
                            sira_no=onceki.sira_no,
                            sayfa_no=onceki.sayfa_no,
                            islem_tarihi=onceki.islem_tarihi,
                            islem_saati=onceki.islem_saati,
                            tutar=onceki.tutar,
                            satir_sonrasi_bakiye=onceki.satir_sonrasi_bakiye,
                            aciklama=f"{onceki.aciklama} {ham.strip()}".strip(),
                            ham_metin=f"{onceki.ham_metin}\n{ham}",
                            tutar_adaylari=onceki.tutar_adaylari,
                        )
                    continue

                gruplar = eslesme.groupdict()
                try:
                    islem_tarihi = date(
                        int(gruplar["yil"]), int(gruplar["ay"]), int(gruplar["gun"])
                    )
                except ValueError:
                    # Gecersiz tarih TAHMIN EDILMEZ; satir atlanir ve
                    # cagiran karantina uretir.
                    continue

                saat: time | None = None
                if gruplar.get("saat") and gruplar.get("dakika"):
                    saat = time(int(gruplar["saat"]), int(gruplar["dakika"]))

                kalan = gruplar.get("kalan") or ""
                adaylar = _tutarlari_bul(kalan)
                if not adaylar:
                    continue

                sira += 1
                satirlar.append(
                    HareketSatiri(
                        sira_no=sira,
                        sayfa_no=sayfa.sayfa_no,
                        islem_tarihi=islem_tarihi,
                        islem_saati=saat,
                        tutar=adaylar[0],
                        satir_sonrasi_bakiye=None,
                        aciklama=kalan.strip(),
                        ham_metin=ham,
                        tutar_adaylari=tuple(adaylar),
                    )
                )
        return satirlar

    #: Belgenin bildirdigi guncel bakiye etiketleri (banka bazli).
    bakiye_etiketleri: tuple[str, ...] = ("Hesap Bakiyesi", "Mevcut Bakiye")
    #: Para birimi etiketleri.
    para_birimi_etiketleri: tuple[str, ...] = ("Para Birimi", "Hesap Dovizi", "Doviz Cinsi")

    def _ozeti_coz(
        self,
        tam_metin: str,
        baslik: EkstreBasligi,
        hareketler: list[HareketSatiri],
        yerlesim: BakiyeYerlesimi | None,
    ) -> dict[str, object]:
        """Belgenin SATIR DISI bildirdigi ozet degerleri coz.

        **Acilis bakiyesi hicbir hesap ekstresinde YAZMAZ.** Iki banka da
        yalnizca guncel bakiyeyi bildirir. Sema ise `hesap_ekstresi`
        icin acilis bakiyesini zorunlu tutar.

        Acilis bakiyesi burada KANITLANMIS bakiye zincirinden turetilir:
        kronolojik ilk hareketin satir sonrasi bakiyesinden o hareketin
        isaretli tutari cikarilir. Bu bir tahmin degildir; zincirin
        kendisi ayrica dogrulanmistir. Zincir kanitlanmamissa acilis
        bakiyesi None kalir ve UYDURULMAZ.

        Kapanis bakiyesi belgenin bildirdigi bakiyeyle karsilastirilir;
        sonuc `kapanis_dogrulandi` olarak kanit halinde raporlanir.
        """

        donem_bas, donem_bit = donem_araligini_coz(tam_metin)
        ham_bakiye = baslik.deger(*self.bakiye_etiketleri)
        bildirilen = tutar_normalize(ham_bakiye, TutarBicimi.TURKCE).deger if ham_bakiye else None

        acilis: Decimal | None = None
        kapanis: Decimal | None = None
        if yerlesim is not None and hareketler:
            # Zincir yonu kanitlanmistir: ARTAN'da ilk satir en eski,
            # AZALAN'da son satir en eskidir.
            kronolojik = (
                hareketler if yerlesim.yon is ZincirYonu.ARTAN else list(reversed(hareketler))
            )
            ilk, son = kronolojik[0], kronolojik[-1]
            gerekli = max(yerlesim.tutar_indeksi, yerlesim.bakiye_indeksi)
            if len(ilk.tutar_adaylari) > gerekli and len(son.tutar_adaylari) > gerekli:
                acilis = (
                    ilk.tutar_adaylari[yerlesim.bakiye_indeksi]
                    - ilk.tutar_adaylari[yerlesim.tutar_indeksi]
                )
                kapanis = son.tutar_adaylari[yerlesim.bakiye_indeksi]

        return {
            "donem_baslangici": donem_bas.isoformat() if donem_bas else None,
            "donem_bitisi": donem_bit.isoformat() if donem_bit else None,
            "para_birimi": baslik.deger(*self.para_birimi_etiketleri) or "TRY",
            "bildirilen_bakiye": str(bildirilen) if bildirilen is not None else None,
            "acilis_bakiyesi": str(acilis) if acilis is not None else None,
            "kapanis_bakiyesi": str(kapanis) if kapanis is not None else None,
            "kapanis_dogrulandi": (
                None if (kapanis is None or bildirilen is None) else kapanis == bildirilen
            ),
        }

    def parse(self, yol: Path, sayfalar: list[SayfaMetni]) -> ParseSonucu:
        """Ekstreyi cozumle. HICBIR VERITABANI ISLEMI YAPMAZ."""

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

        baslik = basligi_coz(sayfalar[0].metin)
        hareketler = self._hareketleri_topla(sayfalar)
        if not hareketler:
            return ParseSonucu(
                ihlaller=(
                    Ihlal(
                        kod=KarantinaKodu.BELGE_AILESI_BELIRSIZ,
                        mesaj="Hareket satiri bulunamadi",
                    ),
                )
            )

        yerlesim = yerlesimi_kanitla(hareketler)
        zincir_ihlalleri = zinciri_dogrula(hareketler, yerlesim) if yerlesim is not None else []
        # Celiski ORANI esigin altindaysa belge islenir ve celisen
        # satirlar tek tek isaretlenir; 168 saglam hareket 5 celiski
        # yuzunden kaybolmaz.
        celisen_satirlar = zincir_ihlali_satirlari(zincir_ihlalleri)
        celiski_orani = len(celisen_satirlar) / len(hareketler) if hareketler else 0.0
        belge_karantinada = celiski_orani > ZINCIR_KARANTINA_ORANI
        ozet = self._ozeti_coz(tam_metin, baslik, hareketler, yerlesim)
        ham_satirlar: list[HamSatir] = []

        for hareket in hareketler:
            tutar = hareket.tutar
            bakiye: Decimal | None = None
            if yerlesim is not None:
                gerekli = max(yerlesim.tutar_indeksi, yerlesim.bakiye_indeksi)
                if len(hareket.tutar_adaylari) > gerekli:
                    tutar = hareket.tutar_adaylari[yerlesim.tutar_indeksi]
                    bakiye = hareket.tutar_adaylari[yerlesim.bakiye_indeksi]

            islem_zamani = (
                datetime.combine(hareket.islem_tarihi, hareket.islem_saati)
                if hareket.islem_saati is not None
                else None
            )

            ham_satirlar.append(
                HamSatir(
                    sira_no=hareket.sira_no,
                    ham_metin=hareket.ham_metin,
                    kayit_turu="HESAP_HAREKETI",
                    metin_kaynagi=MetinKaynagi.METIN_KATMANI,
                    sayfa_no=hareket.sayfa_no,
                    konum_kaniti={"satir_ordinali": hareket.sira_no},
                    ham_alanlar={
                        "tutar_adaylari": [str(x) for x in hareket.tutar_adaylari],
                        "yerlesim_kanitlandi": yerlesim is not None,
                        # Ekonomik yon BELGEDEN gelir. `tutar` mutlak
                        # deger olarak yazildigi icin isaret burada
                        # korunmazsa geri kazanilamaz ve butun gelirler
                        # gider gorunur.
                        "yon": "-" if tutar < 0 else "+",
                        # Belgede bakiye zinciri varsa KORUNUR; yoksa None
                        # kalir ve HESAPLANMAZ (dogrulama V-H4).
                        "satir_sonrasi_bakiye": str(bakiye) if bakiye is not None else None,
                        # Bu satir bakiye zinciriyle CELISIYOR mu?
                        # Celiski satirin atilmasi demek degildir; ham
                        # kanit korunur ve isaret projeksiyona tasinir.
                        "bakiye_zinciri_celisiyor": hareket.sira_no in celisen_satirlar,
                        "aciklama_ham": hareket.aciklama,
                    },
                    islem_tarihi=hareket.islem_tarihi,
                    islem_zamani=islem_zamani,
                    tutar=abs(tutar),
                    para_birimi=baslik.deger("Para Birimi", "Hesap Dovizi") or "TRY",
                    aciklama=hareket.aciklama,
                )
            )

        return ParseSonucu(
            satirlar=tuple(ham_satirlar),
            ozet_alanlari={
                **ozet,
                "baslik_alan_sayisi": len(baslik.alanlar),
                "bakiye_zinciri_kanitlandi": yerlesim is not None,
                "zincir_yonu": yerlesim.yon.value if yerlesim else None,
                "zincir_dogrulama_orani": (round(yerlesim.oran, 4) if yerlesim else None),
                "zincir_ihlali": len(zincir_ihlalleri),
                "zincir_celisen_satir": len(celisen_satirlar),
                "zincir_celiski_orani": round(celiski_orani, 4),
                "hareket_sayisi": len(ham_satirlar),
                "sayfa_sayisi": len(sayfalar),
            },
            # Ihlal listesi YALNIZCA belge karantinaya gidiyorsa
            # doldurulur; aksi halde celiski satir duzeyinde tasinir ve
            # belgenin tamami kaybolmaz.
            ihlaller=tuple(zincir_ihlalleri) if belge_karantinada else (),
        )


class HalkbankHesapEkstresiPdfParserV2(HesapEkstresiPdfParserTemeli):
    """Halkbank hesap ekstresi parser'i."""

    ad = "HalkbankHesapEkstresiPdfParserV2"
    surum = "2.2"
    satir_deseni = "HB_ROW_START"
    kurum_deseni = "HALKBANK_ACCOUNT_DETECTOR"


class IsbankHesapEkstresiPdfParserV2(HesapEkstresiPdfParserTemeli):
    """Is Bankasi hesap ozeti parser'i.

    Is Bankasi satirlari saat bilgisi tasir; saat KORUNUR fakat belgede
    yoksa UYDURULMAZ (kural N-06).
    """

    ad = "IsbankHesapEkstresiPdfParserV2"
    surum = "2.2"
    satir_deseni = "ISBANK_ROW_START"
    kurum_deseni = "ISBANK_ACCOUNT_DETECTOR"
