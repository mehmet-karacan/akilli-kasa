"""Ozel manifest tarama ve dogrulama (import sozlesmesi bolum 1, kapi G3).

Baglayici kurallar:

    M-01  Manifest ile dosya sistemi arasindaki HER yol karsilastirmasi
          NFC normalize edilir. macOS APFS dosya adlarini NFD dondururken
          katalog NFC tutar; normalizasyon olmadan Turkce karakter iceren
          81 dosyanin 69'u "katalog disi" gorunur (bulgu B-31).
    G3.4  Hash veya dosya sayisi farkliysa HICBIR VERI ISLEMI YAPILMAZ.

Manifest dosyasinin kendisi Git disidir; bu modul yalniz YAPISINI bilir,
icerigini tasimaz. Gercek dosya adlari P3 sinifidir ve raporlarda
maskelenir.
"""

from __future__ import annotations

import hashlib
import json
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Final

#: SHA-256 hesaplarken kullanilan okuma blogu.
BLOK_BOYUTU: Final[int] = 1024 * 1024

#: Tarama sirasinda yok sayilan dosya adlari.
YOK_SAYILAN_ADLAR: Final[frozenset[str]] = frozenset({".DS_Store", "Thumbs.db"})


#: KULLANICI KARARIYLA ice aktarma disi birakilan parser profilleri.
#:
#: Ozel manifest bu karari BILMEZ: karar manifest uretildikten sonra
#: verilmistir. Bu yuzden ustyazim repository tarafinda yasar.
#:
#: Anahtar olarak GERCEK DOSYA ADI degil PARSER PROFILI kullanilir;
#: boylece hicbir gercek dosya adi repository'ye girmez (kural R-06) ve
#: kural belgeye baglanmis olur:
#:
#:   SisoftBordroOcrParserV1 -> 2022-09 fotografli bordro.
#:   Kullanici bu belgenin alinmasina gerek olmadigini bildirdi.
#:   Dosya `kaynak_dosya` ve `belge_siniflandirma` uretir, finansal
#:   kayit URETMEZ (import sozlesmesi 2.1).
ICE_AKTARILMAYACAK_PARSER_PROFILLERI: Final[frozenset[str]] = frozenset({"SisoftBordroOcrParserV1"})

#: Ustyazim uygulandiginda atanan politika.
ICE_AKTARILMAYACAK: Final[str] = "ICE_AKTARILMAYACAK"


def yol_nfc(yol: str) -> str:
    """Yolu NFC bicime getir (kural M-01)."""

    return unicodedata.normalize("NFC", yol)


def nfc_esles(kok: Path, desen: str) -> list[Path]:
    """Ozyinelemeli desen eslesmesini NFC normalize ederek yap (kural M-01).

    **Ham `glob`/`rglob` Turkce desenlerde SESSIZ EKSIK sonuc verir.**
    macOS APFS dosya adlarini NFD saklar; NFC yazilmis bir desen o adlari
    eslestiremez. Olculen ornek: ayni dizinde ayni desen icin

        NFC desenli rglob    -> 1 dosya
        NFD desenli rglob    -> 4 dosya
        NFC normalize ederek -> 5 dosya

    Hicbir ham glob dogru degildir; yalniz IKI TARAFI DA normalize eden
    karsilastirma dogrudur. Faz A'daki belge ailesi glob sozlesmesi bu
    fonksiyon uzerinden uygulanmalidir.
    """

    import fnmatch

    normalize_desen = unicodedata.normalize("NFC", desen)
    sonuc: list[Path] = []
    for yol in sorted(kok.rglob("*")):
        if not yol.is_file() or yol.name in YOK_SAYILAN_ADLAR:
            continue
        goreli = unicodedata.normalize("NFC", str(yol.relative_to(kok)))
        if fnmatch.fnmatch(goreli, normalize_desen) or fnmatch.fnmatch(
            unicodedata.normalize("NFC", yol.name), normalize_desen
        ):
            sonuc.append(yol)
    return sonuc


