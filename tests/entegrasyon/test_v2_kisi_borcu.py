"""Kisi borcu projeksiyonu ve atama kapisi (dogrulama V-B2).

Testler izole gecici semada calisir; uretim veritabanina DOKUNMAZ.
"""

from __future__ import annotations

import json
import uuid as uuid_modulu
from collections.abc import Iterator
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, Engine, select, text
from sqlalchemy.orm import Session, sessionmaker

from akilli_kasa.v2 import metadata  # noqa: F401
from akilli_kasa.v2.api.bagimliliklar import v2_oturumu, yazma_oturumu
from akilli_kasa.v2.api.uygulama import ONEK, v2_uygulamasi_olustur
from akilli_kasa.v2.ice_aktarma.kisi_borcu_projeksiyonu import (
    BorcAtamaHatasi,
    KisiBorcuAtamasi,
    borc_adaylari,
    kisi_borcu_sayaclari,
)
from akilli_kasa.v2.kimlik import DenetimOlayi, Kisi
from akilli_kasa.v2.kisi_borcu import KisiBorcKullandirimi
from akilli_kasa.v2.oturum import v2_engine_olustur
from akilli_kasa.v2.temel import Base


@pytest.fixture(scope="module")
def engine(v2_test_url: str) -> Iterator[Engine]:
    motor = v2_engine_olustur(v2_test_url)
    yield motor
    motor.dispose()


@pytest.fixture
def oturum(engine: Engine) -> Iterator[Session]:
    ad = f"v2_kb_{uuid_modulu.uuid4().hex[:12]}"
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
    baglanti.execute(
        text(
            "INSERT INTO kullanici (id, kullanici_adi, kullanici_turu, durum, versiyon_no, "
            "uuid, olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES "
            "(1, 'sistem', 'SISTEM', 'AKTIF', 1, gen_random_uuid(), now(), 1)"
        )
    )
    for kimlik, ad, soyad in ((1, "Mehmet", "Karacan"), (2, "Yunus", "Kepek")):
        baglanti.execute(
            text(
                "INSERT INTO kisi (id, ad, soyad, versiyon_no, uuid, olusturulma_zamani, "
                "olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES (:id, :ad, :soyad, 1, "
                "gen_random_uuid(), now(), 1)"
            ),
            {"id": kimlik, "ad": ad, "soyad": soyad},
        )
    # Kimlikler ELLE verildi; sira ilerletilmezse normal yoldan acilan
    # ilk kisi ayni id'yi ister ve cakisir. Atama ucu tam olarak o
    # yoldan kisi acar.
    baglanti.execute(text("ALTER TABLE kisi ALTER COLUMN id RESTART WITH 3"))
    baglanti.execute(
        text(
            "INSERT INTO deger_birimi (id, birim_kodu, ad, birim_turu, ondalik_basamak, "
            "versiyon_no, uuid, olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM "
            "VALUE VALUES (1, 'USD', 'ABD Dolari', 'PARA', 2, 1, gen_random_uuid(), now(), 1)"
        )
    )
    baglanti.execute(
        text(
            "INSERT INTO kaynak_dosya (id, sha256, manifest_yol_hmac, boyut_bayt, uzanti, "
            "gorunen_ad, orijinal_ad_sifreli, saklanan_yol_sifreli, ilk_gorulme_zamani, uuid, "
            "olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES "
            "(1, repeat('a',64), repeat('b',64), 10, '.png', 'Kisi Borcu Gorsel Kaniti [aaa]', "
            "'\\x00', '\\x00', now(), gen_random_uuid(), now(), 1)"
        )
    )
    baglanti.execute(
        text(
            "INSERT INTO kaynak_isleme (id, kaynak_dosya_id, isleyici_adi, isleyici_surumu, "
            "deneme_no, calistirici_turu, durum, baslama_zamani, bitis_zamani, "
            "uretilen_kayit_sayisi, ozet_hash, uuid, olusturulma_zamani, olusturan_kullanici_id) "
            "OVERRIDING SYSTEM VALUE VALUES (1, 1, 'KisiBorcuGorselParserV1', '1.1', 1, 'TOPLU', "
            "'TAMAMLANDI', now(), now(), 1, repeat('c',64), gen_random_uuid(), now(), 1)"
        )
    )
    baglanti.execute(
        text(
            "INSERT INTO belge_siniflandirma (id, kaynak_isleme_id, belge_ailesi, dedektor_adi, "
            "dedektor_surumu, guven_skoru, ice_aktarma_politikasi, uuid, olusturulma_zamani, "
            "olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES (1, 1, "
            "'KISI_BORCU_GORSEL_KANITI', 'D', '1.0', 1.0, 'PERSONAL_DEBT_EVIDENCE', "
            "gen_random_uuid(), now(), 1)"
        )
    )
    baglanti.commit()


