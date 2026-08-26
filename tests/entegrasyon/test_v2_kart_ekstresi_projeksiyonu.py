"""Kart atamasi ve kart ekstresi projeksiyonu testleri (dogrulama V-B2).

Testler izole gecici semada calisir; uretim veritabanina DOKUNMAZ.
"""

from __future__ import annotations

import json
import uuid as uuid_modulu
from collections.abc import Iterator
from decimal import Decimal

import pytest
from sqlalchemy import Connection, Engine, select, text
from sqlalchemy.orm import Session, sessionmaker

from akilli_kasa.v2 import metadata  # noqa: F401
from akilli_kasa.v2.ice_aktarma.kart_atamasi import (
    AtamaHatasi,
    KartAtamasi,
    kart_adaylari,
)
from akilli_kasa.v2.ice_aktarma.kart_ekstresi_projeksiyonu import (
    KartEkstresiProjeksiyonu,
    kart_ekstresi_sayaclari,
    satir_turunu_coz,
)
from akilli_kasa.v2.kart_kaniti import KartEkstresi, KartEkstresiSatiri
from akilli_kasa.v2.kimlik import DenetimOlayi, Kisi
from akilli_kasa.v2.oturum import v2_engine_olustur
from akilli_kasa.v2.temel import Base


@pytest.fixture(scope="module")
def engine(v2_test_url: str) -> Iterator[Engine]:
    motor = v2_engine_olustur(v2_test_url)
    yield motor
    motor.dispose()


@pytest.fixture
def oturum(engine: Engine) -> Iterator[Session]:
    ad = f"v2_ke_{uuid_modulu.uuid4().hex[:12]}"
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


OZET: dict[str, object] = {
    "hesap_kesim_tarihi": "28/02/2026",
    "son_odeme_tarihi": "10/03/2026",
    "onceki_kesim_tarihi": "30/01/2026",
    "donem_borcu": "9260.09",
    "asgari_odeme": "1852.02",
    "onceki_donem_borcu": "1285.91",
}