def dosya_ozeti(yol: Path) -> str:
    """Dosyanin SHA-256 ozetini hesapla (idempotency katman 1)."""

    ozet = hashlib.sha256()
    with yol.open("rb") as dosya:
        while blok := dosya.read(BLOK_BOYUTU):
            ozet.update(blok)
    return ozet.hexdigest()


@dataclass(frozen=True, slots=True)
class ManifestKaydi:
    """Ozel manifestteki tek bir dosya kaydi.

    `goreli_yol` DAIMA NFC bicimindedir.
    """

    goreli_yol: str
    sha256: str
    boyut_bayt: int
    uzanti: str
    belge_ailesi: str
    parser_profili: str
    ice_aktarma_politikasi: str
    dedektor_profili: str = ""
    ocr_stratejisi: str = ""
    hedef_komponentler: tuple[str, ...] = field(default=())
    validatorler: tuple[str, ...] = field(default=())

    @property
    def finansal_mi(self) -> bool:
        """Bu belge canonical finansal sonuc uretebilir mi?"""

        return self.ice_aktarma_politikasi not in {
            "NON_FINANCIAL_ARCHIVE",
            "ICE_AKTARILMAYACAK",
        }


@dataclass(frozen=True, slots=True)
class TaranmisDosya:
    """Dosya sisteminde bulunan tek bir dosya."""

    goreli_yol: str
    sha256: str
    boyut_bayt: int
    uzanti: str


@dataclass(frozen=True, slots=True)
class ManifestKarsilastirmasi:
    """Manifest ile dosya sisteminin karsilastirma sonucu.

    Butun listeler MASKELIDIR: gercek dosya adi yerine yol ozetinin ilk
    on iki karakteri tasinir (kural R-03).
    """

    eslesen: tuple[str, ...] = field(default=())
    eksik: tuple[str, ...] = field(default=())
    katalog_disi: tuple[str, ...] = field(default=())
    ozet_uyusmayan: tuple[str, ...] = field(default=())
    boyut_uyusmayan: tuple[str, ...] = field(default=())

    @property
    def gecerli(self) -> bool:
        """G3.4 - Herhangi bir fark varsa veri islemi yapilamaz."""

        return not (self.eksik or self.katalog_disi or self.ozet_uyusmayan or self.boyut_uyusmayan)

    def ozet(self) -> dict[str, int]:
        return {
            "eslesen": len(self.eslesen),
            "eksik": len(self.eksik),
            "katalog_disi": len(self.katalog_disi),
            "ozet_uyusmayan": len(self.ozet_uyusmayan),
            "boyut_uyusmayan": len(self.boyut_uyusmayan),
        }


def _maskele(goreli_yol: str) -> str:
    """Gercek dosya adini rapora tasimadan izlenebilir kimlik uret."""

    return hashlib.sha256(yol_nfc(goreli_yol).encode()).hexdigest()[:12]


def manifest_yukle(json_yolu: Path) -> list[ManifestKaydi]:
    """Ozel manifest JSON'undan kayitlari yukle.

    Yollar okunur okunmaz NFC normalize edilir; boylece asagi akista
    normalizasyon unutulamaz (kural M-01).
    """

    veri = json.loads(json_yolu.read_text(encoding="utf-8"))
    kayitlar: list[ManifestKaydi] = []
    for ham in veri.get("files", []):
        parser_profili = ham.get("parser_profile", "")
        politika = ham.get("ingest_policy", "")
        if parser_profili in ICE_AKTARILMAYACAK_PARSER_PROFILLERI:
            politika = ICE_AKTARILMAYACAK
        kayitlar.append(
            ManifestKaydi(
                goreli_yol=yol_nfc(ham["relative_path"]),
                sha256=ham["sha256"],
                boyut_bayt=int(ham["size_bytes"]),
                uzanti=ham["extension"].lower(),
                belge_ailesi=ham.get("document_family", ""),
                parser_profili=parser_profili,
                ice_aktarma_politikasi=politika,
                dedektor_profili=ham.get("detector_profile", ""),
                ocr_stratejisi=ham.get("ocr_strategy", ""),
                hedef_komponentler=tuple(ham.get("target_components", ())),
                validatorler=tuple(ham.get("validators", ())),
            )
        )
    return kayitlar


