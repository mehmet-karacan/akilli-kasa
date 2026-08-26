"""Ekran goruntusu tablo ve zaman cizgisi parser'lari.

Iki aile:

- `IsbankKartTaksitGorselParserV1` (import sozlesmesi 5.2 / bolum 9)
  Taksit plani ekrani: donem, kesim tarihi, vade tarihi ve taksit tutari.
  Donemler SIRALI olmali, vade tarihleri GERIYE GITMEMELIDIR.

- `KisiBorcuGorselParserV1` (import sozlesmesi 5.4)
  Kisiler arasi borc zaman cizgisi: olay tarihi, tutar, kur, doviz
  karsiligi ve yurutulen kalan.

Her ikisi de OCR tabanlidir; guven esigi ve kelime kutusu kaniti
snapshot parser'lariyla ayni kurallara tabidir.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Final

from akilli_kasa.v2.ice_aktarma.cikarici import MetinKaynagi, SayfaMetni
from akilli_kasa.v2.ice_aktarma.karantina import Ihlal, KarantinaKodu
from akilli_kasa.v2.ice_aktarma.normalizer import (
    TURKCE_AYLAR,
    TutarBicimi,
    baslik_normalize,
    tutar_normalize,
)
from akilli_kasa.v2.ice_aktarma.sozlesme import HamSatir, ParseSonucu
from akilli_kasa.v2.parserlar.gorsel_snapshot import ASGARI_OCR_GUVENI

#: OCR TURKCE DIAKRITIKLERI DUSURUR: "Kasım" -> "Kasim",
#: "Aralık" -> "Aralik". Ay adlari bu yuzden diakritik toleransli
#: yazilir; aksi halde yilin dort ayi hic taninmaz.
AY_ADI_DESENI: Final[str] = (
    r"Ocak|[SŞ]ubat|Mart|Nisan|May[iı]s|Haziran|Temmuz|"
    r"A[gğ]ustos|Eyl[uü]l|Ekim|Kas[iı]m|Aral[iı]k"
)

#: Turkce ay adi + yil: "Eylül 2026".
AY_YIL: Final[re.Pattern[str]] = re.compile(
    rf"(?i)(?P<ay_adi>{AY_ADI_DESENI})\s+(?P<yil>20\d{{2}})"
)

#: Gun + Turkce ay adi + yil: "12 Şubat 2026".
GUN_AY_YIL: Final[re.Pattern[str]] = re.compile(
    rf"(?i)(?P<gun>\d{{1,2}})\s+(?P<ay_adi>{AY_ADI_DESENI})\s+(?P<yil>20\d{{2}})"
)

TARIH_DMY: Final[re.Pattern[str]] = re.compile(
    r"(?<!\d)(?P<gun>0?[1-9]|[12]\d|3[01])/(?P<ay>0?[1-9]|1[0-2])/(?P<yil>20\d{2})(?!\d)"
)

EN_TUTAR: Final[re.Pattern[str]] = re.compile(r"(?<![\d.,])-?\d{1,3}(?:,\d{3})*\.\d{2}(?![\d.,])")
TR_TUTAR: Final[re.Pattern[str]] = re.compile(r"(?<![\d.,])-?\d{1,3}(?:\.\d{3})*,\d{2}(?![\d.,])")

#: Kur satiri: "Kur: 34,1234 — 250,00 USD" ve varsa "Kalan: 100,00 USD".
KUR_SATIRI: Final[re.Pattern[str]] = re.compile(r"(?i)kur\s*:?\s*(?P<kur>\d{1,4}[.,]\d{1,6})")
DOVIZ_MIKTARI: Final[re.Pattern[str]] = re.compile(
    r"(?P<miktar>\d{1,3}(?:[.,]\d{3})*[.,]\d{2})\s*(?P<birim>USD|EUR|GBP|XAU)"
)
KALAN_SATIRI: Final[re.Pattern[str]] = re.compile(
    r"(?i)kalan\s*:?\s*(?P<miktar>\d{1,3}(?:[.,]\d{3})*[.,]\d{2})\s*(?P<birim>USD|EUR|GBP|XAU)?"
)


def bicimi_kanitla(metin: str) -> TutarBicimi:
    """Belgenin tutar bicimini kanitla (kural N-03).

    Taksit ekrani Ingilizce ("12,345.67"), kisi borcu Turkce
    ("-1.234,56") bicim kullanir; bicim VARSAYILMAZ.
    """

    return (
        TutarBicimi.INGILIZCE
        if len(EN_TUTAR.findall(metin)) > len(TR_TUTAR.findall(metin))
        else TutarBicimi.TURKCE
    )


def kur_coz(ham: str) -> Decimal | None:
    """Kur degerini coz.

    **Kur bir PARA degeri DEGIL, bir ORANDIR** ve dort veya daha fazla
    ondalik tasiyabilir ("34,1234"). Para normalizasyonu ondaligi ikiyle
    sinirladigi icin kur degerlerini reddeder; bu yuzden ayri cozulur.
    """

    temiz = ham.strip().replace(".", "").replace(",", ".")
    try:
        deger = Decimal(temiz)
    except (ArithmeticError, ValueError):
        return None
    return deger if deger > 0 else None


def _tutarlar(metin: str, bicim: TutarBicimi) -> list[Decimal]:
    desen = EN_TUTAR if bicim is TutarBicimi.INGILIZCE else TR_TUTAR
    sonuc: list[Decimal] = []
    for eslesme in desen.finditer(metin):
        deger = tutar_normalize(eslesme.group(0), bicim).deger
        if deger is not None:
            sonuc.append(deger)
    return sonuc


def _ay_numarasi(ay_adi: str) -> int | None:
    """Ay adini numaraya cevir; OCR'in dusurdugu diakritikleri tolere eder."""

    hedef = baslik_normalize(ay_adi)
    for ad, numara in TURKCE_AYLAR.items():
        if baslik_normalize(ad) == hedef:
            return numara
    return None


