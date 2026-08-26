"""Ekran goruntusu snapshot parser'lari (import sozlesmesi 5.6).

Zorunlu kurallar:

    V-S1  gozlem zamani (observation time) ZORUNLU
    V-S2  Snapshot canonical islem URETMEZ
    V-S3  Toplu finansal durum yalniz reconciliation check'tir
    V-S4  Eski snapshot yeni snapshot tarafindan UPDATE EDILMEZ
    V-S5  Snapshot ile turetilmis toplam arasindaki fark HATA DEGIL,
          olculen ve raporlanan bir mutabakat farkidir

GOZLEM ZAMANI KARARI
--------------------
Olculen gercek durum: **11 ekran goruntusunun yalniz 5'i tarih iceriyor,
hicbiri saat icermiyor.**

Gozlem zamani ekran goruntusu icin belgenin ICERIGINE degil CEKIM
OLAYINA ait bir olgudur; bu yuzden mesru olarak belge disindan gelebilir.
Ancak:

- ASLA dosya `mtime`'indan turetilmez. Dosya kopyalama `mtime`'i
  degistirir; legacy kodun bu hatasi bulgu B-15 olarak kayitlidir.
- Kaynagi ACIKCA kaydedilir (`gozlem_zamani_kaynagi`).
- Hicbir kaynak yoksa snapshot URETILMEZ ve belge karantinaya gider.

Boylece V-S1 dururust bicimde saglanir: zaman zorunludur ve nereden
geldigi her zaman bellidir.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from typing import Final

from akilli_kasa.v2.ice_aktarma.cikarici import (
    KelimeKutusu,
    MetinKaynagi,
    SayfaMetni,
    capa_degeri,
)
from akilli_kasa.v2.ice_aktarma.karantina import Ihlal, KarantinaKodu
from akilli_kasa.v2.ice_aktarma.normalizer import (
    TutarBicimi,
    baslik_normalize,
    tarih_normalize,
    tutar_normalize,
)
from akilli_kasa.v2.ice_aktarma.sozlesme import HamSatir, ParseSonucu

#: OCR guveni bu esigin altindaysa kritik alan icin deger uretilmez.
ASGARI_OCR_GUVENI: Final[Decimal] = Decimal("0.60")

TARIH_DESENI: Final[re.Pattern[str]] = re.compile(
    r"(?<!\d)(?P<gun>0?[1-9]|[12]\d|3[01])[./-](?P<ay>0?[1-9]|1[0-2])"
    r"[./-](?P<yil>(?:19|20)\d{2})(?!\d)"
)


class ZamanKaynagi(StrEnum):
    """Gozlem zamaninin nereden geldigi."""

    BELGEDEN = "BELGEDEN"
    ICE_AKTARMA_BAGLAMI = "ICE_AKTARMA_BAGLAMI"


@dataclass(frozen=True, slots=True)
class GozlemZamani:
    """Snapshot'in gozlem zamani ve kaynagi."""

    zaman: datetime
    kaynak: ZamanKaynagi


@dataclass(frozen=True, slots=True)
class SnapshotAlani:
    """Capa etiketiyle okunan tek snapshot alani."""

    anahtar: str
    etiketler: tuple[str, ...]
    zorunlu: bool = False


def belgeden_tarih_coz(metin: str) -> date | None:
    """Belgede gecen TEK tarihi coz.

    Birden fazla tarih adayi varsa gozlem tarihi BELIRSIZDIR ve
    tahmin edilmez.
    """

    adaylar = {tarih_normalize(eslesme.group(0)).deger for eslesme in TARIH_DESENI.finditer(metin)}
    gecerli = {aday for aday in adaylar if aday is not None}
    return gecerli.pop() if len(gecerli) == 1 else None


def gozlem_zamani_coz(metin: str, ice_aktarma_zamani: datetime | None) -> GozlemZamani | None:
    """Gozlem zamanini coz (kural V-S1).

    Sira: belge icerigi -> ice aktarma baglami. Ikisi de yoksa `None`
    doner ve cagiran karantina acar. Dosya `mtime`'i ASLA kullanilmaz.
    """

    belge_tarihi = belgeden_tarih_coz(metin)
    if belge_tarihi is not None:
        return GozlemZamani(
            zaman=datetime.combine(belge_tarihi, datetime.min.time()),
            kaynak=ZamanKaynagi.BELGEDEN,
        )
    if ice_aktarma_zamani is not None:
        return GozlemZamani(zaman=ice_aktarma_zamani, kaynak=ZamanKaynagi.ICE_AKTARMA_BAGLAMI)
    return None


def _tutar_coz(ham: str | None) -> Decimal | None:
    if not ham:
        return None
    temiz = re.sub(r"(?i)\s*(TL|TRY|₺)\s*$", "", ham.strip())
    sonuc = tutar_normalize(temiz, TutarBicimi.TURKCE)
    if sonuc.deger is not None:
        return sonuc.deger
    return tutar_normalize(temiz, TutarBicimi.INGILIZCE).deger


