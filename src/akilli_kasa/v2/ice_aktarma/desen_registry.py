"""Merkezi, surumlu desen registry'si (kural P-04, bulgu B-16).

Bugunku legacy kodda 62 regex kullanimi 26 module dagilmis durumda ve
merkezi bir kayit yok. V2'de bir parser, registry'de KAYITLI OLMAYAN bir
regex kullanamaz.

Baglayici kurallar:

- P-04  Butun desenler bu modulde tanimlanir; parser dosyalarina dagilmaz.
- P-05  `validator` alani dolu olan bir desenin sonucu, o validator'dan
        gecmeden domain kaydi uretemez.
- Desen degisirse `surum` artar; eski surum registry'de KALIR.
  `kaynak_isleme.desen_registry_surumu` hangi surumun kullanildigini kaydeder.
- `ornekler` alanindaki butun degerler SENTETIKTIR; gercek belgelerden
  kopyalanmaz (AGENTS.md md. 5).

Kuruma ozel desenler (Halkbank, Is Bankasi, bordro profilleri) Faz D'de
bu registry'ye EKLENIR; Faz C yalniz ortak sozlugu tasir.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Final

#: Registry'nin butun surumu. Desen eklendiginde veya degistiginde artar
#: ve `kaynak_isleme.desen_registry_surumu` alanina yazilir.
REGISTRY_SURUMU: Final[str] = "1.5"


@dataclass(frozen=True, slots=True)
class Desen:
    """Kayitli tek bir desen."""

    anahtar: str
    surum: str
    desen: re.Pattern[str]
    aciklama: str
    #: Zorunlu validator kodu. Dolu ise sonuc bu validator'dan gecmeden
    #: domain kaydi uretemez (kural P-05).
    validator: str | None = None
    #: Sentetik ornekler. Gercek belge degeri ICERMEZ.
    ornekler: tuple[str, ...] = field(default=())
    #: Eslesmemesi gereken sentetik ornekler (yanlis pozitif testi T-03).
    karsi_ornekler: tuple[str, ...] = field(default=())
    #: Eslesen degerin loglanip loglanamayacagi (kural R-03).
    loglanabilir: bool = True


# --- Ortak yapi taslari -----------------------------------------------------

WS = r"[ \t ]+"
OPT_WS = r"[ \t ]*"

_DESENLER: dict[str, Desen] = {}


def _kaydet(desen: Desen) -> Desen:
    if desen.anahtar in _DESENLER:
        raise ValueError(f"Desen anahtari zaten kayitli: {desen.anahtar}")
    _DESENLER[desen.anahtar] = desen
    return desen


def kaydet(
    anahtar: str,
    ham_desen: str,
    aciklama: str,
    *,
    surum: str = "1.0",
    bayraklar: int = 0,
    validator: str | None = None,
    ornekler: tuple[str, ...] = (),
    karsi_ornekler: tuple[str, ...] = (),
    loglanabilir: bool = True,
) -> Desen:
    """Yeni bir deseni registry'ye ekle.

    Faz D kuruma ozel desenleri bu fonksiyonla ekler.
    """

    return _kaydet(
        Desen(
            anahtar=anahtar,
            surum=surum,
            desen=re.compile(ham_desen, bayraklar),
            aciklama=aciklama,
            validator=validator,
            ornekler=ornekler,
            karsi_ornekler=karsi_ornekler,
            loglanabilir=loglanabilir,
        )
    )


def desen_al(anahtar: str) -> Desen:
    """Kayitli deseni dondur. Kayitli degilse hata verir (kural P-04)."""

    try:
        return _DESENLER[anahtar]
    except KeyError as hata:
        raise KeyError(
            f"Desen registry'de kayitli degil: {anahtar}. "
            "Parser kayitli olmayan regex kullanamaz (kural P-04)."
        ) from hata


def tum_desenler() -> dict[str, Desen]:
    """Registry'nin salt okunur kopyasini dondur."""

    return dict(_DESENLER)


# --- Tarih ------------------------------------------------------------------

kaydet(
    "DATE_DMY",
    r"(?P<gun>0?[1-9]|[12]\d|3[01])[./-](?P<ay>0?[1-9]|1[0-2])[./-](?P<yil>(?:19|20)\d{2})",
    "Gun.Ay.Yil bicimli tarih. Iki haneli yil GENISLETILMEZ (kural N-05).",
    validator="tarih_gecerli",
    ornekler=("04.03.2026", "4/3/2026", "31-12-2025"),
    karsi_ornekler=("32.03.2026", "04.13.2026", "04.03.26"),
)

