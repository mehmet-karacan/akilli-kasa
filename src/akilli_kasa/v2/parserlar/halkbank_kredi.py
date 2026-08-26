"""Halkbank kredi odeme plani XLSX parser'i (import sozlesmesi 5.3).

Legacy `kredi/halkbank_excel.py` uc kritik hata tasiyordu:

- B-17  Kolonlar sabit harflerle adresleniyordu (`satir["E"]`, `ozet["G"]`).
- B-18  Ayrismamis `faiz`/`kkdf`/`bsmv` bilesenleri NULL yerine 0 yaziliyordu.
- B-19  Hicbir aritmetik invariant kontrol edilmiyordu.
- B-20  Yeniden import taksitleri SILIP yeniden yaziyordu.

V2 parser'i:

- Kolonlari BASLIK METNINDEN indeksler (kural X-02).
- Ayrismamis bilesen icin SATIR YAZMAZ; yalniz FINANSMAN_MALIYETI uretir.
- I-K1..I-K6 invariantlarini plan yazilmadan ONCE dogrular; ihlal halinde
  plan URETILMEZ ve isleme karantinaya gecer.
- Hicbir veritabani islemi yapmaz (kurallar P-11, P-12).

**Kolon basliklari YANILTICIDIR.** Kaynak belgede:

    "Taksit Tutari"          -> brut taksit
    "Faiz+Vergi+Fon"         -> ayrismamis finansman maliyeti
    "Toplam Taksit Tutari"   -> ANAPARA bileseni   <- basligi yaniltici
    "Kalan Anapara Borc Bakiye" -> kalan anapara

Basliga korlemesine guvenilseydi anapara "toplam" sanilirdi. Gercek
dosyada `brut = finansman + anapara` kimligi dogrulanmis, semantik
boylece kanitlanmistir.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any, Final

from akilli_kasa.v2.ice_aktarma.cikarici import MetinKaynagi, SayfaMetni
from akilli_kasa.v2.ice_aktarma.karantina import Ihlal, KarantinaKodu
from akilli_kasa.v2.ice_aktarma.normalizer import (
    TutarBicimi,
    tarih_normalize,
    tutar_normalize,
)
from akilli_kasa.v2.ice_aktarma.sozlesme import HamSatir, ParseSonucu
from akilli_kasa.v2.ice_aktarma.validator import yaklasik_esit
from akilli_kasa.v2.ice_aktarma.xlsx import Tablo, TabloSatiri, tabloyu_coz, tarih_serisi_coz

#: Ozet tablosunun zorunlu basliklari (kural X-03).
OZET_BASLIKLARI: Final[tuple[str, ...]] = (
    "Hesap No",
    "Kredi Tutari",
    "Kalan Taksit Adedi",
    "Toplam Taksit Adedi",
    "Kredi Kullandirim Tarihi",
)

#: Plan tablosunun zorunlu basliklari.
PLAN_BASLIKLARI: Final[tuple[str, ...]] = (
    "Taksit No",
    "Taksit Tarihi",
    "Taksit Tutari",
    "Kalan Anapara Borc Bakiye",
)

#: Baslik -> anlamsal alan eslemesi. Basliklar yaniltici oldugu icin
#: bu esleme ACIKCA yazilir ve testle kanitlanir.
PLAN_ALAN_ESLEMESI: Final[dict[str, str]] = {
    "sira": "Taksit No",
    "vade": "Taksit Tarihi",
    "brut_taksit": "Taksit Tutari",
    "finansman_maliyeti": "Faiz+Vergi+Fon",
    "anapara": "Toplam Taksit Tutari",
    "kalan_anapara": "Kalan Anapara Borc Bakiye",
}


def _para(ham: str | None) -> Decimal | None:
    """Turkce tutari cozumle; para birimi soneki temizlenir."""

    if not ham:
        return None
    temiz = ham.replace("TL", "").replace("₺", "").strip()
    sonuc = tutar_normalize(temiz, TutarBicimi.TURKCE)
    return sonuc.deger


def _tarih(satir: TabloSatiri, baslik: str) -> date | None:
    """Hucreyi tarih olarak coz; hem seri hem metin bicimini dener."""

    hucre = satir.basliga_gore.get(_normalize_baslik(baslik))
    if hucre is None or hucre.bos_mu:
        return None
    seri = tarih_serisi_coz(hucre)
    if seri is not None:
        return seri
    return tarih_normalize(hucre.ham).deger


def _normalize_baslik(baslik: str) -> str:
    from akilli_kasa.v2.ice_aktarma.normalizer import baslik_normalize

    return baslik_normalize(baslik)


@dataclass(frozen=True, slots=True)
class PlanTaksiti:
    """Cozumlenmis tek plan taksidi."""

    sira: int
    vade: date
    brut_taksit: Decimal
    kalan_anapara: Decimal
    finansman_maliyeti: Decimal | None = None
    anapara: Decimal | None = None

    def bilesenler(self) -> dict[str, Decimal]:
        """Yazilacak bilesenleri dondur.

        Ayrismamis bilesen icin ANAHTAR URETILMEZ; `0` yazilmaz (B-18).
        """

        sonuc: dict[str, Decimal] = {}
        if self.anapara is not None:
            sonuc["ANAPARA"] = self.anapara
        if self.finansman_maliyeti is not None:
            sonuc["FINANSMAN_MALIYETI"] = self.finansman_maliyeti
        return sonuc


@dataclass(frozen=True, slots=True)
class KrediPlanOzeti:
    """Belge ozetinden okunan plan basligi."""

    toplam_taksit: int | None = None
    kalan_taksit: int | None = None
    kredi_tutari: Decimal | None = None
    kalan_toplam_borc: Decimal | None = None
    kapama_tutari: Decimal | None = None
    kullandirim_tarihi: date | None = None
    faiz_orani: Decimal | None = None
    hesap_referansi_ham: str | None = field(default=None, repr=False)


def _ihlal(mesaj: str, **ek: Any) -> Ihlal:
    return Ihlal(kod=KarantinaKodu.TAKSIT_ARITMETIGI_TUTARSIZ, mesaj=mesaj, **ek)


def aritmetigi_dogrula(taksitler: list[PlanTaksiti], ozet: KrediPlanOzeti) -> list[Ihlal]:
    """I-K1..I-K6 invariantlarini dogrula.

    Ihlal halinde plan YAZILMAZ (import sozlesmesi 5.3, dogrulama V-L3..V-L6).
    """

    ihlaller: list[Ihlal] = []
    if not taksitler:
        return [_ihlal("Plan taksiti bulunamadi")]

    # I-K1: brut taksit ~= bilesen toplami
    for taksit in taksitler:
        bilesenler = taksit.bilesenler()
        if len(bilesenler) < 2:
            # Bilesen ayrismamis; bu bir IHLAL DEGILDIR. Ayrismamis maliyet
            # uydurularak bolunmez (dogrulama V-L7).
            continue
        toplam = sum(bilesenler.values(), Decimal("0"))
        if not yaklasik_esit(taksit.brut_taksit, toplam):
            ihlaller.append(
                _ihlal(
                    "Brut taksit bilesen toplamina esit degil (I-K1)",
                    satir_no=taksit.sira,
                    beklenen=str(taksit.brut_taksit),
                    gorulen=str(toplam),
                )
            )

    # I-K6: taksit tarihleri kesin artan
    for onceki, sonraki in zip(taksitler, taksitler[1:], strict=False):
        if sonraki.vade <= onceki.vade:
            ihlaller.append(
                _ihlal("Taksit tarihleri kesin artan degil (I-K6)", satir_no=sonraki.sira)
            )
            break

    # I-K2: kalan anapara monoton azalir
    for onceki, sonraki in zip(taksitler, taksitler[1:], strict=False):
        if sonraki.kalan_anapara > onceki.kalan_anapara:
            ihlaller.append(
                _ihlal(
                    "Kalan anapara artiyor (I-K2)",
                    satir_no=sonraki.sira,
                    beklenen=f"<= {onceki.kalan_anapara}",
                    gorulen=str(sonraki.kalan_anapara),
                )
            )
            break

    # I-K3: son kalan anapara sifir
    if taksitler[-1].kalan_anapara != Decimal("0"):
        ihlaller.append(
            _ihlal(
                "Son taksitte kalan anapara sifir degil (I-K3)",
                satir_no=taksitler[-1].sira,
                beklenen="0",
                gorulen=str(taksitler[-1].kalan_anapara),
            )
        )

    # I-K4: plan satir sayisi ozet KALAN taksit adediyle tutarli olmalidir.
    #
    # Bu belge bir KALAN odeme planidir, orijinal tam plan degildir:
    # odenmiş taksitler listede yer almaz ve `Taksit No` ORIJINAL siradir
    # (ornegin 24 taksitlik bir kredide 2..24 arasi 23 satir).
    # Karsilastirma `toplam_taksit` ile yapilirsa her kismen odenmis kredi
    # yanlis yere karantinaya gider.
    if ozet.kalan_taksit is not None and len(taksitler) != ozet.kalan_taksit:
        ihlaller.append(
            _ihlal(
                "Plan satir sayisi ozet kalan taksit adediyle uyusmuyor (I-K4)",
                beklenen=str(ozet.kalan_taksit),
                gorulen=str(len(taksitler)),
            )
        )

    # Kalan taksit adedi toplami asamaz.
    if (
        ozet.toplam_taksit is not None
        and ozet.kalan_taksit is not None
        and ozet.kalan_taksit > ozet.toplam_taksit
    ):
        ihlaller.append(
            _ihlal(
                "Kalan taksit adedi toplam taksit adedini asiyor (I-K4)",
                beklenen=f"<= {ozet.toplam_taksit}",
                gorulen=str(ozet.kalan_taksit),
            )
        )

    # Taksit sirasi orijinal plandaki sirayi tasir; toplami asamaz.
    if ozet.toplam_taksit is not None and taksitler[-1].sira > ozet.toplam_taksit:
        ihlaller.append(
            _ihlal(
                "Taksit sirasi toplam taksit adedini asiyor (I-K4)",
                satir_no=taksitler[-1].sira,
                beklenen=f"<= {ozet.toplam_taksit}",
                gorulen=str(taksitler[-1].sira),
            )
        )

    # I-K5: kalan borc ozetle tutarli
    if ozet.kalan_toplam_borc is not None:
        bekleyen_toplam = sum((t.brut_taksit for t in taksitler), Decimal("0"))
        if not yaklasik_esit(bekleyen_toplam, ozet.kalan_toplam_borc):
            ihlaller.append(
                _ihlal(
                    "Bekleyen taksit toplami ozet kalan borcla uyusmuyor (I-K5)",
                    beklenen=str(ozet.kalan_toplam_borc),
                    gorulen=str(bekleyen_toplam),
                )
            )

    return ihlaller


class HalkbankKrediOdemePlaniXlsxParserV2:
    """Halkbank kredi odeme plani XLSX parser'i."""

    ad = "HalkbankKrediOdemePlaniXlsxParserV2"
    surum = "2.0"
    belge_ailesi = "KREDI_ODEME_PLANI_XLSX"

    def _ozeti_coz(self, yol: Path) -> KrediPlanOzeti | Ihlal:
        tablo = tabloyu_coz(yol, OZET_BASLIKLARI)
        if isinstance(tablo, Ihlal):
            return tablo
        if not tablo.satirlar:
            return Ihlal(
                kod=KarantinaKodu.BELGE_AILESI_BELIRSIZ,
                mesaj="Ozet tablosunda veri satiri yok",
            )
        satir = tablo.satirlar[0]

        oran_ham = satir.deger("Krediye Ait Faiz Orani")
        faiz_orani: Decimal | None = None
        if oran_ham:
            temiz = oran_ham.replace("%", "").strip()
            faiz_orani = tutar_normalize(temiz, TutarBicimi.TURKCE).deger
            if faiz_orani is None:
                # Bazi belgeler orani nokta ondalikli yazar.
                faiz_orani = tutar_normalize(temiz, TutarBicimi.INGILIZCE).deger

        def _tam_sayi(baslik: str) -> int | None:
            deger = _para(satir.deger(baslik))
            return int(deger) if deger is not None else None

        return KrediPlanOzeti(
            toplam_taksit=_tam_sayi("Toplam Taksit Adedi"),
            kalan_taksit=_tam_sayi("Kalan Taksit Adedi"),
            kredi_tutari=_para(satir.deger("Kredi Tutari")),
            kalan_toplam_borc=_para(satir.deger("Kalan Taksit Toplami")),
            kapama_tutari=_para(satir.deger("Kredi Kapama Bakiyesi")),
            kullandirim_tarihi=_tarih(satir, "Kredi Kullandirim Tarihi"),
            faiz_orani=faiz_orani,
            hesap_referansi_ham=satir.deger("Hesap No"),
        )

    def _taksitleri_coz(self, tablo: Tablo) -> tuple[list[PlanTaksiti], list[Ihlal]]:
        taksitler: list[PlanTaksiti] = []
        ihlaller: list[Ihlal] = []

        for satir in tablo.satirlar:
            sira_ham = satir.deger(PLAN_ALAN_ESLEMESI["sira"])
            if not sira_ham or not sira_ham.strip().isdigit():
                continue

            vade = _tarih(satir, PLAN_ALAN_ESLEMESI["vade"])
            brut = _para(satir.deger(PLAN_ALAN_ESLEMESI["brut_taksit"]))
            kalan = _para(satir.deger(PLAN_ALAN_ESLEMESI["kalan_anapara"]))

            if vade is None:
                ihlaller.append(
                    Ihlal(
                        kod=KarantinaKodu.TARIH_GECERSIZ,
                        mesaj="Taksit tarihi okunamadi",
                        satir_no=int(sira_ham),
                    )
                )
                continue
            if brut is None or kalan is None:
                ihlaller.append(
                    _ihlal("Taksit tutari veya kalan anapara okunamadi", satir_no=int(sira_ham))
                )
                continue

            taksitler.append(
                PlanTaksiti(
                    sira=int(sira_ham),
                    vade=vade,
                    brut_taksit=brut,
                    kalan_anapara=kalan,
                    finansman_maliyeti=_para(satir.deger(PLAN_ALAN_ESLEMESI["finansman_maliyeti"])),
                    anapara=_para(satir.deger(PLAN_ALAN_ESLEMESI["anapara"])),
                )
            )

        return taksitler, ihlaller

    def parse(self, yol: Path, sayfalar: list[SayfaMetni]) -> ParseSonucu:
        """Plani cozumle. HICBIR VERITABANI ISLEMI YAPMAZ."""

        tablo = tabloyu_coz(yol, PLAN_BASLIKLARI)
        if isinstance(tablo, Ihlal):
            return ParseSonucu(ihlaller=(tablo,))

        ozet = self._ozeti_coz(yol)
        if isinstance(ozet, Ihlal):
            return ParseSonucu(ihlaller=(ozet,))

        taksitler, ihlaller = self._taksitleri_coz(tablo)
        ihlaller.extend(aritmetigi_dogrula(taksitler, ozet))

        if ihlaller:
            # Ihlal varsa plan URETILMEZ (dogrulama V-L3..V-L6).
            return ParseSonucu(ihlaller=tuple(ihlaller))

        satirlar = tuple(
            HamSatir(
                sira_no=taksit.sira,
                ham_metin=f"taksit {taksit.sira}",
                kayit_turu="KREDI_PLAN_TAKSITI",
                metin_kaynagi=MetinKaynagi.TABLO,
                sayfa_no=1,
                konum_kaniti={"tablo_satiri": taksit.sira},
                ham_alanlar={
                    "taksit_sirasi": taksit.sira,
                    # Orijinal plandaki toplam; kalan satir sayisi DEGIL.
                    # Aksi halde sira 24 / toplam 23 gorunur ve
                    # TaksitSirasiTutarli validator'i satiri reddeder.
                    "toplam_taksit": ozet.toplam_taksit or len(taksitler),
                    "kalan_taksit": len(taksitler),
                    "bilesenler": {
                        anahtar: str(deger) for anahtar, deger in taksit.bilesenler().items()
                    },
                },
                islem_tarihi=taksit.vade,
                tutar=taksit.brut_taksit,
                para_birimi="TRY",
            )
            for taksit in taksitler
        )

        return ParseSonucu(
            satirlar=satirlar,
            ozet_alanlari={
                "toplam_taksit": ozet.toplam_taksit,
                "kalan_taksit": ozet.kalan_taksit,
                "kredi_tutari": str(ozet.kredi_tutari) if ozet.kredi_tutari else None,
                "kullandirim_tarihi": (
                    ozet.kullandirim_tarihi.isoformat() if ozet.kullandirim_tarihi else None
                ),
                "faiz_orani": str(ozet.faiz_orani) if ozet.faiz_orani else None,
            },
        )
