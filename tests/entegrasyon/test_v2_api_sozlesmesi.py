"""V2 API sozlesme testleri (API sozlesmesi bolum 1).

Testler izole gecici semada calisir; uretim veritabanina DOKUNMAZ.
Sozlesme kurallari A-01..A-10 burada DOGRULANIR, iddia edilmez.
"""

from __future__ import annotations

import json
import uuid as uuid_modulu
from collections.abc import Iterator
from datetime import date, timedelta
from decimal import Decimal

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Connection, Engine, text
from sqlalchemy.orm import Session, sessionmaker

from akilli_kasa.v2 import metadata  # noqa: F401
from akilli_kasa.v2.api.bagimliliklar import v2_oturumu, yazma_oturumu
from akilli_kasa.v2.api.uygulama import ONEK, v2_uygulamasi_olustur
from akilli_kasa.v2.oturum import v2_engine_olustur
from akilli_kasa.v2.temel import Base


@pytest.fixture(scope="module")
def engine(v2_test_url: str) -> Iterator[Engine]:
    motor = v2_engine_olustur(v2_test_url)
    yield motor
    motor.dispose()


@pytest.fixture
def istemci(engine: Engine) -> Iterator[TestClient]:
    ad = f"v2_api_{uuid_modulu.uuid4().hex[:12]}"
    with engine.begin() as baglanti:
        baglanti.execute(text(f'CREATE SCHEMA "{ad}"'))
    try:
        with engine.connect() as baglanti:
            baglanti.execute(text(f'SET search_path TO "{ad}"'))
            Base.metadata.create_all(baglanti)
            baglanti.commit()
            baglanti.execute(text(f'SET search_path TO "{ad}"'))
            _veri_kur(baglanti)
            fabrika = sessionmaker(bind=baglanti, expire_on_commit=False)

            def _oturum() -> Iterator[Session]:
                with fabrika() as oturum:
                    oturum.execute(text(f'SET search_path TO "{ad}"'))
                    yield oturum

            uygulama: FastAPI = v2_uygulamasi_olustur()
            uygulama.dependency_overrides[v2_oturumu] = _oturum
            # Yazma ucu AYRI bir bagimlilik kullanir; test de ikisini
            # ayri ayri baglamak zorundadir. Bu, ayrimin gercek
            # oldugunun kanitidir.
            uygulama.dependency_overrides[yazma_oturumu] = _oturum
            yield TestClient(uygulama)
    finally:
        with engine.begin() as baglanti:
            baglanti.execute(text(f'DROP SCHEMA IF EXISTS "{ad}" CASCADE'))


ISLEM_UUID = "11111111-1111-1111-1111-111111111111"
IPTAL_UUID = "22222222-2222-2222-2222-222222222222"
URUN_UUID = "33333333-3333-3333-3333-333333333333"


def _veri_kur(baglanti: Connection) -> None:
    """Iki islem: biri gorunur, biri IPTAL."""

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
            "OVERRIDING SYSTEM VALUE VALUES (1, 1, 'KART_HESABI', 'AKTIF', "
            "'KART_HESABI *7373', 'TRY', 1, CAST(:u AS uuid), now(), 1)"
        ),
        {"u": URUN_UUID},
    )
    baglanti.execute(
        text(
            "INSERT INTO kaynak_dosya (id, sha256, manifest_yol_hmac, boyut_bayt, uzanti, "
            "gorunen_ad, orijinal_ad_sifreli, saklanan_yol_sifreli, ilk_gorulme_zamani, "
            "uuid, olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM VALUE "
            "VALUES (1, repeat('a',64), repeat('b',64), 10, '.pdf', 'Kart [00000001]', "
            "'\\x00', '\\x00', now(), gen_random_uuid(), now(), 1)"
        )
    )
    baglanti.execute(
        text(
            "INSERT INTO kaynak_isleme (id, kaynak_dosya_id, isleyici_adi, isleyici_surumu, "
            "deneme_no, calistirici_turu, durum, baslama_zamani, bitis_zamani, "
            "uretilen_kayit_sayisi, ozet_hash, uuid, olusturulma_zamani, "
            "olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES (1, 1, "
            "'HalkbankKartEkstresiPdfParserV2', '3.0', 1, 'TOPLU', 'TAMAMLANDI', now(), "
            "now(), 1, repeat('c',64), gen_random_uuid(), now(), 1)"
        )
    )
    baglanti.execute(
        text(
            "INSERT INTO belge_siniflandirma (id, kaynak_isleme_id, belge_ailesi, "
            "dedektor_adi, dedektor_surumu, guven_skoru, ice_aktarma_politikasi, uuid, "
            "olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES "
            "(1, 1, 'KART_EKSTRESI_PDF', 'D', '1.0', 1.0, 'AUTHORITATIVE_STATEMENT_SOURCE', "
            "gen_random_uuid(), now(), 1)"
        )
    )
    baglanti.execute(
        text(
            "INSERT INTO kaynak_kayit (id, kaynak_isleme_id, belge_siniflandirma_id, "
            "sira_no, sayfa_no, metin_kaynagi, ham_metin, ham_alanlar, tutar, para_birimi, "
            "islem_tarihi, kayit_turu, uuid, olusturulma_zamani, olusturan_kullanici_id) "
            "OVERRIDING SYSTEM VALUE VALUES (1, 1, 1, 1, 2, 'METIN_KATMANI', "
            "'01/03/2026 ORNEK ISYERI 250,00', CAST(:a AS jsonb), 250.00, 'TRY', "
            "DATE '2026-03-01', 'KART_EKSTRESI_SATIRI', gen_random_uuid(), now(), 1)"
        ),
        {"a": json.dumps({"yon": "-"})},
    )
    # Mutabakat adayinin iki tarafi FARKLI kayit olmali; sema bunu
    # `taraflar_farkli` kisitiyla zorunlu kiliyor.
    baglanti.execute(
        text(
            "INSERT INTO kaynak_kayit (id, kaynak_isleme_id, belge_siniflandirma_id, "
            "sira_no, sayfa_no, metin_kaynagi, ham_metin, ham_alanlar, tutar, para_birimi, "
            "islem_tarihi, kayit_turu, uuid, olusturulma_zamani, olusturan_kullanici_id) "
            "OVERRIDING SYSTEM VALUE VALUES (2, 1, 1, 2, 2, 'METIN_KATMANI', "
            "'01/03/2026 HESAPTAN ODEME 250,00', CAST(:a AS jsonb), 250.00, 'TRY', "
            "DATE '2026-03-01', 'KART_EKSTRESI_SATIRI', gen_random_uuid(), now(), 1)"
        ),
        {"a": json.dumps({"yon": "+"})},
    )
    for kimlik, islem_uuid, durum in ((1, ISLEM_UUID, "TASLAK"), (2, IPTAL_UUID, "IPTAL")):
        baglanti.execute(
            text(
                "INSERT INTO islem (id, olay_tarihi, olay_turu, durum, kaynak_niteligi, "
                "aciklama, versiyon_no, uuid, olusturulma_zamani, olusturan_kullanici_id) "
                "OVERRIDING SYSTEM VALUE VALUES (:id, DATE '2026-03-01', 'HARCAMA', :d, "
                "'KESIN', 'ORNEK ISYERI', 1, CAST(:u AS uuid), now(), 1)"
            ),
            {"id": kimlik, "d": durum, "u": islem_uuid},
        )
        baglanti.execute(
            text(
                "INSERT INTO islem_ayagi (islem_id, finansal_urun_id, yon, tutar, "
                "para_birimi, uuid, olusturulma_zamani, olusturan_kullanici_id) VALUES "
                "(:id, 1, '-', 250.00, 'TRY', gen_random_uuid(), now(), 1)"
            ),
            {"id": kimlik},
        )
    baglanti.execute(
        text(
            "INSERT INTO islem_kaynagi (islem_id, kaynak_kayit_id, kanit_turu, uuid, "
            "olusturulma_zamani, olusturan_kullanici_id) VALUES "
            "(1, 1, 'KAYNAK_KAYIT', gen_random_uuid(), now(), 1)"
        )
    )
    baglanti.commit()


