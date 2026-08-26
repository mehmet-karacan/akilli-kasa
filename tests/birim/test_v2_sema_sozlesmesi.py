"""V2 sema sozlesmesi testleri (gecis plani G1.6-G1.13).

Bu testler METADATA uzerinde calisir ve veritabani GEREKTIRMEZ; her
kosuda calisir. Veritabani seviyesindeki karsiliklari
`tests/entegrasyon/test_v2_migration_sozlesmesi.py` icindedir.
"""

import pytest
from sqlalchemy import CheckConstraint, Float, Numeric, String

from akilli_kasa.v2 import metadata  # noqa: F401
from akilli_kasa.v2.koruma import (
    append_only_izinli_kolonlar,
    append_only_tablolar,
    immutable_tablolar,
)
from akilli_kasa.v2.temel import Base, Pii, YasamDongusu

#: Karar K-02 geregi V2 semasinda BULUNMAMASI gereken legacy tablo adlari.
LEGACY_TABLO_ADLARI = frozenset(
    {
        "hesap",
        "kredi",
        "kredi_taksiti",
        "bordro",
        "plan_kalemi",
        "ucret_bildirimi",
        "yan_hak_cuzdani",
        "yan_hak_hareketi",
        "borc_kalemi",
        "kural",
        "kural_uygulama",
        "kural_uygulama_kaydi",
        "kategori_tanimi",
        "kayit_mutabakat_adayi",
        "kategorilendirme_kurali",
        "karsi_taraf_aliasi",
        "islem_kategori_atamasi",
        "islem_karsi_tarafi",
        "kredi_odeme_esleme_adayi",
        "ucret_bildirimi_eslesmesi",
        "ek_hesap_durum_goruntusu_legacy",
    }
)

TABLOLAR = Base.metadata.tables


def test_sema_beklenen_tablo_sayisini_tasir() -> None:
    assert len(TABLOLAR) == 96


@pytest.mark.parametrize("tablo_adi", sorted(TABLOLAR))
def test_her_tablo_yasam_dongusu_bildirir(tablo_adi: str) -> None:
    """G1.6 - Her tablo yasam dongusu sinifini ve amacini bildirmek zorundadir."""

    bilgi = TABLOLAR[tablo_adi].info or {}
    assert "yasam_dongusu" in bilgi, f"{tablo_adi} yasam dongusu bildirmiyor"
    assert bilgi["yasam_dongusu"] in {sinif.value for sinif in YasamDongusu}
    assert bilgi.get("aciklama"), f"{tablo_adi} amac aciklamasi tasimiyor"


@pytest.mark.parametrize("tablo_adi", sorted(TABLOLAR))
def test_her_kolon_pii_sinifi_bildirir(tablo_adi: str) -> None:
    """G1.6 - Her kolon gizlilik sinifini bildirmek zorundadir."""

    gecerli = {sinif.value for sinif in Pii}
    for kolon in TABLOLAR[tablo_adi].c:
        bilgi = kolon.info or {}
        assert "pii" in bilgi, f"{tablo_adi}.{kolon.name} PII sinifi bildirmiyor"
        assert bilgi["pii"] in gecerli


@pytest.mark.parametrize("tablo_adi", sorted(TABLOLAR))
def test_kolon_sirasi_uuid_ve_audit_blogunu_sonda_tutar(tablo_adi: str) -> None:
    """G1.6 - `uuid` audit blogundan hemen once, `id` her zaman ilk kolondur."""

    kolonlar = [kolon.name for kolon in TABLOLAR[tablo_adi].c]
    assert kolonlar[0] == "id", f"{tablo_adi} ilk kolonu id degil"
    assert "uuid" in kolonlar, f"{tablo_adi} uuid tasimiyor"
    assert "olusturulma_zamani" in kolonlar
    assert "olusturan_kullanici_id" in kolonlar
    assert kolonlar.index("uuid") < kolonlar.index("olusturulma_zamani")
    assert kolonlar.index("olusturulma_zamani") < kolonlar.index("olusturan_kullanici_id")


