"""Belge metninden urun referans kaniti cikarma (import sozlesmesi 2.3).

Bu, PLATFORM katmaninin isidir, parser'in degil: bir IBAN ya da kart
son dordu her belge ailesinde ayni sekilde bir urunu isaret eder ve her
parser'in ayni kodu tekrar yazmasi gerekmez.

**Cikti `ParseSonucu`'na EKLENMEZ.** `kaynak_isleme.ozet_hash` parser'in
determinizmini kanitlar; platformun urettigi alanlar oraya karisirsa
parser hic degismedigi halde ozet degisir ve determinizm kapisi yanlis
alarm verir. Referans kaniti yaziciya AYRI gecirilir.

Tam referans HICBIR YERE YAZILMAZ: yalniz son dort hane ve anahtarli
HMAC saklanir (karar K-09, risk R-02).
"""

from __future__ import annotations

from dataclasses import asdict

from akilli_kasa.v2.gizli_anahtar import AnahtarBulunamadi, anahtar_al
from akilli_kasa.v2.parserlar.cozumleyici import ReferansKaniti, belgeden_urun_coz

#: `belge_ozeti.alanlar` icinde referans kanitlarinin tutuldugu anahtar.
REFERANS_ANAHTARI = "urun_referanslari"

#: Kurum kodunun tutuldugu anahtar.
KURUM_ANAHTARI = "kurum_kodu"


def _sozluge_cevir(kanit: ReferansKaniti) -> dict[str, object]:
    return dict(asdict(kanit))


def referans_ozeti(
    belge_metni: str,
    kaynak_sistemi: str,
    *,
    anahtar: bytes | None = None,
    anahtar_surumu: int = 1,
) -> dict[str, object]:
    """Belge metninden urun referans kanitlarini ozet sozlugu olarak uret.

    HMAC anahtari bulunamazsa referans kaniti URETILMEZ ve import
    durmaz: kanit zinciri yine yazilir, yalnizca urun birlestirmesi
    yapilamaz. Anahtarsiz sahte bir kimlik uretmek, kimlik uretmemekten
    cok daha kotudur.
    """

    try:
        gizli = anahtar if anahtar is not None else anahtar_al(anahtar_surumu)
    except AnahtarBulunamadi:
        return {REFERANS_ANAHTARI: [], KURUM_ANAHTARI: None, "referans_anahtari_yok": True}

    sonuc = belgeden_urun_coz(
        belge_metni, kaynak_sistemi, anahtar=gizli, anahtar_surumu=anahtar_surumu
    )
    return {
        REFERANS_ANAHTARI: [_sozluge_cevir(kanit) for kanit in sonuc.kanitlar],
        KURUM_ANAHTARI: sonuc.kurum_kodu,
        "referans_guveni": str(sonuc.guven),
    }
