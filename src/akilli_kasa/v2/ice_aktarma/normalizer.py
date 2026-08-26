"""Alan normalizasyonu (import sozlesmesi bolum 4.3, kurallar N-01..N-10).

Her normalize sonucu HAM DEGERI DE TASIR: ham deger
`kaynak_kayit.ham_alanlar` icinde kanit olarak korunur.

Baglayici kurallar:

    N-01  Turkce tutar: binlik ".", ondalik ","      -> Decimal
    N-02  Ingilizce tutar: binlik ",", ondalik "."   -> Decimal
    N-03  Bicim BELGE AILESINE gore secilir; satir bazinda tahmin edilmez
    N-04  Tutar Decimal'dir; float KULLANILMAZ (AGENTS.md md. 6)
    N-05  Iki haneli yil GENISLETILMEZ, karantinaya gider
    N-06  Saat yoksa yalniz DATE yazilir; saat uydurulmaz
    N-07  Para birimi belgeden okunur; varsayilan TRY ATANMAZ
    N-08  Metin normalizasyonu Turkce I/i ayrimina uyar
    N-09  Butun yol karsilastirmalari NFC normalize edilir (M-01)
    N-10  Tekil tutar bekleyen ailede coklu aday -> BIRDEN_FAZLA_TUTAR_BELIRSIZ
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from typing import Final

from akilli_kasa.v2.ice_aktarma.desen_registry import desen_al
from akilli_kasa.v2.ice_aktarma.karantina import Ihlal, KarantinaKodu

#: Turkce ay adlari. Buyuk/kucuk harf duyarsiz eslesir.
TURKCE_AYLAR: Final[dict[str, int]] = {
    "ocak": 1,
    "şubat": 2,
    "mart": 3,
    "nisan": 4,
    "mayıs": 5,
    "haziran": 6,
    "temmuz": 7,
    "ağustos": 8,
    "eylül": 9,
    "ekim": 10,
    "kasım": 11,
    "aralık": 12,
}

#: Belgede gorulebilecek para birimi yazimlari -> ISO 4217.
PARA_BIRIMI_ESLEMESI: Final[dict[str, str]] = {
    "TL": "TRY",
    "TRY": "TRY",
    "₺": "TRY",
    "USD": "USD",
    "$": "USD",
    "EUR": "EUR",
    "€": "EUR",
}


class TutarBicimi(StrEnum):
    """Tutar bicimi BELGE AILESINE gore secilir (kural N-03)."""

    TURKCE = "TURKCE"
    INGILIZCE = "INGILIZCE"


@dataclass(frozen=True, slots=True)
class NormalizeAlan[T]:
    """Normalize edilmis deger ve ham kaniti.

    `deger` `None` ise `ihlal` doludur; ikisi birden dolu olmaz.
    """

    ham: str
    deger: T | None = None
    ihlal: Ihlal | None = None

    @property
    def gecerli(self) -> bool:
        return self.deger is not None

    @classmethod
    def basarili(cls, ham: str, deger: T) -> NormalizeAlan[T]:
        return cls(ham=ham, deger=deger)

    @classmethod
    def basarisiz(cls, ham: str, ihlal: Ihlal) -> NormalizeAlan[T]:
        return cls(ham=ham, ihlal=ihlal)


def metin_normalize(metin: str) -> str:
    """Turkce duyarli metin normalizasyonu (kural N-08).

    Python `casefold` Turkce 'I' -> 'ı' esleme yapmaz; nokta birlestirici
    isaret ayrica temizlenir ki 'İ' ve 'I' ayni kokte bulussun.
    """

    temiz = unicodedata.normalize("NFKC", metin)
    temiz = temiz.replace("I", "ı").replace("İ", "i")
    temiz = temiz.casefold().replace("̇", "")
    temiz = re.sub(r"[^\w\s]", " ", temiz)
    return " ".join(temiz.split())


def baslik_normalize(metin: str) -> str:
    """YAPISAL etiketleri karsilastirmak icin normalize et.

    `metin_normalize`den AYRIDIR ve bu ayrim bilerektir:

    - `metin_normalize` DOGAL METIN icindir (isyeri adi, aciklama). Turkce
      I/i ayrimini KORUR: "İŞBANK" ve "ISBANK" farkli kelimelerdir.
    - `baslik_normalize` YAPISAL TOKEN icindir (tablo basligi, capa
      etiketi). Belgeler ayni basligi "Taksit Tutari", "TAKSIT TUTARI" ve
      "Taksit Tutarı" olarak yazabilir; bunlarin hepsi AYNI KOLONU
      gosterir. Turkce harfler ASCII karsiliklarina katlanir.

    Dogal metin normalizasyonu burada kullanilsaydi "TAKSIT NO" -> "taksıt no"
    olur ve "Taksit No" basligiyla eslesmezdi.
    """

    temiz = unicodedata.normalize("NFKD", metin)
    temiz = "".join(karakter for karakter in temiz if not unicodedata.combining(karakter))
    temiz = temiz.replace("ı", "i").replace("İ", "I")
    temiz = temiz.casefold()
    temiz = re.sub(r"[^\w\s]", " ", temiz)
    return " ".join(temiz.split())


def yol_normalize(yol: str) -> str:
    """Yolu NFC bicime getir (kural N-09 / M-01, bulgu B-31)."""

    return unicodedata.normalize("NFC", yol)


def _decimal_uret(tam: str, kesir: str | None, isaret: str | None) -> Decimal:
    govde = f"{tam}.{kesir}" if kesir else tam
    deger = Decimal(govde)
    return -deger if isaret == "-" else deger


def tutar_normalize(
    ham: str,
    bicim: TutarBicimi,
    *,
    satir_no: int | None = None,
    sayfa_no: int | None = None,
) -> NormalizeAlan[Decimal]:
    """Tutari `Decimal` olarak cozumle (kurallar N-01, N-02, N-04).

    Bicim CAGIRAN tarafindan verilir; satir icerigine bakilarak tahmin
    EDILMEZ (kural N-03).
    """

    metin = ham.strip()
    anahtar = "TR_AMOUNT" if bicim is TutarBicimi.TURKCE else "EN_AMOUNT"
    eslesme = desen_al(anahtar).desen.fullmatch(metin)
    if eslesme is None:
        return NormalizeAlan.basarisiz(
            ham,
            Ihlal(
                kod=KarantinaKodu.BIRDEN_FAZLA_TUTAR_BELIRSIZ,
                mesaj="Tutar beklenen bicimde ayristirilamadi",
                satir_no=satir_no,
                sayfa_no=sayfa_no,
            ),
        )

    tam = re.sub(r"[.\s,]", "", eslesme.group("tam"))
    try:
        deger = _decimal_uret(tam, eslesme.group("kesir"), eslesme.group("isaret"))
    except InvalidOperation:
        return NormalizeAlan.basarisiz(
            ham,
            Ihlal(
                kod=KarantinaKodu.BIRDEN_FAZLA_TUTAR_BELIRSIZ,
                mesaj="Tutar sayiya cevrilemedi",
                satir_no=satir_no,
                sayfa_no=sayfa_no,
            ),
        )
    return NormalizeAlan.basarili(ham, deger)


def tutar_adaylari(metin: str, bicim: TutarBicimi) -> list[str]:
    """Satirdaki tutar adaylarini bul (kural N-10 girdisi)."""

    anahtar = "TR_AMOUNT" if bicim is TutarBicimi.TURKCE else "EN_AMOUNT"
    desen = desen_al(anahtar).desen
    adaylar = []
    for eslesme in desen.finditer(metin):
        parca = eslesme.group(0).strip()
        # Tek basina duran kisa rakam parcalari tutar adayi sayilmaz.
        if parca and re.search(r"\d", parca):
            adaylar.append(parca)
    return adaylar


def tekil_tutar_sec(
    metin: str,
    bicim: TutarBicimi,
    *,
    satir_no: int | None = None,
    sayfa_no: int | None = None,
) -> NormalizeAlan[Decimal]:
    """Tekil tutar bekleyen ailede tutari sec (kural N-10).

    Birden fazla aday varsa deger URETILMEZ; karantinaya gider.
    """

    adaylar = tutar_adaylari(metin, bicim)
    if not adaylar:
        return NormalizeAlan.basarisiz(
            metin,
            Ihlal(
                kod=KarantinaKodu.BIRDEN_FAZLA_TUTAR_BELIRSIZ,
                mesaj="Satirda tutar adayi bulunamadi",
                satir_no=satir_no,
                sayfa_no=sayfa_no,
            ),
        )
    if len(adaylar) > 1:
        return NormalizeAlan.basarisiz(
            metin,
            Ihlal(
                kod=KarantinaKodu.BIRDEN_FAZLA_TUTAR_BELIRSIZ,
                mesaj=f"Satirda {len(adaylar)} tutar adayi var; tekil tutar beklendi",
                satir_no=satir_no,
                sayfa_no=sayfa_no,
            ),
        )
    return tutar_normalize(adaylar[0], bicim, satir_no=satir_no, sayfa_no=sayfa_no)


def para_birimi_normalize(
    ham: str | None,
    *,
    satir_no: int | None = None,
    sayfa_no: int | None = None,
) -> NormalizeAlan[str]:
    """Para birimini ISO 4217'ye cevir (kural N-07).

    Varsayilan `TRY` ATANMAZ; okunamayan para birimi karantinaya gider.
    """

    if ham is None or not ham.strip():
        return NormalizeAlan.basarisiz(
            ham or "",
            Ihlal(
                kod=KarantinaKodu.PARA_BIRIMI_BELIRSIZ,
                mesaj="Para birimi belgeden okunamadi",
                satir_no=satir_no,
                sayfa_no=sayfa_no,
            ),
        )
    kod = PARA_BIRIMI_ESLEMESI.get(ham.strip().upper())
    if kod is None:
        return NormalizeAlan.basarisiz(
            ham,
            Ihlal(
                kod=KarantinaKodu.PARA_BIRIMI_BELIRSIZ,
                mesaj="Tanimsiz para birimi",
                satir_no=satir_no,
                sayfa_no=sayfa_no,
            ),
        )
    return NormalizeAlan.basarili(ham, kod)


def _gecersiz_tarih(
    ham: str, mesaj: str, satir_no: int | None, sayfa_no: int | None
) -> NormalizeAlan[date]:
    return NormalizeAlan.basarisiz(
        ham,
        Ihlal(
            kod=KarantinaKodu.TARIH_GECERSIZ,
            mesaj=mesaj,
            satir_no=satir_no,
            sayfa_no=sayfa_no,
        ),
    )


def tarih_normalize(
    ham: str,
    *,
    satir_no: int | None = None,
    sayfa_no: int | None = None,
) -> NormalizeAlan[date]:
    """Tarihi cozumle (kural N-05).

    Takvim dogrulamasi zorunludur; gecersiz tarih DUZELTILMEZ veya
    TAHMIN EDILMEZ. Iki haneli yil genisletilmez.
    """

    metin = ham.strip()

    eslesme = desen_al("DATE_DMY").desen.fullmatch(metin)
    if eslesme is not None:
        try:
            return NormalizeAlan.basarili(
                ham,
                date(
                    int(eslesme.group("yil")),
                    int(eslesme.group("ay")),
                    int(eslesme.group("gun")),
                ),
            )
        except ValueError:
            return _gecersiz_tarih(ham, "Takvimde bulunmayan tarih", satir_no, sayfa_no)

    eslesme = desen_al("DATE_TR_TEXT").desen.fullmatch(metin)
    if eslesme is not None:
        ay = TURKCE_AYLAR.get(eslesme.group("ay_adi").casefold())
        if ay is None:  # pragma: no cover - desen zaten kumeyi sinirliyor
            return _gecersiz_tarih(ham, "Tanimsiz ay adi", satir_no, sayfa_no)
        try:
            return NormalizeAlan.basarili(
                ham, date(int(eslesme.group("yil")), ay, int(eslesme.group("gun")))
            )
        except ValueError:
            return _gecersiz_tarih(ham, "Takvimde bulunmayan tarih", satir_no, sayfa_no)

    return _gecersiz_tarih(ham, "Tarih beklenen bicimde degil", satir_no, sayfa_no)


def saat_normalize(
    ham: str | None,
    *,
    satir_no: int | None = None,
    sayfa_no: int | None = None,
) -> NormalizeAlan[time] | None:
    """Saati cozumle (kural N-06).

    Belge saat vermiyorsa `None` doner: saat UYDURULMAZ ve bu bir ihlal
    DEGILDIR. Yalniz okunamayan saat metni ihlal uretir.
    """

    if ham is None or not ham.strip():
        return None
    eslesme = desen_al("TIME_HM").desen.fullmatch(ham.strip())
    if eslesme is None:
        return NormalizeAlan.basarisiz(
            ham,
            Ihlal(
                kod=KarantinaKodu.TARIH_GECERSIZ,
                mesaj="Saat beklenen bicimde degil",
                satir_no=satir_no,
                sayfa_no=sayfa_no,
            ),
        )
    return NormalizeAlan.basarili(
        ham, time(int(eslesme.group("saat")), int(eslesme.group("dakika")))
    )


def zaman_birlestir(gun: date, saat: time | None) -> datetime | None:
    """Tarih ve saati birlestir.

    Saat yoksa `None` doner; cagiran yalniz `islem_tarihi` yazar ve
    `islem_zamani` NULL kalir (kural N-06, bulgu B-15).
    """

    if saat is None:
        return None
    return datetime.combine(gun, saat)