def _temel_veri(baglanti: Connection) -> None:
    baglanti.execute(
        text(
            "INSERT INTO kullanici (id, kullanici_adi, kullanici_turu, durum, versiyon_no, "
            "uuid, olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM VALUE "
            "VALUES (1, 'sistem', 'SISTEM', 'AKTIF', 1, gen_random_uuid(), now(), 1)"
        )
    )
    baglanti.execute(
        text(
            "INSERT INTO kurum (id, kurum_kodu, kurum_turu, durum, kisa_ad, versiyon_no, uuid, "
            "olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES "
            "(1, 'HALKBANK', 'BANKA', 'AKTIF', 'Halkbank', 1, gen_random_uuid(), now(), 1)"
        )
    )
    baglanti.execute(
        text(
            "INSERT INTO finansal_urun (id, kurum_id, urun_turu, durum, gorunen_ad, para_birimi, "
            "versiyon_no, uuid, olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM "
            "VALUE VALUES (1, 1, 'KART_HESABI', 'AKTIF', 'KART_HESABI *7373', 'TRY', 1, "
            "gen_random_uuid(), now(), 1)"
        )
    )
    baglanti.execute(
        text(
            "INSERT INTO kart_hesabi (id, finansal_urun_id, durum, versiyon_no, uuid, "
            "olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES "
            "(1, 1, 'AKTIF', 1, gen_random_uuid(), now(), 1)"
        )
    )
    baglanti.execute(
        text(
            "INSERT INTO kaynak_dosya (id, sha256, manifest_yol_hmac, boyut_bayt, uzanti, "
            "gorunen_ad, orijinal_ad_sifreli, saklanan_yol_sifreli, ilk_gorulme_zamani, uuid, "
            "olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES "
            "(1, repeat('a',64), repeat('b',64), 10, '.pdf', 'Kart Ekstresi Pdf [00000001]', "
            "'\\x00', '\\x00', now(), gen_random_uuid(), now(), 1)"
        )
    )
    baglanti.execute(
        text(
            "INSERT INTO kaynak_isleme (id, kaynak_dosya_id, isleyici_adi, isleyici_surumu, "
            "deneme_no, calistirici_turu, durum, baslama_zamani, bitis_zamani, "
            "uretilen_kayit_sayisi, ozet_hash, uuid, olusturulma_zamani, olusturan_kullanici_id) "
            "OVERRIDING SYSTEM VALUE VALUES (1, 1, 'HalkbankKartEkstresiPdfParserV2', '3.0', 1, "
            "'TOPLU', 'TAMAMLANDI', now(), now(), 1, repeat('c',64), gen_random_uuid(), now(), 1)"
        )
    )
    baglanti.execute(
        text(
            "INSERT INTO belge_siniflandirma (id, kaynak_isleme_id, belge_ailesi, dedektor_adi, "
            "dedektor_surumu, guven_skoru, ice_aktarma_politikasi, uuid, olusturulma_zamani, "
            "olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES (1, 1, 'KART_EKSTRESI_PDF', "
            "'D', '1.0', 1.0, 'AUTHORITATIVE_STATEMENT_SOURCE', gen_random_uuid(), now(), 1)"
        )
    )
    baglanti.execute(
        text(
            "INSERT INTO belge_ozeti (kaynak_isleme_id, uretici, uretici_surumu, alanlar, uuid, "
            "olusturulma_zamani, olusturan_kullanici_id) VALUES (1, 'PARSER', '3.0', "
            "CAST(:a AS jsonb), gen_random_uuid(), now(), 1)"
        ),
        {"a": json.dumps(OZET)},
    )
    # Dosya -> urun bagi maskeli referans HMAC'i uzerinden kurulur;
    # fixture o bagi da kurmali yoksa belge "hesabi cozulemedi" olur.
    referans = {
        "referans_turu": "KART_SONU",
        "referans_sonu": "7373",
        "referans_hmac": "d" * 64,
        "hmac_anahtar_surumu": 1,
        "kaynak_sistemi": "HalkbankKartEkstresiPdfParserV2",
    }
    baglanti.execute(
        text(
            "INSERT INTO belge_ozeti (kaynak_isleme_id, uretici, uretici_surumu, alanlar, uuid, "
            "olusturulma_zamani, olusturan_kullanici_id) VALUES (1, 'PLATFORM', '1.5', "
            "CAST(:a AS jsonb), gen_random_uuid(), now(), 1)"
        ),
        {"a": json.dumps({"urun_referanslari": [referans], "kurum_kodu": "HALKBANK"})},
    )
    baglanti.execute(
        text(
            "INSERT INTO finansal_urun_referansi (finansal_urun_id, referans_turu, "
            "referans_sonu, referans_hmac, hmac_anahtar_surumu, kaynak_sistemi, uuid, "
            "olusturulma_zamani, olusturan_kullanici_id) VALUES (1, 'KART_SONU', '7373', "
            "repeat('d',64), 1, 'HalkbankKartEkstresiPdfParserV2', gen_random_uuid(), now(), 1)"
        )
    )
    baglanti.commit()


def _satir_ekle(
    session: Session, sira: int, tutar: str, yon: str, kart_sonu: str | None = "7373"
) -> None:
    baglam = (
        json.dumps(
            {
                "kart_sonu": kart_sonu,
                "kart_formu": "FIZIKSEL",
                "hamil_turu": "ASIL",
                "ham_baglam": f"KART NO :6587-83##- ####-{kart_sonu}/ MEHMET",
            }
        )
        if kart_sonu
        else None
    )
    session.execute(
        text(
            "INSERT INTO kaynak_kayit (kaynak_isleme_id, belge_siniflandirma_id, sira_no, "
            "sayfa_no, metin_kaynagi, ham_metin, ham_alanlar, bolum_baglami, tutar, para_birimi, "
            "islem_tarihi, kayit_turu, aciklama, uuid, olusturulma_zamani, olusturan_kullanici_id) "
            "VALUES (1, 1, :sira, 1, 'METIN_KATMANI', 'satir', CAST(:a AS jsonb), "
            "CAST(:b AS jsonb), CAST(:tutar AS numeric), 'TRY', DATE '2026-02-03', "
            "'KART_EKSTRESI_SATIRI', 'ORNEK ISYERI', gen_random_uuid(), now(), 1)"
        ),
        {"sira": sira, "tutar": tutar, "a": json.dumps({"yon": yon}), "b": baglam},
    )
    session.flush()


