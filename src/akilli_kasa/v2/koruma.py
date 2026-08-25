"""V2 yazma korumasi DDL uretimi.

Yasam dongusu siniflari uygulama katmaninda degil VERITABANI SEVIYESINDE
uygulanir (veri modeli bolum 1.4): uygulama tek savunma katmani degildir.

- `IMMUTABLE`   : UPDATE ve DELETE tamamen engellenir.
- `APPEND_ONLY` : DELETE engellenir; UPDATE yalniz izinli durum/kapanis
                  kolonlarinda serbesttir.

Tetikleyici listesi model metadata'sindan URETILIR; yeni bir tablo
eklendiginde listeyi elle guncellemek gerekmez ve sozlesme testi
metadata ile veritabanini karsilastirir.
"""

from akilli_kasa.v2.temel import Base, YasamDongusu

#: APPEND_ONLY tablolarda guncellenmesine izin verilen kolonlar.
#: Bunlar yasam dongusu gecisi ve audit alanlaridir; is verisi degildir.
APPEND_ONLY_IZINLI_KOLONLAR = frozenset(
    {
        "durum",
        "eslesme_durumu",
        "onay_durumu",
        "bitis_zamani",
        "teslim_zamani",
        "cozen_kullanici_id",
        "cozum_zamani",
        "onaylayan_kullanici_id",
        "onay_zamani",
        "uretilen_kayit_sayisi",
        "ozet_hash",
        "hata_kodu",
        "guncellenme_zamani",
        "guncelleyen_kullanici_id",
        "versiyon_no",
    }
)

IMMUTABLE_FONKSIYONU = """
CREATE OR REPLACE FUNCTION v2_immutable_engeli() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION
        'V2 sozlesmesi: % tablosu IMMUTABLE; % islemi yapilamaz.',
        TG_TABLE_NAME, TG_OP
        USING ERRCODE = 'restrict_violation';
END;
$$ LANGUAGE plpgsql;
"""

APPEND_ONLY_FONKSIYONU = """
CREATE OR REPLACE FUNCTION v2_append_only_engeli() RETURNS trigger AS $$
DECLARE
    izinli text[] := TG_ARGV[0]::text[];
    eski jsonb := to_jsonb(OLD);
    yeni jsonb := to_jsonb(NEW);
    anahtar text;
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION
            'V2 sozlesmesi: % tablosu APPEND_ONLY; satir silinemez.',
            TG_TABLE_NAME
            USING ERRCODE = 'restrict_violation';
    END IF;

    FOR anahtar IN SELECT jsonb_object_keys(eski) LOOP
        IF eski -> anahtar IS DISTINCT FROM yeni -> anahtar
           AND NOT (anahtar = ANY (izinli)) THEN
            RAISE EXCEPTION
                'V2 sozlesmesi: % tablosunda % kolonu APPEND_ONLY; degistirilemez.',
                TG_TABLE_NAME, anahtar
                USING ERRCODE = 'restrict_violation';
        END IF;
    END LOOP;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
"""

FINANSAL_POLITIKA_FONKSIYONU = """
CREATE OR REPLACE FUNCTION v2_finansal_politika_engeli() RETURNS trigger AS $$
DECLARE
    politika text;
BEGIN
    IF NEW.kaynak_kayit_id IS NULL THEN
        RETURN NEW;
    END IF;

    SELECT bs.ice_aktarma_politikasi INTO politika
    FROM kaynak_kayit kk
    JOIN belge_siniflandirma bs ON bs.id = kk.belge_siniflandirma_id
    WHERE kk.id = NEW.kaynak_kayit_id;

    IF politika IN ('NON_FINANCIAL_ARCHIVE', 'ICE_AKTARILMAYACAK') THEN
        RAISE EXCEPTION
            'V2 sozlesmesi: % politikali belge canonical islem uretemez.',
            politika
            USING ERRCODE = 'restrict_violation';
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
"""


def _yasam_dongusune_gore(sinif: YasamDongusu) -> list[str]:
    return sorted(
        ad
        for ad, tablo in Base.metadata.tables.items()
        if (tablo.info or {}).get("yasam_dongusu") == sinif
    )


def immutable_tablolar() -> list[str]:
    """UPDATE/DELETE tamamen engellenecek tablolar."""

    return _yasam_dongusune_gore(YasamDongusu.IMMUTABLE)


def append_only_tablolar() -> list[str]:
    """DELETE engellenecek, UPDATE'i kisitlanacak tablolar."""

    return _yasam_dongusune_gore(YasamDongusu.APPEND_ONLY)


def append_only_izinli_kolonlar(tablo_adi: str) -> list[str]:
    """Bir APPEND_ONLY tablosunda guncellenebilir kolonlari dondur."""

    tablo = Base.metadata.tables[tablo_adi]
    return sorted(k.name for k in tablo.c if k.name in APPEND_ONLY_IZINLI_KOLONLAR)


def tetikleyici_adi(tablo_adi: str) -> str:
    """Bir tablonun yazma koruma tetikleyicisinin adini dondur."""

    return f"trg_{tablo_adi}_yazma_korumasi"


def kurulum_ifadeleri() -> list[str]:
    """Butun koruma fonksiyonlarini ve tetikleyicilerini uretecek SQL listesi."""

    ifadeler = [IMMUTABLE_FONKSIYONU, APPEND_ONLY_FONKSIYONU, FINANSAL_POLITIKA_FONKSIYONU]

    for ad in immutable_tablolar():
        ifadeler.append(
            f"CREATE TRIGGER {tetikleyici_adi(ad)} "
            f"BEFORE UPDATE OR DELETE ON {ad} "
            f"FOR EACH ROW EXECUTE FUNCTION v2_immutable_engeli();"
        )

    for ad in append_only_tablolar():
        izinli = append_only_izinli_kolonlar(ad)
        dizi = "{" + ",".join(izinli) + "}"
        ifadeler.append(
            f"CREATE TRIGGER {tetikleyici_adi(ad)} "
            f"BEFORE UPDATE OR DELETE ON {ad} "
            f"FOR EACH ROW EXECUTE FUNCTION v2_append_only_engeli('{dizi}');"
        )

    ifadeler.append(
        "CREATE TRIGGER trg_islem_kaynagi_finansal_politika "
        "BEFORE INSERT OR UPDATE ON islem_kaynagi "
        "FOR EACH ROW EXECUTE FUNCTION v2_finansal_politika_engeli();"
    )
    return ifadeler


def kaldirma_ifadeleri() -> list[str]:
    """Kurulumun tersini uretecek SQL listesi."""

    ifadeler = ["DROP TRIGGER IF EXISTS trg_islem_kaynagi_finansal_politika ON islem_kaynagi;"]
    for ad in immutable_tablolar() + append_only_tablolar():
        ifadeler.append(f"DROP TRIGGER IF EXISTS {tetikleyici_adi(ad)} ON {ad};")
    ifadeler.extend(
        [
            "DROP FUNCTION IF EXISTS v2_finansal_politika_engeli();",
            "DROP FUNCTION IF EXISTS v2_append_only_engeli();",
            "DROP FUNCTION IF EXISTS v2_immutable_engeli();",
        ]
    )
    return ifadeler