class TestGenelKurallar:
    def test_uclar_api_v2_onekiyle_yasar(self, istemci: TestClient) -> None:
        """Kural A-01."""

        assert istemci.get(f"{ONEK}/hareketler").status_code == 200
        # Legacy uc yuzeyi V2'de BULUNMAZ.
        assert istemci.get("/api/v1/islemler").status_code == 404

    def test_sayisal_id_api_yuzeyinde_yoktur(self, istemci: TestClient) -> None:
        """Kural A-02 - Disariya id degil uuid verilir."""

        govde = istemci.get(f"{ONEK}/hareketler").json()
        hareket = govde["hareketler"][0]
        assert "id" not in hareket
        assert "id" not in hareket["ayak"]["urun"]
        assert hareket["uuid"] == ISLEM_UUID

    def test_para_string_serialize_edilir(self, istemci: TestClient) -> None:
        """Kural A-04 - JSON float KULLANILMAZ."""

        ham = istemci.get(f"{ONEK}/hareketler").text
        govde = json.loads(ham)
        tutar = govde["hareketler"][0]["ayak"]["tutar"]
        assert isinstance(tutar, str)
        assert tutar == "250.00"
        assert Decimal(tutar) == Decimal("250.00")

    def test_saat_bilinmiyorsa_uydurulmaz(self, istemci: TestClient) -> None:
        """Kural A-05 / N-06."""

        govde = istemci.get(f"{ONEK}/hareketler").json()
        assert govde["hareketler"][0]["olay_zamani"] is None
        assert govde["hareketler"][0]["olay_tarihi"] == "2026-03-01"

    def test_listeleme_veri_tazeligi_tasir(self, istemci: TestClient) -> None:
        """Kural A-09."""

        tazelik = istemci.get(f"{ONEK}/hareketler").json()["veri_tazeligi"]
        assert set(tazelik) >= {
            "son_import_zamani",
            "en_eski_kanit_tarihi",
            "en_yeni_kanit_tarihi",
            "acik_mutabakat_adayi",
        }

    def test_hata_makine_okunur_kod_tasir(self, istemci: TestClient) -> None:
        """Kural A-10 - Serbest metin hata YOKTUR."""

        cevap = istemci.get(f"{ONEK}/hareketler/00000000-0000-0000-0000-000000000000")
        assert cevap.status_code == 404
        govde = cevap.json()
        assert govde["hata"]["kod"] == "HAREKET_BULUNAMADI"
        assert "mesaj" in govde["hata"]