def _ay_yil_tarihi(metin: str) -> date | None:
    eslesme = AY_YIL.search(metin)
    if eslesme is None:
        return None
    ay = _ay_numarasi(eslesme.group("ay_adi"))
    if ay is None:
        return None
    return date(int(eslesme.group("yil")), ay, 1)


def _gun_ay_yil_tarihi(metin: str) -> date | None:
    eslesme = GUN_AY_YIL.search(metin)
    if eslesme is None:
        return None
    ay = _ay_numarasi(eslesme.group("ay_adi"))
    if ay is None:
        return None
    try:
        return date(int(eslesme.group("yil")), ay, int(eslesme.group("gun")))
    except ValueError:
        return None


def _dmy_tarihleri(metin: str) -> list[date]:
    tarihler: list[date] = []
    for eslesme in TARIH_DMY.finditer(metin):
        try:
            tarihler.append(
                date(
                    int(eslesme.group("yil")),
                    int(eslesme.group("ay")),
                    int(eslesme.group("gun")),
                )
            )
        except ValueError:
            continue
    return tarihler


@dataclass(frozen=True, slots=True)
class TaksitDonemi:
    """Taksit ekranindan cozulen tek donem."""

    sira_no: int
    donem: date
    #: Ekranda donem tutari gosterilmiyorsa `None` kalir; UYDURULMAZ.
    tutar: Decimal | None
    kesim_tarihi: date | None = None
    vade_tarihi: date | None = None


def taksit_donemlerini_dogrula(donemler: list[TaksitDonemi]) -> list[Ihlal]:
    """Donemler SIRALI, vadeler GERIYE GITMEMELIDIR (import sozlesmesi 9)."""

    ihlaller: list[Ihlal] = []
    for onceki, sonraki in zip(donemler, donemler[1:], strict=False):
        if sonraki.donem <= onceki.donem:
            ihlaller.append(
                Ihlal(
                    kod=KarantinaKodu.TAKSIT_ARITMETIGI_TUTARSIZ,
                    mesaj="Taksit donemleri sirali degil",
                    satir_no=sonraki.sira_no,
                )
            )
            break
        if (
            onceki.vade_tarihi is not None
            and sonraki.vade_tarihi is not None
            and sonraki.vade_tarihi < onceki.vade_tarihi
        ):
            ihlaller.append(
                Ihlal(
                    kod=KarantinaKodu.TAKSIT_ARITMETIGI_TUTARSIZ,
                    mesaj="Vade tarihi geriye gidiyor",
                    satir_no=sonraki.sira_no,
                )
            )
            break
    return ihlaller


