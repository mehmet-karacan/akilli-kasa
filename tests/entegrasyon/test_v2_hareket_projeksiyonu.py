"""Urun ve hareket projeksiyonu testleri (gecis plani G5 ikinci asama).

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
from akilli_kasa.v2.hareket import Islem, IslemAyagi, IslemKaynagi
from akilli_kasa.v2.ice_aktarma.hareket_projeksiyonu import (
    SATIR_TURU_OLAY,
    HareketProjeksiyonu,
    hareket_sayaclari,
)
from akilli_kasa.v2.ice_aktarma.urun_projeksiyonu import (
    UrunProjeksiyonu,
    dosya_urun_haritasi,
    urun_sayaclari,
)
from akilli_kasa.v2.kurum_urun import FinansalUrun, Kurum
from akilli_kasa.v2.oturum import v2_engine_olustur
from akilli_kasa.v2.temel import Base


@pytest.fixture(scope="module")
def engine(v2_test_url: str) -> Iterator[Engine]:
    motor = v2_engine_olustur(v2_test_url)
    yield motor
    motor.dispose()


@pytest.fixture
def oturum(engine: Engine) -> Iterator[Session]:
    ad = f"v2_hrk_{uuid.uuid4().hex[:12]}"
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


def _kanit_zinciri(
    session: Session,
    *,
    dosya_id: int,
    isleme_id: int,
    profil: str = "HalkbankKartEkstresiPdfParserV2",
    surum: str = "2.1",
    aile: str = "KART_EKSTRESI_PDF",
    politika: str = "AUTHORITATIVE_STATEMENT_SOURCE",
    durum: str = "TAMAMLANDI",
    referanslar: list[dict[str, object]] | None = None,
    kurum_kodu: str | None = None,
) -> None:
    """Bir dosya icin kaynak kanit zincirinin ust katlarini kur."""

    session.execute(
        text(
            "INSERT INTO kaynak_dosya (id, sha256, manifest_yol_hmac, boyut_bayt, "
            "uzanti, gorunen_ad, orijinal_ad_sifreli, saklanan_yol_sifreli, "
            "ilk_gorulme_zamani, uuid, olusturulma_zamani, olusturan_kullanici_id) "
            "OVERRIDING SYSTEM VALUE VALUES (:dosya, repeat(:s,64), repeat(:h,64), "
            "100, '.pdf', :ad, '\\x00', '\\x00', now(), gen_random_uuid(), now(), 1)"
        ),
        {
            "dosya": dosya_id,
            "s": str(dosya_id),
            "h": str(dosya_id),
            "ad": f"Kart Ekstresi Pdf [{dosya_id:08d}]",
        },
    )
    session.execute(
        text(
            "INSERT INTO kaynak_isleme (id, kaynak_dosya_id, isleyici_adi, "
            "isleyici_surumu, deneme_no, calistirici_turu, durum, baslama_zamani, "
            "bitis_zamani, uretilen_kayit_sayisi, ozet_hash, uuid, olusturulma_zamani, "
            "olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES (:isleme, :dosya, "
            ":profil, :surum, 1, 'TOPLU', :durum, now(), now(), 1, repeat('c',64), "
            "gen_random_uuid(), now(), 1)"
        ),
        {
            "isleme": isleme_id,
            "dosya": dosya_id,
            "profil": profil,
            "surum": surum,
            "durum": durum,
        },
    )
    session.execute(
        text(
            "INSERT INTO belge_siniflandirma (id, kaynak_isleme_id, belge_ailesi, "
            "dedektor_adi, dedektor_surumu, guven_skoru, ice_aktarma_politikasi, uuid, "
            "olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM VALUE "
            "VALUES (:isleme, :isleme, :aile, 'BelgeAilesiDedektoruV1', '1.0', 1.0, "
            ":politika, gen_random_uuid(), now(), 1)"
        ),
        {"isleme": isleme_id, "aile": aile, "politika": politika},
    )
    if referanslar is not None:
        session.execute(
            text(
                "INSERT INTO belge_ozeti (kaynak_isleme_id, uretici, uretici_surumu, "
                "alanlar, uuid, olusturulma_zamani, olusturan_kullanici_id) VALUES "
                "(:isleme, 'PLATFORM', '1.5', CAST(:alanlar AS jsonb), "
                "gen_random_uuid(), now(), 1)"
            ),
            {
                "isleme": isleme_id,
                "alanlar": json.dumps({"urun_referanslari": referanslar, "kurum_kodu": kurum_kodu}),
            },
        )
    session.flush()


def _hareket_ekle(
    session: Session,
    *,
    isleme_id: int,
    sira: int,
    tutar: str | None,
    yon: str = "-",
    kayit_turu: str = "KART_EKSTRESI_SATIRI",
    satir_turu: str | None = None,
) -> None:
    session.execute(
        text(
            "INSERT INTO kaynak_kayit (kaynak_isleme_id, belge_siniflandirma_id, "
            "sira_no, sayfa_no, metin_kaynagi, ham_metin, ham_alanlar, tutar, "
            "para_birimi, islem_tarihi, kayit_turu, aciklama, uuid, olusturulma_zamani, "
            "olusturan_kullanici_id) VALUES (:isleme, :isleme, :sira, 1, "
            "'METIN_KATMANI', 'ornek satir', CAST(:alanlar AS jsonb), :tutar, "
            ":pb, DATE '2026-02-03', :tur, 'ornek', gen_random_uuid(), now(), 1)"
        ),
        {
            "isleme": isleme_id,
            "sira": sira,
            "tutar": None if tutar is None else Decimal(tutar),
            "pb": None if tutar is None else "TRY",
            "tur": kayit_turu,
            "alanlar": json.dumps({"yon": yon, "satir_turu": satir_turu}),
        },
    )
    session.flush()


def _projele(session: Session) -> tuple[object, object]:
    urun = UrunProjeksiyonu(sistem_kullanici_id=1).projele(session)
    session.flush()
    hareket = HareketProjeksiyonu(sistem_kullanici_id=1).projele(session)
    session.flush()
    return urun, hareket


class TestUrunProjeksiyonu:
    def test_kurum_parser_profilinden_cozulur(self, oturum: Session) -> None:
        """Kurum `gorunen_ad`dan cikarilamaz; profil kanitindan gelir."""

        _kanit_zinciri(oturum, dosya_id=1, isleme_id=1)
        UrunProjeksiyonu(sistem_kullanici_id=1).projele(oturum)
        oturum.flush()

        kurum = oturum.scalar(select(Kurum))
        assert kurum is not None
        assert kurum.kurum_kodu == "HALKBANK"

    def test_kurum_bildirmeyen_profil_tahmin_uretmez(self, oturum: Session) -> None:
        _kanit_zinciri(
            oturum,
            dosya_id=1,
            isleme_id=1,
            profil="KisiBorcuGorselParserV1",
            aile="KART_EKSTRESI_PDF",
        )
        UrunProjeksiyonu(sistem_kullanici_id=1).projele(oturum)
        oturum.flush()

        kurum = oturum.scalar(select(Kurum))
        assert kurum is not None
        assert kurum.kurum_kodu == "BILINMEYEN"

    def test_urun_uretmeyen_aile_atlanir(self, oturum: Session) -> None:
        _kanit_zinciri(oturum, dosya_id=1, isleme_id=1, aile="BORDRO_PDF")
        rapor = UrunProjeksiyonu(sistem_kullanici_id=1).projele(oturum)
        oturum.flush()

        assert rapor.urunsuz_dosya == 1
        assert urun_sayaclari(oturum)["finansal_urun"] == 0

    def test_idempotenttir(self, oturum: Session) -> None:
        _kanit_zinciri(oturum, dosya_id=1, isleme_id=1)
        projeksiyon = UrunProjeksiyonu(sistem_kullanici_id=1)
        projeksiyon.projele(oturum)
        oturum.flush()
        onceki = urun_sayaclari(oturum)

        rapor = projeksiyon.projele(oturum)
        oturum.flush()

        assert rapor.toplam_uretilen() == 0
        assert urun_sayaclari(oturum) == onceki

    def test_dosya_urun_haritasi_dosyayi_urune_baglar(self, oturum: Session) -> None:
        _kanit_zinciri(oturum, dosya_id=1, isleme_id=1)
        UrunProjeksiyonu(sistem_kullanici_id=1).projele(oturum)
        oturum.flush()

        harita = dosya_urun_haritasi(oturum)
        urun = oturum.scalar(select(FinansalUrun))
        assert urun is not None
        assert harita == {1: urun.id}


class TestHareketProjeksiyonu:
    def test_her_islem_kanit_tasir(self, oturum: Session) -> None:
        """Karar K-04 - Kanitsiz finansal kayit URETILEMEZ (G7.6)."""

        _kanit_zinciri(oturum, dosya_id=1, isleme_id=1)
        _hareket_ekle(oturum, isleme_id=1, sira=1, tutar="1250.00")
        _projele(oturum)

        islem = oturum.scalar(select(Islem))
        assert islem is not None
        kanit = oturum.scalar(select(IslemKaynagi).where(IslemKaynagi.islem_id == islem.id))
        assert kanit is not None
        assert kanit.kaynak_kayit_id is not None

    def test_ayak_tutari_her_zaman_pozitiftir(self, oturum: Session) -> None:
        """Karar K-05 - Ekonomik yon `yon` kolonundadir, isarette degil."""

        _kanit_zinciri(oturum, dosya_id=1, isleme_id=1)
        _hareket_ekle(oturum, isleme_id=1, sira=1, tutar="-450.00", yon="-")
        _projele(oturum)

        ayak = oturum.scalar(select(IslemAyagi))
        assert ayak is not None
        assert ayak.tutar == Decimal("450.00")
        assert ayak.yon == "-"

    def test_sifir_tutarli_satir_islem_uretmez(self, oturum: Session) -> None:
        """Sifir tutar sema tarafindan da reddedilir; sessizce gecilmez."""

        _kanit_zinciri(oturum, dosya_id=1, isleme_id=1)
        _hareket_ekle(oturum, isleme_id=1, sira=1, tutar="0.00")
        _, hareket = _projele(oturum)

        assert hareket.tutarsiz_kayit == 1  # type: ignore[attr-defined]
        assert hareket_sayaclari(oturum)["islem"] == 0

    def test_tutarsiz_satir_islem_uretmez(self, oturum: Session) -> None:
        _kanit_zinciri(oturum, dosya_id=1, isleme_id=1)
        _hareket_ekle(oturum, isleme_id=1, sira=1, tutar=None)
        _, hareket = _projele(oturum)

        assert hareket.tutarsiz_kayit == 1  # type: ignore[attr-defined]
        assert hareket_sayaclari(oturum)["islem"] == 0

    def test_finans_disi_politika_islem_uretmez(self, oturum: Session) -> None:
        """Import sozlesmesi 2.2 - Finans disi belge canonical akisa girmez."""

        _kanit_zinciri(
            oturum,
            dosya_id=1,
            isleme_id=1,
            politika="RECONCILIATION_SNAPSHOT_ONLY",
        )
        _hareket_ekle(oturum, isleme_id=1, sira=1, tutar="1250.00")
        _projele(oturum)

        assert hareket_sayaclari(oturum)["islem"] == 0

    def test_hicbir_satir_turu_transfer_uretmez(self) -> None:
        """Invariant I-C2 - Transferin hem '+' hem '-' ayagi olmali.

        Tek belgeden uretilen islem tek ayaklidir; TRANSFER etiketi
        dogrudan invariant ihlalidir. Yukseltme mutabakat motorunun isi.
        """

        assert "TRANSFER" not in SATIR_TURU_OLAY.values()

    def test_yalnizca_guncel_isleme_projelenir(self, oturum: Session) -> None:
        """Parser surumu yukseldiginde eski satirlar TEKRAR projelenmez.

        Kanit zinciri APPEND_ONLY'dir: hatali surumun satirlari yerinde
        kalir. Filtre olmazsa ayni hareket iki kez islem uretir.
        """

        _kanit_zinciri(oturum, dosya_id=1, isleme_id=1, surum="2.0")
        _hareket_ekle(oturum, isleme_id=1, sira=1, tutar="0.01")
        # Ayni dosyanin duzeltilmis surumu.
        oturum.execute(
            text(
                "INSERT INTO kaynak_isleme (id, kaynak_dosya_id, isleyici_adi, "
                "isleyici_surumu, deneme_no, calistirici_turu, durum, baslama_zamani, "
                "bitis_zamani, uretilen_kayit_sayisi, ozet_hash, uuid, "
                "olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM VALUE "
                "VALUES (2, 1, 'HalkbankKartEkstresiPdfParserV2', '2.1', 1, 'TOPLU', "
                "'TAMAMLANDI', now(), now(), 1, repeat('d',64), gen_random_uuid(), "
                "now(), 1)"
            )
        )
        oturum.execute(
            text(
                "INSERT INTO belge_siniflandirma (id, kaynak_isleme_id, belge_ailesi, "
                "dedektor_adi, dedektor_surumu, guven_skoru, ice_aktarma_politikasi, "
                "uuid, olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM "
                "VALUE VALUES (2, 2, 'KART_EKSTRESI_PDF', 'BelgeAilesiDedektoruV1', "
                "'1.0', 1.0, 'AUTHORITATIVE_STATEMENT_SOURCE', gen_random_uuid(), now(), 1)"
            )
        )
        oturum.flush()
        _hareket_ekle(oturum, isleme_id=2, sira=1, tutar="1250.00")
        _projele(oturum)

        ayaklar = list(oturum.scalars(select(IslemAyagi)))
        assert len(ayaklar) == 1
        assert ayaklar[0].tutar == Decimal("1250.00")

    def test_idempotenttir(self, oturum: Session) -> None:
        _kanit_zinciri(oturum, dosya_id=1, isleme_id=1)
        _hareket_ekle(oturum, isleme_id=1, sira=1, tutar="1250.00")
        _projele(oturum)
        onceki = hareket_sayaclari(oturum)

        _, hareket = _projele(oturum)

        assert hareket.toplam_uretilen() == 0  # type: ignore[attr-defined]
        assert hareket.zaten_var == 1  # type: ignore[attr-defined]
        assert hareket_sayaclari(oturum) == onceki


def _referans(turu: str, sonu: str, hmac_ozeti: str) -> dict[str, object]:
    """Tek bir maskeli referans kaniti uret."""

    return {
        "referans_turu": turu,
        "referans_sonu": sonu,
        "referans_hmac": hmac_ozeti * 64 if len(hmac_ozeti) == 1 else hmac_ozeti,
        "hmac_anahtar_surumu": 1,
        "kaynak_sistemi": "TestParser",
    }


class TestUrunBirlestirme:
    """Urun kimligi DOSYADAN DEGIL, MASKELI REFERANSTAN gelir.

    Ayni kartin bes aylik ekstresi tek bir urundur; dosya basina urun
    uretilirse donemler birbirine baglanamaz ve mutabakat imkansizlasir.
    """

    def test_ayni_referansli_iki_dosya_tek_urun_uretir(self, oturum: Session) -> None:
        kart = [_referans("KART_SONU", "7373", "a")]
        _kanit_zinciri(oturum, dosya_id=1, isleme_id=1, referanslar=kart)
        _kanit_zinciri(oturum, dosya_id=2, isleme_id=2, referanslar=kart)
        UrunProjeksiyonu(sistem_kullanici_id=1).projele(oturum)
        oturum.flush()

        assert urun_sayaclari(oturum)["finansal_urun"] == 1
        harita = dosya_urun_haritasi(oturum)
        assert harita[1] == harita[2]

    def test_farkli_referans_ayri_urun_uretir(self, oturum: Session) -> None:
        _kanit_zinciri(
            oturum, dosya_id=1, isleme_id=1, referanslar=[_referans("KART_SONU", "7373", "a")]
        )
        _kanit_zinciri(
            oturum, dosya_id=2, isleme_id=2, referanslar=[_referans("KART_SONU", "1919", "b")]
        )
        UrunProjeksiyonu(sistem_kullanici_id=1).projele(oturum)
        oturum.flush()

        assert urun_sayaclari(oturum)["finansal_urun"] == 2

    def test_ek_kart_ayri_urun_uretmez(self, oturum: Session) -> None:
        """Ek kart ayni hesabin altindaki baska bir karttir, ayri urun DEGIL."""

        _kanit_zinciri(
            oturum,
            dosya_id=1,
            isleme_id=1,
            referanslar=[
                _referans("KART_SONU", "7141", "a"),
                _referans("KART_SONU", "0166", "b"),
            ],
        )
        UrunProjeksiyonu(sistem_kullanici_id=1).projele(oturum)
        oturum.flush()

        assert urun_sayaclari(oturum)["finansal_urun"] == 1
        assert urun_sayaclari(oturum)["finansal_urun_referansi"] == 1

    def test_hesap_iki_referans_bicimiyle_birlesir(self, oturum: Session) -> None:
        """Bir belge hesap numarasini, digeri IBAN'i yazar; ikisi ayni hesaptir."""

        hesap = _referans("HESAP_SONU", "0964", "a")
        iban = _referans("IBAN_SONU", "0964", "b")
        _kanit_zinciri(
            oturum,
            dosya_id=1,
            isleme_id=1,
            aile="BANKA_HESAP_EKSTRESI_PDF",
            profil="HalkbankHesapEkstresiPdfParserV2",
            referanslar=[hesap],
        )
        _kanit_zinciri(
            oturum,
            dosya_id=2,
            isleme_id=2,
            aile="BANKA_HESAP_DURUM_GORUNTUSU",
            profil="HesapDurumGorselParserV1",
            referanslar=[iban, hesap],
        )
        UrunProjeksiyonu(sistem_kullanici_id=1).projele(oturum)
        oturum.flush()

        assert urun_sayaclari(oturum)["finansal_urun"] == 1
        # Iki bicim de urune baglanir; boylece hangi bicimi yazan belge
        # gelirse gelsin ayni urune cozulur.
        assert urun_sayaclari(oturum)["finansal_urun_referansi"] == 2
        harita = dosya_urun_haritasi(oturum)
        assert harita[1] == harita[2]

    def test_kurum_bilinmeyenden_yukseltilir(self, oturum: Session) -> None:
        """Sonuc, belgelerin islenme SIRASINA bagli olmamalidir."""

        kart = [_referans("KART_SONU", "7373", "a")]
        _kanit_zinciri(
            oturum,
            dosya_id=1,
            isleme_id=1,
            profil="KisiBorcuGorselParserV1",
            referanslar=kart,
        )
        _kanit_zinciri(
            oturum,
            dosya_id=2,
            isleme_id=2,
            profil="HalkbankKartEkstresiPdfParserV2",
            referanslar=kart,
        )
        UrunProjeksiyonu(sistem_kullanici_id=1).projele(oturum)
        oturum.flush()

        urun = oturum.scalar(select(FinansalUrun))
        assert urun is not None
        kurum = oturum.get(Kurum, urun.kurum_id)
        assert kurum is not None
        assert kurum.kurum_kodu == "HALKBANK"

    def test_bilinen_kurum_bilinmeyene_dusurulmez(self, oturum: Session) -> None:
        kart = [_referans("KART_SONU", "7373", "a")]
        _kanit_zinciri(
            oturum,
            dosya_id=1,
            isleme_id=1,
            profil="HalkbankKartEkstresiPdfParserV2",
            referanslar=kart,
        )
        _kanit_zinciri(
            oturum,
            dosya_id=2,
            isleme_id=2,
            profil="KisiBorcuGorselParserV1",
            referanslar=kart,
        )
        UrunProjeksiyonu(sistem_kullanici_id=1).projele(oturum)
        oturum.flush()

        urun = oturum.scalar(select(FinansalUrun))
        assert urun is not None
        kurum = oturum.get(Kurum, urun.kurum_id)
        assert kurum is not None
        assert kurum.kurum_kodu == "HALKBANK"