class TestHareketDefteri:
    def test_iptal_islem_defterde_gorunmez(self, istemci: TestClient) -> None:
        """Eskimis surumden turemis islem SILINMEZ ama GORUNMEZ."""

        uuidler = {h["uuid"] for h in istemci.get(f"{ONEK}/hareketler").json()["hareketler"]}
        assert ISLEM_UUID in uuidler
        assert IPTAL_UUID not in uuidler

    def test_urun_filtresi_calisir(self, istemci: TestClient) -> None:
        govde = istemci.get(f"{ONEK}/hareketler", params={"urun": URUN_UUID}).json()
        assert len(govde["hareketler"]) == 1

    def test_bilinmeyen_urun_hata_doner(self, istemci: TestClient) -> None:
        cevap = istemci.get(
            f"{ONEK}/hareketler",
            params={"urun": "00000000-0000-0000-0000-000000000000"},
        )
        assert cevap.status_code == 404
        assert cevap.json()["hata"]["kod"] == "URUN_BULUNAMADI"

    def test_ters_tarih_araligi_reddedilir(self, istemci: TestClient) -> None:
        cevap = istemci.get(
            f"{ONEK}/hareketler", params={"baslangic": "2026-05-01", "bitis": "2026-01-01"}
        )
        assert cevap.status_code == 400
        assert cevap.json()["hata"]["kod"] == "GECERSIZ_TARIH_ARALIGI"

    def test_eski_donem_reddedilmez(self, istemci: TestClient) -> None:
        """Karar K-08 - Varsayilan donem bir sunum tercihi, veri kisiti DEGIL."""

        cevap = istemci.get(
            f"{ONEK}/hareketler", params={"baslangic": "2019-01-01", "bitis": "2026-12-31"}
        )
        assert cevap.status_code == 200

    def test_bozuk_imlec_sessizce_yok_sayilmaz(self, istemci: TestClient) -> None:
        cevap = istemci.get(f"{ONEK}/hareketler", params={"cursor": "bozuk!!!"})
        assert cevap.status_code == 400
        assert cevap.json()["hata"]["kod"] == "GECERSIZ_IMLEC"

    def test_imlec_sayfalamasi_ilerler(self, istemci: TestClient) -> None:
        ilk = istemci.get(f"{ONEK}/hareketler", params={"limit": 1}).json()
        assert len(ilk["hareketler"]) == 1
        # Tek gorunur islem var; ikinci sayfa olmamali.
        assert ilk["next_cursor"] is None


class TestKanitDrilldown:
    def test_hareket_kanitini_tasir(self, istemci: TestClient) -> None:
        """Karar K-04 - Kanitsiz finansal kayit uretilemez."""

        govde = istemci.get(f"{ONEK}/hareketler/{ISLEM_UUID}").json()
        assert len(govde["kanitlar"]) == 1
        kanit = govde["kanitlar"][0]
        assert kanit["kayit_turu"] == "KART_EKSTRESI_SATIRI"
        assert kanit["sayfa_no"] == 2
        # Hangi parser surumunun urettigi GORUNUR olmali.
        assert kanit["isleyici_surumu"] == "3.0"

    def test_ham_metin_kanit_olarak_doner(self, istemci: TestClient) -> None:
        govde = istemci.get(f"{ONEK}/hareketler/{ISLEM_UUID}").json()
        assert "ORNEK ISYERI" in govde["kanitlar"][0]["ham_metin"]


DOSYA_UUID_SORGUSU = "SELECT uuid FROM kaynak_dosya LIMIT 1"


class TestUrunUclari:
    def test_urun_listesi_hareket_sayisi_tasir(self, istemci: TestClient) -> None:
        govde = istemci.get(f"{ONEK}/finansal-urunler").json()
        assert len(govde["urunler"]) == 1
        urun = govde["urunler"][0]
        assert urun["uuid"] == URUN_UUID
        # IPTAL islem sayilmaz.
        assert urun["hareket_sayisi"] == 1

    def test_urun_detayi_maskeli_referans_doner(self, istemci: TestClient) -> None:
        """Karar K-09 - Tam referans HICBIR cevapta yer almaz."""

        govde = istemci.get(f"{ONEK}/finansal-urunler/{URUN_UUID}").json()
        assert govde["gorunen_ad"] == "KART_HESABI *7373"
        for referans in govde["referanslar"]:
            assert set(referans) == {"referans_turu", "referans_sonu"}
            assert len(referans["referans_sonu"]) == 4

    def test_urun_detayi_iptal_islemi_saymaz(self, istemci: TestClient) -> None:
        govde = istemci.get(f"{ONEK}/finansal-urunler/{URUN_UUID}").json()
        ozet = govde["hareket_ozeti"]
        assert ozet["hareket_sayisi"] == 1
        assert ozet["cikis_toplami"] == "250.00"

    def test_bilinmeyen_urun_detayi_hata_doner(self, istemci: TestClient) -> None:
        cevap = istemci.get(f"{ONEK}/finansal-urunler/00000000-0000-0000-0000-000000000000")
        assert cevap.status_code == 404
        assert cevap.json()["hata"]["kod"] == "URUN_BULUNAMADI"