def alanlari_oku(
    kutular: tuple[KelimeKutusu, ...], alanlar: tuple[SnapshotAlani, ...]
) -> tuple[dict[str, Decimal], list[str]]:
    """Capa etiketleriyle snapshot alanlarini oku (kural G-01).

    Bulunamayan zorunlu alanlarin anahtarlari ikinci donusta listelenir;
    kritik alan icin deger URETILMEZ (kural G-03).
    """

    okunan: dict[str, Decimal] = {}
    eksik: list[str] = []

    for alan in alanlar:
        deger: Decimal | None = None
        for etiket in alan.etiketler:
            ham = capa_degeri(kutular, etiket)
            deger = _tutar_coz(ham)
            if deger is not None:
                break
        if deger is not None:
            okunan[alan.anahtar] = deger
        elif alan.zorunlu:
            eksik.append(alan.anahtar)

    return okunan, eksik


class GorselSnapshotParserTemeli:
    """Ekran goruntusu snapshot parser'lari icin ortak govde."""

    ad = "GorselSnapshotParserTemeli"
    surum = "1.0"
    belge_ailesi = "BANKA_HESAP_DURUM_GORUNTUSU"
    #: Belge ailesi capasi (normalize metinde aranir).
    capalar: tuple[str, ...] = ()
    #: Okunacak snapshot alanlari.
    alanlar: tuple[SnapshotAlani, ...] = ()
    #: Uretilen kaynak kayit turu.
    kayit_turu: str = "SNAPSHOT"

    def __init__(self, ice_aktarma_zamani: datetime | None = None) -> None:
        """Parser olustur.

        `ice_aktarma_zamani` belgede tarih bulunmadiginda kullanilir ve
        `ICE_AKTARMA_BAGLAMI` olarak kaydedilir.
        """

        self.ice_aktarma_zamani = ice_aktarma_zamani

    def _aile_dogrula(self, metin: str) -> bool:
        if not self.capalar:
            return True
        normalize = baslik_normalize(metin)
        return any(baslik_normalize(capa) in normalize for capa in self.capalar)

    def parse(self, yol: Path, sayfalar: list[SayfaMetni]) -> ParseSonucu:
        """Snapshot'i cozumle. CANONICAL ISLEM URETMEZ (kural V-S2)."""

        if not sayfalar:
            return ParseSonucu(
                ihlaller=(
                    Ihlal(
                        kod=KarantinaKodu.KAYNAK_DOSYA_BOZUK,
                        mesaj="Goruntu okunamadi",
                    ),
                )
            )

        sayfa = sayfalar[0]
        if sayfa.ocr_guveni is not None and sayfa.ocr_guveni < ASGARI_OCR_GUVENI:
            return ParseSonucu(
                ihlaller=(
                    Ihlal(
                        kod=KarantinaKodu.OCR_GUVENI_DUSUK,
                        mesaj="OCR guveni esik altinda; snapshot uretilmedi",
                        beklenen=f">= {ASGARI_OCR_GUVENI}",
                        gorulen=str(sayfa.ocr_guveni),
                    ),
                )
            )

        if not self._aile_dogrula(sayfa.metin):
            return ParseSonucu(
                ihlaller=(
                    Ihlal(
                        kod=KarantinaKodu.BELGE_AILESI_BELIRSIZ,
                        mesaj="Belge ailesi capasi goruntude bulunamadi",
                    ),
                )
            )

        gozlem = gozlem_zamani_coz(sayfa.metin, self.ice_aktarma_zamani)
        if gozlem is None:
            # Kural V-S1 - Gozlem zamani ZORUNLU; mtime'dan TURETILMEZ.
            return ParseSonucu(
                ihlaller=(
                    Ihlal(
                        kod=KarantinaKodu.TARIH_GECERSIZ,
                        mesaj="Snapshot gozlem zamani belirlenemedi",
                    ),
                )
            )

        okunan, eksik = alanlari_oku(sayfa.kelime_kutulari, self.alanlar)
        if eksik:
            return ParseSonucu(
                ihlaller=(
                    Ihlal(
                        kod=KarantinaKodu.OCR_GUVENI_DUSUK,
                        mesaj="Zorunlu snapshot alani capa ile okunamadi",
                        beklenen=", ".join(eksik),
                    ),
                )
            )

        satir = HamSatir(
            sira_no=1,
            ham_metin=sayfa.satirlar[0] if sayfa.satirlar else "",
            kayit_turu=self.kayit_turu,
            metin_kaynagi=MetinKaynagi.OCR,
            sayfa_no=1,
            konum_kaniti={"kelime_kutusu_sayisi": len(sayfa.kelime_kutulari)},
            ocr_guveni=sayfa.ocr_guveni,
            ham_alanlar={
                "gozlem_zamani": gozlem.zaman.isoformat(),
                "gozlem_zamani_kaynagi": gozlem.kaynak.value,
                "olculen_alanlar": {anahtar: str(deger) for anahtar, deger in okunan.items()},
                # Kural V-S2 - Snapshot canonical islem URETMEZ.
                "canonical_islem_uretmez": True,
            },
            islem_tarihi=gozlem.zaman.date(),
            aciklama=f"{self.belge_ailesi} snapshot",
        )

        return ParseSonucu(
            satirlar=(satir,),
            ozet_alanlari={
                "gozlem_zamani_kaynagi": gozlem.kaynak.value,
                "okunan_alan_sayisi": len(okunan),
                "ocr_guveni": str(sayfa.ocr_guveni) if sayfa.ocr_guveni else None,
            },
        )