@pytest.mark.parametrize("tablo_adi", sorted(TABLOLAR))
def test_durum_alanlari_check_kisiti_tasir(tablo_adi: str) -> None:
    """G1.7 - Serbest metin durum YASAKTIR; her durum alani CHECK ile kapalidir."""

    tablo = TABLOLAR[tablo_adi]
    durum_kolonlari = [
        kolon.name for kolon in tablo.c if kolon.name == "durum" or kolon.name.endswith("_durumu")
    ]
    if not durum_kolonlari:
        pytest.skip("durum alani yok")

    check_metni = " ".join(
        str(kisit.sqltext) for kisit in tablo.constraints if isinstance(kisit, CheckConstraint)
    )
    for kolon_adi in durum_kolonlari:
        assert f"{kolon_adi} IN (" in check_metni, f"{tablo_adi}.{kolon_adi} CHECK ile kapatilmamis"


def test_hicbir_para_alani_float_degildir() -> None:
    """G1.8 - Para icin `float` KULLANILMAZ (AGENTS.md md. 6)."""

    floatlar = [
        f"{ad}.{kolon.name}"
        for ad, tablo in TABLOLAR.items()
        for kolon in tablo.c
        if isinstance(kolon.type, Float)
    ]
    assert floatlar == []


def test_para_alanlari_iki_ondalikli_numeric_kullanir() -> None:
    """G1.8 - Tutar alanlari NUMERIC(18,2)'dir."""

    hatali = []
    for ad, tablo in TABLOLAR.items():
        for kolon in tablo.c:
            if kolon.name in {
                "tutar",
                "brut_taksit",
                "net_odenen",
                "brut_kazanc",
            } or kolon.name.endswith(
                ("_tutari", "_borc", "_bakiye", "_karsiligi", "_limit", "_maliyet")
            ):
                if not isinstance(kolon.type, Numeric):
                    hatali.append(f"{ad}.{kolon.name} Numeric degil")
    assert hatali == []


def test_legacy_tablo_adlari_v2_semasinda_bulunmaz() -> None:
    """G1.13 - Ayni kavram icin hem legacy hem V2 tablo birakilamaz (K-02)."""

    kalan = sorted(LEGACY_TABLO_ADLARI & set(TABLOLAR))
    assert kalan == []


def test_kaynak_kayit_tekilligi_isleme_bazlidir() -> None:
    """G1.12 - Bulgu B-07: tekillik `(kaynak_isleme_id, sira_no)` olmalidir.

    Eski `(kaynak_dosya_id, sira_no)` anahtari yeni parser surumunun satir
    eklemesini SEMA DUZEYINDE engelliyordu.
    """

    tablo = TABLOLAR["kaynak_kayit"]
    tekil_kumeler = {
        tuple(kolon.name for kolon in kisit.columns)
        for kisit in tablo.constraints
        if kisit.__class__.__name__ == "UniqueConstraint"
    }
    assert ("kaynak_isleme_id", "sira_no") in tekil_kumeler
    assert not any("kaynak_dosya_id" in kumesi for kumesi in tekil_kumeler)


def test_kaynak_kayit_sayfa_ve_konum_kaniti_tasir() -> None:
    """Bulgu B-06 - Her kaynak satiri sayfa ve konum kaniti tasimalidir."""

    kolonlar = {kolon.name for kolon in TABLOLAR["kaynak_kayit"].c}
    for beklenen in ("sayfa_no", "konum_kaniti", "metin_kaynagi", "bolum_baglami"):
        assert beklenen in kolonlar
    # OCR ve alan guveni AYRI tutulur (kural P-06).
    assert {"ocr_guveni", "cikarim_guveni"} <= kolonlar


