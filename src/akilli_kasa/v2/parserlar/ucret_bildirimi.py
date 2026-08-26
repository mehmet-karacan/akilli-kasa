"""Ucret artisi ve prim/ozel odul bildirim parser'lari (import sozlesmesi 5.5).

**Bildirim kaniti bordro veya banka hareketi DEGILDIR.** Uygun donem ve
tutarla mutabakat bagi kurulabilir; BAGIMSIZ GELIR KAYDI URETILMEZ
(import sozlesmesi bolum 13). Bu yuzden uretilen satirlar
`ucret_bildirimi_kaniti` hedefine gider, `islem` hedefine degil.

Tur bazli zorunlu alanlar (sema CHECK'leriyle hizali):

    UCRET_ARTISI -> gecerlilik tarihi ZORUNLU
    PRIM/OZEL_ODUL -> net tutar ZORUNLU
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
    TutarBicimi,
    baslik_normalize,
    tarih_normalize,
    tutar_normalize,
)
from akilli_kasa.v2.ice_aktarma.sozlesme import HamSatir, ParseSonucu

#: Bildirim turu capalari. Belge KONU satirindan tanimlanir.
#: Etiket alias'lari YILLAR ARASINDA degisir; bu yuzden tek sozlukte
#: toplanir ve koda dagilmaz (import sozlesmesi 12.3).
#:
#: Olculen varyasyonlar: "Ucret Artisiniz Hakkinda" (uzun form) ve
#: "Ucret Artisi" (kisa form). Yalniz uzun form aranirsa belgelerin bir
#: kismi taninmaz.
BILDIRIM_CAPALARI: Final[dict[str, tuple[str, ...]]] = {
    "UCRET_ARTISI": (
        "ucret artisiniz hakkinda",
        "ucret artisi hakkinda",
        "konu ucret artisi",
        "ucret artisi",
    ),
    "PRIM": ("prim odemesi hakkinda", "prim hakkinda", "konu prim"),
    "OZEL_ODUL": ("ozel odul", "ozel odullendirme"),
}

#: Tarih deseni (gun.ay.yil).
TARIH_DESENI: Final[re.Pattern[str]] = re.compile(
    r"(?<!\d)(?P<gun>0?[1-9]|[12]\d|3[01])[./-](?P<ay>0?[1-9]|1[0-2])"
    r"[./-](?P<yil>(?:19|20)\d{2})(?!\d)"
)

#: "... tarihinden itibaren gecerli" baglamindaki tarih.
#: Olculen varyasyonlar:
#:   "01.01.2026 tarihinden itibaren gecerli"
#:   "01.01.2026 itibariyle gecerli"
GECERLILIK_BAGLAMI: Final[re.Pattern[str]] = re.compile(
    r"(?i)(?P<tarih>\d{1,2}[./-]\d{1,2}[./-](?:19|20)\d{2})\s*"
    r"(?:tarihinden\s+itibaren|itibariyle|itibaren|tarihinden)\s+ge[cç]erli"
)

#: Bildirimlerde tutar ondaliksiz ve "TL"ye YAPISIK yazilabilir:
#: "25.000TLNet", "hesabiniza yatirilacak tutarin 12.500TL".
BILDIRIM_TUTARI: Final[re.Pattern[str]] = re.compile(
    r"(?<![\d.,])(?P<tutar>\d{1,3}(?:\.\d{3})+(?:,\d{2})?|\d{4,}(?:,\d{2})?)\s*"
    r"(?:TL|TRY|₺)"
)

#: Yuzde orani.
ORAN_DESENI: Final[re.Pattern[str]] = re.compile(
    r"(?P<oran>\d{1,3}(?:,\d{1,4})?)\s*%|%\s*(?P<oran2>\d{1,3}(?:,\d{1,4})?)"
)


@dataclass(frozen=True, slots=True)
class BildirimAlanlari:
    """Bildirimden cozulen alanlar."""

    bildirim_turu: str
    bildirim_tarihi: date | None = None
    gecerlilik_tarihi: date | None = None
    net_tutar: Decimal | None = None
    artis_orani: Decimal | None = None


def bildirim_turunu_coz(metin: str) -> str | None:
    """Belge KONU satirindan bildirim turunu coz.

    Dosya adi kullanilmaz; belge icerigi otoritedir.
    """

    normalize = baslik_normalize(metin)
    for tur, capalar in BILDIRIM_CAPALARI.items():
        if any(capa in normalize for capa in capalar):
            return tur
    return None


def _tarihleri_bul(metin: str) -> list[date]:
    tarihler: list[date] = []
    for eslesme in TARIH_DESENI.finditer(metin):
        sonuc = tarih_normalize(eslesme.group(0))
        if sonuc.deger is not None:
            tarihler.append(sonuc.deger)
    return tarihler


def alanlari_coz(metin: str, bildirim_turu: str) -> BildirimAlanlari:
    """Bildirim alanlarini coz.

    Gecerlilik tarihi BAGLAM ETIKETIYLE aranir ("... tarihinden itibaren
    gecerli"); baglamsiz herhangi bir tarih gecerlilik sayilmaz.
    """

    gecerlilik: date | None = None
    baglam = GECERLILIK_BAGLAMI.search(metin)
    if baglam is not None:
        gecerlilik = tarih_normalize(baglam.group("tarih")).deger

    tarihler = _tarihleri_bul(metin)
    # Bildirim tarihi belgenin ustundedir; ilk tarih adayidir.
    bildirim_tarihi = tarihler[0] if tarihler else None

    net_tutar: Decimal | None = None
    tutar_eslesmesi = BILDIRIM_TUTARI.search(metin)
    if tutar_eslesmesi is not None:
        ham = tutar_eslesmesi.group("tutar")
        # Ondaligi olmayan tutarlarda binlik ayirici korunur.
        net_tutar = tutar_normalize(ham, TutarBicimi.TURKCE).deger

    artis_orani: Decimal | None = None
    if bildirim_turu == "UCRET_ARTISI":
        oran_eslesmesi = ORAN_DESENI.search(metin)
        if oran_eslesmesi is not None:
            ham_oran = oran_eslesmesi.group("oran") or oran_eslesmesi.group("oran2")
            if ham_oran:
                artis_orani = tutar_normalize(
                    ham_oran if "," in ham_oran else f"{ham_oran},00", TutarBicimi.TURKCE
                ).deger

    return BildirimAlanlari(
        bildirim_turu=bildirim_turu,
        bildirim_tarihi=bildirim_tarihi,
        gecerlilik_tarihi=gecerlilik,
        net_tutar=net_tutar,
        artis_orani=artis_orani,
    )


def zorunlu_alanlari_dogrula(alanlar: BildirimAlanlari) -> list[Ihlal]:
    """Tur bazli zorunlu alan kapisi (sema CHECK'leriyle hizali)."""

    if alanlar.bildirim_turu == "UCRET_ARTISI" and alanlar.gecerlilik_tarihi is None:
        return [
            Ihlal(
                kod=KarantinaKodu.TARIH_GECERSIZ,
                mesaj="Ucret artisi bildirimi gecerlilik tarihi tasimiyor",
            )
        ]
    if alanlar.bildirim_turu != "UCRET_ARTISI" and alanlar.net_tutar is None:
        return [
            Ihlal(
                kod=KarantinaKodu.BIRDEN_FAZLA_TUTAR_BELIRSIZ,
                mesaj="Prim/odul bildirimi net tutar tasimiyor",
            )
        ]
    return []


class UcretBildirimiParserTemeli:
    """Ucret artisi ve prim bildirimleri icin ortak govde."""

    ad = "UcretBildirimiParserTemeli"
    surum = "2.0"
    belge_ailesi = "UCRET_ARTISI_BILDIRIMI_PDF"
    duzen_modu_gerekli = True
    #: Bu parser'in kabul ettigi bildirim turleri.
    kabul_edilen_turler: tuple[str, ...] = ("UCRET_ARTISI",)

    def parse(self, yol: Path, sayfalar: list[SayfaMetni]) -> ParseSonucu:
        """Bildirimi cozumle. HICBIR VERITABANI ISLEMI YAPMAZ."""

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
        tur = bildirim_turunu_coz(tam_metin)
        if tur is None or tur not in self.kabul_edilen_turler:
            return ParseSonucu(
                ihlaller=(
                    Ihlal(
                        kod=KarantinaKodu.BELGE_AILESI_BELIRSIZ,
                        mesaj="Bildirim turu belgeden cozulemedi",
                        beklenen=", ".join(self.kabul_edilen_turler),
                        gorulen=tur or "<yok>",
                    ),
                )
            )

        alanlar = alanlari_coz(tam_metin, tur)
        ihlaller = zorunlu_alanlari_dogrula(alanlar)
        if ihlaller:
            return ParseSonucu(ihlaller=tuple(ihlaller))

        satir = HamSatir(
            sira_no=1,
            ham_metin=tam_metin.splitlines()[0] if tam_metin.splitlines() else "",
            kayit_turu="UCRET_BILDIRIMI_KANITI",
            metin_kaynagi=MetinKaynagi.METIN_KATMANI,
            sayfa_no=1,
            konum_kaniti={"belge_govdesi": True},
            ham_alanlar={
                "bildirim_turu": alanlar.bildirim_turu,
                "bildirim_tarihi": (
                    alanlar.bildirim_tarihi.isoformat() if alanlar.bildirim_tarihi else None
                ),
                "gecerlilik_tarihi": (
                    alanlar.gecerlilik_tarihi.isoformat() if alanlar.gecerlilik_tarihi else None
                ),
                "artis_orani": str(alanlar.artis_orani) if alanlar.artis_orani else None,
                # Bagimsiz gelir kaydi URETILMEZ; bu yalniz kanittir.
                "gelir_kaydi_uretmez": True,
            },
            islem_tarihi=alanlar.gecerlilik_tarihi or alanlar.bildirim_tarihi,
            tutar=alanlar.net_tutar,
            para_birimi="TRY" if alanlar.net_tutar is not None else None,
            aciklama=f"{alanlar.bildirim_turu} bildirimi",
        )

        return ParseSonucu(
            satirlar=(satir,),
            ozet_alanlari={
                "bildirim_turu": alanlar.bildirim_turu,
                "gecerlilik_tarihi_var": alanlar.gecerlilik_tarihi is not None,
                "net_tutar_var": alanlar.net_tutar is not None,
                "artis_orani_var": alanlar.artis_orani is not None,
            },
        )


class UcretArtisiBildirimParserV2(UcretBildirimiParserTemeli):
    """Ucret artisi bildirimi parser'i."""

    ad = "UcretArtisiBildirimParserV2"
    surum = "2.0"
    belge_ailesi = "UCRET_ARTISI_BILDIRIMI_PDF"
    kabul_edilen_turler = ("UCRET_ARTISI",)


class PrimOzelOdulBildirimParserV2(UcretBildirimiParserTemeli):
    """Prim ve ozel odul bildirimi parser'i."""

    ad = "PrimOzelOdulBildirimParserV2"
    surum = "2.0"
    belge_ailesi = "PRIM_OZEL_ODUL_BILDIRIMI_PDF"
    kabul_edilen_turler = ("PRIM", "OZEL_ODUL")
