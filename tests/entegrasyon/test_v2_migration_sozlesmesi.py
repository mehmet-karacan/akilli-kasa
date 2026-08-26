"""V2 migration ve veritabani sozlesmesi testleri (G1.1-G1.19).

Bu testler GERCEK PostgreSQL uzerinde calisir ve ATLANMAZ (G1.15).
Her test kendi gecici semasini kurup dusurur; kalici V2 veritabanina
veya legacy veritabanina DOKUNMAZ.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator

import pytest
from sqlalchemy import Connection, Engine, text

from akilli_kasa.v2 import metadata  # noqa: F401
from akilli_kasa.v2.koruma import (
    append_only_tablolar,
    immutable_tablolar,
    kurulum_ifadeleri,
    tetikleyici_adi,
)
from akilli_kasa.v2.oturum import v2_engine_olustur
from akilli_kasa.v2.temel import Base


@pytest.fixture(scope="module")
def engine(v2_test_url: str) -> Iterator[Engine]:
    motor = v2_engine_olustur(v2_test_url)
    yield motor
    motor.dispose()


@pytest.fixture
def sema(engine: Engine) -> Iterator[Connection]:
    """Izole gecici sema kur, sema icinde V2 tablolarini yarat, sonra dusur."""

    ad = f"v2_sozlesme_{uuid.uuid4().hex[:12]}"
    with engine.begin() as baglanti:
        baglanti.execute(text(f'CREATE SCHEMA "{ad}"'))
    try:
        with engine.connect() as baglanti:
            baglanti.execute(text(f'SET search_path TO "{ad}"'))
            Base.metadata.create_all(baglanti)
            for ifade in kurulum_ifadeleri():
                baglanti.execute(text(ifade))
            baglanti.commit()
            baglanti.execute(text(f'SET search_path TO "{ad}"'))
            yield baglanti
    finally:
        with engine.begin() as baglanti:
            baglanti.execute(text(f'DROP SCHEMA IF EXISTS "{ad}" CASCADE'))


def _sema_adi(baglanti: Connection) -> str:
    return baglanti.execute(text("SELECT current_schema()")).scalar_one()


def test_v2_baglantisi_postgresql_olmalidir(engine: Engine) -> None:
    """K-01 - V2 yalniz PostgreSQL hedefler; SQLite dallanmasi yoktur."""

    assert engine.dialect.name == "postgresql"


def test_sqlite_baglantisi_reddedilir() -> None:
    """K-01 - V2 engine SQLite baglantisini kabul etmemelidir."""

    with pytest.raises(ValueError, match="yalniz PostgreSQL"):
        v2_engine_olustur("sqlite:///:memory:")


def test_butun_tablolar_kurulur(sema: Connection) -> None:
    """G1.3 - Sema sifirdan bos bir veritabani uzerinde kurulabilmelidir."""

    adet = sema.execute(
        text(
            "SELECT count(*) FROM information_schema.tables "
            "WHERE table_schema = :sema AND table_type = 'BASE TABLE'"
        ),
        {"sema": _sema_adi(sema)},
    ).scalar_one()
    assert adet == len(Base.metadata.tables)


def test_yetim_foreign_key_yoktur(sema: Connection) -> None:
    """G1.14 - Butun dis anahtar hedefleri mevcut olmalidir."""

    eksik = sema.execute(
        text(
            "SELECT con.conname FROM pg_constraint con "
            "JOIN pg_namespace ns ON ns.oid = con.connamespace "
            "WHERE ns.nspname = :sema AND con.contype = 'f' "
            "AND con.confrelid = 0"
        ),
        {"sema": _sema_adi(sema)},
    ).all()
    assert eksik == []


def test_float_kolon_yoktur(sema: Connection) -> None:
    """G1.8 - Para icin `float` KULLANILMAZ."""

    adet = sema.execute(
        text(
            "SELECT count(*) FROM information_schema.columns "
            "WHERE table_schema = :sema AND data_type IN ('double precision', 'real')"
        ),
        {"sema": _sema_adi(sema)},
    ).scalar_one()
    assert adet == 0


def test_koruma_tetikleyicileri_kurulur(sema: Connection) -> None:
    """G1.9 / G1.10 - Her IMMUTABLE ve APPEND_ONLY tablosu tetikleyici tasir."""

    kurulu = {
        satir[0]
        for satir in sema.execute(
            text(
                "SELECT tg.tgname FROM pg_trigger tg "
                "JOIN pg_class cls ON cls.oid = tg.tgrelid "
                "JOIN pg_namespace ns ON ns.oid = cls.relnamespace "
                "WHERE ns.nspname = :sema AND NOT tg.tgisinternal"
            ),
            {"sema": _sema_adi(sema)},
        )
    }
    for ad in immutable_tablolar() + append_only_tablolar():
        assert tetikleyici_adi(ad) in kurulu, f"{ad} yazma korumasi tasimiyor"
    assert "trg_islem_kaynagi_finansal_politika" in kurulu


def _sistem_kullanicisi(baglanti: Connection) -> None:
    baglanti.execute(
        text(
            "INSERT INTO kullanici (id, kullanici_adi, kullanici_turu, durum, versiyon_no, "
            "uuid, olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM VALUE "
            "VALUES (1, 'sistem', 'SISTEM', 'AKTIF', 1, gen_random_uuid(), now(), 1)"
        )
    )


def _kaynak_dosya(baglanti: Connection) -> None:
    baglanti.execute(
        text(
            "INSERT INTO kaynak_dosya (id, sha256, manifest_yol_hmac, boyut_bayt, uzanti, "
            "gorunen_ad, orijinal_ad_sifreli, saklanan_yol_sifreli, ilk_gorulme_zamani, "
            "uuid, olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM VALUE "
            "VALUES (1, repeat('a', 64), repeat('b', 64), 100, '.pdf', 'Ornek belge', "
            "'\\x00', '\\x00', now(), gen_random_uuid(), now(), 1)"
        )
    )


def test_immutable_tablo_guncellenemez(sema: Connection) -> None:
    """G1.9 - IMMUTABLE tabloda UPDATE veritabani seviyesinde reddedilir."""

    _sistem_kullanicisi(sema)
    _kaynak_dosya(sema)
    with pytest.raises(Exception, match="IMMUTABLE"):
        sema.execute(text("UPDATE kaynak_dosya SET gorunen_ad = 'degisti' WHERE id = 1"))
    sema.rollback()


def test_immutable_tablo_silinemez(sema: Connection) -> None:
    """G1.9 - IMMUTABLE tabloda DELETE veritabani seviyesinde reddedilir."""

    _sistem_kullanicisi(sema)
    _kaynak_dosya(sema)
    with pytest.raises(Exception, match="IMMUTABLE"):
        sema.execute(text("DELETE FROM kaynak_dosya WHERE id = 1"))
    sema.rollback()


def _isleme_ve_siniflandirma(baglanti: Connection, politika: str) -> None:
    baglanti.execute(
        text(
            "INSERT INTO kaynak_isleme (id, kaynak_dosya_id, isleyici_adi, isleyici_surumu, "
            "deneme_no, calistirici_turu, durum, baslama_zamani, uretilen_kayit_sayisi, uuid, "
            "olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES "
            "(1, 1, 'OrnekParserV1', '1.0', 1, 'TOPLU', 'BASLADI', now(), 0, "
            "gen_random_uuid(), now(), 1)"
        )
    )
    baglanti.execute(
        text(
            "INSERT INTO belge_siniflandirma (id, kaynak_isleme_id, belge_ailesi, dedektor_adi, "
            "dedektor_surumu, guven_skoru, ice_aktarma_politikasi, uuid, olusturulma_zamani, "
            "olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES "
            "(1, 1, 'ORNEK_AILE', 'BelgeAilesiDedektoruV1', '1.0', 0.99, :politika, "
            "gen_random_uuid(), now(), 1)"
        ),
        {"politika": politika},
    )


def test_append_only_tablo_silinemez(sema: Connection) -> None:
    """G1.10 - APPEND_ONLY tabloda DELETE reddedilir."""

    _sistem_kullanicisi(sema)
    _kaynak_dosya(sema)
    _isleme_ve_siniflandirma(sema, "AUTHORITATIVE_STATEMENT_SOURCE")
    with pytest.raises(Exception, match="APPEND_ONLY"):
        sema.execute(text("DELETE FROM belge_siniflandirma WHERE id = 1"))
    sema.rollback()


def test_append_only_is_kolonu_degistirilemez(sema: Connection) -> None:
    """G1.10 - APPEND_ONLY tabloda is verisi UPDATE'i reddedilir."""

    _sistem_kullanicisi(sema)
    _kaynak_dosya(sema)
    _isleme_ve_siniflandirma(sema, "AUTHORITATIVE_STATEMENT_SOURCE")
    with pytest.raises(Exception, match="APPEND_ONLY"):
        sema.execute(text("UPDATE belge_siniflandirma SET belge_ailesi = 'BASKA' WHERE id = 1"))
    sema.rollback()