class IsbankKartTaksitGorselParserV1:
    """Kart taksit plani ekrani parser'i."""

    ad = "IsbankKartTaksitGorselParserV1"
    surum = "1.0"
    belge_ailesi = "KART_TAKSIT_GORUNTUSU"
    capalar: Final[tuple[str, ...]] = ("taksitlerim", "taksitler toplami")

    def parse(self, yol: Path, sayfalar: list[SayfaMetni]) -> ParseSonucu:
        """Taksit ekranini cozumle. HICBIR VERITABANI ISLEMI YAPMAZ."""

        if not sayfalar:
            return ParseSonucu(
                ihlaller=(Ihlal(kod=KarantinaKodu.KAYNAK_DOSYA_BOZUK, mesaj="Goruntu okunamadi"),)
            )
        sayfa = sayfalar[0]
        if sayfa.ocr_guveni is not None and sayfa.ocr_guveni < ASGARI_OCR_GUVENI:
            return ParseSonucu(
                ihlaller=(
                    Ihlal(
                        kod=KarantinaKodu.OCR_GUVENI_DUSUK,
                        mesaj="OCR guveni esik altinda",
                    ),
                )
            )

        normalize = baslik_normalize(sayfa.metin)
        if not any(baslik_normalize(capa) in normalize for capa in self.capalar):
            return ParseSonucu(
                ihlaller=(
                    Ihlal(
                        kod=KarantinaKodu.BELGE_AILESI_BELIRSIZ,
                        mesaj="Taksit ekrani capasi bulunamadi",
                    ),
                )
            )

        bicim = bicimi_kanitla(sayfa.metin)
        donemler: list[TaksitDonemi] = []
        sira = 0

        for ham in sayfa.satirlar:
            donem = _ay_yil_tarihi(ham)
            if donem is None:
                continue
            # Bazi ekranlarda donem tutarlari AYRI BIR BLOKTA gosterilir ve
            # satirda yalniz donem ve vade tarihleri bulunur. Tutar yoksa
            # donem yine de KANITTIR: vade tarihi yukumluluk uretir.
            tutarlar = _tutarlar(ham, bicim)
            tarihler = _dmy_tarihleri(ham)
            if not tarihler and not tutarlar:
                continue
            sira += 1
            donemler.append(
                TaksitDonemi(
                    sira_no=sira,
                    donem=donem,
                    tutar=abs(tutarlar[-1]) if tutarlar else None,
                    kesim_tarihi=tarihler[0] if tarihler else None,
                    vade_tarihi=tarihler[1] if len(tarihler) > 1 else None,
                )
            )

        if not donemler:
            return ParseSonucu(
                ihlaller=(
                    Ihlal(
                        kod=KarantinaKodu.BELGE_AILESI_BELIRSIZ,
                        mesaj="Taksit donemi bulunamadi",
                    ),
                )
            )

        ihlaller = taksit_donemlerini_dogrula(donemler)
        if ihlaller:
            return ParseSonucu(ihlaller=tuple(ihlaller))

        satirlar = tuple(
            HamSatir(
                sira_no=d.sira_no,
                ham_metin=f"taksit donemi {d.donem.isoformat()}",
                kayit_turu="KART_TAKSITI",
                metin_kaynagi=MetinKaynagi.OCR,
                sayfa_no=1,
                konum_kaniti={"satir_ordinali": d.sira_no},
                ocr_guveni=sayfa.ocr_guveni,
                ham_alanlar={
                    "donem": d.donem.isoformat(),
                    "kesim_tarihi": d.kesim_tarihi.isoformat() if d.kesim_tarihi else None,
                    "vade_tarihi": d.vade_tarihi.isoformat() if d.vade_tarihi else None,
                    "taksit_sirasi": d.sira_no,
                    "toplam_taksit": len(donemler),
                },
                islem_tarihi=d.vade_tarihi or d.donem,
                tutar=d.tutar,
                para_birimi="TRY" if d.tutar is not None else None,
                aciklama="kart taksit donemi",
            )
            for d in donemler
        )
        return ParseSonucu(
            satirlar=satirlar,
            ozet_alanlari={
                "donem_sayisi": len(donemler),
                "tutarli_donem_sayisi": sum(1 for d in donemler if d.tutar is not None),
                "tutar_bicimi": bicim.value,
                "ocr_guveni": str(sayfa.ocr_guveni) if sayfa.ocr_guveni else None,
            },
        )


#: Kur satiri aranirken bakilacak azami satir sayisi.
KUR_ARAMA_PENCERESI: Final[int] = 3


