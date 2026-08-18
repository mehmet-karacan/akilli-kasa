import json
from collections.abc import Mapping
from typing import Any


class DenetimOzetiHatasi(ValueError):
    """Denetim olayina izin verilmeyen veya buyuk veri yazilmak istendiginde uretilir."""


OLAY_ALAN_ALLOWLIST: dict[str, frozenset[str]] = {
    "KIMLIK_BAGLANDI": frozenset({"issuer", "subject_hash", "audience"}),
    "KIMLIK_BAGI_KESILDI": frozenset({"issuer", "subject_hash", "neden"}),
    "ROL_ATANDI": frozenset({"rol_kodu", "gecerlilik_baslangici", "neden"}),
    "ROL_SONA_ERDI": frozenset({"rol_kodu", "gecerlilik_bitisi", "neden"}),
    "YETKI_REDDEDILDI": frozenset({"endpoint", "http_metodu", "yetki_kodu"}),
    "BELGE_ONAYLANDI": frozenset({"durum", "kayit_sayisi"}),
    "MIGRASYON_TAMAMLANDI": frozenset({"revision", "satir_sayisi", "manifest_hash"}),
}

YASAKLI_ANAHTAR_PARCLARI = (
    "parola",
    "password",
    "token",
    "cookie",
    "otp",
    "cvv",
    "iban",
    "kart_numarasi",
    "ham_metin",
    "ham_veri",
)
AZAMI_OZET_BOYUTU = 4096


def denetim_ozetini_dogrula(olay_turu: str, ozet: Mapping[str, Any] | None) -> dict | None:
    if ozet is None:
        return None
    izinli = OLAY_ALAN_ALLOWLIST.get(olay_turu)
    if izinli is None:
        raise DenetimOzetiHatasi("Olay turu icin denetim ozeti allowlist'i yok")
    bilinmeyen = set(ozet) - izinli
    if bilinmeyen:
        raise DenetimOzetiHatasi("Denetim ozeti izin verilmeyen alan iceriyor")
    for anahtar in ozet:
        kucuk = anahtar.casefold()
        if any(yasakli in kucuk for yasakli in YASAKLI_ANAHTAR_PARCLARI):
            raise DenetimOzetiHatasi("Denetim ozeti hassas alan iceriyor")
    sonuc = dict(ozet)
    if len(json.dumps(sonuc, ensure_ascii=False, default=str).encode()) > AZAMI_OZET_BOYUTU:
        raise DenetimOzetiHatasi("Denetim ozeti boyut sinirini asiyor")
    return sonuc