class TestKaynakUclari:
    def _dosya_uuid(self, istemci: TestClient) -> str:
        govde = istemci.get(f"{ONEK}/importlar").json()
        assert govde["importlar"]
        return govde["importlar"][0]["uuid"]

    def test_import_listesi_durum_dagilimi_tasir(self, istemci: TestClient) -> None:
        govde = istemci.get(f"{ONEK}/importlar").json()
        assert govde["toplam"] == 1
        assert govde["durum_dagilimi"] == {"TAMAMLANDI": 1}
        assert govde["importlar"][0]["belge_ailesi"] == "KART_EKSTRESI_PDF"

    def test_import_durum_filtresi_calisir(self, istemci: TestClient) -> None:
        bos = istemci.get(f"{ONEK}/importlar", params={"durum": "KARANTINA"}).json()
        assert bos["importlar"] == []
        # Toplam ve dagilim FILTREDEN ETKILENMEZ; kapsam gizlenmez.
        assert bos["toplam"] == 1

    def test_kaynak_detayi_gercek_dosya_adi_tasimaz(self, istemci: TestClient) -> None:
        """Kural A-06 - P3 alanlar HICBIR cevapta yer almaz."""

        import_govdesi = istemci.get(f"{ONEK}/importlar").json()
        assert import_govdesi["importlar"]
        # Dosya uuid'ini dogrudan sorgudan al.
        from sqlalchemy import text as sql

        oturum = next(istemci.app.dependency_overrides[v2_oturumu]())
        dosya_uuid = oturum.execute(sql(DOSYA_UUID_SORGUSU)).scalar()

        govde = istemci.get(f"{ONEK}/kaynaklar/{dosya_uuid}").json()
        assert govde["gorunen_ad"] == "Kart [00000001]"
        metin = json.dumps(govde)
        assert "orijinal_ad" not in metin
        assert "saklanan_yol" not in metin
        # Tam sha256 de bir kimlikleyicidir; yalniz onod doner.
        assert len(govde["icerik_ozeti_onodu"]) == 12

    def test_kaynak_detayi_guncel_islemeyi_isaretler(self, istemci: TestClient) -> None:
        """Kanit zinciri APPEND_ONLY; hangi kosu canonical akista, gorunur."""

        from sqlalchemy import text as sql

        oturum = next(istemci.app.dependency_overrides[v2_oturumu]())
        dosya_uuid = oturum.execute(sql(DOSYA_UUID_SORGUSU)).scalar()

        govde = istemci.get(f"{ONEK}/kaynaklar/{dosya_uuid}").json()
        guncel = [i for i in govde["islemeler"] if i["guncel_mi"]]
        assert len(guncel) == 1
        assert guncel[0]["isleyici_surumu"] == "3.0"

    def test_bilinmeyen_kaynak_hata_doner(self, istemci: TestClient) -> None:
        cevap = istemci.get(f"{ONEK}/kaynaklar/00000000-0000-0000-0000-000000000000")
        assert cevap.status_code == 404
        assert cevap.json()["hata"]["kod"] == "KAYNAK_BULUNAMADI"


class TestDashboard:
    def test_hesaplanamayan_deger_null_doner_ve_gerekce_tasir(self, istemci: TestClient) -> None:
        """Eksik veriden toplam UYDURULMAZ; neden hesaplanamadigi soylenir."""

        govde = istemci.get(f"{ONEK}/dashboard").json()
        assert govde["varlik_ozeti"]["toplam_borc"] is None
        assert govde["varlik_ozeti"]["net_varlik"] is None
        alanlar = {not_u["alan"] for not_u in govde["kapsam"]}
        assert {"toplam_borc", "net_varlik"} <= alanlar
        for not_u in govde["kapsam"]:
            assert not_u["neden"]

    def test_iptal_islem_donem_ozetine_girmez(self, istemci: TestClient) -> None:
        govde = istemci.get(
            f"{ONEK}/dashboard",
            params={"donem_baslangici": "2026-01-01", "donem_bitisi": "2026-12-31"},
        ).json()
        assert govde["donem_ozeti"]["donem_gideri"] == "250.00"

    def test_ters_donem_reddedilir(self, istemci: TestClient) -> None:
        cevap = istemci.get(
            f"{ONEK}/dashboard",
            params={"donem_baslangici": "2026-12-01", "donem_bitisi": "2026-01-01"},
        )
        assert cevap.status_code == 400
        assert cevap.json()["hata"]["kod"] == "GECERSIZ_TARIH_ARALIGI"

    def test_eski_donem_reddedilmez(self, istemci: TestClient) -> None:
        """Karar K-08."""

        cevap = istemci.get(
            f"{ONEK}/dashboard",
            params={"donem_baslangici": "2019-01-01", "donem_bitisi": "2019-12-31"},
        )
        assert cevap.status_code == 200


class TestAylikAkis:
    """Grafigin serisi ile panonun ozeti AYNI kaynaktan gelmelidir."""

    DONEM = {"baslangic": "2026-01-01", "bitis": "2026-12-31"}

    def test_seri_toplami_panonun_donem_ozetine_esittir(self, istemci: TestClient) -> None:
        """Iki ekran ayni donem icin FARKLI sayi gosteremez.

        Grafik ayri bir sorgudan beslenir; kurallari (transfer harici,
        iptal gizli) panodan ayrisirsa kullanici hangisine inanacagini
        bilemez. Esitlik iddia degil, olcum.
        """

        akis = istemci.get(f"{ONEK}/aylik-akis", params=self.DONEM).json()
        pano = istemci.get(
            f"{ONEK}/dashboard",
            params={
                "donem_baslangici": self.DONEM["baslangic"],
                "donem_bitisi": self.DONEM["bitis"],
            },
        ).json()

        gelir = sum((Decimal(ay["gelir"]) for ay in akis["aylar"]), Decimal("0"))
        gider = sum((Decimal(ay["gider"]) for ay in akis["aylar"]), Decimal("0"))
        assert str(gelir) == pano["donem_ozeti"]["donem_geliri"]
        assert str(gider) == pano["donem_ozeti"]["donem_gideri"]

    def test_iptal_islem_seriye_girmez(self, istemci: TestClient) -> None:
        govde = istemci.get(f"{ONEK}/aylik-akis", params=self.DONEM).json()
        assert len(govde["aylar"]) == 1
        assert govde["aylar"][0]["ay"] == "2026-03"
        assert govde["aylar"][0]["gider"] == "250.00"

    def test_olcek_sunucudan_gelir(self, istemci: TestClient) -> None:
        """Arayuz olcegi kendi hesaplasa parayi sayiya cevirmek zorunda kalirdi."""

        govde = istemci.get(f"{ONEK}/aylik-akis", params=self.DONEM).json()
        assert govde["en_yuksek"] == "250.00"
        assert isinstance(govde["en_yuksek"], str)

    def test_ters_aralik_reddedilir(self, istemci: TestClient) -> None:
        cevap = istemci.get(
            f"{ONEK}/aylik-akis",
            params={"baslangic": "2026-12-01", "bitis": "2026-01-01"},
        )
        assert cevap.status_code == 400
        assert cevap.json()["hata"]["kod"] == "GECERSIZ_TARIH_ARALIGI"

    def test_alt_sinir_yoktur(self, istemci: TestClient) -> None:
        """Kural A-07."""

        cevap = istemci.get(f"{ONEK}/aylik-akis", params={"baslangic": "2019-01-01"})
        assert cevap.status_code == 200