class TestSatirTuru:
    def test_odeme_aciklamadan_cozulur(self) -> None:
        assert satir_turunu_coz("Hesaptan Ödeme - Teşekkür Ederiz", "+") == "ODEME"

    def test_eslesme_yoksa_yon_karar_verir(self) -> None:
        """Alacak bir odeme, cikis bir harcamadir; kart hesabinin tanimi."""

        assert satir_turunu_coz("ORNEK ISYERI", "-") == "HARCAMA"
        assert satir_turunu_coz("ORNEK ISYERI", "+") == "ODEME"


class TestKartAdaylari:
    def test_kanittan_kart_adayi_cikarilir(self, oturum: Session) -> None:
        _satir_ekle(oturum, 1, "250.00", "-")
        _satir_ekle(oturum, 2, "100.00", "-", kart_sonu="6510")

        adaylar = kart_adaylari(oturum)
        assert {aday.kart_sonu for aday in adaylar} == {"7373", "6510"}
        assert all(not aday.atanmis_mi for aday in adaylar)

    def test_aday_listesi_hicbir_sey_yaratmaz(self, oturum: Session) -> None:
        _satir_ekle(oturum, 1, "250.00", "-")
        kart_adaylari(oturum)
        oturum.flush()

        assert oturum.scalar(select(Kisi)) is None


class TestKartAtamasi:
    def test_yeni_kisi_ile_atama_denetim_olayi_yazar(self, oturum: Session) -> None:
        kart = KartAtamasi(kullanici_id=1).uygula(
            oturum,
            kart_hesabi_id=1,
            kart_sonu="7373",
            kisi_id=None,
            yeni_kisi_ad="Mehmet",
            yeni_kisi_soyad="Karacan",
            kart_formu="FIZIKSEL",
            hamil_turu="ASIL",
            gorunen_ad="Paraf ****7373",
        )
        oturum.flush()

        assert kart.kart_sonu == "7373"
        olay = oturum.scalar(select(DenetimOlayi))
        assert olay is not None
        assert olay.olay_turu == "KART_KISIYE_ATANDI"
        # Denetim ozetinde kisi ADI YOKTUR (kural R-05).
        assert olay.ozet is not None
        assert "ad" not in olay.ozet
        assert olay.ozet["yeni_kisi"] is True

    def test_adsiz_kisi_yaratilmaz(self, oturum: Session) -> None:
        with pytest.raises(AtamaHatasi, match="ADSIZ"):
            KartAtamasi(kullanici_id=1).uygula(
                oturum,
                kart_hesabi_id=1,
                kart_sonu="7373",
                kisi_id=None,
                yeni_kisi_ad=None,
                yeni_kisi_soyad=None,
                kart_formu="FIZIKSEL",
                hamil_turu="ASIL",
                gorunen_ad="Paraf ****7373",
            )

    def test_ayni_kart_iki_kez_atanmaz(self, oturum: Session) -> None:
        atama = KartAtamasi(kullanici_id=1)
        ortak = {
            "kart_hesabi_id": 1,
            "kart_sonu": "7373",
            "kisi_id": None,
            "yeni_kisi_ad": "Mehmet",
            "yeni_kisi_soyad": "Karacan",
            "kart_formu": "FIZIKSEL",
            "hamil_turu": "ASIL",
            "gorunen_ad": "Paraf ****7373",
        }
        atama.uygula(oturum, **ortak)  # type: ignore[arg-type]
        oturum.flush()

        with pytest.raises(AtamaHatasi, match="zaten atanmis"):
            atama.uygula(oturum, **ortak)  # type: ignore[arg-type]


