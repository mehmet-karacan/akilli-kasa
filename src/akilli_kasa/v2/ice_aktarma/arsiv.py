"""Arsiv envanterleme ve guvenlik korumalari (kurallar A-01..A-07).

Calisma arsivleri (`.rar`) FINANSAL PARSER ZINCIRINE SOKULMAZ. Bu modul
yalniz UYE MANIFESTI cikarir; uyeler diske acilmaz ve icerikleri
okunmaz (kural A-06).

Baglayici kurallar:

    A-01  Cikarim gerekirse yalniz izole gecici dizine yapilir.
    A-02  Path traversal: "..", mutlak yol ve surucu harfi REDDEDILIR.
    A-03  Symlink ve hardlink uyeleri REDDEDILIR.
    A-04  Uye sayisi, tekil uye boyutu ve toplam acilim boyutu sinirlidir.
    A-05  Sikistirma orani esigi asilirsa DESTEKLENMEYEN_ARSIV.
    A-06  Uyeler finansal parser zincirine SOKULMAZ; yalniz manifest.
    A-07  Uye adlari da P3 sinifidir; acik metin LOGLANMAZ.
"""

from __future__ import annotations

import hashlib
import re
import subprocess
import zipfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Final

from akilli_kasa.v2.ice_aktarma.karantina import Ihlal, KarantinaKodu

#: A-04 sinirlari.
AZAMI_UYE_SAYISI: Final[int] = 5_000
AZAMI_UYE_BAYTI: Final[int] = 256 * 1024 * 1024
AZAMI_TOPLAM_BAYT: Final[int] = 1024 * 1024 * 1024

#: A-05 sikistirma orani esigi (acilim / sikistirilmis).
AZAMI_SIKISTIRMA_ORANI: Final[int] = 200

#: Uye adinda kabul edilmeyen desenler (A-02).
SURUCU_HARFI: Final[re.Pattern[str]] = re.compile(r"^[A-Za-z]:")


@dataclass(frozen=True, slots=True)
class ArsivUyesi:
    """Arsiv icindeki tek bir uyenin MANIFEST kaydi.

    Uye adi P3 sinifidir; `ad_ozeti` disariya verilir (kural A-07).
    """

    ad_ozeti: str
    uzanti: str
    boyut_bayt: int
    sikistirilmis_bayt: int
    dizin_mi: bool


@dataclass(frozen=True, slots=True)
class ArsivManifesti:
    """Arsivin guvenli envanteri."""

    uye_sayisi: int
    toplam_bayt: int
    uyeler: tuple[ArsivUyesi, ...] = field(default=())
    uzanti_sayaclari: dict[str, int] = field(default_factory=dict)


def _ad_ozeti(ad: str) -> str:
    """Uye adini rapora tasimadan izlenebilir kimlik uret (kural A-07)."""

    return hashlib.sha256(ad.encode()).hexdigest()[:12]


def uye_adi_guvenli_mi(ad: str) -> bool:
    """Path traversal ve mutlak yol kontrolu (kural A-02)."""

    if not ad or ad.startswith(("/", "\\")):
        return False
    if SURUCU_HARFI.match(ad):
        return False
    normalize = ad.replace("\\", "/")
    return all(parca not in {"..", ""} for parca in PurePosixPath(normalize).parts)


def _sinir_ihlali(mesaj: str, beklenen: str, gorulen: str) -> Ihlal:
    return Ihlal(
        kod=KarantinaKodu.DESTEKLENMEYEN_ARSIV,
        mesaj=mesaj,
        beklenen=beklenen,
        gorulen=gorulen,
    )


def _uyeleri_dogrula(
    ham_uyeler: list[tuple[str, int, int, bool, bool]],
) -> ArsivManifesti | Ihlal:
    """Ortak guvenlik kontrolleri (A-02..A-05)."""

    if len(ham_uyeler) > AZAMI_UYE_SAYISI:
        return _sinir_ihlali(
            "Arsiv uye sayisi sinirini asiyor",
            f"<= {AZAMI_UYE_SAYISI}",
            str(len(ham_uyeler)),
        )

    uyeler: list[ArsivUyesi] = []
    toplam_bayt = 0
    toplam_sikistirilmis = 0

    for ad, boyut, sikistirilmis, dizin_mi, bag_mi in ham_uyeler:
        if not uye_adi_guvenli_mi(ad):
            return Ihlal(
                kod=KarantinaKodu.DESTEKLENMEYEN_ARSIV,
                mesaj="Uye adi path traversal veya mutlak yol iceriyor",
                gorulen=_ad_ozeti(ad),
            )
        if bag_mi:
            return Ihlal(
                kod=KarantinaKodu.DESTEKLENMEYEN_ARSIV,
                mesaj="Symlink veya hardlink uyesi reddedildi",
                gorulen=_ad_ozeti(ad),
            )
        if boyut > AZAMI_UYE_BAYTI:
            return _sinir_ihlali("Uye boyutu sinirini asiyor", f"<= {AZAMI_UYE_BAYTI}", str(boyut))

        toplam_bayt += boyut
        toplam_sikistirilmis += sikistirilmis
        if toplam_bayt > AZAMI_TOPLAM_BAYT:
            return _sinir_ihlali(
                "Toplam acilim boyutu sinirini asiyor",
                f"<= {AZAMI_TOPLAM_BAYT}",
                str(toplam_bayt),
            )

        uyeler.append(
            ArsivUyesi(
                ad_ozeti=_ad_ozeti(ad),
                uzanti=PurePosixPath(ad.replace("\\", "/")).suffix.lower(),
                boyut_bayt=boyut,
                sikistirilmis_bayt=sikistirilmis,
                dizin_mi=dizin_mi,
            )
        )

    if toplam_sikistirilmis > 0:
        oran = toplam_bayt / toplam_sikistirilmis
        if oran > AZAMI_SIKISTIRMA_ORANI:
            return _sinir_ihlali(
                "Sikistirma orani esigi asildi (arsiv bombasi korumasi)",
                f"<= {AZAMI_SIKISTIRMA_ORANI}",
                f"{oran:.0f}",
            )

    sayaclar: dict[str, int] = {}
    for uye in uyeler:
        if not uye.dizin_mi:
            sayaclar[uye.uzanti] = sayaclar.get(uye.uzanti, 0) + 1

    return ArsivManifesti(
        uye_sayisi=sum(1 for uye in uyeler if not uye.dizin_mi),
        toplam_bayt=toplam_bayt,
        uyeler=tuple(uyeler),
        uzanti_sayaclari=sayaclar,
    )