class TestUrunDagilimi:
    """Cikis paylari, donem giderinin ayni kaynaktan dagilimidir."""

    DONEM = {"baslangic": "2026-01-01", "bitis": "2026-12-31"}

    def test_paylarin_toplami_donem_giderine_esittir(self, istemci: TestClient) -> None:
        """Bir pasta diliminin toplami butunu vermelidir.

        Dagilim ayri bir sorgudan beslenir; kurallari (transfer harici,
        iptal gizli) panodan ayrisirsa dilimler toplandiginda gider
        tutmaz ve grafik sessizce yanlis bir resim cizer.
        """

        dagilim = istemci.get(f"{ONEK}/urun-dagilimi", params=self.DONEM).json()
        pano = istemci.get(
            f"{ONEK}/dashboard",
            params={
                "donem_baslangici": self.DONEM["baslangic"],
                "donem_bitisi": self.DONEM["bitis"],
            },
        ).json()

        toplam = sum((Decimal(pay["tutar"]) for pay in dagilim["paylar"]), Decimal("0"))
        assert str(toplam) == pano["donem_ozeti"]["donem_gideri"]
        assert dagilim["toplam"] == pano["donem_ozeti"]["donem_gideri"]

    def test_buyukten_kucuge_siralanir(self, istemci: TestClient) -> None:
        govde = istemci.get(f"{ONEK}/urun-dagilimi", params=self.DONEM).json()
        tutarlar = [Decimal(pay["tutar"]) for pay in govde["paylar"]]
        assert tutarlar == sorted(tutarlar, reverse=True)

    def test_iptal_islem_dagilima_girmez(self, istemci: TestClient) -> None:
        govde = istemci.get(f"{ONEK}/urun-dagilimi", params=self.DONEM).json()
        assert len(govde["paylar"]) == 1
        assert govde["paylar"][0]["tutar"] == "250.00"

    def test_islem_sayisi_donem_ozetinde_doner(self, istemci: TestClient) -> None:
        """V1'in dorduncu KPI'si islem sayisiydi; ozet onu da tasimali."""

        govde = istemci.get(
            f"{ONEK}/dashboard",
            params={
                "donem_baslangici": self.DONEM["baslangic"],
                "donem_bitisi": self.DONEM["bitis"],
            },
        ).json()
        assert govde["donem_ozeti"]["islem_sayisi"] == 1


