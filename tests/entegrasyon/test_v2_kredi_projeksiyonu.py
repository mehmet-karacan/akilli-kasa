"""Kredi projeksiyonu testleri (gecis plani G5 ucuncu asama).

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
from akilli_kasa.v2.ice_aktarma.kredi_projeksiyonu import (
    KrediProjeksiyonu,
    kredi_sayaclari,
)
from akilli_kasa.v2.ice_aktarma.urun_projeksiyonu import UrunProjeksiyonu
from akilli_kasa.v2.kredi_kaniti import KrediPlanTaksiti, KrediTaksitiBileseni
from akilli_kasa.v2.kurum_urun import KrediSozlesmesi
from akilli_kasa.v2.oturum import v2_engine_olustur
from akilli_kasa.v2.temel import Base


@pytest.fixture(scope="module")
def engine(v2_test_url: str) -> Iterator[Engine]:
    motor = v2_engine_olustur(v2_test_url)
    yield motor
    motor.dispose()


@pytest.fixture
def oturum(engine: Engine) -> Iterator[Session]:
    ad = f"v2_kredi_{uuid.uuid4().hex[:12]}"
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


OZET: dict[str, object] = {
    "toplam_taksit": 24,
    "kalan_taksit": 3,
    "kredi_tutari": "250000.00",
    "kullandirim_tarihi": "2026-06-22",
    "faiz_orani": "3.79",
}


def _kanit_zinciri(session: Session, ozet: dict[str, object]) -> None:
    session.execute(
        text(
            "INSERT INTO kaynak_dosya (id, sha256, manifest_yol_hmac, boyut_bayt, "
            "uzanti, gorunen_ad, orijinal_ad_sifreli, saklanan_yol_sifreli, "
            "ilk_gorulme_zamani, uuid, olusturulma_zamani, olusturan_kullanici_id) "
            "OVERRIDING SYSTEM VALUE VALUES (1, repeat('a',64), repeat('b',64), 100, "
            "'.xlsx', 'Kredi Odeme Plani Xlsx [00000001]', '\\x00', '\\x00', now(), "
            "gen_random_uuid(), now(), 1)"
        )
    )
    session.execute(
        text(
            "INSERT INTO kaynak_isleme (id, kaynak_dosya_id, isleyici_adi, "
            "isleyici_surumu, deneme_no, calistirici_turu, durum, baslama_zamani, "
            "bitis_zamani, uretilen_kayit_sayisi, ozet_hash, uuid, olusturulma_zamani, "
            "olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES (1, 1, "
            "'HalkbankKrediOdemePlaniXlsxParserV2', '2.0', 1, 'TOPLU', 'TAMAMLANDI', "
            "now(), now(), 3, repeat('c',64), gen_random_uuid(), now(), 1)"
        )
    )
    session.execute(
        text(
            "INSERT INTO belge_siniflandirma (id, kaynak_isleme_id, belge_ailesi, "
            "dedektor_adi, dedektor_surumu, guven_skoru, ice_aktarma_politikasi, uuid, "
            "olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM VALUE "
            "VALUES (1, 1, 'KREDI_ODEME_PLANI_XLSX', 'BelgeAilesiDedektoruV1', '1.0', "
            "1.0, 'AUTHORITATIVE_PLAN_SOURCE', gen_random_uuid(), now(), 1)"
        )
    )
    session.execute(
        text(
            "INSERT INTO belge_ozeti (kaynak_isleme_id, uretici, uretici_surumu, "
            "alanlar, uuid, olusturulma_zamani, olusturan_kullanici_id) VALUES "
            "(1, 'PARSER', '2.0', CAST(:alanlar AS jsonb), gen_random_uuid(), now(), 1)"
        ),
        {"alanlar": json.dumps(ozet)},
    )
    session.flush()


def _taksit_ekle(
    session: Session,
    sira: int,
    tarih: str,
    brut: str,
    *,
    anapara: str | None = "1000.00",
    faiz: str | None = "500.00",
) -> None:
    bilesenler: dict[str, str] = {}
    if anapara is not None:
        bilesenler["ANAPARA"] = anapara
    if faiz is not None:
        bilesenler["FAIZ"] = faiz
    session.execute(
        text(
            "INSERT INTO kaynak_kayit (kaynak_isleme_id, belge_siniflandirma_id, "
            "sira_no, sayfa_no, metin_kaynagi, ham_metin, ham_alanlar, tutar, "
            "para_birimi, islem_tarihi, kayit_turu, uuid, olusturulma_zamani, "
            "olusturan_kullanici_id) VALUES (1, 1, :sira, 1, 'METIN_KATMANI', 'satir', "
            "CAST(:alanlar AS jsonb), :brut, 'TRY', CAST(:tarih AS date), "
            "'KREDI_PLAN_TAKSITI', gen_random_uuid(), now(), 1)"
        ),
        {
            "sira": sira,
            "brut": Decimal(brut),
            "tarih": tarih,
            "alanlar": json.dumps(
                {"taksit_sirasi": sira, "toplam_taksit": 24, "bilesenler": bilesenler}
            ),
        },
    )
    session.flush()


def _projele(session: Session) -> object:
    UrunProjeksiyonu(sistem_kullanici_id=1).projele(session)
    session.flush()
    rapor = KrediProjeksiyonu(sistem_kullanici_id=1).projele(session)
    session.flush()
    return rapor


class TestKrediProjeksiyonu:
    def test_sozlesme_ve_plan_uretilir(self, oturum: Session) -> None:
        _kanit_zinciri(oturum, OZET)
        _taksit_ekle(oturum, 22, "2026-08-31", "1500.00")
        _projele(oturum)

        sozlesme = oturum.scalar(select(KrediSozlesmesi))
        assert sozlesme is not None
        assert sozlesme.kredi_tutari == Decimal("250000.00")
        assert sozlesme.toplam_taksit == 24
        assert kredi_sayaclari(oturum)["kredi_odeme_plani"] == 1

    def test_kalan_anapara_sonraki_taksitlerin_toplamidir(self, oturum: Session) -> None:
        """Kalan anapara belgede YAZMAZ; anapara paylarindan turetilir."""

        _kanit_zinciri(oturum, OZET)
        _taksit_ekle(oturum, 22, "2026-08-31", "1500.00", anapara="1000.00")
        _taksit_ekle(oturum, 23, "2026-09-30", "1500.00", anapara="1100.00")
        _taksit_ekle(oturum, 24, "2026-10-31", "1500.00", anapara="1200.00")
        _projele(oturum)

        taksitler = list(
            oturum.scalars(select(KrediPlanTaksiti).order_by(KrediPlanTaksiti.taksit_sirasi))
        )
        assert [t.kalan_anapara for t in taksitler] == [
            Decimal("2300.00"),  # 1100 + 1200
            Decimal("1200.00"),
            Decimal("0.00"),  # Invariant I-K3
        ]

    def test_kalan_anapara_monoton_azalir(self, oturum: Session) -> None:
        """Invariant I-K2."""

        _kanit_zinciri(oturum, OZET)
        for sira in (22, 23, 24):
            _taksit_ekle(oturum, sira, f"2026-{sira - 14:02d}-28", "1500.00")
        _projele(oturum)

        kalanlar = [
            t.kalan_anapara
            for t in oturum.scalars(
                select(KrediPlanTaksiti).order_by(KrediPlanTaksiti.taksit_sirasi)
            )
        ]
        assert kalanlar == sorted(kalanlar, reverse=True)

    def test_ayrismamis_bilesen_icin_satir_yazilmaz(self, oturum: Session) -> None:
        """Bulgu B-18 - 0 yazmak 'bilinmiyor' degil 'sifir tutar' demektir."""

        _kanit_zinciri(oturum, OZET)
        _taksit_ekle(oturum, 24, "2026-10-31", "1500.00", faiz=None)
        _projele(oturum)

        turler = {b.bilesen_turu for b in oturum.scalars(select(KrediTaksitiBileseni))}
        assert turler == {"ANAPARA"}

    def test_kredi_tutari_yoksa_sozlesme_uretilmez(self, oturum: Session) -> None:
        ozet = dict(OZET)
        ozet["kredi_tutari"] = None
        _kanit_zinciri(oturum, ozet)
        _taksit_ekle(oturum, 24, "2026-10-31", "1500.00")
        rapor = _projele(oturum)

        assert rapor.ozetsiz_belge == 1  # type: ignore[attr-defined]
        assert kredi_sayaclari(oturum)["kredi_sozlesmesi"] == 0

    def test_listelenen_taksit_toplamdan_az_olabilir(self, oturum: Session) -> None:
        """Elde bulunan plan KALAN plandir; bu bir eksiklik degildir (I-K4)."""

        _kanit_zinciri(oturum, OZET)
        _taksit_ekle(oturum, 24, "2026-10-31", "1500.00")
        _projele(oturum)

        assert kredi_sayaclari(oturum)["kredi_plan_taksiti"] == 1
        sozlesme = oturum.scalar(select(KrediSozlesmesi))
        assert sozlesme is not None
        assert sozlesme.toplam_taksit == 24

    def test_idempotenttir(self, oturum: Session) -> None:
        _kanit_zinciri(oturum, OZET)
        _taksit_ekle(oturum, 24, "2026-10-31", "1500.00")
        _projele(oturum)
        onceki = kredi_sayaclari(oturum)

        rapor = _projele(oturum)

        assert rapor.toplam_uretilen() == 0  # type: ignore[attr-defined]
        assert rapor.zaten_var == 1  # type: ignore[attr-defined]
        assert kredi_sayaclari(oturum) == onceki
