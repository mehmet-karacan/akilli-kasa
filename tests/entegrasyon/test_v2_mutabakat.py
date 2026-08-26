"""Mutabakat aday uretimi testleri (gecis plani G5, risk R-05).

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
from akilli_kasa.v2.hareket import MutabakatAdayi
from akilli_kasa.v2.ice_aktarma.mutabakat import (
    BELIRSIZ_SKOR,
    TEKIL_SKOR,
    MutabakatMotoru,
    mutabakat_sayaclari,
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
    ad = f"v2_mut_{uuid.uuid4().hex[:12]}"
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


def _belge(
    session: Session,
    *,
    dosya_id: int,
    aile: str,
    profil: str,
    referans_sonu: str,
    referans_turu: str,
    hmac_harfi: str,
) -> None:
    """Bir belgenin kanit zincirini ve urun referansini kur."""

    session.execute(
        text(
            "INSERT INTO kaynak_dosya (id, sha256, manifest_yol_hmac, boyut_bayt, "
            "uzanti, gorunen_ad, orijinal_ad_sifreli, saklanan_yol_sifreli, "
            "ilk_gorulme_zamani, uuid, olusturulma_zamani, olusturan_kullanici_id) "
            "OVERRIDING SYSTEM VALUE VALUES (:d, repeat(:s,64), repeat(:s,64), 100, "
            "'.pdf', :ad, '\\x00', '\\x00', now(), gen_random_uuid(), now(), 1)"
        ),
        {"d": dosya_id, "s": str(dosya_id), "ad": f"{aile} [{dosya_id:08d}]"},
    )
    session.execute(
        text(
            "INSERT INTO kaynak_isleme (id, kaynak_dosya_id, isleyici_adi, "
            "isleyici_surumu, deneme_no, calistirici_turu, durum, baslama_zamani, "
            "bitis_zamani, uretilen_kayit_sayisi, ozet_hash, uuid, olusturulma_zamani, "
            "olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES (:d, :d, :p, "
            "'2.0', 1, 'TOPLU', 'TAMAMLANDI', now(), now(), 1, repeat('c',64), "
            "gen_random_uuid(), now(), 1)"
        ),
        {"d": dosya_id, "p": profil},
    )
    session.execute(
        text(
            "INSERT INTO belge_siniflandirma (id, kaynak_isleme_id, belge_ailesi, "
            "dedektor_adi, dedektor_surumu, guven_skoru, ice_aktarma_politikasi, uuid, "
            "olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM VALUE "
            "VALUES (:d, :d, :a, 'BelgeAilesiDedektoruV1', '1.0', 1.0, "
            "'AUTHORITATIVE_STATEMENT_SOURCE', gen_random_uuid(), now(), 1)"
        ),
        {"d": dosya_id, "a": aile},
    )
    session.execute(
        text(
            "INSERT INTO belge_ozeti (kaynak_isleme_id, uretici, uretici_surumu, "
            "alanlar, uuid, olusturulma_zamani, olusturan_kullanici_id) VALUES "
            "(:d, 'PLATFORM', '1.5', CAST(:alanlar AS jsonb), gen_random_uuid(), "
            "now(), 1)"
        ),
        {
            "d": dosya_id,
            "alanlar": json.dumps(
                {
                    "urun_referanslari": [
                        {
                            "referans_turu": referans_turu,
                            "referans_sonu": referans_sonu,
                            "referans_hmac": hmac_harfi * 64,
                            "hmac_anahtar_surumu": 1,
                            "kaynak_sistemi": profil,
                        }
                    ],
                    "kurum_kodu": "HALKBANK",
                }
            ),
        },
    )
    session.flush()


def _satir(
    session: Session,
    *,
    dosya_id: int,
    sira: int,
    tarih: str,
    tutar: str,
    yon: str,
    kayit_turu: str,
) -> None:
    session.execute(
        text(
            "INSERT INTO kaynak_kayit (kaynak_isleme_id, belge_siniflandirma_id, "
            "sira_no, sayfa_no, metin_kaynagi, ham_metin, ham_alanlar, tutar, "
            "para_birimi, islem_tarihi, kayit_turu, uuid, olusturulma_zamani, "
            "olusturan_kullanici_id) VALUES (:d, :d, :sira, 1, 'METIN_KATMANI', "
            "'satir', CAST(:alanlar AS jsonb), :tutar, 'TRY', CAST(:tarih AS date), "
            ":tur, gen_random_uuid(), now(), 1)"
        ),
        {
            "d": dosya_id,
            "sira": sira,
            "tutar": Decimal(tutar),
            "tarih": tarih,
            "tur": kayit_turu,
            "alanlar": json.dumps({"yon": yon}),
        },
    )
    session.flush()


def _kart_odemesi_kurulumu(session: Session, *, kart_tarihi: str = "2026-03-01") -> None:
    """Hesaptan cikis ve kartta alacak: bir kart odemesinin iki ayagi."""

    _belge(
        session,
        dosya_id=1,
        aile="BANKA_HESAP_EKSTRESI_PDF",
        profil="HalkbankHesapEkstresiPdfParserV2",
        referans_sonu="0964",
        referans_turu="HESAP_SONU",
        hmac_harfi="a",
    )
    _belge(
        session,
        dosya_id=2,
        aile="KART_EKSTRESI_PDF",
        profil="HalkbankKartEkstresiPdfParserV2",
        referans_sonu="7373",
        referans_turu="KART_SONU",
        hmac_harfi="b",
    )
    _satir(
        session,
        dosya_id=1,
        sira=1,
        tarih="2026-03-01",
        tutar="2970.00",
        yon="-",
        kayit_turu="HESAP_HAREKETI",
    )
    _satir(
        session,
        dosya_id=2,
        sira=1,
        tarih=kart_tarihi,
        tutar="2970.00",
        yon="+",
        kayit_turu="KART_EKSTRESI_SATIRI",
    )


def _uret(session: Session) -> object:
    UrunProjeksiyonu(sistem_kullanici_id=1).projele(session)
    session.flush()
    rapor = MutabakatMotoru(sistem_kullanici_id=1).adaylari_uret(session)
    session.flush()
    return rapor


class TestKartOdemesiAdaylari:
    def test_iki_ayak_eslesir(self, oturum: Session) -> None:
        _kart_odemesi_kurulumu(oturum)
        _uret(oturum)

        aday = oturum.scalar(select(MutabakatAdayi))
        assert aday is not None
        assert aday.aday_turu == "KART_ODEMESI"
        assert aday.skor == TEKIL_SKOR

    def test_hicbir_aday_otomatik_onaylanmaz(self, oturum: Session) -> None:
        """Risk R-05 - Esik, gercek dagilim olculmeden secilemez."""

        _kart_odemesi_kurulumu(oturum)
        _uret(oturum)

        durumlar = {a.durum for a in oturum.scalars(select(MutabakatAdayi))}
        assert durumlar == {"ACIK"}

    def test_tolerans_icindeki_gun_farki_eslesir(self, oturum: Session) -> None:
        """Odeme karta bir sonraki is gunu yansiyabilir."""

        _kart_odemesi_kurulumu(oturum, kart_tarihi="2026-03-03")
        _uret(oturum)

        aday = oturum.scalar(select(MutabakatAdayi))
        assert aday is not None
        # Gun farki varsa skor belirsizligi bildirir.
        assert aday.skor == BELIRSIZ_SKOR

    def test_tolerans_disindaki_gun_farki_eslesmez(self, oturum: Session) -> None:
        _kart_odemesi_kurulumu(oturum, kart_tarihi="2026-03-20")
        _uret(oturum)

        assert mutabakat_sayaclari(oturum)["mutabakat_adayi"] == 0

    def test_farkli_tutar_eslesmez(self, oturum: Session) -> None:
        _kart_odemesi_kurulumu(oturum)
        oturum.execute(text("UPDATE kaynak_kayit SET tutar = 3000.00 WHERE kaynak_isleme_id = 2"))
        oturum.flush()
        _uret(oturum)

        assert mutabakat_sayaclari(oturum)["mutabakat_adayi"] == 0

    def test_bir_kart_satiri_iki_kez_eslesmez(self, oturum: Session) -> None:
        """Bir alacak yalniz BIR cikisi kapatabilir."""

        _kart_odemesi_kurulumu(oturum)
        _satir(
            oturum,
            dosya_id=1,
            sira=2,
            tarih="2026-03-01",
            tutar="2970.00",
            yon="-",
            kayit_turu="HESAP_HAREKETI",
        )
        _uret(oturum)

        assert mutabakat_sayaclari(oturum)["mutabakat_adayi"] == 1

    def test_idempotenttir(self, oturum: Session) -> None:
        _kart_odemesi_kurulumu(oturum)
        _uret(oturum)
        onceki = mutabakat_sayaclari(oturum)

        rapor = _uret(oturum)

        assert rapor.toplam_uretilen() == 0  # type: ignore[attr-defined]
        assert rapor.zaten_var == 1  # type: ignore[attr-defined]
        assert mutabakat_sayaclari(oturum) == onceki


class TestDonemIciAdaylari:
    def test_ayni_harcama_ekstrede_tekrar_gorunurse_eslesir(self, oturum: Session) -> None:
        """Eslesmezse ayni harcama canonical katmanda IKI KEZ sayilir."""

        _belge(
            oturum,
            dosya_id=1,
            aile="KART_DONEM_ICI_HAREKETLER_PDF",
            profil="IsbankKartDonemIciPdfParserV2",
            referans_sonu="7141",
            referans_turu="KART_SONU",
            hmac_harfi="a",
        )
        _belge(
            oturum,
            dosya_id=2,
            aile="KART_EKSTRESI_PDF",
            profil="IsbankKartEkstresiPdfParserV2",
            referans_sonu="7141",
            referans_turu="KART_SONU",
            hmac_harfi="a",
        )
        for dosya_id in (1, 2):
            _satir(
                oturum,
                dosya_id=dosya_id,
                sira=1,
                tarih="2026-07-20",
                tutar="41.00",
                yon="-",
                kayit_turu="KART_EKSTRESI_SATIRI",
            )
        _uret(oturum)

        aday = oturum.scalar(select(MutabakatAdayi))
        assert aday is not None
        assert aday.aday_turu == "DONEM_ICI_EKSTRE"
        assert aday.skor == TEKIL_SKOR

    def test_ayni_gun_ayni_tutarli_coklu_satir_belirsiz_isaretlenir(self, oturum: Session) -> None:
        """Ayni gun iki kez toplu tasima gecisi GERCEKTEN olur."""

        _belge(
            oturum,
            dosya_id=1,
            aile="KART_DONEM_ICI_HAREKETLER_PDF",
            profil="IsbankKartDonemIciPdfParserV2",
            referans_sonu="7141",
            referans_turu="KART_SONU",
            hmac_harfi="a",
        )
        _belge(
            oturum,
            dosya_id=2,
            aile="KART_EKSTRESI_PDF",
            profil="IsbankKartEkstresiPdfParserV2",
            referans_sonu="7141",
            referans_turu="KART_SONU",
            hmac_harfi="a",
        )
        for dosya_id in (1, 2):
            for sira in (1, 2):
                _satir(
                    oturum,
                    dosya_id=dosya_id,
                    sira=sira,
                    tarih="2026-07-20",
                    tutar="41.00",
                    yon="-",
                    kayit_turu="KART_EKSTRESI_SATIRI",
                )
        _uret(oturum)

        adaylar = list(oturum.scalars(select(MutabakatAdayi)))
        assert len(adaylar) == 2
        assert {a.skor for a in adaylar} == {BELIRSIZ_SKOR}

    def test_kapsam_sifir_adayin_nedenini_soyler(self, oturum: Session) -> None:
        """Olcumsuz bir sifir yaniltir."""

        rapor = _uret(oturum)
        assert rapor.kapsam["DONEM_ICI_EKSTRE"] == (0, 0, 0)  # type: ignore[attr-defined]


class TestEskimisAdaylar:
    """Parser surumu ilerledigi zaman aday sayisi IKIYE KATLANMAMALI."""

    def test_eskimis_kaynak_kaydinin_adayi_kapatilir(self, oturum: Session) -> None:
        _kart_odemesi_kurulumu(oturum)
        _uret(oturum)
        assert mutabakat_sayaclari(oturum)["mutabakat_adayi"] == 1

        # Ayni dosyanin duzeltilmis surumu: yeni isleme, yeni satirlar.
        oturum.execute(
            text(
                "INSERT INTO kaynak_isleme (id, kaynak_dosya_id, isleyici_adi, "
                "isleyici_surumu, deneme_no, calistirici_turu, durum, baslama_zamani, "
                "bitis_zamani, uretilen_kayit_sayisi, ozet_hash, uuid, "
                "olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM VALUE "
                "VALUES (99, 1, 'HalkbankHesapEkstresiPdfParserV2', '9.9', 1, 'TOPLU', "
                "'TAMAMLANDI', now(), now(), 1, repeat('e',64), gen_random_uuid(), "
                "now(), 1)"
            )
        )
        oturum.flush()
        rapor = _uret(oturum)

        assert rapor.kapatilan_eskimis == 1  # type: ignore[attr-defined]
        aday = oturum.scalar(select(MutabakatAdayi))
        assert aday is not None
        assert aday.durum == "REDDEDILDI"
        # Red gerekcesi, eslesmenin yanlisligi DEGIL kanitin eskimesidir.
        assert aday.gerekce is not None
        assert "KANITI ESKIDIGI" in aday.gerekce


class TestBordroBankaAdaylari:
    """Bordro bir ODEME KANITI DEGILDIR.

    Bordro "su kadar odenecek" der; paranin gercekten yattigini yalnizca
    hesap ekstresi gosterir. Iki kanit eslestirilene kadar bordro bir
    BEKLENTI, banka girisi ise kaynagi bilinmeyen bir gelirdir.
    """

    def _bordro_kur(self, oturum: Session, net: str, yil: int, ay: int) -> None:
        oturum.execute(
            text(
                "INSERT INTO kurum (id, kurum_kodu, kurum_turu, durum, kisa_ad, versiyon_no, "
                "uuid, olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM VALUE "
                "VALUES (9, 'ISVEREN', 'ISVEREN', 'AKTIF', 'Isveren', 1, gen_random_uuid(), "
                "now(), 1) ON CONFLICT DO NOTHING"
            )
        )
        oturum.execute(
            text(
                "INSERT INTO kisi (id, ad, soyad, versiyon_no, uuid, olusturulma_zamani, "
                "olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES (1, 'Mehmet', "
                "'Karacan', 1, gen_random_uuid(), now(), 1) ON CONFLICT DO NOTHING"
            )
        )
        oturum.execute(
            text(
                "INSERT INTO personel (id, kisi_id, versiyon_no, uuid, olusturulma_zamani, "
                "olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES (1, 1, 1, "
                "gen_random_uuid(), now(), 1) ON CONFLICT DO NOTHING"
            )
        )
        oturum.execute(
            text(
                "INSERT INTO istihdam (id, personel_id, kurum_id, durum, baslangic_tarihi, "
                "versiyon_no, uuid, olusturulma_zamani, olusturan_kullanici_id) OVERRIDING "
                "SYSTEM VALUE VALUES (1, 1, 9, 'AKTIF', DATE '2022-11-14', 1, "
                "gen_random_uuid(), now(), 1) ON CONFLICT DO NOTHING"
            )
        )
        oturum.execute(
            text(
                "INSERT INTO bordro_kaydi (istihdam_id, kaynak_dosya_id, donem_yili, "
                "donem_ayi, brut_kazanc, net_odenen, para_birimi, uuid, "
                "olusturulma_zamani, olusturan_kullanici_id) VALUES (1, 1, :yil, :ay, "
                "CAST(:net AS numeric) * 2, CAST(:net AS numeric), 'TRY', "
                "gen_random_uuid(), now(), 1)"
            ),
            {"yil": yil, "ay": ay, "net": net},
        )
        # Bordronun KAYNAK KAYDI olmadan eslesme kurulamaz; kanit
        # zinciri iki tarafta da HAM SATIRA baglanir.
        oturum.execute(
            text(
                "INSERT INTO bordro_kalemi (bordro_kaydi_id, kaynak_kayit_id, sira_no, "
                "kalem_turu, kalem_adi, tutar, para_birimi, uuid, olusturulma_zamani, "
                "olusturan_kullanici_id) SELECT id, 2, 1, 'KAZANC', 'Aylik', "
                "CAST(:net AS numeric), 'TRY', gen_random_uuid(), now(), 1 "
                "FROM bordro_kaydi WHERE donem_yili = :yil AND donem_ayi = :ay"
            ),
            {"yil": yil, "ay": ay, "net": net},
        )
        oturum.flush()

    def test_ayni_tutarli_maas_girisi_eslesir(self, oturum: Session) -> None:
        _belge(
            oturum,
            dosya_id=1,
            aile="BANKA_HESAP_EKSTRESI_PDF",
            profil="HalkbankHesapEkstresiPdfParserV2",
            referans_sonu="0964",
            referans_turu="HESAP_SONU",
            hmac_harfi="a",
        )
        _satir(
            oturum,
            dosya_id=1,
            sira=1,
            tarih="2026-03-01",
            tutar="144740.00",
            yon="+",
            kayit_turu="HESAP_HAREKETI",
        )
        # Bordronun kaynak kaydi, banka satirindan AYRI bir kayittir.
        _satir(
            oturum,
            dosya_id=1,
            sira=2,
            tarih="2026-02-28",
            tutar="144740.00",
            yon="-",
            kayit_turu="BORDRO_KALEMI",
        )
        self._bordro_kur(oturum, "144740.00", 2026, 2)
        _uret(oturum)

        aday = oturum.scalar(
            select(MutabakatAdayi).where(MutabakatAdayi.aday_turu == "BORDRO_BANKA")
        )
        assert aday is not None
        assert aday.durum == "ACIK"

    def test_pencere_disindaki_giris_eslesmez(self, oturum: Session) -> None:
        """Maas donem sonuyla sonraki ayin ilk gunleri arasinda yatar."""

        _belge(
            oturum,
            dosya_id=1,
            aile="BANKA_HESAP_EKSTRESI_PDF",
            profil="HalkbankHesapEkstresiPdfParserV2",
            referans_sonu="0964",
            referans_turu="HESAP_SONU",
            hmac_harfi="a",
        )
        _satir(
            oturum,
            dosya_id=1,
            sira=1,
            tarih="2026-05-01",
            tutar="144740.00",
            yon="+",
            kayit_turu="HESAP_HAREKETI",
        )
        _satir(
            oturum,
            dosya_id=1,
            sira=2,
            tarih="2026-02-28",
            tutar="144740.00",
            yon="-",
            kayit_turu="BORDRO_KALEMI",
        )
        self._bordro_kur(oturum, "144740.00", 2026, 2)
        _uret(oturum)

        assert (
            oturum.scalar(select(MutabakatAdayi).where(MutabakatAdayi.aday_turu == "BORDRO_BANKA"))
            is None
        )

    def test_kapsam_ortusen_DONEM_sayisini_bildirir(self, oturum: Session) -> None:
        """Bordro bir DONEMDIR; ortusme gun cinsinden olculemez."""

        rapor = _uret(oturum)
        sol, sag, ortusen = rapor.kapsam["BORDRO_BANKA"]  # type: ignore[attr-defined]
        assert (sol, sag, ortusen) == (0, 0, 0)
