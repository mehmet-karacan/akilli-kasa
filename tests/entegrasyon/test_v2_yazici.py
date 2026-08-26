"""Kaynak kanit yazicisi testleri (gecis plani G5, G6).

Testler izole gecici semada calisir; kalici V2 veritabanina DOKUNMAZ.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from decimal import Decimal

import pytest
from sqlalchemy import Connection, Engine, text
from sqlalchemy.orm import Session, sessionmaker

from akilli_kasa.v2 import metadata  # noqa: F401
from akilli_kasa.v2.ice_aktarma.cikarici import MetinKaynagi
from akilli_kasa.v2.ice_aktarma.karantina import Ihlal, KarantinaKodu
from akilli_kasa.v2.ice_aktarma.manifest import ManifestKaydi
from akilli_kasa.v2.ice_aktarma.sozlesme import HamSatir, ParseSonucu
from akilli_kasa.v2.ice_aktarma.yazici import (
    DeterminizmIhlali,
    KaynakKanitYazicisi,
    YazmaSonucu,
    kaynak_sayaclari,
)
from akilli_kasa.v2.oturum import v2_engine_olustur
from akilli_kasa.v2.temel import Base

TEST_ANAHTARI = bytes.fromhex("11" * 32)


@pytest.fixture(scope="module")
def engine(v2_test_url: str) -> Iterator[Engine]:
    motor = v2_engine_olustur(v2_test_url)
    yield motor
    motor.dispose()


@pytest.fixture
def oturum(engine: Engine) -> Iterator[Session]:
    """Izole gecici semada V2 tablolarini kur, sonra dusur."""

    ad = f"v2_yazici_{uuid.uuid4().hex[:12]}"
    with engine.begin() as baglanti:
        baglanti.execute(text(f'CREATE SCHEMA "{ad}"'))
    try:
        with engine.connect() as baglanti:
            baglanti.execute(text(f'SET search_path TO "{ad}"'))
            Base.metadata.create_all(baglanti)
            baglanti.commit()
            baglanti.execute(text(f'SET search_path TO "{ad}"'))
            _sistem_kullanicisi_ekle(baglanti)
            _karantina_katalogunu_ekle(baglanti)
            fabrika = sessionmaker(bind=baglanti, expire_on_commit=False)
            with fabrika() as session:
                session.execute(text(f'SET search_path TO "{ad}"'))
                yield session
    finally:
        with engine.begin() as baglanti:
            baglanti.execute(text(f'DROP SCHEMA IF EXISTS "{ad}" CASCADE'))


def _sistem_kullanicisi_ekle(baglanti: Connection) -> None:
    baglanti.execute(
        text(
            "INSERT INTO kullanici (id, kullanici_adi, kullanici_turu, durum, "
            "versiyon_no, uuid, olusturulma_zamani, olusturan_kullanici_id) "
            "OVERRIDING SYSTEM VALUE VALUES "
            "(1, 'sistem', 'SISTEM', 'AKTIF', 1, gen_random_uuid(), now(), 1)"
        )
    )
    baglanti.commit()


def _karantina_katalogunu_ekle(baglanti: Connection) -> None:
    """Karantina kodu katalogu seed'i.

    `kaynak_karantina.neden_kodu` bu kataloga FK ile bagli; serbest metin
    hata kodu yazilamaz (kural P-07).
    """

    from akilli_kasa.v2.seed import KARANTINA_NEDENLERI

    for kod, aciklama, _cozum in KARANTINA_NEDENLERI:
        baglanti.execute(
            text(
                "INSERT INTO belge_karantina_nedeni (kod, aciklama, "
                "manuel_cozum_gerekli_mi, versiyon_no, uuid, olusturulma_zamani, "
                "olusturan_kullanici_id) VALUES (:kod, :aciklama, true, 1, "
                "gen_random_uuid(), now(), 1)"
            ),
            {"kod": kod, "aciklama": aciklama},
        )
    baglanti.commit()


def _kayit(
    sha: str = "a" * 64,
    politika: str = "AUTHORITATIVE_STATEMENT_SOURCE",
    goreli_yol: str = "A/belge.pdf",
) -> ManifestKaydi:
    return ManifestKaydi(
        goreli_yol=goreli_yol,
        sha256=sha,
        boyut_bayt=100,
        uzanti=".pdf",
        belge_ailesi="BANKA_HESAP_EKSTRESI_PDF",
        parser_profili="OrnekParserV1",
        ice_aktarma_politikasi=politika,
    )


def _sonuc(satir_sayisi: int = 2, ham_metin: str = "ornek") -> ParseSonucu:
    return ParseSonucu(
        tuple(
            HamSatir(
                sira_no=sira,
                ham_metin=f"{ham_metin} {sira}",
                kayit_turu="HESAP_HAREKETI",
                metin_kaynagi=MetinKaynagi.METIN_KATMANI,
                sayfa_no=1,
                konum_kaniti={"satir_ordinali": sira},
                tutar=Decimal("100.00"),
                para_birimi="TRY",
            )
            for sira in range(1, satir_sayisi + 1)
        )
    )


def _yazici() -> KaynakKanitYazicisi:
    return KaynakKanitYazicisi(sistem_kullanici_id=1, hmac_anahtari=TEST_ANAHTARI)


def test_kanit_zinciri_yazilir(oturum: Session) -> None:
    """G5 - Kaynak kanit zinciri eksiksiz yazilir."""

    rapor = _yazici().yaz(
        oturum, _kayit(), _sonuc(3), parser_adi="OrnekParser", parser_surumu="1.0"
    )
    oturum.commit()

    assert rapor.sonuc is YazmaSonucu.YAZILDI
    assert rapor.uretilen_kayit == 3
    sayaclar = kaynak_sayaclari(oturum)
    assert sayaclar["kaynak_dosya"] == 1
    assert sayaclar["kaynak_isleme"] == 1
    assert sayaclar["belge_siniflandirma"] == 1
    assert sayaclar["kaynak_kayit"] == 3


def test_ikinci_kosu_sifir_yeni_kayit_uretir(oturum: Session) -> None:
    """G6 - Ayni dosya + ayni parser surumu YENI KAYIT URETMEZ."""

    yazici = _yazici()
    yazici.yaz(oturum, _kayit(), _sonuc(3), parser_adi="OrnekParser", parser_surumu="1.0")
    oturum.commit()
    onceki = kaynak_sayaclari(oturum)

    rapor = yazici.yaz(oturum, _kayit(), _sonuc(3), parser_adi="OrnekParser", parser_surumu="1.0")
    oturum.commit()

    assert rapor.sonuc is YazmaSonucu.ZATEN_VAR
    assert kaynak_sayaclari(oturum) == onceki


def test_determinizm_ihlali_import_durdurur(oturum: Session) -> None:
    """G6 katman 3 - Ayni dosya + surum FARKLI ozet uretemez."""

    yazici = _yazici()
    yazici.yaz(oturum, _kayit(), _sonuc(3), parser_adi="OrnekParser", parser_surumu="1.0")
    oturum.commit()

    with pytest.raises(DeterminizmIhlali, match="farkli ozet"):
        yazici.yaz(
            oturum,
            _kayit(),
            _sonuc(3, ham_metin="DEGISTI"),
            parser_adi="OrnekParser",
            parser_surumu="1.0",
        )


def test_yeni_parser_surumu_yeni_isleme_acar(oturum: Session) -> None:
    """Bulgu B-07 - Yeni surum eski satiri EZMEZ, yeni isleme acar."""

    yazici = _yazici()
    yazici.yaz(oturum, _kayit(), _sonuc(2), parser_adi="OrnekParser", parser_surumu="1.0")
    oturum.commit()

    rapor = yazici.yaz(oturum, _kayit(), _sonuc(2), parser_adi="OrnekParser", parser_surumu="2.0")
    oturum.commit()

    assert rapor.sonuc is YazmaSonucu.YAZILDI
    sayaclar = kaynak_sayaclari(oturum)
    assert sayaclar["kaynak_dosya"] == 1, "Ayni dosya iki kez kaydedilmemeli"
    assert sayaclar["kaynak_isleme"] == 2
    assert sayaclar["kaynak_kayit"] == 4, "Eski satirlar korunmali"


def test_karantina_da_bir_sonuctur(oturum: Session) -> None:
    """Kural O-02 - Karantina kaydedilir; domain sonucu yazilmaz."""

    bozuk = ParseSonucu(
        ihlaller=(Ihlal(kod=KarantinaKodu.BAKIYE_ZINCIRI_TUTARSIZ, mesaj="zincir tutmuyor"),)
    )
    rapor = _yazici().yaz(oturum, _kayit(), bozuk, parser_adi="OrnekParser", parser_surumu="1.0")
    oturum.commit()

    assert rapor.sonuc is YazmaSonucu.KARANTINA
    sayaclar = kaynak_sayaclari(oturum)
    assert sayaclar["kaynak_dosya"] == 1
    assert sayaclar["kaynak_karantina"] == 1
    assert sayaclar["kaynak_kayit"] == 0, "Karantinada kaynak kaydi uretilmemeli"


def test_gorunen_ad_gercek_dosya_adi_tasimaz(oturum: Session) -> None:
    """Kural R-03 - Gercek dosya adi P3'tur ve acik metin saklanmaz."""

    from sqlalchemy import select

    from akilli_kasa.v2.kaynak import KaynakDosya

    _yazici().yaz(oturum, _kayit(), _sonuc(1), parser_adi="OrnekParser", parser_surumu="1.0")
    oturum.commit()

    dosya = oturum.scalar(select(KaynakDosya))
    assert dosya is not None
    assert "belge.pdf" not in dosya.gorunen_ad
    assert dosya.orijinal_ad_sifreli == b""