class TestYaklasanOdemeler:
    """Vade projeksiyonunun API yuzeyi."""

    def _vade_kur(self, istemci: TestClient, **alanlar: object) -> None:
        """Bir yukumluluk ve vadesi olustur."""

        from sqlalchemy import text as sql

        oturum = next(istemci.app.dependency_overrides[v2_oturumu]())
        oturum.execute(
            sql(
                "INSERT INTO yukumluluk (id, finansal_urun_id, yukumluluk_turu, "
                "tekrar_deseni, durum, baslik, versiyon_no, uuid, olusturulma_zamani, "
                "olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES (1, 1, "
                "'KREDI_TAKSITI', 'AYLIK', 'AKTIF', 'Ornek kredi taksiti', 1, "
                "gen_random_uuid(), now(), 1) ON CONFLICT DO NOTHING"
            )
        )
        # Vade tarihi PYTHON'un tarihinden turetilir, veritabaninin
        # `CURRENT_DATE`'inden degil. Uygulama "bugun"u kendi saatinde
        # (`date.today()`) hesaplar; veritabani baska bir zaman diliminde
        # olabilir ve gece yarisindan sonraki birkac saatte iki taraf
        # FARKLI gunde olur. Iki saatli bir test, gunde birkac saat
        # yaniltici biçimde kirilir.
        gun = int(alanlar.pop("gun"))  # type: ignore[call-overload]
        alanlar["vade"] = date.today() + timedelta(days=gun)
        oturum.execute(
            sql(
                "INSERT INTO yukumluluk_donemi (yukumluluk_id, vade_tarihi, "
                "toplam_odeme_tutari, para_birimi, durum, versiyon_no, uuid, "
                "olusturulma_zamani, olusturan_kullanici_id) VALUES (1, "
                "CAST(:vade AS date), CAST(:tutar AS numeric), 'TRY', "
                ":durum, 1, gen_random_uuid(), now(), 1)"
            ),
            alanlar,
        )
        oturum.commit()

    def test_gecikmis_vade_ufkun_disinda_kalsa_da_gorunur(self, istemci: TestClient) -> None:
        """Gecmis bir vade, gelecekteki vadelerden daha aciltir."""

        self._vade_kur(istemci, gun=-10, tutar="500.00", durum="BEKLIYOR")
        govde = istemci.get(f"{ONEK}/yaklasan-odemeler", params={"ufuk_gunu": 5}).json()
        assert len(govde["gruplar"]["gecikmis"]) == 1

    def test_belirsiz_vade_gizlenmez(self, istemci: TestClient) -> None:
        """Kullanicinin eksik veriyi gormesi bir KABUL KRITERIDIR."""

        self._vade_kur(istemci, gun=3, tutar=None, durum="BELIRSIZ")
        govde = istemci.get(f"{ONEK}/yaklasan-odemeler").json()
        belirsizler = govde["gruplar"]["belirsiz"]
        assert len(belirsizler) == 1
        assert belirsizler[0]["toplam_odeme_tutari"] is None
        assert belirsizler[0]["aciklama"]
        # Tutari bilinmeyen vade TOPLAMA GIRMEZ; girseydi toplam
        # oldugundan kucuk gorunurdu ve bu gorunmezdi.
        assert govde["toplam"]["adet"] == 0

    def test_kalan_turetilir(self, istemci: TestClient) -> None:
        self._vade_kur(istemci, gun=3, tutar="1000.00", durum="BEKLIYOR")
        govde = istemci.get(f"{ONEK}/yaklasan-odemeler").json()
        vade = govde["gruplar"]["bu_hafta"][0]
        assert vade["odenen"] == "0.00"
        assert vade["kalan"] == "1000.00"

    def test_takvim_ay_bicimini_dogrular(self, istemci: TestClient) -> None:
        cevap = istemci.get(f"{ONEK}/takvim", params={"ay": "2026-13"})
        assert cevap.status_code == 400

    def test_yukumluluk_kalani_TURETILIR(self, istemci: TestClient) -> None:
        """Saklanmis bir kalan, odeme eslesmesi degisince sessizce eskir."""

        self._vade_kur(istemci, gun=3, tutar="1000.00", durum="BEKLIYOR")
        self._vade_kur(istemci, gun=33, tutar="1500.00", durum="BEKLIYOR")
        govde = istemci.get(f"{ONEK}/yukumluluklar").json()
        assert govde["toplam"] == 1
        satir = govde["yukumluluklar"][0]
        assert satir["vade_sayisi"] == 2
        assert satir["bekleyen_vade"] == 2
        assert satir["kalan_toplam"] == "2500.00"
        assert govde["kalan_genel_toplam"] == "2500.00"

    def test_tutari_bilinmeyen_vade_kalana_GIRMEZ(self, istemci: TestClient) -> None:
        """Girseydi kalan oldugundan kucuk gorunur ve bu gorunmezdi."""

        self._vade_kur(istemci, gun=3, tutar="1000.00", durum="BEKLIYOR")
        self._vade_kur(istemci, gun=10, tutar=None, durum="BELIRSIZ")
        satir = istemci.get(f"{ONEK}/yukumluluklar").json()["yukumluluklar"][0]
        assert satir["vade_sayisi"] == 2
        assert satir["bekleyen_vade"] == 1
        assert satir["kalan_toplam"] == "1000.00"

    def test_takvim_gunleri_gruplar(self, istemci: TestClient) -> None:
        self._vade_kur(istemci, gun=1, tutar="250.00", durum="BEKLIYOR")
        yarin = date.today() + timedelta(days=1)
        govde = istemci.get(
            f"{ONEK}/takvim", params={"ay": f"{yarin.year:04d}-{yarin.month:02d}"}
        ).json()
        tarihler = [gun["tarih"] for gun in govde["gunler"]]
        assert yarin.isoformat() in tarihler


class TestMaskeleme:
    """Kural A-06 - Tam kart numarasi API yuzeyinde DONMEZ.

    Olculen gercek durum: banka hareket aciklamalari tam kart numarasi
    icerebiliyor ("15.195,096587830090947373 Kredi Kart Odeme"). Ham
    metin KANITTIR ve kaynak zincirinde durur; ama disariya cikmaz.
    """

    def test_uzun_rakam_dizisi_maskelenir(self) -> None:
        from akilli_kasa.v2.api.maskeleme import metni_maskele

        cikti = metni_maskele("-537,00 15.195,096587830090947373 Kredi Kart Odeme")
        assert "6587830090947373" not in cikti
        assert cikti.endswith("7373 Kredi Kart Odeme")

    def test_kisa_rakamlar_bozulmaz(self) -> None:
        from akilli_kasa.v2.api.maskeleme import metni_maskele

        assert metni_maskele("ODEME 1234 TL") == "ODEME 1234 TL"
        assert metni_maskele("FATURA 123456789012") == "FATURA 123456789012"

    def test_bos_deger_korunur(self) -> None:
        from akilli_kasa.v2.api.maskeleme import metni_maskele

        assert metni_maskele(None) is None
        assert metni_maskele("") == ""


