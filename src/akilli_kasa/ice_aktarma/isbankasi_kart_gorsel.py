import hashlib
import re
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation

from akilli_kasa.ice_aktarma.whatsapp import HamKayitDTO, ParseSonucu
from akilli_kasa.normalizasyon import metin_normalize

AYLAR = {
    "oca": 1,
    "sub": 2,
    "şub": 2,
    "mar": 3,
    "nis": 4,
    "may": 5,
    "haz": 6,
    "tem": 7,
    "agu": 8,
    "ağu": 8,
    "eyl": 9,
    "eki": 10,
    "kas": 11,
    "ara": 12,
}
SAAT = re.compile(r"(?<!\d)([01]?\d|2[0-3]):([0-5]\d)(?!\d)")
ISARETLI_TUTAR = re.compile(r"(?P<isaret>[+-])\s*(?P<tutar>\d[\d.,]*)\s*(?:TL|TRY|T[LI|])\b", re.I)
DOSYA_YILI = re.compile(r"^(20\d{2})\d{4}_")


@dataclass(frozen=True)
class GorselHareket:
    aciklama: str
    tutar: Decimal
    kayit_turu: str
    durum: str
    saat: tuple[int, int]


def isbankasi_kart_hareket_gorseli_mi(metin: str) -> bool:
    normalize = metin_normalize(metin)
    return "kart hareketleri" in normalize and any(
        ifade in normalize for ifade in ("donem ici", "dönem içi")
    )


def dosya_yili(dosya_adi: str, varsayilan_yil: int) -> int:
    eslesme = DOSYA_YILI.match(dosya_adi)
    return int(eslesme.group(1)) if eslesme else varsayilan_yil


def _gun_aylari_ayikla(metin: str) -> list[tuple[int, int]]:
    gun_aylari: list[tuple[int, int]] = []
    gun: int | None = None
    for ham_satir in metin.splitlines():
        satir = ham_satir.strip()
        if not satir:
            continue
        sade_sayi = satir.translate(str.maketrans({"I": "1", "l": "1", "|": "1"}))
        gun_eslesmesi = (
            None if ":" in sade_sayi else re.search(r"(?<!\d)(\d{1,2})(?!\d)", sade_sayi)
        )
        if gun_eslesmesi:
            aday_gun = int(gun_eslesmesi.group(1))
            gun = aday_gun if 1 <= aday_gun <= 31 else None
            continue
        normalize = metin_normalize(satir)
        ay_kodu = next((kod for kod in AYLAR if kod in normalize.split()), None)
        if ay_kodu and gun is not None:
            gun_aylari.append((gun, AYLAR[ay_kodu]))
            gun = None
    return gun_aylari


def tarihleri_ayikla(metin: str, yil: int) -> list[datetime]:
    gun_aylari = _gun_aylari_ayikla(metin)
    saatler = [
        (int(eslesme.group(1)), int(eslesme.group(2)))
        for satir in metin.splitlines()
        if (eslesme := SAAT.search(satir))
    ]
    if len(gun_aylari) != len(saatler):
        raise ValueError("Gorsel kart tarihi ve saati uyusmuyor")
    return [
        datetime(yil, ay, gun, saat, dakika)
        for (gun, ay), (saat, dakika) in zip(gun_aylari, saatler, strict=True)
    ]


def _ondalik(sayi: str) -> Decimal:
    ayiraclar = [konum for konum, karakter in enumerate(sayi) if karakter in ".,"]
    if not ayiraclar:
        normalize = sayi
    else:
        son = ayiraclar[-1]
        ondalik_mi = len(sayi) - son - 1 == 2
        tam = re.sub(r"[.,]", "", sayi[:son])
        kesir = re.sub(r"[.,]", "", sayi[son + 1 :])
        normalize = f"{tam}.{kesir}" if ondalik_mi else f"{tam}{kesir}"
    try:
        return Decimal(normalize)
    except InvalidOperation as exc:
        raise ValueError("Gorsel kart tutari okunamadi") from exc


def _aciklama_temizle(satirlar: list[str]) -> str:
    temiz: list[str] = []
    for satir in satirlar:
        normalize = metin_normalize(satir)
        if not normalize or any(
            ifade in normalize
            for ifade in (
                "temassiz odeme",
                "kazanilan maximil",
                "kazanilan maxipuan",
                "iptal edilen maximil",
                "beklemede",
                "gerceklesen",
            )
        ):
            continue
        satir = re.sub(r"^\s*\d{1,2}\s+", "", satir)
        satir = re.sub(r"\s*[-–>]\s*\d{1,2}:\d{2}\s*$", "", satir)
        satir = re.sub(r"^[^\wÇĞİÖŞÜçğıöşü]+", "", satir).strip()
        if satir:
            temiz.append(satir)
    return " ".join(temiz[-2:]).strip()