def _kaynak_kayit_ve_islem(baglanti: Connection) -> None:
    baglanti.execute(
        text(
            "INSERT INTO kaynak_kayit (id, kaynak_isleme_id, belge_siniflandirma_id, sira_no, "
            "metin_kaynagi, ham_metin, ham_alanlar, kayit_turu, uuid, olusturulma_zamani, "
            "olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES "
            "(1, 1, 1, 1, 'METIN_KATMANI', 'ornek satir', '{}'::jsonb, 'SATIR', "
            "gen_random_uuid(), now(), 1)"
        )
    )
    baglanti.execute(
        text(
            "INSERT INTO islem (id, olay_tarihi, olay_turu, durum, kaynak_niteligi, versiyon_no, "
            "uuid, olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES "
            "(1, DATE '2026-03-04', 'HARCAMA', 'TASLAK', 'KESIN', 1, gen_random_uuid(), "
            "now(), 1)"
        )
    )


_ISLEM_KAYNAGI_EKLE = (
    "INSERT INTO islem_kaynagi (islem_id, kaynak_kayit_id, kanit_turu, uuid, "
    "olusturulma_zamani, olusturan_kullanici_id) VALUES "
    "(1, 1, 'KAYNAK_KAYIT', gen_random_uuid(), now(), 1)"
)


