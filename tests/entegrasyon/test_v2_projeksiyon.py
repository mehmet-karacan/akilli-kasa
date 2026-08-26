"""Domain projeksiyonu testleri (gecis plani G5 ikinci asama).

Testler izole gecici semada calisir.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Iterator
from decimal import Decimal

import pytest
from sqlalchemy import Connection, Engine, select, text
from sqlalchemy.orm import Session, sessionmaker

from akilli_kasa.v2 import metadata  # noqa: F401
from akilli_kasa.v2.ice_aktarma.projeksiyon import (
    BordroProjeksiyonu,
    domain_sayaclari,
)
from akilli_kasa.v2.oturum import v2_engine_olustur
from akilli_kasa.v2.personel import BordroKalemi, BordroKaydi
from akilli_kasa.v2.temel import Base


@pytest.fixture(scope="module")
def engine(v2_test_url: str) -> Iterator[Engine]:
    motor = v2_engine_olustur(v2_test_url)
    yield motor
    motor.dispose()


@pytest.fixture
def oturum(engine: Engine) -> Iterator[Session]:
    ad = f"v2_proj_{uuid.uuid4().hex[:12]}"
    with engine.begin() as baglanti:
        baglanti.execute(text(f'CREATE SCHEMA "{ad}"'))
    try:
        with engine.connect() as baglanti:
            baglanti.execute(text(f'SET search_path TO "{ad}"'))
            Base.metadata.create_all(baglanti)
            baglanti.commit()
            baglanti.execute(text(f'SET search_path TO "{ad}"'))
            _temel_veri(baglanti)
            fabrika = sessionmaker(bind=baglanti, expire_on_commit=False)
            with fabrika() as session:
                session.execute(text(f'SET search_path TO "{ad}"'))
                yield session
    finally:
        with engine.begin() as baglanti:
            baglanti.execute(text(f'DROP SCHEMA IF EXISTS "{ad}" CASCADE'))


def _temel_veri(baglanti: Connection) -> None:
    """Sistem kullanicisi ve bir bordro kanit zinciri kur."""

    baglanti.execute(
        text(
            "INSERT INTO kullanici (id, kullanici_adi, kullanici_turu, durum, "
            "versiyon_no, uuid, olusturulma_zamani, olusturan_kullanici_id) "
            "OVERRIDING SYSTEM VALUE VALUES (1, 'sistem', 'SISTEM', 'AKTIF', 1, "
            "gen_random_uuid(), now(), 1)"
        )
    )
    baglanti.execute(
        text(
            "INSERT INTO kaynak_dosya (id, sha256, manifest_yol_hmac, boyut_bayt, "
            "uzanti, gorunen_ad, orijinal_ad_sifreli, saklanan_yol_sifreli, "
            "ilk_gorulme_zamani, uuid, olusturulma_zamani, olusturan_kullanici_id) "
            "OVERRIDING SYSTEM VALUE VALUES (1, repeat('a',64), repeat('b',64), 100, "
            "'.pdf', 'Bordro', '\\x00', '\\x00', now(), gen_random_uuid(), now(), 1)"
        )
    )
    baglanti.execute(
        text(
            "INSERT INTO kaynak_isleme (id, kaynak_dosya_id, isleyici_adi, "
            "isleyici_surumu, deneme_no, calistirici_turu, durum, baslama_zamani, "
            "bitis_zamani, uretilen_kayit_sayisi, ozet_hash, uuid, olusturulma_zamani, "
            "olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES (1, 1, "
            "'InnovanceBordroPdfParserV2', '2.0', 1, 'TOPLU', 'TAMAMLANDI', now(), "
            "now(), 2, repeat('c',64), gen_random_uuid(), now(), 1)"
        )
    )
    baglanti.execute(
        text(
            "INSERT INTO belge_siniflandirma (id, kaynak_isleme_id, belge_ailesi, "
            "dedektor_adi, dedektor_surumu, guven_skoru, ice_aktarma_politikasi, uuid, "
            "olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM VALUE "
            "VALUES (1, 1, 'BORDRO_PDF', 'BelgeAilesiDedektoruV1', '1.0', 1.0, "
            "'AUTHORITATIVE_PAYROLL_SOURCE', gen_random_uuid(), now(), 1)"
        )
    )
    baglanti.commit()


def _kalem_ekle(
    session: Session,
    sira: int,
    tur: str,
    tutar: str,
    *,
    kazanc_toplami: str | None = None,
    toplam_odenen: str | None = None,
) -> None:
    session.execute(
        text(
            "INSERT INTO kaynak_kayit (kaynak_isleme_id, belge_siniflandirma_id, "
            "sira_no, sayfa_no, metin_kaynagi, ham_metin, ham_alanlar, tutar, "
            "para_birimi, kayit_turu, uuid, olusturulma_zamani, olusturan_kullanici_id) "
            "VALUES (1, 1, :sira, 1, 'METIN_KATMANI', 'ornek', "
            "CAST(:alanlar AS jsonb), :tutar, 'TRY', 'BORDRO_KALEMI', "
            "gen_random_uuid(), now(), 1)"
        ),
        {
            "sira": sira,
            "tutar": Decimal(tutar),
            "alanlar": json.dumps(
                {
                    "kalem_turu": tur,
                    "kalem_adi": "ornek",
                    "donem_yili": 2026,
                    "donem_ayi": 3,
                    "kazanc_toplami": kazanc_toplami,
                    "toplam_odenen": toplam_odenen,
                }
            ),
        },
    )
    session.flush()


def test_belge_toplami_yoksa_bordro_uretilmez(oturum: Session) -> None:
    """Net maas UYDURULMAZ.

    Toplami kalem toplamindan turetmek cazip fakat yanlistir: bordro
    govdesinde matrah ve tesvik kalemleri de bulunur ve toplama katilirsa
    net maas tamamen bozulur.
    """

    _kalem_ekle(oturum, 1, "KAZANC", "1000.00")
    _kalem_ekle(oturum, 2, "YASAL_KESINTI", "200.00")

    rapor = BordroProjeksiyonu(sistem_kullanici_id=1).projele(oturum)
    oturum.commit()

    assert rapor.uretilen["bordro_kaydi"] == 0
    assert rapor.toplam_okunamayan_donem == 1
    assert domain_sayaclari(oturum)["bordro_kaydi"] == 0


def test_belge_toplami_varsa_bordro_uretilir(oturum: Session) -> None:
    """Toplam BELGEDEN gelir, kalem toplamindan turetilmez."""

    _kalem_ekle(oturum, 1, "KAZANC", "1000.00", kazanc_toplami="5000.00", toplam_odenen="4200.00")
    _kalem_ekle(oturum, 2, "YASAL_KESINTI", "200.00")

    rapor = BordroProjeksiyonu(sistem_kullanici_id=1).projele(oturum)
    oturum.commit()

    assert rapor.uretilen["bordro_kaydi"] == 1
    assert rapor.uretilen["bordro_kalemi"] == 2

    bordro = oturum.scalar(select(BordroKaydi))
    assert bordro is not None
    # Belgenin bildirdigi degerler; kalem toplami (1000/800) DEGIL.
    assert bordro.brut_kazanc == Decimal("5000.00")
    assert bordro.net_odenen == Decimal("4200.00")


def test_projeksiyon_idempotenttir(oturum: Session) -> None:
    """Ayni donem ikinci kez projelenmez."""

    _kalem_ekle(oturum, 1, "KAZANC", "1000.00", kazanc_toplami="5000.00", toplam_odenen="4200.00")
    projeksiyon = BordroProjeksiyonu(sistem_kullanici_id=1)
    projeksiyon.projele(oturum)
    oturum.commit()
    onceki = domain_sayaclari(oturum)

    rapor = projeksiyon.projele(oturum)
    oturum.commit()

    assert rapor.uretilen["bordro_kaydi"] == 0
    assert rapor.zaten_var_donem == 1
    assert domain_sayaclari(oturum) == onceki


def test_her_kalem_kaynak_kaydina_baglanir(oturum: Session) -> None:
    """Karar K-04 - Her finansal sonuc bir kaynaga baglanir."""

    _kalem_ekle(oturum, 1, "KAZANC", "1000.00", kazanc_toplami="5000.00", toplam_odenen="4200.00")
    BordroProjeksiyonu(sistem_kullanici_id=1).projele(oturum)
    oturum.commit()

    kalem = oturum.scalar(select(BordroKalemi))
    assert kalem is not None
    assert kalem.kaynak_kayit_id is not None


def test_kimlik_zinciri_bir_kez_olusturulur(oturum: Session) -> None:
    _kalem_ekle(oturum, 1, "KAZANC", "1000.00", kazanc_toplami="5000.00", toplam_odenen="4200.00")
    projeksiyon = BordroProjeksiyonu(sistem_kullanici_id=1)
    projeksiyon.projele(oturum)
    projeksiyon.projele(oturum)
    oturum.commit()

    sayaclar = domain_sayaclari(oturum)
    assert sayaclar["kisi"] == 1
    assert sayaclar["personel"] == 1
    assert sayaclar["istihdam"] == 1