def beklenen_envanter(json_yolu: Path) -> dict[str, int]:
    """Manifestin bildirdigi envanter sayaclarini dondur."""

    veri = json.loads(json_yolu.read_text(encoding="utf-8"))
    envanter = veri.get("inventory", {})
    sayaclar = {"dosya": int(envanter.get("file_count", 0))}
    for uzanti, adet in (envanter.get("extension_counts") or {}).items():
        sayaclar[uzanti.lower()] = int(adet)
    return sayaclar


def koku_tara(kok: Path) -> list[TaranmisDosya]:
    """Kaynak kokunu OZYINELEMELI tara ve her dosyanin ozetini hesapla.

    Yollar NFC normalize edilir (kural M-01).
    """

    if not kok.is_dir():
        raise ValueError(f"Kaynak koku bulunamadi: {kok}")

    dosyalar: list[TaranmisDosya] = []
    for yol in sorted(kok.rglob("*")):
        if not yol.is_file() or yol.name in YOK_SAYILAN_ADLAR:
            continue
        goreli = yol_nfc(str(yol.relative_to(kok)))
        dosyalar.append(
            TaranmisDosya(
                goreli_yol=goreli,
                sha256=dosya_ozeti(yol),
                boyut_bayt=yol.stat().st_size,
                uzanti=yol.suffix.lower(),
            )
        )
    return dosyalar


def gercek_envanter(dosyalar: list[TaranmisDosya]) -> dict[str, int]:
    """Taranan dosyalarin envanter sayaclarini dondur."""

    sayaclar: dict[str, int] = {"dosya": len(dosyalar)}
    sayaclar.update(Counter(dosya.uzanti for dosya in dosyalar))
    return sayaclar


def karsilastir(
    manifest: list[ManifestKaydi], taranan: list[TaranmisDosya]
) -> ManifestKarsilastirmasi:
    """Manifest ile taramayi karsilastir (kapi G3).

    Karsilastirma NFC normalize yollar uzerinden yapilir. Ham string
    karsilastirmasi macOS'ta Turkce karakterli yollarda YANLIS SONUC
    verir (bulgu B-31).
    """

    manifest_haritasi = {kayit.goreli_yol: kayit for kayit in manifest}
    tarama_haritasi = {dosya.goreli_yol: dosya for dosya in taranan}

    eslesen: list[str] = []
    ozet_uyusmayan: list[str] = []
    boyut_uyusmayan: list[str] = []

    for goreli_yol, kayit in manifest_haritasi.items():
        dosya = tarama_haritasi.get(goreli_yol)
        if dosya is None:
            continue
        if dosya.sha256 != kayit.sha256:
            ozet_uyusmayan.append(_maskele(goreli_yol))
            continue
        if dosya.boyut_bayt != kayit.boyut_bayt:
            boyut_uyusmayan.append(_maskele(goreli_yol))
            continue
        eslesen.append(_maskele(goreli_yol))

    eksik = [_maskele(yol) for yol in manifest_haritasi if yol not in tarama_haritasi]
    katalog_disi = [_maskele(yol) for yol in tarama_haritasi if yol not in manifest_haritasi]

    return ManifestKarsilastirmasi(
        eslesen=tuple(sorted(eslesen)),
        eksik=tuple(sorted(eksik)),
        katalog_disi=tuple(sorted(katalog_disi)),
        ozet_uyusmayan=tuple(sorted(ozet_uyusmayan)),
        boyut_uyusmayan=tuple(sorted(boyut_uyusmayan)),
    )


def envanter_farki(beklenen: dict[str, int], gercek: dict[str, int]) -> dict[str, str]:
    """Envanter sayac farklarini dondur. Bos sozluk = fark yok."""

    farklar: dict[str, str] = {}
    for anahtar in sorted(set(beklenen) | set(gercek)):
        b, g = beklenen.get(anahtar, 0), gercek.get(anahtar, 0)
        if b != g:
            farklar[anahtar] = f"beklenen={b} gercek={g}"
    return farklar