@pytest.mark.parametrize("politika", ["NON_FINANCIAL_ARCHIVE", "ICE_AKTARILMAYACAK"])
def test_finans_disi_belge_canonical_islem_uretemez(sema: Connection, politika: str) -> None:
    """Import sozlesmesi 2.2 - Finans disi arsiv canonical akista yer almaz.

    `ICE_AKTARILMAYACAK`, kullanici karariyla kapsam disi birakilan
    2022-09 fotografli bordronun politikasidir.
    """

    _sistem_kullanicisi(sema)
    _kaynak_dosya(sema)
    _isleme_ve_siniflandirma(sema, politika)
    _kaynak_kayit_ve_islem(sema)
    with pytest.raises(Exception, match=politika):
        sema.execute(text(_ISLEM_KAYNAGI_EKLE))
    sema.rollback()


def test_finansal_belge_canonical_islem_uretebilir(sema: Connection) -> None:
    """Politika engeli yalniz finans disi belgeler icindir; digerleri gecer."""

    _sistem_kullanicisi(sema)
    _kaynak_dosya(sema)
    _isleme_ve_siniflandirma(sema, "AUTHORITATIVE_STATEMENT_SOURCE")
    _kaynak_kayit_ve_islem(sema)
    sema.execute(text(_ISLEM_KAYNAGI_EKLE))
    adet = sema.execute(text("SELECT count(*) FROM islem_kaynagi")).scalar_one()
    assert adet == 1
    sema.rollback()


def test_ayni_dosya_ikinci_kez_kaydedilemez(sema: Connection) -> None:
    """Idempotency katman 1 - `kaynak_dosya.sha256` tekildir."""

    _sistem_kullanicisi(sema)
    _kaynak_dosya(sema)
    with pytest.raises(Exception, match="sha256"):
        sema.execute(
            text(
                "INSERT INTO kaynak_dosya (sha256, manifest_yol_hmac, boyut_bayt, uzanti, "
                "gorunen_ad, orijinal_ad_sifreli, saklanan_yol_sifreli, ilk_gorulme_zamani, "
                "uuid, olusturulma_zamani, olusturan_kullanici_id) VALUES "
                "(repeat('a', 64), repeat('c', 64), 200, '.pdf', 'Baska ad', '\\x00', "
                "'\\x00', now(), gen_random_uuid(), now(), 1)"
            )
        )
    sema.rollback()


