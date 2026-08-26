"""V2 HMAC anahtar yonetimi (karar K-09, risk R-02).

Deterministik urun ve kisi cozumlemesi ANAHTARLI HMAC-SHA256 ile yapilir.
Bugunku legacy yaklasim acik namespace'li `uuid5` kullaniyordu (bulgu
B-26); namespace repository'de acik oldugu icin kisa girdiler -- dort
haneli referans, bilinen BBAN yapisi -- kaba kuvvetle geri cozulebiliyordu.

Baglayici kurallar:

- Anahtar repository'ye veya veritabanina DUZ METIN YAZILMAZ.
- Ortam degiskeni yalniz anahtarin YOLUNU tasir, anahtarin kendisini degil.
- Anahtar hicbir log satirinda, hata mesajinda veya `repr` ciktisinda
  gorunmez.
- Ham deger HMAC uretimi icin yalniz BELLEKTE yasar (kural R-02).

Cozumleme sirasi: macOS Keychain birincil, `0600` dosya fallback.
Yeni bagimlilik EKLENMEZ; Keychain isletim sisteminin `security`
komutuyla okunur (AGENTS.md md. 8).
"""

from __future__ import annotations

import hmac
import os
import re
import subprocess
import unicodedata
from hashlib import sha256
from pathlib import Path
from typing import Final

#: Keychain'de anahtarin saklandigi servis adi.
KEYCHAIN_SERVISI: Final[str] = "akilli-kasa-v2-hmac"

#: Anahtarin dosya yolunu tasiyan ortam degiskeni. ANAHTARIN KENDISI DEGIL.
ANAHTAR_YOLU_DEGISKENI: Final[str] = "AKILLI_KASA_V2_HMAC_ANAHTAR_YOLU"

#: Anahtar surumunu tasiyan ortam degiskeni.
ANAHTAR_SURUMU_DEGISKENI: Final[str] = "AKILLI_KASA_V2_HMAC_ANAHTAR_SURUMU"

#: Uretilen anahtarin bayt uzunlugu.
ANAHTAR_UZUNLUGU: Final[int] = 32


#: Alan bazli ayirici. Ayni ham deger farkli baglamlarda FARKLI HMAC uretir;
#: boylece bir baglamdaki eslesme digerine sizmaz.
class Baglam:
    """HMAC alan ayiricilari."""

    URUN_REFERANSI: Final[str] = "finansal_urun_referansi"
    KART_REFERANSI: Final[str] = "kart_referansi"
    KARSI_TARAF_HESABI: Final[str] = "karsi_taraf_hesabi"
    MANIFEST_YOLU: Final[str] = "manifest_yolu"
    KISI_ALIASI: Final[str] = "kisi_aliasi"


class AnahtarBulunamadi(RuntimeError):
    """Anahtar hicbir depoda bulunamadi.

    Mesaj anahtarin kendisini ICERMEZ; yalnizca nasil kurulacagini soyler.
    """


def _keychain_oku(surum: int) -> bytes | None:
    """macOS Keychain'den anahtari oku. Bulunamazsa `None` dondur."""

    if not Path("/usr/bin/security").is_file():
        return None
    sonuc = subprocess.run(
        [
            "/usr/bin/security",
            "find-generic-password",
            "-s",
            KEYCHAIN_SERVISI,
            "-a",
            str(surum),
            "-w",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if sonuc.returncode != 0:
        return None
    deger = sonuc.stdout.strip()
    return bytes.fromhex(deger) if deger else None


def _dosyadan_oku(yol: Path) -> bytes | None:
    """`0600` izinli dosyadan anahtari oku.

    Izinler gevsekse anahtar KULLANILMAZ; sessizce kabul edilmez.
    """

    if not yol.is_file():
        return None
    izin = yol.stat().st_mode & 0o777
    if izin & 0o077:
        raise AnahtarBulunamadi(
            f"Anahtar dosyasinin izinleri gevsek ({izin:o}); 0600 olmalidir: {yol}"
        )
    return bytes.fromhex(yol.read_text(encoding="utf-8").strip())


def anahtar_al(surum: int | None = None) -> bytes:
    """Gecerli HMAC anahtarini cozumle.

    Sira: macOS Keychain -> `0600` dosya. Ikisi de yoksa hata verilir.
    """

    surum = surum or int(os.environ.get(ANAHTAR_SURUMU_DEGISKENI, "1"))

    anahtar = _keychain_oku(surum)
    if anahtar:
        return anahtar

    ham_yol = os.environ.get(ANAHTAR_YOLU_DEGISKENI, "")
    if ham_yol:
        anahtar = _dosyadan_oku(Path(ham_yol).expanduser())
        if anahtar:
            return anahtar

    raise AnahtarBulunamadi(
        "V2 HMAC anahtari bulunamadi.\n"
        "Olusturmak icin:\n"
        "    uv run python scripts/v2_hmac_anahtari_olustur.py\n"
        f"Alternatif olarak {ANAHTAR_YOLU_DEGISKENI} degiskeni 0600 izinli "
        "bir anahtar dosyasini gostermelidir."
    )


def referans_normalize(deger: str) -> str:
    """Ham kimlikleyiciyi HMAC oncesi kanonik bicime getir.

    Ayni IBAN'in bosluklu ve bosluksuz yazimi AYNI HMAC uretmelidir;
    aksi halde ayni urun iki kez cozumlenir.
    """

    temiz = unicodedata.normalize("NFKC", deger)
    temiz = re.sub(r"[\s\-./]", "", temiz)
    return temiz.upper()


def hmac_uret(baglam: str, ham_deger: str, anahtar: bytes | None = None) -> str:
    """Baglam ayiricili HMAC-SHA256 hex ozeti uret.

    `ham_deger` yalniz bellekte yasar; hicbir yere yazilmaz.
    """

    if not baglam:
        raise ValueError("HMAC baglami bos olamaz")
    normalize = referans_normalize(ham_deger)
    if not normalize:
        raise ValueError("HMAC girdisi bos olamaz")

    anahtar = anahtar or anahtar_al()
    mesaj = f"{baglam}\x1f{normalize}".encode()
    return hmac.new(anahtar, mesaj, sha256).hexdigest()


def yol_hmac_uret(goreli_yol: str, anahtar: bytes | None = None) -> str:
    """Manifest yolu icin HMAC uret.

    Yol **NFC normalize** edilir (kural M-01, bulgu B-31): macOS APFS
    dosya adlarini NFD dondururken katalog NFC tutar; normalizasyon
    olmadan ayni dosya farkli gorunur.

    Yol ayiricilar ve bosluklar ANLAMLIDIR; bu yuzden
    `referans_normalize` yerine yalniz NFC uygulanir.
    """

    normalize = unicodedata.normalize("NFC", goreli_yol)
    if not normalize:
        raise ValueError("Manifest yolu bos olamaz")

    anahtar = anahtar or anahtar_al()
    mesaj = f"{Baglam.MANIFEST_YOLU}\x1f{normalize}".encode()
    return hmac.new(anahtar, mesaj, sha256).hexdigest()


def son_dort(deger: str) -> str:
    """Sunum icin maskeli son dort basamagi dondur.

    Tam deger hicbir kolonda saklanmaz; yalniz bu deger ve HMAC tutulur.
    """

    rakamlar = re.sub(r"\D", "", deger)
    if len(rakamlar) < 4:
        raise ValueError("Referans en az dort rakam icermelidir")
    return rakamlar[-4:]