class HesapDurumGorselParserV1(GorselSnapshotParserTemeli):
    """Hesap ve ek hesap durum goruntusu."""

    ad = "HesapDurumGorselParserV1"
    belge_ailesi = "BANKA_HESAP_DURUM_GORUNTUSU"
    kayit_turu = "HESAP_DURUM_GORUNTUSU"
    # Capalar AYIRT EDICI olmalidir; tek ortak kelime butun goruntuleri
    # eslestirir. Uretimde aile manifestten gelir, bu capa ikinci savunmadir.
    capalar = ("kullanılabilir kredili bakiye", "bakiye bilgileri", "hesap bakiyesi")
    alanlar = (
        SnapshotAlani("bakiye", ("Hesap Bakiyesi", "Bakiye")),
        SnapshotAlani("net_bakiye", ("Net Bakiye",)),
        SnapshotAlani("kullanilabilir_bakiye", ("Kullanılabilir Bakiye",)),
        SnapshotAlani("kullanilabilir_kredili_bakiye", ("Kullanılabilir Kredili Bakiye",)),
        SnapshotAlani("ek_hesap_limiti", ("Açık Hesap Limiti", "Kredili Mevduat Limiti")),
    )


class KartDurumGorselParserV1(GorselSnapshotParserTemeli):
    """Kart limit ve borc durum goruntusu."""

    ad = "KartDurumGorselParserV1"
    belge_ailesi = "KART_DURUM_GORUNTUSU"
    kayit_turu = "KART_DURUM_GORUNTUSU"
    capalar = ("kredi kartı limiti", "kullanılabilir limit", "ekstreden kalan borç")
    alanlar = (
        SnapshotAlani("kullanilabilir_limit", ("Kullanılabilir Limit",)),
        SnapshotAlani("toplam_limit", ("Kredi Kartı Limiti",)),
        SnapshotAlani("ekstreden_kalan_borc", ("Ekstreden Kalan Borç",)),
        SnapshotAlani("donem_ici_harcama", ("Dönem İçi Harcama",)),
    )


class KrediDurumGorselParserV1(GorselSnapshotParserTemeli):
    """Kredi kalan borc ve sonraki taksit goruntusu.

    Sonraki taksit yalniz KAYNAKTA BILINIYORSA yazilir; tahmin edilmez.
    """

    ad = "KrediDurumGorselParserV1"
    belge_ailesi = "KREDI_DURUM_GORUNTUSU"
    kayit_turu = "KREDI_DURUM_GORUNTUSU"
    capalar = ("ihtiyaç kredisi", "kalan anapara", "ödenmiş taksit sayısı")
    alanlar = (
        SnapshotAlani("kalan_anapara", ("Kalan Anapara",)),
        SnapshotAlani("sonraki_taksit_tutari", ("Taksit Tutarı",)),
        SnapshotAlani("kapama_tutari", ("Bugün Kapatılırsa",)),
        SnapshotAlani("kredi_limiti", ("Kredi Limiti",)),
    )


class FinansalDurumGorselParserV1(GorselSnapshotParserTemeli):
    """Toplu finansal durum goruntusu.

    Kural V-S3 - Bu goruntu YALNIZ RECONCILIATION CHECK'TIR; canonical
    islem uretmez ve net varlik hesabinin otoritesi DEGILDIR.
    """

    ad = "IsbankFinansalDurumGorselParserV1"
    belge_ailesi = "TOPLU_FINANSAL_DURUM_GORUNTUSU"
    kayit_turu = "NET_VARLIK_GORUNTUSU"
    capalar = ("varlıklarım", "borçlarım", "net varlık")
    alanlar = (
        SnapshotAlani("toplam_varlik", ("Varlıklarım", "Toplam Varlık")),
        SnapshotAlani("toplam_borc", ("Borçlarım", "Toplam Borç")),
        SnapshotAlani("net_varlik", ("Net Varlık",)),
    )