def test_yeni_parser_surumu_ayni_sira_numarasini_yeniden_kullanabilir(sema: Connection) -> None:
    """Bulgu B-07 - Yeni isleme kendi satir kumesini uretebilmelidir.

    Eski `(kaynak_dosya_id, sira_no)` tekilligi bunu engelliyordu; V2
    tekilligi `(kaynak_isleme_id, sira_no)`dur.
    """

    _sistem_kullanicisi(sema)
    _kaynak_dosya(sema)
    _isleme_ve_siniflandirma(sema, "AUTHORITATIVE_STATEMENT_SOURCE")
    _kaynak_kayit_ve_islem(sema)

    # Ayni dosya icin ikinci parser surumu
    sema.execute(
        text(
            "INSERT INTO kaynak_isleme (id, kaynak_dosya_id, onceki_isleme_id, isleyici_adi, "
            "isleyici_surumu, deneme_no, calistirici_turu, durum, baslama_zamani, "
            "uretilen_kayit_sayisi, uuid, olusturulma_zamani, olusturan_kullanici_id) "
            "OVERRIDING SYSTEM VALUE VALUES (2, 1, 1, 'OrnekParserV1', '2.0', 1, "
            "'YENIDEN_ISLEME', 'BASLADI', now(), 0, gen_random_uuid(), now(), 1)"
        )
    )
    sema.execute(
        text(
            "INSERT INTO belge_siniflandirma (id, kaynak_isleme_id, belge_ailesi, dedektor_adi, "
            "dedektor_surumu, guven_skoru, ice_aktarma_politikasi, uuid, olusturulma_zamani, "
            "olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES "
            "(2, 2, 'ORNEK_AILE', 'BelgeAilesiDedektoruV1', '1.0', 0.99, "
            "'AUTHORITATIVE_STATEMENT_SOURCE', gen_random_uuid(), now(), 1)"
        )
    )
    # Ayni sira_no, yeni isleme -> kabul edilmelidir
    sema.execute(
        text(
            # OCR kaydi guven tasimak ZORUNDADIR (kural P-06); CHECK bunu zorlar.
            "INSERT INTO kaynak_kayit (id, kaynak_isleme_id, belge_siniflandirma_id, sira_no, "
            "metin_kaynagi, ocr_guveni, ham_metin, ham_alanlar, kayit_turu, uuid, "
            "olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES "
            "(2, 2, 2, 1, 'OCR', 0.87, 'yeniden okundu', '{}'::jsonb, 'SATIR', "
            "gen_random_uuid(), now(), 1)"
        )
    )
    adet = sema.execute(text("SELECT count(*) FROM kaynak_kayit WHERE sira_no = 1")).scalar_one()
    assert adet == 2, "Yeni parser surumu eski satiri ezmeden kendi satirini uretemedi"
    sema.rollback()


def test_ocr_kaydi_guven_tasimak_zorundadir(sema: Connection) -> None:
    """Kural P-06 - OCR ve alan guveni ayri tutulur; OCR kaydi guvensiz olamaz."""

    _sistem_kullanicisi(sema)
    _kaynak_dosya(sema)
    _isleme_ve_siniflandirma(sema, "AUTHORITATIVE_STATEMENT_SOURCE")
    with pytest.raises(Exception, match="ocr_kaydi_guven_tasir"):
        sema.execute(
            text(
                "INSERT INTO kaynak_kayit (kaynak_isleme_id, belge_siniflandirma_id, sira_no, "
                "metin_kaynagi, ham_metin, ham_alanlar, kayit_turu, uuid, olusturulma_zamani, "
                "olusturan_kullanici_id) VALUES (1, 1, 1, 'OCR', 'guvensiz', '{}'::jsonb, "
                "'SATIR', gen_random_uuid(), now(), 1)"
            )
        )
    sema.rollback()


def test_saati_bilinmeyen_kayit_tarih_tasir(sema: Connection) -> None:
    """Bulgu B-15 - Saat uydurulmaz; zamanli kayit tarih tasimak zorundadir."""

    _sistem_kullanicisi(sema)
    _kaynak_dosya(sema)
    _isleme_ve_siniflandirma(sema, "AUTHORITATIVE_STATEMENT_SOURCE")
    with pytest.raises(Exception, match="zamanli_kayit_tarih_tasir"):
        sema.execute(
            text(
                "INSERT INTO kaynak_kayit (kaynak_isleme_id, belge_siniflandirma_id, sira_no, "
                "metin_kaynagi, islem_zamani, ham_metin, ham_alanlar, kayit_turu, uuid, "
                "olusturulma_zamani, olusturan_kullanici_id) VALUES "
                "(1, 1, 1, 'METIN_KATMANI', now(), 'zamanli ama tarihsiz', '{}'::jsonb, "
                "'SATIR', gen_random_uuid(), now(), 1)"
            )
        )
    sema.rollback()