def test_kaynak_dosya_parser_kimligi_tasimaz() -> None:
    """Bulgu B-08 - Parser kimliginin tek otoritesi `kaynak_isleme`dir."""

    kolonlar = {kolon.name for kolon in TABLOLAR["kaynak_dosya"].c}
    assert "parser_adi" not in kolonlar
    assert "parser_surumu" not in kolonlar
    assert {"isleyici_adi", "isleyici_surumu"} <= {
        kolon.name for kolon in TABLOLAR["kaynak_isleme"].c
    }


def test_kaynak_dosya_ad_ve_yolu_acik_metin_tutmaz() -> None:
    """Bulgu B-09 - Gercek dosya adi ve yolu P3'tur ve sifreli saklanir."""

    tablo = TABLOLAR["kaynak_dosya"]
    for kolon_adi in ("orijinal_ad_sifreli", "saklanan_yol_sifreli"):
        kolon = tablo.c[kolon_adi]
        assert kolon.info["pii"] == Pii.P3
        assert not isinstance(kolon.type, String), f"{kolon_adi} acik metin tutuyor"
    assert "orijinal_ad" not in {kolon.name for kolon in tablo.c}
    assert "saklanan_yol" not in {kolon.name for kolon in tablo.c}


def test_kart_ekstresi_satiri_kart_kimligi_tasir() -> None:
    """Karar K-06 / bulgu B-11 - Faz A'nin en somut sema karari."""

    tablo = TABLOLAR["kart_ekstresi_satiri"]
    assert "kart_id" in tablo.c
    # Kart bilinmiyorsa satir KAYBEDILMEZ; kart_id nullable olmalidir.
    assert tablo.c.kart_id.nullable is True

    bilesik = {
        kisit.name: [kolon.name for kolon in kisit.columns]
        for kisit in tablo.foreign_key_constraints
        if len(kisit.columns) > 1
    }
    assert bilesik["fk_kart_satiri_kart_hesabi"] == ["kart_id", "kart_hesabi_id"]
    assert bilesik["fk_kart_satiri_ekstre_hesabi"] == ["kart_ekstresi_id", "kart_hesabi_id"]


def test_kartsiz_satir_kalite_durumu_zorunlu_kilinir() -> None:
    """Karar K-06 - Kart bilinmiyorsa satir `KART_BELIRSIZ` isaretlenir."""

    metin = " ".join(
        str(kisit.sqltext)
        for kisit in TABLOLAR["kart_ekstresi_satiri"].constraints
        if isinstance(kisit, CheckConstraint)
    )
    assert "kart_id IS NOT NULL OR kalite_durumu = 'KART_BELIRSIZ'" in metin


def test_islem_tutar_kolonu_tasimaz() -> None:
    """Karar K-05 - Tutar yalniz `islem_ayagi` uzerinde yasar.

    Bu, transferin gelir/gider olarak iki kez sayilmasini sema duzeyinde
    engeller.
    """

    kolonlar = {kolon.name for kolon in TABLOLAR["islem"].c}
    assert "tutar" not in kolonlar
    assert "try_karsiligi" not in kolonlar
    assert TABLOLAR["islem_ayagi"].c.tutar is not None


def test_islem_ayagi_tutari_her_zaman_pozitiftir() -> None:
    """Karar K-05 - Ekonomik yon `yon` kolonunda, tutar daima pozitif."""

    metin = " ".join(
        str(kisit.sqltext)
        for kisit in TABLOLAR["islem_ayagi"].constraints
        if isinstance(kisit, CheckConstraint)
    )
    assert "tutar > 0" in metin
    assert "yon IN ('+', '-')" in metin


def test_islem_ayagi_kart_urun_tutarliligi_zorlanir() -> None:
    """Invariant I-C5 - Ayagin karti gercekten o urune ait olmalidir."""

    bilesik = {
        kisit.name: [kolon.name for kolon in kisit.columns]
        for kisit in TABLOLAR["islem_ayagi"].foreign_key_constraints
        if len(kisit.columns) > 1
    }
    assert bilesik["fk_islem_ayagi_kart_hesabi"] == ["kart_id", "kart_hesabi_id"]
    assert bilesik["fk_islem_ayagi_hesap_urun"] == ["kart_hesabi_id", "finansal_urun_id"]