kaydet(
    "DATE_TR_TEXT",
    r"(?P<gun>\d{1,2})\s+"
    r"(?P<ay_adi>Ocak|Şubat|Mart|Nisan|Mayıs|Haziran|Temmuz|"
    r"Ağustos|Eylül|Ekim|Kasım|Aralık)\s+"
    r"(?P<yil>(?:19|20)\d{2})",
    "Turkce ay adiyla yazilmis tarih.",
    validator="tarih_gecerli",
    ornekler=("4 Mart 2026", "31 Aralık 2025"),
    # "32 Mart 2026" bilerek karsi ornek DEGILDIR: desen yalniz BICIMI
    # dogrular, takvim gecerliligini `tarih_gecerli` validator'i reddeder
    # (kural P-05). Regex'e takvim mantigi gomulmez.
    karsi_ornekler=("4 Marc 2026", "4 Mart 26"),
)

kaydet(
    "TIME_HM",
    r"(?P<saat>[01]\d|2[0-3])[:.](?P<dakika>[0-5]\d)",
    "Saat:dakika. Belgede saat yoksa UYDURULMAZ (kural N-06).",
    ornekler=("14:05", "09.30", "23:59"),
    karsi_ornekler=("24:00", "12:60", "1405"),
)

# --- Tutar ------------------------------------------------------------------

kaydet(
    "TR_AMOUNT",
    r"(?P<isaret>[+-])?\s*"
    r"(?P<tam>\d{1,3}(?:[.\s]\d{3})*|\d+)"
    r"(?:,(?P<kesir>\d{1,2}))?\s*"
    r"(?P<para_birimi>TL|TRY|₺|USD|EUR)?",
    "Turkce tutar: binlik '.', ondalik ','. Locale TAHMIN EDILMEZ (N-03).",
    validator="tutar_ayristirilabilir",
    ornekler=("1.234,56 TL", "-250,00", "+45.000,00 TRY", "12"),
    karsi_ornekler=("1,234.56",),
)

kaydet(
    "EN_AMOUNT",
    r"(?P<isaret>[+-])?\s*"
    r"(?P<tam>\d{1,3}(?:,\d{3})*|\d+)"
    r"(?:\.(?P<kesir>\d{1,2}))?\s*"
    r"(?P<para_birimi>TRY|TL|USD|EUR)?",
    "Ingilizce tutar: binlik ',', ondalik '.'. Locale TAHMIN EDILMEZ (N-03).",
    validator="tutar_ayristirilabilir",
    ornekler=("1,234.56 USD", "-250.00", "12"),
)

kaydet(
    "PERCENT_TR",
    r"%?\s*(?P<oran>\d{1,3}(?:,\d{1,6})?)\s*%?",
    "Yuzde orani; oncesinde veya sonrasinda '%' bulunabilir.",
    ornekler=("%3,49", "3,49%", "%12"),
)

# --- Kimlikleyiciler --------------------------------------------------------
#
# Bu desenlerin ESLESEN DEGERLERI LOGLANMAZ (kural R-03). Ham deger yalniz
# bellekte yasar ve HMAC uretimi icin kullanilir (kural R-02).

kaydet(
    "IBAN_FULL",
    r"(?<![A-Z0-9])TR(?:\s?\d){24}(?![A-Z0-9])",
    "Tam IBAN. ASLA acik metin saklanmaz; HMAC ve son dort uretilir.",
    validator="iban_mod97",
    ornekler=("TR12 0006 4000 0011 2345 6789 01",),
    karsi_ornekler=("TR12 0006 4000 0011 2345 6789",),
    loglanabilir=False,
)

kaydet(
    "IBAN_MASKED",
    r"(?<![A-Z0-9])TR(?:\s?[0-9*Xx]){24}(?![A-Z0-9])",
    "Maskeli IBAN. Mod-97 dogrulanamaz; yalniz son dort cikarilir.",
    ornekler=("TR12 **** **** **** **** 6789 01",),
    loglanabilir=False,
)