# --- Rol sozlesmesi (G1.16-G1.19) -------------------------------------------


def test_uygulama_rolu_immutable_tabloda_yazma_yetkisi_almaz() -> None:
    """G1.19 - Tetikleyici IKINCI katmandir; grant ilk katmandir.

    IMMUTABLE tabloda uygulama rolu UPDATE/DELETE yetkisini HIC ALMAZ.
    """

    from akilli_kasa.v2.roller import uygulama_yetkileri

    for tablo_adi in immutable_tablolar():
        yetkiler = set(uygulama_yetkileri(tablo_adi))
        assert yetkiler == {"SELECT", "INSERT"}, f"{tablo_adi} fazla yetki tasiyor"


def test_uygulama_rolu_append_only_tabloda_delete_almaz() -> None:
    """G1.19 - APPEND_ONLY tabloda DELETE yetkisi hicbir zaman verilmez."""

    from akilli_kasa.v2.roller import uygulama_yetkileri

    for tablo_adi in append_only_tablolar():
        yetkiler = uygulama_yetkileri(tablo_adi)
        assert "DELETE" not in yetkiler, f"{tablo_adi} DELETE yetkisi tasiyor"
        # Verilen UPDATE varsa yalniz izinli kolonlarda olmalidir.
        for yetki in yetkiler:
            if yetki.startswith("UPDATE"):
                assert yetki.startswith("UPDATE ("), (
                    f"{tablo_adi} tablo genisliginde UPDATE yetkisi tasiyor"
                )


def test_uygulama_ve_migration_rolleri_ayri_olmalidir() -> None:
    """G1.17 - Migration rolu runtime'da kullanilmaz."""

    from pydantic import ValidationError

    from akilli_kasa.v2.yapilandirma import V2Ayarlar

    ayni = "postgresql+psycopg://ayni_rol:parola@127.0.0.1:5432/akilli_kasa_v2"
    with pytest.raises(ValidationError, match="ayri olmalidir"):
        V2Ayarlar(db_url=ayni, migration_db_url=ayni)


def test_v2_ayarlari_postgresql_disini_reddeder() -> None:
    """K-01 - V2 yalniz PostgreSQL kullanir."""

    from pydantic import ValidationError

    from akilli_kasa.v2.yapilandirma import V2Ayarlar

    with pytest.raises(ValidationError, match="yalniz PostgreSQL"):
        V2Ayarlar(db_url="sqlite:///veriler/akilli_kasa.db")


def test_yetki_matrisi_metadata_ile_tutarlidir() -> None:
    """G1.16 - Yetki matrisi yasam dongusunden turetilir, elle yazilmaz."""

    from akilli_kasa.v2.roller import beklenen_yetki_matrisi

    matris = beklenen_yetki_matrisi()
    assert set(matris) == set(Base.metadata.tables)
    for tablo_adi in immutable_tablolar():
        assert matris[tablo_adi] == {"SELECT", "INSERT"}


# --- G7 invariant kontrolleri -----------------------------------------------


def test_invariant_kontrolleri_gecerli_sql_uretir(sema: Connection) -> None:
    """G7 - Butun invariant sorgulari calisabilmelidir.

    Sorgu yazim hatasi kontrolun SESSIZCE ATLANMASINA yol acar; bu test
    her sorgunun gercekten calistigini dogrular.
    """

    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
    from v2_invariant_kontrolu import KONTROL_GRUPLARI

    for _grup, kontroller in KONTROL_GRUPLARI:
        for kontrol in kontroller:
            sonuc = sema.execute(text(kontrol.sorgu)).scalar_one()
            assert sonuc == 0, f"{kontrol.kimlik} bos semada sifir dondurmeli"


def test_invariant_kontrolleri_kanit_kapsamini_icerir() -> None:
    """G7.6 mimarinin temel ilkesinin sinamasidir ve ATLANAMAZ."""

    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
    from v2_invariant_kontrolu import KANIT_KONTROLLERI

    kimlikler = {kontrol.kimlik for kontrol in KANIT_KONTROLLERI}
    assert {"G7.6", "G7.7", "G7.8"} <= kimlikler