def test_yukumluluk_donemi_kalan_tutari_saklamaz() -> None:
    """Karar K-07 - Kalan tutar turetilir, kolon olarak SAKLANMAZ."""

    kolonlar = {kolon.name for kolon in TABLOLAR["yukumluluk_donemi"].c}
    assert "kalan_tutar" not in kolonlar
    assert "odenen_tutar" not in kolonlar
    # Asgari ve toplam odeme AYRI alanlardir.
    assert {"asgari_odeme_tutari", "toplam_odeme_tutari"} <= kolonlar


def test_bildirim_teslimati_idempotenttir() -> None:
    """Karar K-07 - Bildirim occurrence + kural icin tekil olmalidir."""

    tekil_kumeler = {
        tuple(kolon.name for kolon in kisit.columns)
        for kisit in TABLOLAR["bildirim_teslimati"].constraints
        if kisit.__class__.__name__ == "UniqueConstraint"
    }
    assert (
        "yukumluluk_donemi_id",
        "hatirlatma_kurali_id",
        "planlanan_zaman",
    ) in tekil_kumeler


def test_bordro_kaydinda_alt_tarih_siniri_yoktur() -> None:
    """Karar K-08 - Bordrolar 2022-2026 erisilebilir olmalidir.

    Bugunku global 2026 tabani (bulgu B-22, B-23) V2'de bulunmamalidir.
    """

    metin = " ".join(
        str(kisit.sqltext)
        for kisit in TABLOLAR["bordro_kaydi"].constraints
        if isinstance(kisit, CheckConstraint)
    )
    assert "2026" not in metin
    assert "donem_yili BETWEEN 1900 AND 2999" in metin


def test_referans_cozumlemesi_anahtarli_hmac_kullanir() -> None:
    """Karar K-09 - Acik namespace `uuid5` yerine anahtarli HMAC (bulgu B-26)."""

    tablo = TABLOLAR["finansal_urun_referansi"]
    assert {"referans_hmac", "hmac_anahtar_surumu"} <= {kolon.name for kolon in tablo.c}
    # Tam referans hicbir kolonda saklanmaz; yalniz son dort tutulur.
    assert tablo.c.referans_sonu.type.length == 4


def test_ajan_erisimi_varsayilan_salt_okunurdur() -> None:
    """Invariant I-A3 - Ajan varsayilan olarak hicbir seye yazamaz."""

    tablo = TABLOLAR["ajan_baglanti_profili"]
    assert tablo.c.erisim_modu.default.arg == "SALT_OKUNUR"
    assert tablo.c.aktif_mi.default.arg is False


def test_oneri_zorunlu_kanit_alanlarini_tasir() -> None:
    """Invariant I-A1 - Oneri kesim zamani, model ve harness surumu tasir."""

    tablo = TABLOLAR["onerim"]
    for kolon_adi in ("veri_kesim_zamani", "model_surumu", "harness_surumu", "aciklama"):
        assert tablo.c[kolon_adi].nullable is False


def test_koruma_listeleri_metadata_ile_tutarlidir() -> None:
    """G1.9 / G1.10 - Tetikleyici listesi metadata'dan uretilir."""

    assert len(immutable_tablolar()) == 20
    assert len(append_only_tablolar()) == 38
    # Hicbir tablo iki listede birden olamaz.
    assert not set(immutable_tablolar()) & set(append_only_tablolar())
    # IMMUTABLE tablolarda guncellenebilir kolon kavrami yoktur.
    for ad in append_only_tablolar():
        izinli = append_only_izinli_kolonlar(ad)
        assert all(kolon in TABLOLAR[ad].c for kolon in izinli)
