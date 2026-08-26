"""Yukumluluk projeksiyonu testleri (gecis plani G5 dorduncu asama).

Testler izole gecici semada calisir; uretim veritabanina DOKUNMAZ.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import Connection, Engine, select, text
from sqlalchemy.orm import Session, sessionmaker

from akilli_kasa.v2 import metadata  # noqa: F401
from akilli_kasa.v2.ice_aktarma.yukumluluk_projeksiyonu import (
    YukumlulukProjeksiyonu,
    yukumluluk_sayaclari,
)
from akilli_kasa.v2.oturum import v2_engine_olustur
from akilli_kasa.v2.temel import Base
from akilli_kasa.v2.yukumluluk import Yukumluluk, YukumlulukDonemi


@pytest.fixture(scope="module")
def engine(v2_test_url: str) -> Iterator[Engine]:
    motor = v2_engine_olustur(v2_test_url)
    yield motor
    motor.dispose()


@pytest.fixture
def oturum(engine: Engine) -> Iterator[Session]:
    ad = f"v2_yuk_{uuid.uuid4().hex[:12]}"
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
    """Kredi urunu, sozlesmesi ve bos bir plan kur."""

    baglanti.execute(
        text(
            "INSERT INTO kullanici (id, kullanici_adi, kullanici_turu, durum, versiyon_no, "
            "uuid, olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM VALUE "
            "VALUES (1, 'sistem', 'SISTEM', 'AKTIF', 1, gen_random_uuid(), now(), 1)"
        )
    )
    baglanti.execute(
        text(
            "INSERT INTO kurum (id, kurum_kodu, kurum_turu, durum, kisa_ad, versiyon_no, "
            "uuid, olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM VALUE "
            "VALUES (1, 'HALKBANK', 'BANKA', 'AKTIF', 'Halkbank', 1, gen_random_uuid(), "
            "now(), 1)"
        )
    )
    baglanti.execute(
        text(
            "INSERT INTO finansal_urun (id, kurum_id, urun_turu, durum, gorunen_ad, "
            "para_birimi, versiyon_no, uuid, olusturulma_zamani, olusturan_kullanici_id) "
            "OVERRIDING SYSTEM VALUE VALUES (1, 1, 'KREDI', 'AKTIF', 'KREDI *1234', 'TRY', "
            "1, gen_random_uuid(), now(), 1)"
        )
    )
    baglanti.execute(
        text(
            "INSERT INTO kredi_sozlesmesi (id, finansal_urun_id, kredi_turu, durum, "
            "kredi_tutari, para_birimi, toplam_taksit, versiyon_no, uuid, "
            "olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES "
            "(1, 1, 'IHTIYAC', 'AKTIF', 100000.00, 'TRY', 12, 1, gen_random_uuid(), "
            "now(), 1)"
        )
    )
    baglanti.execute(
        text(
            "INSERT INTO kaynak_dosya (id, sha256, manifest_yol_hmac, boyut_bayt, uzanti, "
            "gorunen_ad, orijinal_ad_sifreli, saklanan_yol_sifreli, ilk_gorulme_zamani, "
            "uuid, olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM VALUE "
            "VALUES (1, repeat('a',64), repeat('b',64), 10, '.xlsx', 'Plan [00000001]', "
            "'\\x00', '\\x00', now(), gen_random_uuid(), now(), 1)"
        )
    )
    baglanti.commit()


def _plan_ekle(session: Session, plan_id: int, durum: str) -> None:
    session.execute(
        text(
            "INSERT INTO kredi_odeme_plani (id, kredi_sozlesmesi_id, kaynak_dosya_id, "
            "revizyon_no, durum, gecerlilik_baslangici, toplam_taksit, para_birimi, uuid, "
            "olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES "
            "(:id, 1, 1, :id, :durum, DATE '2026-01-01', 12, 'TRY', gen_random_uuid(), "
            "now(), 1)"
        ),
        {"id": plan_id, "durum": durum},
    )
    session.flush()


def _taksit_ekle(session: Session, plan_id: int, sira: int, tarih: str, tutar: str) -> None:
    session.execute(
        text(
            "INSERT INTO kredi_plan_taksiti (kredi_odeme_plani_id, taksit_sirasi, "
            "vade_tarihi, brut_taksit, kalan_anapara, para_birimi, durum, uuid, "
            "olusturulma_zamani, olusturan_kullanici_id) VALUES (:plan, :sira, "
            "CAST(:tarih AS date), CAST(:tutar AS numeric), 0, 'TRY', 'BEKLIYOR', "
            "gen_random_uuid(), now(), 1)"
        ),
        {"plan": plan_id, "sira": sira, "tarih": tarih, "tutar": tutar},
    )
    session.flush()


class TestYukumlulukProjeksiyonu:
    def test_taksitler_vadeye_donusur(self, oturum: Session) -> None:
        _plan_ekle(oturum, 1, "GECERLI")
        _taksit_ekle(oturum, 1, 1, "2026-02-15", "1500.00")
        _taksit_ekle(oturum, 1, 2, "2026-03-15", "1500.00")
        YukumlulukProjeksiyonu(sistem_kullanici_id=1).projele(oturum)
        oturum.flush()

        sayaclar = yukumluluk_sayaclari(oturum)
        assert sayaclar["yukumluluk"] == 1
        assert sayaclar["yukumluluk_donemi"] == 2

    def test_vade_saati_uydurulmaz(self, oturum: Session) -> None:
        """Bildirim saati bir KULLANICI KURALIDIR, belge verisi degil."""

        _plan_ekle(oturum, 1, "GECERLI")
        _taksit_ekle(oturum, 1, 1, "2026-02-15", "1500.00")
        YukumlulukProjeksiyonu(sistem_kullanici_id=1).projele(oturum)
        oturum.flush()

        donem = oturum.scalar(select(YukumlulukDonemi))
        assert donem is not None
        assert donem.vade_zamani is None
        assert donem.vade_tarihi == date(2026, 2, 15)

    def test_kredi_taksidinde_asgari_odeme_yoktur(self, oturum: Session) -> None:
        _plan_ekle(oturum, 1, "GECERLI")
        _taksit_ekle(oturum, 1, 1, "2026-02-15", "1500.00")
        YukumlulukProjeksiyonu(sistem_kullanici_id=1).projele(oturum)
        oturum.flush()

        donem = oturum.scalar(select(YukumlulukDonemi))
        assert donem is not None
        assert donem.asgari_odeme_tutari is None
        assert donem.toplam_odeme_tutari == Decimal("1500.00")

    def test_arsiv_plan_vade_uretmez(self, oturum: Session) -> None:
        """Arsivlenmis plan artik odenecek bir sey tarif ETMEZ."""

        _plan_ekle(oturum, 1, "ARSIV")
        _taksit_ekle(oturum, 1, 1, "2026-02-15", "1500.00")
        YukumlulukProjeksiyonu(sistem_kullanici_id=1).projele(oturum)
        oturum.flush()

        assert yukumluluk_sayaclari(oturum)["yukumluluk_donemi"] == 0

    def test_ileriye_vade_uydurulmaz(self, oturum: Session) -> None:
        """Belgede 2 taksit varsa 12 vade DEGIL 2 vade uretilir."""

        _plan_ekle(oturum, 1, "GECERLI")
        _taksit_ekle(oturum, 1, 1, "2026-02-15", "1500.00")
        _taksit_ekle(oturum, 1, 2, "2026-03-15", "1500.00")
        YukumlulukProjeksiyonu(sistem_kullanici_id=1).projele(oturum)
        oturum.flush()

        yukumluluk = oturum.scalar(select(Yukumluluk))
        assert yukumluluk is not None
        # Sozlesme 12 taksit diyor; belge 2 taksit listeliyor.
        assert yukumluluk_sayaclari(oturum)["yukumluluk_donemi"] == 2

    def test_idempotenttir(self, oturum: Session) -> None:
        _plan_ekle(oturum, 1, "GECERLI")
        _taksit_ekle(oturum, 1, 1, "2026-02-15", "1500.00")
        projeksiyon = YukumlulukProjeksiyonu(sistem_kullanici_id=1)
        projeksiyon.projele(oturum)
        oturum.flush()
        onceki = yukumluluk_sayaclari(oturum)

        rapor = projeksiyon.projele(oturum)
        oturum.flush()

        assert rapor.toplam_uretilen() == 0
        assert rapor.zaten_var == 1
        assert yukumluluk_sayaclari(oturum) == onceki