def zip_manifesti(yol: Path) -> ArsivManifesti | Ihlal:
    """ZIP arsivinin guvenli envanterini cikar. Uye ACILMAZ."""

    try:
        with zipfile.ZipFile(yol) as arsiv:
            ham = [
                (
                    bilgi.filename,
                    bilgi.file_size,
                    bilgi.compress_size,
                    bilgi.is_dir(),
                    # ZIP'te symlink dis izin bitleriyle isaretlenir.
                    bool((bilgi.external_attr >> 16) & 0o120000 == 0o120000),
                )
                for bilgi in arsiv.infolist()
            ]
    except (zipfile.BadZipFile, OSError) as hata:
        return Ihlal(
            kod=KarantinaKodu.KAYNAK_DOSYA_BOZUK,
            mesaj=f"ZIP okunamadi: {type(hata).__name__}",
        )
    return _uyeleri_dogrula(ham)


def _yedi_zip_yolu() -> str | None:
    for aday in ("7z", "7zz", "7za"):
        yol = Path("/opt/homebrew/bin") / aday
        if yol.is_file():
            return str(yol)
        yol = Path("/usr/local/bin") / aday
        if yol.is_file():
            return str(yol)
    return None


#: `7z l -slt` uye listesini bu ayiricidan SONRA yazar. Ayiricidan onceki
#: blok ARSIVIN KENDI yolunu ve turunu tasir; uye DEGILDIR.
YEDI_ZIP_AYIRICI: Final[str] = "----------"


def _yedi_zip_listesini_coz(cikti: str) -> list[tuple[str, int, int, bool, bool]]:
    """`7z l -slt` ciktisini uye kayitlarina cevir.

    Ayiricidan onceki baslik blogu ATLANIR: orada `Path` alani arsivin
    KENDI mutlak yolunu tasir ve uye sanilirsa path traversal korumasi
    yanlis pozitif uretir.
    """

    _, ayirac, uye_bolumu = cikti.partition(YEDI_ZIP_AYIRICI)
    if not ayirac:
        return []

    uyeler: list[tuple[str, int, int, bool, bool]] = []
    blok: dict[str, str] = {}
    for satir in uye_bolumu.splitlines():
        if not satir.strip():
            if "Path" in blok:
                oznitelik = blok.get("Attributes", "")
                uyeler.append(
                    (
                        blok["Path"],
                        int(blok.get("Size") or 0),
                        int(blok.get("Packed Size") or 0),
                        oznitelik.startswith("D"),
                        "l" in oznitelik.split()[0] if oznitelik else False,
                    )
                )
            blok = {}
            continue
        if " = " in satir:
            anahtar, _, deger = satir.partition(" = ")
            blok[anahtar.strip()] = deger.strip()
    if "Path" in blok:
        oznitelik = blok.get("Attributes", "")
        uyeler.append(
            (
                blok["Path"],
                int(blok.get("Size") or 0),
                int(blok.get("Packed Size") or 0),
                oznitelik.startswith("D"),
                False,
            )
        )
    return uyeler


def rar_manifesti(yol: Path) -> ArsivManifesti | Ihlal:
    """RAR arsivinin guvenli envanterini cikar. Uye ACILMAZ (kural A-06).

    `7z` bulunamazsa envanter cikarilamaz ve belge karantinaya gider;
    SESSIZCE BOS gecilmez.
    """

    arac = _yedi_zip_yolu()
    if arac is None:
        return Ihlal(
            kod=KarantinaKodu.DESTEKLENMEYEN_ARSIV,
            mesaj="Arsiv envanterleyicisi (7z) bulunamadi",
        )

    sonuc = subprocess.run(
        [arac, "l", "-slt", "-p", "--", str(yol)],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    if sonuc.returncode != 0:
        return Ihlal(
            kod=KarantinaKodu.KAYNAK_DOSYA_BOZUK,
            mesaj="RAR listelenemedi",
        )
    return _uyeleri_dogrula(_yedi_zip_listesini_coz(sonuc.stdout))


def arsiv_manifesti(yol: Path) -> ArsivManifesti | Ihlal:
    """Uzantiya gore uygun envanterleyiciyi sec."""

    uzanti = yol.suffix.lower()
    if uzanti == ".zip":
        return zip_manifesti(yol)
    if uzanti == ".rar":
        return rar_manifesti(yol)
    return Ihlal(
        kod=KarantinaKodu.DESTEKLENMEYEN_ARSIV,
        mesaj=f"Desteklenmeyen arsiv uzantisi: {uzanti}",
    )