class TestKartEkstresiProjeksiyonu:
    def test_ekstre_ve_satirlari_uretilir(self, oturum: Session) -> None:
        _satir_ekle(oturum, 1, "250.00", "-")
        KartEkstresiProjeksiyonu(sistem_kullanici_id=1).projele(oturum)
        oturum.flush()

        ekstre = oturum.scalar(select(KartEkstresi))
        assert ekstre is not None
        assert ekstre.donem_borcu == Decimal("9260.09")
        # Donem baslangici, onceki kesimin ERTESI gunudur.
        assert ekstre.donem_baslangici.isoformat() == "2026-01-31"
        assert kart_ekstresi_sayaclari(oturum)["kart_ekstresi_satiri"] == 1

    def test_atanmamis_kart_belirsiz_isaretlenir(self, oturum: Session) -> None:
        """Bu bir hata degil, KAPININ KENDISI (dogrulama V-B2)."""

        _satir_ekle(oturum, 1, "250.00", "-")
        rapor = KartEkstresiProjeksiyonu(sistem_kullanici_id=1).projele(oturum)
        oturum.flush()

        assert rapor.kart_belirsiz_satir == 1
        satir = oturum.scalar(select(KartEkstresiSatiri))
        assert satir is not None
        assert satir.kart_id is None
        assert satir.kalite_durumu == "KART_BELIRSIZ"
        assert satir.kart_cozumleme_yontemi == "COZULEMEDI"

    def test_atanmis_kart_satira_baglanir(self, oturum: Session) -> None:
        """Kapi kapandiginda satir kart kimligi TASIR."""

        _satir_ekle(oturum, 1, "250.00", "-")
        KartAtamasi(kullanici_id=1).uygula(
            oturum,
            kart_hesabi_id=1,
            kart_sonu="7373",
            kisi_id=None,
            yeni_kisi_ad="Mehmet",
            yeni_kisi_soyad="Karacan",
            kart_formu="FIZIKSEL",
            hamil_turu="ASIL",
            gorunen_ad="Paraf ****7373",
        )
        oturum.flush()
        rapor = KartEkstresiProjeksiyonu(sistem_kullanici_id=1).projele(oturum)
        oturum.flush()

        assert rapor.kart_belirsiz_satir == 0
        satir = oturum.scalar(select(KartEkstresiSatiri))
        assert satir is not None
        assert satir.kart_id is not None
        assert satir.kalite_durumu == "TAM"

    def test_donem_cozulemezse_ekstre_uretilmez(self, oturum: Session) -> None:
        """Donem UYDURULMAZ."""

        oturum.execute(
            text(
                "UPDATE belge_ozeti SET alanlar = alanlar - 'onceki_kesim_tarihi' "
                "- 'onceki_donem_borcu'"
            )
        )
        oturum.flush()
        _satir_ekle(oturum, 1, "250.00", "-")
        rapor = KartEkstresiProjeksiyonu(sistem_kullanici_id=1).projele(oturum)
        oturum.flush()

        assert rapor.donemsiz_belge == 1
        assert kart_ekstresi_sayaclari(oturum)["kart_ekstresi"] == 0

    def test_idempotenttir(self, oturum: Session) -> None:
        _satir_ekle(oturum, 1, "250.00", "-")
        projeksiyon = KartEkstresiProjeksiyonu(sistem_kullanici_id=1)
        projeksiyon.projele(oturum)
        oturum.flush()
        onceki = kart_ekstresi_sayaclari(oturum)

        rapor = projeksiyon.projele(oturum)
        oturum.flush()

        assert rapor.toplam_uretilen() == 0
        assert rapor.zaten_var == 1
        assert kart_ekstresi_sayaclari(oturum) == onceki
