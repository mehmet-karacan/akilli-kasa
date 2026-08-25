"""V2 kolon tipleri ve sema sabitleri.

V2 yalniz PostgreSQL hedefler (karar K-01); SQLite varyanti YOKTUR.
"""

from typing import Final

from sqlalchemy import CHAR, BigInteger, Date, DateTime, Numeric, SmallInteger

#: Butun birincil ve yabanci anahtarlar icin tekil kimlik turu.
KIMLIK = BigInteger

#: Para tutari. AGENTS.md md. 6 geregi `float` KULLANILMAZ.
PARA = Numeric(18, 2)

#: Kur ve oran degerleri.
ORAN = Numeric(18, 8)

#: Guven skoru; 0 ile 1 arasinda dogrulanir.
GUVEN = Numeric(5, 4)

#: UTC saklanan, `Europe/Istanbul` sunulan zaman damgasi.
ZAMAN = DateTime(timezone=True)

#: Saati bilinmeyen tarih. Saat UYDURULMAZ (karar K-07).
TARIH = Date

#: ISO 4217 para birimi kodu.
PARA_BIRIMI = CHAR(3)

#: Maskeli referansin son dort basamagi.
SON_DORT = CHAR(4)

#: SHA-256 veya HMAC-SHA256 hex ozeti.
OZET64 = CHAR(64)

#: HMAC anahtar surumu.
ANAHTAR_SURUMU = SmallInteger

#: Varsayilan sunum zaman dilimi (karar K-07).
ZAMAN_DILIMI: Final[str] = "Europe/Istanbul"

#: Para karsilastirmalarinda kullanilan tolerans (kurus).
PARA_TOLERANSI: Final[str] = "0.01"
