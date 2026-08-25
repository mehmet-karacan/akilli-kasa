"""V2 rol yetkilerinin yasam dongusunden turetilmesi (G1.16-G1.19).

Tetikleyici IKINCI savunma katmanidir, tek katman degil: uygulama rolu
IMMUTABLE tablolarda `UPDATE`/`DELETE` yetkisini HIC ALMAZ (G1.19).

Yetki matrisi model metadata'sindan uretilir; yeni tablo eklendiginde
matrisi elle guncellemek gerekmez.
"""

from akilli_kasa.v2.koruma import APPEND_ONLY_IZINLI_KOLONLAR
from akilli_kasa.v2.temel import Base, YasamDongusu

V2_MIGRATION_ROLU = "akilli_kasa_v2_migration"
V2_APP_ROLU = "akilli_kasa_v2_app"
V2_READONLY_ROLU = "akilli_kasa_v2_readonly"


def uygulama_yetkileri(tablo_adi: str) -> list[str]:
    """Bir tablo icin uygulama rolune verilecek yetkileri dondur.

    - `IMMUTABLE`   : yalniz SELECT ve INSERT. Yazilan satir degismez.
    - `APPEND_ONLY` : SELECT, INSERT ve yalniz izinli kolonlarda UPDATE.
                      DELETE HICBIR ZAMAN verilmez.
    - digerleri     : SELECT, INSERT, UPDATE, DELETE.
    """

    tablo = Base.metadata.tables[tablo_adi]
    sinif = (tablo.info or {}).get("yasam_dongusu")

    if sinif == YasamDongusu.IMMUTABLE:
        return ["SELECT", "INSERT"]

    if sinif == YasamDongusu.APPEND_ONLY:
        izinli = sorted(k.name for k in tablo.c if k.name in APPEND_ONLY_IZINLI_KOLONLAR)
        if not izinli:
            return ["SELECT", "INSERT"]
        kolonlar = ", ".join(izinli)
        return ["SELECT", "INSERT", f"UPDATE ({kolonlar})"]

    return ["SELECT", "INSERT", "UPDATE", "DELETE"]


def yetki_ifadeleri() -> list[str]:
    """Butun tablolar icin GRANT/REVOKE ifadelerini uret."""

    ifadeler: list[str] = [
        # Once her seyi geri al; yetkiler yalniz asagida acikca verilir.
        f'REVOKE ALL ON ALL TABLES IN SCHEMA public FROM "{V2_APP_ROLU}"',
        f'REVOKE ALL ON ALL TABLES IN SCHEMA public FROM "{V2_READONLY_ROLU}"',
        f'GRANT SELECT ON ALL TABLES IN SCHEMA public TO "{V2_READONLY_ROLU}"',
        f'GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO "{V2_APP_ROLU}"',
    ]

    for tablo_adi in sorted(Base.metadata.tables):
        yetkiler = ", ".join(uygulama_yetkileri(tablo_adi))
        ifadeler.append(f'GRANT {yetkiler} ON {tablo_adi} TO "{V2_APP_ROLU}"')

    return ifadeler


def beklenen_yetki_matrisi() -> dict[str, set[str]]:
    """Sozlesme testi icin tablo -> beklenen ayricalik turu kumesi.

    PostgreSQL `information_schema.role_table_grants` kolon bazli UPDATE'i
    de `UPDATE` olarak raporlar; matris bu duzeyde karsilastirilir.
    """

    matris: dict[str, set[str]] = {}
    for tablo_adi in Base.metadata.tables:
        yetkiler = uygulama_yetkileri(tablo_adi)
        matris[tablo_adi] = {y.split(" ")[0] for y in yetkiler}
    return matris