kaydet(
    "CARD_MASKED",
    # Kart numarasi 16 HANEDIR: 4 rakam + iki dortlu grup + 4 rakam.
    # Uzunluk sabitlenmezse maskeli bir IBAN da bu desene uyar
    # ("TR69000120018250******0964"); onun icin oncesinde harf ya da
    # rakam OLMAMALIDIR.
    #
    # Ileriye bakis en az bir maske karakteri sart kosar: maskesiz tam
    # kart numarasi bu desene UYMAMALIDIR.
    r"(?<![A-Za-z0-9])(?P<onek>\d{4})"
    r"(?P<orta>(?=[\s\-\d#*xX]{0,12}?[#*xX])[\s\-]?[\d#*xX]{4}[\s\-]?[\d#*xX]{4}[\s\-]?)"
    r"(?P<son_dort>\d{4})(?![\d#*xX])",
    "Maskeli kart numarasi; yalniz son dort saklanir. Maske karakteri "
    "bankaya gore degisir: Halkbank '#', Is Bankasi '*' kullanir ve "
    "maskeleme kismi olabilir ('6587-83##-####-7373').",
    ornekler=("4506 **** **** 1234", "4506-XXXX-XXXX-1234", "6587-83##-####-7373"),
    karsi_ornekler=("4506123412341234", "TR69000120018250******0964"),
    loglanabilir=False,
)

kaydet(
    "CARD_LAST4_CONTEXT",
    r"(?:kart\s*numaras[iı]|kart(?:\s+no(?:su)?)?|kartın\s+sonu)\s*[:\-]?\s*"
    r"[\d*xX#\s\-]{0,30}?(?P<son_dort>\d{4})(?![\d*xX#\s\-]*\d)",
    "Etiket baglamiyla kart son dordu. Baglamsiz rakam dizisi KABUL EDILMEZ. "
    "On ek istege baglidir: hem maskeli tam numara hem de yalniz son dort "
    "yazan belgeler eslesir. Maskeli dizinin SON dort rakami alinir; ilk "
    "dort rakam kartin BIN onekidir ve kimlik DEGILDIR.",
    bayraklar=re.IGNORECASE,
    ornekler=(
        "Kart No: **** **** **** 1234",
        "Kartın sonu: 5678",
        "Kart no 4506-XXXX-XXXX-9012",
        "Kart Numarası : 6587-83##-####-7373",
    ),
    karsi_ornekler=("1234",),
    loglanabilir=False,
)

kaydet(
    "TC_KIMLIK_ADAYI",
    r"(?<!\d)(?P<tckn>[1-9]\d{10})(?!\d)",
    "TCKN adayi. Yalniz BAGLAM ETIKETIYLE kabul edilir ve checksum dogrulanir; loga ASLA yazilmaz.",
    validator="tckn_checksum",
    ornekler=("10000000146",),
    karsi_ornekler=("01234567890", "1234567890"),
    loglanabilir=False,
)

kaydet(
    "VERGI_NO_ADAYI",
    r"(?:vergi\s*(?:kimlik\s*)?no)\s*[:#-]?\s*(?P<vkn>\d{10})",
    "Etiketli vergi kimlik numarasi.",
    bayraklar=re.IGNORECASE,
    ornekler=("Vergi No: 1234567890",),
    loglanabilir=False,
)

kaydet(
    "HESAP_NO_ETIKETLI",
    r"hesap\s*no\s*[:#-]?\s*(?P<hesap>[0-9A-Z*Xx /-]{4,40})",
    "Etiketli hesap numarasi. Dosya adi tek basina urun kimligi DEGILDIR.",
    bayraklar=re.IGNORECASE,
    ornekler=("Hesap No: 1234-5678",),
    loglanabilir=False,
)

kaydet(
    "MUSTERI_NO_ETIKETLI",
    r"müşteri\s*no\s*[:#-]?\s*(?P<musteri>[0-9*Xx -]{4,24})",
    "Etiketli musteri numarasi.",
    bayraklar=re.IGNORECASE,
    ornekler=("Müşteri No: 12345678",),
    loglanabilir=False,
)

kaydet(
    "SUBE_ETIKETLI",
    r"şube(?:\s*kodu)?\s*[:#-]?\s*(?P<sube>[0-9A-ZÇĞİÖŞÜ .'-]{2,80})",
    "Etiketli sube adi veya kodu.",
    bayraklar=re.IGNORECASE,
    ornekler=("Şube Kodu: 0123", "Şube: ÖRNEK ŞUBE"),
)

# --- Taksit ve kredi --------------------------------------------------------

