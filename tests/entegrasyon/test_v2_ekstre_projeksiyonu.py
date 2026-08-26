"""Hesap ekstresi projeksiyonu testleri (gecis plani G5 ucuncu asama).

Testler izole gecici semada calisir; uretim veritabanina DOKUNMAZ.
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
from akilli_kasa.v2.hesap_kaniti import HesapEkstresi, HesapEkstresiSatiri
from akilli_kasa.v2.ice_aktarma.ekstre_projeksiyonu import (
    HesapEkstresiProjeksiyonu,
    ekstre_sayaclari,
    satir_turunu_coz,
)
from akilli_kasa.v2.ice_aktarma.urun_projeksiyonu import UrunProjeksiyonu
from akilli_kasa.v2.oturum import v2_engine_olustur
from akilli_kasa.v2.temel import Base


@pytest.fixture(scope="module")
def engine(v2_test_url: str) -> Iterator[Engine]:
    motor = v2_engine_olustur(v2_test_url)
    yield motor
    motor.dispose()


@pytest.fixture
def oturum(engine: Engine) -> Iterator[Session]:
    ad = f"v2_ekst_{uuid.uuid4().hex[:12]}"
    with engine.begin() as baglanti:
        baglanti.execute(text(f'CREATE SCHEMA "{ad}"'))
    try:
        with engine.connect() as baglanti:
            baglanti.execute(text(f'SET search_path TO "{ad}"'))
            Base.metadata.create_all(baglanti)
            baglanti.commit()
            baglanti.execute(text(f'SET search_path TO "{ad}"'))
            _sistem_kullanicisi(baglanti)
            fabrika = sessionmaker(bind=baglanti, expire_on_commit=False)
            with fabrika() as session:
                session.execute(text(f'SET search_path TO "{ad}"'))
                yield session
    finally:
        with engine.begin() as baglanti:
            baglanti.execute(text(f'DROP SCHEMA IF EXISTS "{ad}" CASCADE'))


def _sistem_kullanicisi(baglanti: Connection) -> None:
    baglanti.execute(
        text(
            "INSERT INTO kullanici (id, kullanici_adi, kullanici_turu, durum, "
            "versiyon_no, uuid, olusturulma_zamani, olusturan_kullanici_id) "
            "OVERRIDING SYSTEM VALUE VALUES (1, 'sistem', 'SISTEM', 'AKTIF', 1, "
            "gen_random_uuid(), now(), 1)"
        )
    )
    baglanti.commit()


def _kanit_zinciri(session: Session, ozet: dict[str, object]) -> None:
    """Bir hesap ekstresi belgesinin kanit zincirini kur."""

    session.execute(
        text(
            "INSERT INTO kaynak_dosya (id, sha256, manifest_yol_hmac, boyut_bayt, "
            "uzanti, gorunen_ad, orijinal_ad_sifreli, saklanan_yol_sifreli, "
            "ilk_gorulme_zamani, uuid, olusturulma_zamani, olusturan_kullanici_id) "
            "OVERRIDING SYSTEM VALUE VALUES (1, repeat('a',64), repeat('b',64), 100, "
            "'.pdf', 'Banka Hesap Ekstresi Pdf [00000001]', '\\x00', '\\x00', now(), "
            "gen_random_uuid(), now(), 1)"
        )
    )
    session.execute(
        text(
            "INSERT INTO kaynak_isleme (id, kaynak_dosya_id, isleyici_adi, "
            "isleyici_surumu, deneme_no, calistirici_turu, durum, baslama_zamani, "
            "bitis_zamani, uretilen_kayit_sayisi, ozet_hash, uuid, olusturulma_zamani, "
            "olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES (1, 1, "
            "'HalkbankHesapEkstresiPdfParserV2', '2.1', 1, 'TOPLU', 'TAMAMLANDI', "
            "now(), now(), 2, repeat('c',64), gen_random_uuid(), now(), 1)"
        )
    )
    session.execute(
        text(
            "INSERT INTO belge_siniflandirma (id, kaynak_isleme_id, belge_ailesi, "
            "dedektor_adi, dedektor_surumu, guven_skoru, ice_aktarma_politikasi, uuid, "
            "olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM VALUE "
            "VALUES (1, 1, 'BANKA_HESAP_EKSTRESI_PDF', 'BelgeAilesiDedektoruV1', '1.0', "
            "1.0, 'AUTHORITATIVE_STATEMENT_SOURCE', gen_random_uuid(), now(), 1)"
        )
    )
    session.execute(
        text(
            "INSERT INTO belge_ozeti (kaynak_isleme_id, uretici, uretici_surumu, "
            "alanlar, uuid, olusturulma_zamani, olusturan_kullanici_id) VALUES "
            "(1, 'PARSER', '2.1', CAST(:alanlar AS jsonb), gen_random_uuid(), now(), 1)"
        ),
        {"alanlar": json.dumps(ozet)},
    )
    session.flush()


def _hareket_ekle(
    session: Session, sira: int, tutar: str, yon: str, *, aciklama: str = "ornek", bakiye: str = ""
) -> None:
    session.execute(
        text(
            "INSERT INTO kaynak_kayit (kaynak_isleme_id, belge_siniflandirma_id, "
            "sira_no, sayfa_no, metin_kaynagi, ham_metin, ham_alanlar, tutar, "
            "para_birimi, islem_tarihi, kayit_turu, aciklama, uuid, olusturulma_zamani, "
            "olusturan_kullanici_id) VALUES (1, 1, :sira, 1, 'METIN_KATMANI', 'satir', "
            "CAST(:alanlar AS jsonb), :tutar, 'TRY', DATE '2026-02-03', "
            "'HESAP_HAREKETI', :aciklama, gen_random_uuid(), now(), 1)"
        ),
        {
            "sira": sira,
            "tutar": Decimal(tutar),
            "aciklama": aciklama,
            "alanlar": json.dumps({"yon": yon, "satir_sonrasi_bakiye": bakiye or None}),
        },
    )
    session.flush()


TAM_OZET: dict[str, object] = {
    "donem_baslangici": "2026-01-01",
    "donem_bitisi": "2026-02-28",
    "para_birimi": "TRY",
    "acilis_bakiyesi": "1000.00",
    "kapanis_bakiyesi": "1300.00",
    "kapanis_dogrulandi": True,
}


def _projele(session: Session) -> object:
    UrunProjeksiyonu(sistem_kullanici_id=1).projele(session)
    session.flush()
    rapor = HesapEkstresiProjeksiyonu(sistem_kullanici_id=1).projele(session)
    session.flush()
    return rapor


class TestSatirTuru:
    """Zorlama esleme, yanlis kategorilenmis harcamadan kotudur."""

    def test_bilinen_kalip_eslesir(self) -> None:
        assert satir_turunu_coz("İSCEP KRE.KART BORÇ ÖDEME") == "KART_ODEMESI"
        assert satir_turunu_coz("MAAS ODEMESI") == "MAAS"
        assert satir_turunu_coz("FAST GELEN") == "FAST"

    def test_eslesme_yoksa_diger_kalir(self) -> None:
        assert satir_turunu_coz("ANLASILAMAYAN ACIKLAMA") == "DIGER"

    def test_aciklama_yoksa_diger_kalir(self) -> None:
        assert satir_turunu_coz(None) == "DIGER"


class TestEkstreProjeksiyonu:
    def test_ekstre_ve_satirlari_uretilir(self, oturum: Session) -> None:
        _kanit_zinciri(oturum, TAM_OZET)
        _hareket_ekle(oturum, 1, "500.00", "+", bakiye="1500.00")
        _hareket_ekle(oturum, 2, "200.00", "-", bakiye="1300.00")
        _projele(oturum)

        ekstre = oturum.scalar(select(HesapEkstresi))
        assert ekstre is not None
        assert ekstre.acilis_bakiyesi == Decimal("1000.00")
        assert ekstre.kapanis_bakiyesi == Decimal("1300.00")
        assert ekstre_sayaclari(oturum)["hesap_ekstresi_satiri"] == 2

    def test_satirlarin_neti_bakiye_farkini_kapatir(self, oturum: Session) -> None:
        """Invariant I-H1 - Projeksiyonun tek gercek dogrulamasi."""

        _kanit_zinciri(oturum, TAM_OZET)
        _hareket_ekle(oturum, 1, "500.00", "+")
        _hareket_ekle(oturum, 2, "200.00", "-")
        _projele(oturum)

        ekstre = oturum.scalar(select(HesapEkstresi))
        assert ekstre is not None
        satirlar = list(oturum.scalars(select(HesapEkstresiSatiri)))
        net = sum(s.tutar if s.yon == "+" else -s.tutar for s in satirlar)
        assert net == ekstre.kapanis_bakiyesi - ekstre.acilis_bakiyesi

    def test_bakiyesiz_belge_projelenmez(self, oturum: Session) -> None:
        """Acilis bakiyesi UYDURULMAZ."""

        ozet = dict(TAM_OZET)
        ozet["acilis_bakiyesi"] = None
        ozet["kapanis_bakiyesi"] = None
        _kanit_zinciri(oturum, ozet)
        _hareket_ekle(oturum, 1, "500.00", "+")
        rapor = _projele(oturum)

        assert rapor.bakiyesiz_belge == 1  # type: ignore[attr-defined]
        assert ekstre_sayaclari(oturum)["hesap_ekstresi"] == 0

    def test_donemsiz_belge_projelenmez(self, oturum: Session) -> None:
        ozet = dict(TAM_OZET)
        ozet["donem_baslangici"] = None
        _kanit_zinciri(oturum, ozet)
        rapor = _projele(oturum)

        assert rapor.donemsiz_belge == 1  # type: ignore[attr-defined]
        assert ekstre_sayaclari(oturum)["hesap_ekstresi"] == 0

    def test_sifir_tutarli_satir_ekstre_satiri_uretmez(self, oturum: Session) -> None:
        _kanit_zinciri(oturum, TAM_OZET)
        _hareket_ekle(oturum, 1, "0.00", "-")
        _projele(oturum)

        assert ekstre_sayaclari(oturum)["hesap_ekstresi_satiri"] == 0

    def test_her_satir_kaynak_kaydina_baglanir(self, oturum: Session) -> None:
        """Karar K-04 - Her finansal sonuc bir kaynaga baglanir."""

        _kanit_zinciri(oturum, TAM_OZET)
        _hareket_ekle(oturum, 1, "500.00", "+")
        _projele(oturum)

        satir = oturum.scalar(select(HesapEkstresiSatiri))
        assert satir is not None
        assert satir.kaynak_kayit_id is not None

    def test_idempotenttir(self, oturum: Session) -> None:
        _kanit_zinciri(oturum, TAM_OZET)
        _hareket_ekle(oturum, 1, "500.00", "+")
        _projele(oturum)
        onceki = ekstre_sayaclari(oturum)

        rapor = _projele(oturum)

        assert rapor.toplam_uretilen() == 0  # type: ignore[attr-defined]
        assert rapor.zaten_var == 1  # type: ignore[attr-defined]
        assert ekstre_sayaclari(oturum) == onceki
