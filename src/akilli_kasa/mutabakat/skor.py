from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from rapidfuzz.fuzz import token_set_ratio


@dataclass(frozen=True)
class AdayKayit:
    id: int
    tutar: Decimal
    zaman: datetime
    metin: str
    kaynak_turu: str
    hesap: str | None = None


def skorla(sol: AdayKayit, sag: AdayKayit, tarih_penceresi: int = 5) -> dict:
    if sol.id == sag.id or sol.kaynak_turu == sag.kaynak_turu:
        raise ValueError("Kayitlar farkli kaynaklardan olmali")
    fark = abs(sol.tutar - sag.tutar)
    tolerans = max(Decimal("2"), max(sol.tutar, sag.tutar) * Decimal("0.01"))
    if fark > tolerans:
        raise ValueError("Tutar aday toleransi disinda")
    gun = abs((sol.zaman.date() - sag.zaman.date()).days)
    if gun > tarih_penceresi:
        raise ValueError("Tarih aday penceresi disinda")
    tutar = float(max(Decimal(0), Decimal(1) - fark / tolerans) * 100)
    tarih = max(0.0, (1 - gun / tarih_penceresi) * 100)
    metin = float(token_set_ratio(sol.metin, sag.metin))
    baglam = 100.0 if sol.hesap and sol.hesap == sag.hesap else 0.0
    toplam = tutar * 0.45 + tarih * 0.20 + metin * 0.25 + baglam * 0.10
    return {
        "tutar_skoru": round(tutar, 2),
        "tarih_skoru": round(tarih, 2),
        "metin_skoru": round(metin, 2),
        "baglam_skoru": round(baglam, 2),
        "toplam_skor": round(toplam, 2),
        "nedenler": {"tutar_farki": str(fark), "gun_farki": gun},
    }