def test_farkli_dosya_ayri_kaynak_uretir(oturum: Session) -> None:
    yazici = _yazici()
    # Yol da FARKLI olmalidir: `manifest_yol_hmac` tekildir ve ayni yol
    # iki kez kaydedilemez.
    yazici.yaz(
        oturum,
        _kayit(sha="a" * 64, goreli_yol="A/bir.pdf"),
        _sonuc(1),
        parser_adi="P",
        parser_surumu="1.0",
    )
    yazici.yaz(
        oturum,
        _kayit(sha="b" * 64, goreli_yol="A/iki.pdf"),
        _sonuc(1),
        parser_adi="P",
        parser_surumu="1.0",
    )
    oturum.commit()
    assert kaynak_sayaclari(oturum)["kaynak_dosya"] == 2


def test_isleme_ozet_hash_tasir(oturum: Session) -> None:
    """Determinizm kaniti isleme uzerinde SAKLANIR."""

    from sqlalchemy import select

    from akilli_kasa.v2.kaynak import KaynakIsleme

    _yazici().yaz(oturum, _kayit(), _sonuc(2), parser_adi="OrnekParser", parser_surumu="1.0")
    oturum.commit()

    isleme = oturum.scalar(select(KaynakIsleme))
    assert isleme is not None
    assert isleme.durum == "TAMAMLANDI"
    assert isleme.ozet_hash is not None
    assert isleme.uretilen_kayit_sayisi == 2