def _kur_satirini_bul(satirlar: list[str], olay_indeksi: int) -> str:
    """Olayin altindaki kur satirini bul.

    Kur satiri HER ZAMAN hemen sonraki satirda DEGILDIR: araya baslik
    veya ikon satiri girebilir. Arama bir sonraki OLAY satirinda durur;
    bir olayin kuru baska bir olaya atanamaz.
    """

    son = min(olay_indeksi + 1 + KUR_ARAMA_PENCERESI, len(satirlar))
    for aday in satirlar[olay_indeksi + 1 : son]:
        if GUN_AY_YIL.search(aday):
            break
        if KUR_SATIRI.search(aday):
            return aday
    return ""


@dataclass(frozen=True, slots=True)
class BorcOlayi:
    """Kisi borcu zaman cizgisinden cozulen tek olay."""

    sira_no: int
    olay_tarihi: date
    tutar: Decimal
    kur: Decimal | None = None
    doviz_miktari: Decimal | None = None
    doviz_birimi: str | None = None
    kalan: Decimal | None = None


#: TRY karsiligi ile doviz x kur arasinda kabul edilen sapma orani.
#:
#: Belge yuvarlanmis bir toplam gosterebilir: 886,44 USD x 14,6609 =
#: 12.995,93 iken belge "13.000,00" yazar. Bu bir celiski degil,
#: yuvarlamadir.
KUR_TUTARLILIK_TOLERANSI: Final[Decimal] = Decimal("0.01")


def _kur_tutarli_mi(aday: Decimal, doviz: Decimal, kur: Decimal) -> bool:
    """`aday` degeri `doviz x kur` ile uyusuyor mu?"""

    beklenen = doviz * kur
    if beklenen <= 0:
        return False
    return abs(aday - beklenen) / beklenen <= KUR_TUTARLILIK_TOLERANSI


def _try_tutarini_sec(
    satir_tutarlari: list[Decimal],
    doviz_miktari: Decimal | None,
    kur: Decimal | None,
    satirlar: list[str],
    bicim: TutarBicimi,
) -> Decimal:
    """Olayin TRY tutarini SEC; yanlis kolonu almaktan kacin.

    **Olculen gercek durum: bu belgelerin duzeni SABIT DEGIL.** Bir
    goruntude olay satiri TRY tutarini tasir:

        23 Subat 2022  -6.000,00  -6.000,00
        Kur: 13,7849 - 435,26 USD

    Digerinde tasimaz ve TRY tutari yalniz TOTAL satirindadir:

        Kur: 14,6609 - 886,44 USD  1 Nisan 2022
        TOTAL -13.000,00

    Ikinci durumda satirdaki tek sayi DOVIZ MIKTARIDIR ve onu TRY
    tutari saymak, 886,44 USD'lik bir borcu 886,44 TL gostermek olur;
    gercekte 13.000,00 TL. Bu hata gercek veride oldu.

    Dogru degeri KUR KIMLIGI secer: `doviz x kur` hangi adaya uyuyorsa
    o. Kimlik kurulamiyorsa (kur ya da doviz yoksa) satirin ilk tutari
    korunur ve UYDURMA yapilmaz.
    """

    ilk = abs(satir_tutarlari[0])
    if doviz_miktari is None or kur is None or doviz_miktari <= 0 or kur <= 0:
        return ilk

    for aday in (abs(deger) for deger in satir_tutarlari):
        if _kur_tutarli_mi(aday, doviz_miktari, kur):
            return aday

    # Olay satirinda tutarli bir aday yok; belgenin baska satirlarina
    # bakilir. Bu, yalnizca kur kimligi TUTTUGUNDA kabul edilir.
    for ham in satirlar:
        for aday in (abs(deger) for deger in _tutarlar(ham, bicim)):
            if _kur_tutarli_mi(aday, doviz_miktari, kur):
                return aday
    return ilk


