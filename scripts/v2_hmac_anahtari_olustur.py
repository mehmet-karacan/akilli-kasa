#!/usr/bin/env python3
"""V2 HMAC anahtarini uret ve yerel secret store'a yaz (risk R-02).

Anahtar repository'ye veya veritabanina YAZILMAZ. Ortam degiskeni yalniz
anahtarin YOLUNU tasir; anahtarin kendisini asla tasimaz.

Sira: macOS Keychain birincil, `0600` dosya fallback.

Anahtar kaybi senaryosu: deterministik cozumleme yeniden uretilemez ve
V2 veritabani G2'den itibaren yeniden kurulur. Kaynak kanitlar korundugu
icin bu VERI KAYBI DEGILDIR; yeniden uretim maliyetidir.
"""

from __future__ import annotations

import argparse
import os
import secrets
import subprocess
import sys
from pathlib import Path

from akilli_kasa.v2.gizli_anahtar import (
    ANAHTAR_UZUNLUGU,
    KEYCHAIN_SERVISI,
    _keychain_oku,
)

VARSAYILAN_DOSYA = Path.home() / ".config" / "akilli-kasa" / "v2-hmac.key"


def _keychain_yaz(surum: int, anahtar_hex: str) -> bool:
    """Anahtari macOS Keychain'e yaz. Basarisizsa `False` dondur."""

    if not Path("/usr/bin/security").is_file():
        return False
    sonuc = subprocess.run(
        [
            "/usr/bin/security",
            "add-generic-password",
            "-s",
            KEYCHAIN_SERVISI,
            "-a",
            str(surum),
            "-w",
            anahtar_hex,
            "-U",
            "-T",
            "",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    return sonuc.returncode == 0


def _dosyaya_yaz(yol: Path, anahtar_hex: str) -> None:
    """Anahtari `0600` izinle dosyaya yaz."""

    yol.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    # Once bos ve kisitli olustur, sonra icerigi yaz: anahtar hicbir an
    # gevsek izinli bir dosyada bulunmaz.
    tanitici = os.open(yol, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(tanitici, "w", encoding="utf-8") as dosya:
        dosya.write(anahtar_hex + "\n")
    yol.chmod(0o600)


def olustur(surum: int, dosya_yolu: Path, keychain_kullan: bool) -> int:
    if _keychain_oku(surum) is not None:
        print(f"Surum {surum} anahtari Keychain'de zaten var; uzerine yazilmadi.")
        return 0
    if dosya_yolu.is_file():
        print(f"Anahtar dosyasi zaten var; uzerine yazilmadi: {dosya_yolu}")
        return 0

    anahtar_hex = secrets.token_bytes(ANAHTAR_UZUNLUGU).hex()

    if keychain_kullan and _keychain_yaz(surum, anahtar_hex):
        print(f"Anahtar Keychain'e yazildi (servis {KEYCHAIN_SERVISI}, surum {surum}).")
        print("Ortam degiskenine anahtar YAZILMAZ; cozumleme Keychain uzerinden yapilir.")
        return 0

    _dosyaya_yaz(dosya_yolu, anahtar_hex)
    print(f"Anahtar 0600 izinle dosyaya yazildi: {dosya_yolu}")
    print("Kullanmak icin:")
    print(f"    export AKILLI_KASA_V2_HMAC_ANAHTAR_YOLU={dosya_yolu}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ayristirici = argparse.ArgumentParser(description=__doc__)
    ayristirici.add_argument("--surum", type=int, default=1)
    ayristirici.add_argument("--dosya", type=Path, default=VARSAYILAN_DOSYA)
    ayristirici.add_argument(
        "--keychain-kullanma",
        action="store_true",
        help="Keychain'i atla ve dogrudan dosyaya yaz",
    )
    secenekler = ayristirici.parse_args(argv)
    if secenekler.surum < 1:
        raise SystemExit("Anahtar surumu pozitif olmalidir")
    return olustur(secenekler.surum, secenekler.dosya, not secenekler.keychain_kullanma)


if __name__ == "__main__":
    sys.exit(main())