class TestMutabakatUclari:
    def _aday_kur(self, istemci: TestClient) -> str:
        from sqlalchemy import text as sql

        oturum = next(istemci.app.dependency_overrides[v2_oturumu]())
        oturum.execute(
            sql(
                "INSERT INTO mutabakat_adayi (sol_kaynak_kayit_id, sag_kaynak_kayit_id, "
                "aday_turu, skor, durum, versiyon_no, uuid, olusturulma_zamani, "
                "olusturan_kullanici_id) VALUES (1, 2, 'KART_ODEMESI', 0.95, 'ACIK', 1, "
                "gen_random_uuid(), now(), 1) ON CONFLICT DO NOTHING"
            )
        )
        oturum.commit()
        govde = istemci.get(f"{ONEK}/mutabakat-adaylari").json()
        return govde["adaylar"][0]["uuid"]

    def test_skor_dagilimi_esik_secimi_icin_doner(self, istemci: TestClient) -> None:
        """Risk R-05 - Esik ancak gercek dagilim gorulduginde secilir."""

        self._aday_kur(istemci)
        govde = istemci.get(f"{ONEK}/mutabakat-adaylari").json()
        assert govde["skor_dagilimi"]
        assert govde["durum_dagilimi"]

    def test_gecersiz_karar_reddedilir(self, istemci: TestClient) -> None:
        aday_uuid = self._aday_kur(istemci)
        cevap = istemci.post(
            f"{ONEK}/mutabakat-adaylari/{aday_uuid}/karar", json={"karar": "BELKI"}
        )
        assert cevap.status_code == 422

    def test_bilinmeyen_aday_hata_doner(self, istemci: TestClient) -> None:
        cevap = istemci.post(
            f"{ONEK}/mutabakat-adaylari/00000000-0000-0000-0000-000000000000/karar",
            json={"karar": "REDDEDILDI"},
        )
        assert cevap.status_code == 404
        assert cevap.json()["hata"]["kod"] == "KAYNAK_BULUNAMADI"

    def test_birlestirilemeyen_aday_cakisma_doner(self, istemci: TestClient) -> None:
        """Bir tarafi canonical islem uretmemis aday BIRLESTIRILEMEZ."""

        aday_uuid = self._aday_kur(istemci)
        cevap = istemci.post(
            f"{ONEK}/mutabakat-adaylari/{aday_uuid}/karar", json={"karar": "ONAYLANDI"}
        )
        assert cevap.status_code == 409
        assert cevap.json()["hata"]["kod"] == "GECERSIZ_KARAR"


class TestBordroUclari:
    """Karar K-08 - 2022 bordrosu erisilebilir olmali (bulgu B-23).

    Legacy'de sekiz endpoint `Query(2026, ge=2026)` imzasi tasiyordu ve
    2022 bordrosu HIC gorulemiyordu.
    """

    def _bordro_kur(self, istemci: TestClient) -> None:
        from sqlalchemy import text as sql

        oturum = next(istemci.app.dependency_overrides[v2_oturumu]())
        for sql_metni in (
            "INSERT INTO kisi (id, ad, soyad, versiyon_no, uuid, olusturulma_zamani, "
            "olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES (1, 'Mehmet', "
            "'Karacan', 1, gen_random_uuid(), now(), 1) ON CONFLICT DO NOTHING",
            "INSERT INTO personel (id, kisi_id, versiyon_no, uuid, olusturulma_zamani, "
            "olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES (1, 1, 1, "
            "gen_random_uuid(), now(), 1) ON CONFLICT DO NOTHING",
            "INSERT INTO istihdam (id, personel_id, kurum_id, durum, baslangic_tarihi, "
            "versiyon_no, uuid, olusturulma_zamani, olusturan_kullanici_id) OVERRIDING "
            "SYSTEM VALUE VALUES (1, 1, 1, 'AKTIF', DATE '2022-11-14', 1, "
            "gen_random_uuid(), now(), 1) ON CONFLICT DO NOTHING",
            "INSERT INTO bordro_kaydi (istihdam_id, kaynak_dosya_id, donem_yili, donem_ayi, "
            "brut_kazanc, net_odenen, para_birimi, uuid, olusturulma_zamani, "
            "olusturan_kullanici_id) VALUES (1, 1, 2022, 12, 38779.87, 21037.00, 'TRY', "
            "gen_random_uuid(), now(), 1) ON CONFLICT DO NOTHING",
        ):
            oturum.execute(sql(sql_metni))
        oturum.commit()

    def test_2022_bordrosu_erisilebilir(self, istemci: TestClient) -> None:
        self._bordro_kur(istemci)
        govde = istemci.get(f"{ONEK}/bordrolar", params={"yil": 2022}).json()
        assert govde["toplam"] == 1
        assert govde["bordrolar"][0]["donem_yili"] == 2022

    def test_net_toplam_string_doner(self, istemci: TestClient) -> None:
        """Kural A-04."""

        self._bordro_kur(istemci)
        govde = istemci.get(f"{ONEK}/bordrolar").json()
        assert isinstance(govde["net_toplam"], str)
        assert govde["net_toplam"] == "21037.00"

    def test_bordro_detayi_kapsam_notu_tasir(self, istemci: TestClient) -> None:
        """Toplamlar kalem toplamindan TURETILMEZ; cevap bunu soyler."""

        self._bordro_kur(istemci)
        liste = istemci.get(f"{ONEK}/bordrolar").json()
        detay = istemci.get(f"{ONEK}/bordrolar/{liste['bordrolar'][0]['uuid']}").json()
        assert "TÜRETİLMEZ" in detay["kapsam_notu"]
        assert detay["brut_kazanc"] == "38779.87"

    def test_bilinmeyen_bordro_hata_doner(self, istemci: TestClient) -> None:
        cevap = istemci.get(f"{ONEK}/bordrolar/00000000-0000-0000-0000-000000000000")
        assert cevap.status_code == 404
        assert cevap.json()["hata"]["kod"] == "BORDRO_BULUNAMADI"