class KisiBorcuGorselParserV1:
    """Kisiler arasi borc zaman cizgisi parser'i.

    Dogrulama V-B2 geregi KISI ESLESTIRMESI YAPMAZ: kisi cozumlemesi ilk
    importta manuel onay kapilidir. Parser yalniz olay kanidini uretir.
    """

    ad = "KisiBorcuGorselParserV1"
    surum = "1.1"
    belge_ailesi = "KISI_BORCU_GORSEL_KANITI"

    def parse(self, yol: Path, sayfalar: list[SayfaMetni]) -> ParseSonucu:
        """Zaman cizgisini cozumle. HICBIR VERITABANI ISLEMI YAPMAZ."""

        if not sayfalar:
            return ParseSonucu(
                ihlaller=(Ihlal(kod=KarantinaKodu.KAYNAK_DOSYA_BOZUK, mesaj="Goruntu okunamadi"),)
            )
        sayfa = sayfalar[0]
        if sayfa.ocr_guveni is not None and sayfa.ocr_guveni < ASGARI_OCR_GUVENI:
            return ParseSonucu(
                ihlaller=(
                    Ihlal(
                        kod=KarantinaKodu.OCR_GUVENI_DUSUK,
                        mesaj="OCR guveni esik altinda",
                    ),
                )
            )

        bicim = bicimi_kanitla(sayfa.metin)
        olaylar: list[BorcOlayi] = []
        sira = 0

        satirlar_listesi = sayfa.satirlar
        for indeks, ham in enumerate(satirlar_listesi):
            olay_tarihi = _gun_ay_yil_tarihi(ham)
            if olay_tarihi is None:
                continue
            tutarlar = _tutarlar(ham, bicim)
            if not tutarlar:
                continue

            # Kur ve kalan bilgisi olayin ALTINDAKI satirlardan birindedir,
            # ama her zaman hemen sonraki satirda degildir:
            #   "12 Subat 2026  -1.234,56  -5.000,00"
            #   (araya baslik/ikon satiri girebilir)
            #   "Kur: 34,1234 - 250,00 USD, Kalan: 100,00 USD"
            ham = f"{ham} {_kur_satirini_bul(satirlar_listesi, indeks)}"

            kur_eslesmesi = KUR_SATIRI.search(ham)
            # Kur bir PARA degeri DEGIL, bir ORANDIR ve dort ondalik
            # tasiyabilir; para normalizasyonu bunu reddeder.
            kur = kur_coz(kur_eslesmesi.group("kur")) if kur_eslesmesi else None
            doviz = DOVIZ_MIKTARI.search(ham)
            kalan = KALAN_SATIRI.search(ham)

            doviz_miktari = tutar_normalize(doviz.group("miktar"), bicim).deger if doviz else None
            try_tutari = _try_tutarini_sec(tutarlar, doviz_miktari, kur, sayfa.satirlar, bicim)

            sira += 1
            olaylar.append(
                BorcOlayi(
                    sira_no=sira,
                    olay_tarihi=olay_tarihi,
                    tutar=try_tutari,
                    kur=kur,
                    doviz_miktari=doviz_miktari,
                    doviz_birimi=doviz.group("birim") if doviz else None,
                    kalan=(tutar_normalize(kalan.group("miktar"), bicim).deger if kalan else None),
                )
            )

        if not olaylar:
            return ParseSonucu(
                ihlaller=(
                    Ihlal(
                        kod=KarantinaKodu.BELGE_AILESI_BELIRSIZ,
                        mesaj="Borc olayi bulunamadi",
                    ),
                )
            )

        satirlar = tuple(
            HamSatir(
                sira_no=o.sira_no,
                ham_metin=f"borc olayi {o.olay_tarihi.isoformat()}",
                kayit_turu="KISI_BORC_OLAYI",
                metin_kaynagi=MetinKaynagi.OCR,
                sayfa_no=1,
                konum_kaniti={"satir_ordinali": o.sira_no},
                ocr_guveni=sayfa.ocr_guveni,
                ham_alanlar={
                    "kur": str(o.kur) if o.kur else None,
                    "doviz_miktari": str(o.doviz_miktari) if o.doviz_miktari else None,
                    "doviz_birimi": o.doviz_birimi,
                    "kalan": str(o.kalan) if o.kalan else None,
                    # Dogrulama V-B2 - Kisi eslestirmesi MANUEL ONAY KAPILI.
                    "kisi_eslestirmesi_onay_bekliyor": True,
                },
                islem_tarihi=o.olay_tarihi,
                tutar=o.tutar,
                para_birimi="TRY",
                aciklama="kisi borcu olayi",
            )
            for o in olaylar
        )
        return ParseSonucu(
            satirlar=satirlar,
            ozet_alanlari={
                "olay_sayisi": len(olaylar),
                "tutar_bicimi": bicim.value,
                "kur_tasiyan_olay": sum(1 for o in olaylar if o.kur is not None),
            },
        )