kaydet(
    "INSTALLMENT",
    r"(?:\((?P<sira>\d{1,3})/(?P<toplam>\d{1,3})\s*TK\)"
    r"|(?<!\d)(?P<sira2>\d{1,3})/(?P<toplam2>\d{1,3})(?!\d))",
    "Taksit sirasi ve toplami.",
    validator="taksit_sirasi_tutarli",
    ornekler=("(3/12 TK)", "3/12"),
    karsi_ornekler=("2026/03",),
)

kaydet(
    "LOAN_REF",
    r"(?<![A-Z0-9])(?P<sube>\d{4})\s+(?P<seri>[A-ZÇĞİÖŞÜ]{1,4})(?P<numara>\d{4,12})"
    r"(?![A-Z0-9])",
    "Kredi referansi. Tam referans saklanmaz; HMAC ve son dort uretilir.",
    ornekler=("0123 AB000456",),
    loglanabilir=False,
)


def kayitli_anahtarlar() -> tuple[str, ...]:
    """Kayitli desen anahtarlarini sirali dondur."""

    return tuple(sorted(_DESENLER))


# --- Kuruma ozel desenler (Faz D) -------------------------------------------
#
# Bu desenler kurum belgelerinin YAPISINI tanimlar; gercek deger icermez.

kaydet(
    "HALKBANK_ACCOUNT_DETECTOR",
    r"(?:HALKBANK|(?:T\.\s*)?HALK\s*BANKASI|PARAF)",
    "Halkbank kurum capasi.\n\n"
    "**Kart ekstresi bankanin adini yazmayabilir; yalniz KART MARKASINI "
    "yazar.** Bu yuzden capa marka adini (PARAF) da icerir. Yalniz banka "
    "unvani aranirsa kart ekstreleri kurumsuz kalir ve karantinaya gider.",
    bayraklar=re.IGNORECASE | re.DOTALL,
    ornekler=("HALKBANK", "T. HALK BANKASI", "HALK BANKASI", "PARAF"),
    karsi_ornekler=("ORNEK BANKA",),
)

kaydet(
    "ISBANK_ACCOUNT_DETECTOR",
    r"(?:TÜRKİYE\s*İŞ\s*BANKASI|İŞBANK|ISBANK|MAXIMILES|MAXIMUM)",
    "Is Bankasi kurum capasi.\n\n"
    "**Olculen gercek durum: kart ekstresi banka unvanini HIC gecirmiyor, "
    "yalniz kart markasini (MAXIMILES) yaziyor.** Marka capasi olmadan "
    "bes kart ekstresinin tamami kurumsuz kalip karantinaya giderdi.",
    bayraklar=re.IGNORECASE | re.DOTALL,
    ornekler=("TÜRKİYE İŞ BANKASI", "İŞBANK", "MAXIMILES BLACK", "Maximum"),
    karsi_ornekler=("ORNEK BANKA",),
)

kaydet(
    "ETIKETLI_ALAN",
    r"^\s*(?P<etiket>[^:\n]{2,60}?)\s*:\s*(?P<deger>.*?)\s*$",
    "Belge basligindaki 'Etiket : Deger' satiri. Halkbank ve Is Bankasi "
    "basliklarinin ortak bicimidir.",
    bayraklar=re.MULTILINE,
    ornekler=("Hesap No :1234", "IBAN : TR12 0006 4000"),
    karsi_ornekler=("bu satirda etiket yok",),
    loglanabilir=False,
)

kaydet(
    "HB_ROW_START",
    r"^\s*(?P<gun>\d{1,2})[-./](?P<ay>\d{1,2})[-./](?P<yil>\d{4})\s+(?P<kalan>.+)$",
    "Halkbank hesap ekstresi hareket satiri baslangici. Aciklama bir "
    "sonraki tarih satirina kadar cok satirli blok olarak toplanir.",
    bayraklar=re.MULTILINE,
    ornekler=("01-01-2026 250,00 1.000,00 ORNEK ISYERI",),
    karsi_ornekler=("ORNEK ISYERI 250,00",),
    loglanabilir=False,
)

kaydet(
    "ISBANK_ROW_START",
    r"^\s*(?P<gun>\d{1,2})/(?P<ay>\d{1,2})/(?P<yil>\d{4})"
    r"(?:-(?P<saat>[01]\d|2[0-3]):(?P<dakika>[0-5]\d)(?::(?P<saniye>[0-5]\d))?)?"
    r"\s+(?P<kalan>.+)$",
    "Is Bankasi hesap ozeti hareket satiri. Saat bilgisi belgede varsa korunur; yoksa UYDURULMAZ.",
    bayraklar=re.MULTILINE,
    ornekler=(
        "19/08/2026-09:56:39 AN 250,00 1.000,00 ORNEK",
        "19/08/2026 250,00 1.000,00 ORNEK",
    ),
    karsi_ornekler=("ORNEK 19/08/2026",),
    loglanabilir=False,
)