class TestKartHareketleri:
    """Karar K-06 - Tekil kart filtresi eksik veri gosterebilir.

    `kapsam_uyarisi` ZORUNLUDUR ve bos bir uyari degil bir OLCUMDUR.
    """

    def _kart_kur(self, istemci: TestClient, *, belirsiz: bool = False) -> tuple[str, str]:
        """Kart hesabi, kart ve iki ekstre satiri kur."""

        from sqlalchemy import text as sql

        oturum = next(istemci.app.dependency_overrides[v2_oturumu]())
        oturum.execute(
            sql(
                "INSERT INTO kart_hesabi (id, finansal_urun_id, durum, versiyon_no, uuid, "
                "olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES "
                "(1, 1, 'AKTIF', 1, gen_random_uuid(), now(), 1) ON CONFLICT DO NOTHING"
            )
        )
        oturum.execute(
            sql(
                "INSERT INTO kisi (id, ad, soyad, versiyon_no, uuid, olusturulma_zamani, "
                "olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES (1, 'Mehmet', "
                "'Karacan', 1, gen_random_uuid(), now(), 1) ON CONFLICT DO NOTHING"
            )
        )
        oturum.execute(
            sql(
                "INSERT INTO kart (id, kart_hesabi_id, kart_hamili_kisi_id, kart_sonu, "
                "kart_turu, kart_formu, hamil_turu, durum, gorunen_ad, versiyon_no, uuid, "
                "olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES "
                "(1, 1, 1, '7373', 'KREDI', 'FIZIKSEL', 'ASIL', 'AKTIF', 'Kart ****7373', 1, "
                "gen_random_uuid(), now(), 1) ON CONFLICT DO NOTHING"
            )
        )
        oturum.execute(
            sql(
                "INSERT INTO kart_ekstresi (id, kart_hesabi_id, kaynak_dosya_id, "
                "donem_baslangici, donem_bitisi, hesap_kesim_tarihi, son_odeme_tarihi, "
                "para_birimi, uuid, olusturulma_zamani, olusturan_kullanici_id) OVERRIDING "
                "SYSTEM VALUE VALUES (1, 1, 1, DATE '2026-02-01', DATE '2026-02-28', "
                "DATE '2026-02-28', DATE '2026-03-10', 'TRY', gen_random_uuid(), now(), 1) "
                "ON CONFLICT DO NOTHING"
            )
        )
        oturum.execute(
            sql(
                "INSERT INTO kart_ekstresi_satiri (kart_ekstresi_id, kart_hesabi_id, kart_id, "
                "kaynak_kayit_id, sira_no, islem_tarihi, satir_turu, yon, tutar, para_birimi, "
                "kart_cozumleme_yontemi, kalite_durumu, aciklama, uuid, olusturulma_zamani, "
                "olusturan_kullanici_id) VALUES (1, 1, 1, 1, 1, DATE '2026-02-10', 'HARCAMA', "
                "'-', 250.00, 'TRY', 'BOLUM_BAGLAMI', 'TAM', 'ORNEK ISYERI', "
                "gen_random_uuid(), now(), 1)"
            )
        )
        if belirsiz:
            oturum.execute(
                sql(
                    "INSERT INTO kart_ekstresi_satiri (kart_ekstresi_id, kart_hesabi_id, "
                    "kart_id, kaynak_kayit_id, sira_no, islem_tarihi, satir_turu, yon, tutar, "
                    "para_birimi, kart_cozumleme_yontemi, kalite_durumu, aciklama, uuid, "
                    "olusturulma_zamani, olusturan_kullanici_id) VALUES (1, 1, NULL, 2, 2, "
                    "DATE '2026-02-11', 'HARCAMA', '-', 400.00, 'TRY', 'COZULEMEDI', "
                    "'KART_BELIRSIZ', 'BELIRSIZ SATIR', gen_random_uuid(), now(), 1)"
                )
            )
        oturum.commit()
        kart_uuid = istemci.get(f"{ONEK}/kartlar").json()[0]["uuid"]
        return URUN_UUID, kart_uuid

    def test_hesap_gorunumu_belirsiz_satiri_DAHIL_eder(self, istemci: TestClient) -> None:
        """Karti bilinmese de o hesabin harcamasidir."""

        urun_uuid, _ = self._kart_kur(istemci, belirsiz=True)
        govde = istemci.get(f"{ONEK}/kart-hesaplari/{urun_uuid}/hareketler").json()
        assert len(govde["satirlar"]) == 2
        assert govde["toplam"]["harcama"] == "650.00"
        assert "DAHILDIRLER" in govde["kapsam_uyarisi"]["mesaj"]

    def test_tekil_kart_gorunumu_belirsiz_satiri_GOSTERMEZ(self, istemci: TestClient) -> None:
        _, kart_uuid = self._kart_kur(istemci, belirsiz=True)
        govde = istemci.get(f"{ONEK}/kartlar/{kart_uuid}/hareketler").json()
        assert len(govde["satirlar"]) == 1
        assert govde["toplam"]["harcama"] == "250.00"

    def test_kapsam_uyarisi_eksigi_OLCEREK_bildirir(self, istemci: TestClient) -> None:
        """Bos bir uyari degil, bir olcum."""

        _, kart_uuid = self._kart_kur(istemci, belirsiz=True)
        uyari = istemci.get(f"{ONEK}/kartlar/{kart_uuid}/hareketler").json()["kapsam_uyarisi"]
        assert uyari["kart_belirsiz_satir"] == 1
        assert uyari["kart_belirsiz_tutar"] == "400.00"
        assert "GORUNMEZLER" in uyari["mesaj"]

    def test_belirsiz_satir_yoksa_uyari_bunu_soyler(self, istemci: TestClient) -> None:
        _, kart_uuid = self._kart_kur(istemci)
        uyari = istemci.get(f"{ONEK}/kartlar/{kart_uuid}/hareketler").json()["kapsam_uyarisi"]
        assert uyari["kart_belirsiz_satir"] == 0
        assert uyari["kart_belirsiz_tutar"] == "0.00"

    def test_bilinmeyen_kart_hata_doner(self, istemci: TestClient) -> None:
        cevap = istemci.get(f"{ONEK}/kartlar/00000000-0000-0000-0000-000000000000/hareketler")
        assert cevap.status_code == 404
        assert cevap.json()["hata"]["kod"] == "KAYNAK_BULUNAMADI"