def _olay_ekle(session: Session, sira: int, tarih: str, tutar: str, doviz: str, kur: str) -> None:
    session.execute(
        text(
            "INSERT INTO kaynak_kayit (kaynak_isleme_id, belge_siniflandirma_id, sira_no, "
            "metin_kaynagi, ham_metin, ham_alanlar, tutar, para_birimi, islem_tarihi, "
            "kayit_turu, ocr_guveni, uuid, olusturulma_zamani, olusturan_kullanici_id) VALUES "
            "(1, 1, :sira, 'OCR', 'borc olayi', CAST(:a AS jsonb), CAST(:tutar AS numeric), "
            "'TRY', CAST(:tarih AS date), 'KISI_BORC_OLAYI', 0.87, gen_random_uuid(), now(), 1)"
        ),
        {
            "sira": sira,
            "tutar": tutar,
            "tarih": tarih,
            "a": json.dumps({"doviz_miktari": doviz, "kur": kur, "doviz_birimi": "USD"}),
        },
    )
    session.flush()


class TestBorcAdaylari:
    def test_kanittan_aday_cikarilir(self, oturum: Session) -> None:
        _olay_ekle(oturum, 1, "2022-04-01", "13000.00", "886.44", "14.6609")
        adaylar = borc_adaylari(oturum)

        assert len(adaylar) == 1
        assert adaylar[0].olay_sayisi == 1
        assert adaylar[0].toplam_try == Decimal("13000.00")
        assert not adaylar[0].atanmis_mi

    def test_aday_listesi_hicbir_iliski_kurmaz(self, oturum: Session) -> None:
        _olay_ekle(oturum, 1, "2022-04-01", "13000.00", "886.44", "14.6609")
        borc_adaylari(oturum)
        oturum.flush()

        assert kisi_borcu_sayaclari(oturum)["kisi_borc_iliskisi"] == 0


class TestBorcAtamasi:
    def test_iliski_ve_kullandirim_yazilir(self, oturum: Session) -> None:
        _olay_ekle(oturum, 1, "2022-04-01", "13000.00", "886.44", "14.6609")
        iliski = KisiBorcuAtamasi(kullanici_id=1).uygula(
            oturum,
            kaynak_dosya_id=1,
            alacakli_kisi_id=2,
            borclu_kisi_id=1,
            deger_birimi_kodu="USD",
        )
        oturum.flush()

        assert iliski.alacakli_kisi_id == 2
        assert iliski.borclu_kisi_id == 1
        kullandirim = oturum.scalar(select(KisiBorcKullandirimi))
        assert kullandirim is not None
        # Uc deger de BELGEDEN gelir; hicbiri digerinden hesaplanmaz.
        assert kullandirim.asil_miktar == Decimal("886.44")
        assert kullandirim.kur == Decimal("14.6609")
        assert kullandirim.try_karsiligi == Decimal("13000.00")

    def test_ayni_kisi_iki_taraf_olamaz(self, oturum: Session) -> None:
        """Invariant I-B1."""

        _olay_ekle(oturum, 1, "2022-04-01", "13000.00", "886.44", "14.6609")
        with pytest.raises(BorcAtamaHatasi, match="ayni kisi"):
            KisiBorcuAtamasi(kullanici_id=1).uygula(
                oturum,
                kaynak_dosya_id=1,
                alacakli_kisi_id=1,
                borclu_kisi_id=1,
                deger_birimi_kodu="USD",
            )

    def test_celiskili_kur_kullandirim_YAZMAZ(self, oturum: Session) -> None:
        """886,44 USD x 14,6609 = 12.996; 886,44 TL OLAMAZ.

        Bu kontrol gercek veride bir parser hatasini yakaladi.
        """

        _olay_ekle(oturum, 1, "2022-04-01", "886.44", "886.44", "14.6609")
        with pytest.raises(BorcAtamaHatasi, match="celiskili"):
            KisiBorcuAtamasi(kullanici_id=1).uygula(
                oturum,
                kaynak_dosya_id=1,
                alacakli_kisi_id=2,
                borclu_kisi_id=1,
                deger_birimi_kodu="USD",
            )

    def test_yuvarlama_celiski_sayilmaz(self, oturum: Session) -> None:
        """Belge yuvarlanmis toplam gosterebilir; bu celiski degildir."""

        _olay_ekle(oturum, 1, "2022-02-23", "6000.00", "435.26", "13.7849")
        iliski = KisiBorcuAtamasi(kullanici_id=1).uygula(
            oturum,
            kaynak_dosya_id=1,
            alacakli_kisi_id=2,
            borclu_kisi_id=1,
            deger_birimi_kodu="USD",
        )
        oturum.flush()
        assert iliski.id is not None

    def test_atama_denetim_olayi_yazar(self, oturum: Session) -> None:
        _olay_ekle(oturum, 1, "2022-04-01", "13000.00", "886.44", "14.6609")
        KisiBorcuAtamasi(kullanici_id=1).uygula(
            oturum,
            kaynak_dosya_id=1,
            alacakli_kisi_id=2,
            borclu_kisi_id=1,
            deger_birimi_kodu="USD",
        )
        oturum.flush()

        olay = oturum.scalar(select(DenetimOlayi))
        assert olay is not None
        assert olay.olay_turu == "KISI_BORCU_TARAFLARI_ATANDI"
        # Denetim ozetinde kisi ADI ve TUTAR yoktur (kural R-05).
        assert olay.ozet is not None
        assert "ad" not in olay.ozet
        assert "tutar" not in olay.ozet

    def test_bilinmeyen_deger_birimi_reddedilir(self, oturum: Session) -> None:
        _olay_ekle(oturum, 1, "2022-04-01", "13000.00", "886.44", "14.6609")
        with pytest.raises(BorcAtamaHatasi, match="Deger birimi"):
            KisiBorcuAtamasi(kullanici_id=1).uygula(
                oturum,
                kaynak_dosya_id=1,
                alacakli_kisi_id=2,
                borclu_kisi_id=1,
                deger_birimi_kodu="XYZ",
            )