def hareketleri_ayikla(metin: str, kati: bool = True) -> list[GorselHareket]:
    hareketler: list[GorselHareket] = []
    aciklama_satirlari: list[str] = []
    durum = "BELIRSIZ"
    for ham_satir in metin.splitlines():
        satir = ham_satir.strip()
        if not satir:
            continue
        normalize = metin_normalize(satir)
        if "beklemede" in normalize:
            durum = "BEKLEMEDE"
            aciklama_satirlari.clear()
            continue
        if any(x in normalize for x in ("gerceklesen", "gerçekleşen")):
            durum = "GERCEKLESEN"
            aciklama_satirlari.clear()
            continue
        tutar = ISARETLI_TUTAR.search(satir)
        if tutar:
            aciklama = _aciklama_temizle(aciklama_satirlari)
            saatler = [
                eslesme
                for aciklama_satiri in aciklama_satirlari
                if (eslesme := SAAT.search(aciklama_satiri))
            ]
            aciklama_satirlari.clear()
            if "toplam" in metin_normalize(aciklama):
                continue
            if not aciklama or not saatler:
                if kati:
                    raise ValueError("Gorsel kart hareketi aciklamasi okunamadi")
                continue
            miktar = _ondalik(tutar.group("tutar"))
            iade = tutar.group("isaret") == "+"
            son_saat = saatler[-1]
            hareketler.append(
                GorselHareket(
                    aciklama=aciklama,
                    tutar=miktar,
                    kayit_turu="KART_IADESI" if iade else "KART_HARCAMASI",
                    durum=durum,
                    saat=(int(son_saat.group(1)), int(son_saat.group(2))),
                )
            )
            continue
        aciklama_satirlari.append(satir)
    return hareketler


def parse_sonucu(
    tarih_metni: str, hareket_metni: str, yil: int, durum_metni: str | None = None
) -> ParseSonucu:
    gun_aylari = _gun_aylari_ayikla(tarih_metni)
    hareketler = hareketleri_ayikla(hareket_metni)
    if not gun_aylari or len(gun_aylari) != len(hareketler):
        raise ValueError("Gorsel kart hareketi tarih ve tutar sayilari uyusmuyor")

    if durum_metni:
        durum_hareketleri = hareketleri_ayikla(durum_metni, kati=False)
        if len(durum_hareketleri) == len(hareketler):
            hareketler = [
                GorselHareket(
                    aciklama=hareket.aciklama,
                    tutar=hareket.tutar,
                    kayit_turu=hareket.kayit_turu,
                    durum=durum_hareketi.durum,
                    saat=hareket.saat,
                )
                for hareket, durum_hareketi in zip(hareketler, durum_hareketleri, strict=True)
            ]
        else:
            normalize = metin_normalize(durum_metni)
            beklemede = "beklemede" in normalize
            gerceklesen = any(x in normalize for x in ("gerceklesen", "gerçekleşen"))
            if beklemede != gerceklesen:
                varsayilan = "BEKLEMEDE" if beklemede else "GERCEKLESEN"
                hareketler = [
                    GorselHareket(
                        aciklama=hareket.aciklama,
                        tutar=hareket.tutar,
                        kayit_turu=hareket.kayit_turu,
                        durum=varsayilan,
                        saat=hareket.saat,
                    )
                    for hareket in hareketler
                ]

    kayitlar: list[HamKayitDTO] = []
    for sira, ((gun, ay), hareket) in enumerate(zip(gun_aylari, hareketler, strict=True), 1):
        zaman = datetime(yil, ay, gun, hareket.saat[0], hareket.saat[1])
        yon = "GELIR" if hareket.kayit_turu == "KART_IADESI" else "GIDER"
        parmak_girdisi = "|".join(
            (
                "isbankasi-kart-gorsel",
                zaman.isoformat(),
                str(hareket.tutar),
                metin_normalize(hareket.aciklama),
            )
        )
        kayitlar.append(
            HamKayitDTO(
                sira_no=sira,
                ham_metin=hareket.aciklama,
                islem_zamani=zaman,
                aciklama=hareket.aciklama,
                gonderen=None,
                kayit_turu=hareket.kayit_turu,
                tutar=hareket.tutar,
                para_birimi="TRY",
                ham_veri={
                    "banka": "isbankasi",
                    "yon": yon,
                    "islem_durumu": hareket.durum,
                    "ocr": True,
                    "parmak_izi": hashlib.sha256(parmak_girdisi.encode()).hexdigest(),
                },
            )
        )
    return ParseSonucu(kayitlar, 0)