kaydet(
    "SATIR_TUTARI",
    r"(?<![\d.,])-?\d{1,3}(?:\.\d{3})*,\d{2}(?![\d.,])",
    "Hareket satirindaki tam ondalikli Turkce tutar. Iki ondalik ZORUNLU: "
    "aksi halde referans numaralari ve tarih parcalari tutar sanilir.",
    ornekler=("1.234,56", "-250,00", "0,00"),
    karsi_ornekler=("2026", "1.234", "12,3"),
    loglanabilir=False,
)

kaydet(
    "ISBANK_CARD_SECTION",
    r"^\s*(?:(?P<form>SANAL|EK)\s+)?KART\s+NO\s*:\s*"
    r"(?P<kart>\d{4}(?:\s*(?:\*|x|X|\d)){8,20})"
    r"(?:\s+(?P<hamil>[A-ZÇĞİÖŞÜ .\'-]{3,80}))?\s*$",
    "Is Bankasi kart ekstresi BOLUM BASLIGI. Eslesen kart baglami bir "
    "sonraki kart basligina kadar butun hareket satirlarina TASINIR "
    "(karar K-06, bulgu B-12).",
    bayraklar=re.IGNORECASE | re.MULTILINE,
    ornekler=(
        "KART NO : 4506 **** **** 1234",
        "EK KART NO : 4506 **** **** 5678 ORNEK KISI",
        "SANAL KART NO : 4506 **** **** 9012",
    ),
    karsi_ornekler=("KART NO :",),
    loglanabilir=False,
)


kaydet(
    "HB_CARD_SECTION",
    r"^\s*KART\s*NO\s*:\s*(?P<kart>[0-9*#Xx\s-]{4,})\s*$",
    "Halkbank kart ekstresi BOLUM BASLIGI.\n\n"
    "**Kart numarasi IKI SATIRA BOLUNMUS olabilir:** baslik satiri "
    "'KART NO :1234-56##-' ile biter ve son dort SONRAKI satirdadir "
    "('####-9012/ AD'). Tek satirlik eslesme son dordu HIC goremez ve "
    "kart tanimlanamaz; birlestirme ZORUNLUDUR.",
    bayraklar=re.IGNORECASE | re.MULTILINE,
    ornekler=("KART NO :4506-12##-", "KART NO : 4506-12##-####-9012"),
    karsi_ornekler=("KART NO :",),
    loglanabilir=False,
)

kaydet(
    "KART_DEVAM_SATIRI",
    r"^\s*(?P<devam>[0-9*#Xx-]{4,})(?:\s*/\s*(?P<hamil>[A-ZÇĞİÖŞÜ .\'-]{3,80}))?\s*$",
    "Kart bolum basliginin devam satiri. Son dort burada bulunur.",
    bayraklar=re.MULTILINE,
    ornekler=("####-9012/ ORNEK KISI", "####-9012"),
    karsi_ornekler=("bu bir aciklama satiri",),
    loglanabilir=False,
)

kaydet(
    "KART_ROW_START",
    r"^\s*(?P<gun>\d{1,2})[./-](?P<ay>\d{1,2})[./-](?P<yil>\d{4})\s+(?P<kalan>.+)$",
    "Kart ekstresi hareket satiri baslangici.",
    bayraklar=re.MULTILINE,
    ornekler=("03/02/2026 ORNEK ISYERI 250,00",),
    karsi_ornekler=("ORNEK ISYERI 250,00",),
    loglanabilir=False,
)

kaydet(
    "SONEK_ISARETLI_TUTAR",
    r"(?<![\d.,])(?P<tutar>\d{1,3}(?:[.,]\d{3})*[.,]\d{2})\s*(?P<yon>[+-])(?=\s|$)",
    "Is Bankasi kart belgelerinde tutar SONUNDA isaret tasir "
    "(ornek '476.99-'). Isaret ONDE degil ARKADADIR; bastaki eksi arayan "
    "desen bu satirlarda yonu kaybeder.",
    ornekler=("476.99-", "1.234,56 +"),
    karsi_ornekler=("476.99",),
    loglanabilir=False,
)