@pytest.fixture
def istemci(oturum: Session) -> Iterator[TestClient]:
    """Uclari EKRANIN kullandigi oturumun uzerine bagla."""

    def _oturum() -> Iterator[Session]:
        yield oturum

    uygulama = v2_uygulamasi_olustur()
    uygulama.dependency_overrides[v2_oturumu] = _oturum
    uygulama.dependency_overrides[yazma_oturumu] = _oturum
    with TestClient(uygulama) as client:
        yield client


class TestUclar:
    """Kisi Borclari ekraninin yaptigi UC cagri.

    Ekran bu uclara alan ADIYLA baglidir; bir alan yeniden
    adlandirilirsa ekran sessizce bos gosterir. Bu yuzden sozlesme
    HTTP duzeyinde de sinanir.
    """

    def test_aday_listesi_ekranin_okudugu_alanlari_doner(
        self, istemci: TestClient, oturum: Session
    ) -> None:
        _olay_ekle(oturum, 1, "2022-04-01", "13000.00", "886.44", "14.6609")

        cevap = istemci.get(f"{ONEK}/kisi-borcu-adaylari")

        assert cevap.status_code == 200
        govde = cevap.json()
        assert govde["atanmamis_borc"] == 1
        assert govde["kapi_notu"]
        aday = govde["adaylar"][0]
        for alan in (
            "kaynak_gorunen_ad",
            "olay_sayisi",
            "ilk_olay",
            "son_olay",
            "doviz_birimi",
            "toplam_asil_miktar",
            "toplam_try",
            "atanmis_mi",
        ):
            assert alan in aday, alan

    def test_yeni_kisiyle_atama_ekrandan_yapilabilir(
        self, istemci: TestClient, oturum: Session
    ) -> None:
        _olay_ekle(oturum, 1, "2022-04-01", "13000.00", "886.44", "14.6609")
        aday = istemci.get(f"{ONEK}/kisi-borcu-adaylari").json()["adaylar"][0]

        cevap = istemci.post(
            f"{ONEK}/kisi-borclari",
            json={
                "kaynak_gorunen_ad": aday["kaynak_gorunen_ad"],
                "deger_birimi": aday["doviz_birimi"],
                "aciklama": None,
                "alacakli_ad": "Ayse",
                "alacakli_soyad": "Yilmaz",
                "borclu_ad": "Veli",
                "borclu_soyad": "Demir",
            },
        )

        assert cevap.status_code == 200, cevap.text
        borc = cevap.json()
        assert borc["alacakli"]["gorunen_ad"] == "Ayse Yilmaz"
        assert borc["borclu"]["gorunen_ad"] == "Veli Demir"
        assert borc["toplam_try"] == "13000.00"

        liste = istemci.get(f"{ONEK}/kisi-borclari").json()
        assert len(liste) == 1
        assert len(liste[0]["kullandirimlar"]) == 1

    def test_ayni_kisi_iki_taraf_secilirse_hata_sozlesmesi_doner(
        self, istemci: TestClient, oturum: Session
    ) -> None:
        """Ekran mevcut kisiyi UUID ile secer; ayni kisi iki tarafta olamaz."""

        _olay_ekle(oturum, 1, "2022-04-01", "13000.00", "886.44", "14.6609")
        aday = istemci.get(f"{ONEK}/kisi-borcu-adaylari").json()["adaylar"][0]
        kisi_uuid = str(oturum.scalars(select(Kisi.uuid).order_by(Kisi.id)).first())

        cevap = istemci.post(
            f"{ONEK}/kisi-borclari",
            json={
                "kaynak_gorunen_ad": aday["kaynak_gorunen_ad"],
                "deger_birimi": aday["doviz_birimi"],
                "alacakli_kisi_uuid": kisi_uuid,
                "borclu_kisi_uuid": kisi_uuid,
            },
        )

        # A-10: hata govdesi kod tasir; ekran onu oldugu gibi gosterir.
        assert cevap.status_code == 409
        assert cevap.json()["hata"]["kod"] == "GECERSIZ_KARAR"
