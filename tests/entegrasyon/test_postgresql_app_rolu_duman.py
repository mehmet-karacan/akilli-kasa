"""Gercek FastAPI uygulamasinin izole `akilli_kasa_app` rolu duman testi.

Uygulama ayri bir subprocess'te `AKILLI_KASA_CALISMA_PROFILI=postgres_pilot` ve
`AKILLI_KASA_DB_URL=AKILLI_KASA_APP_DB_URL` ile import edilir; boylece test surecinin
kendi ayar/DB durumu etkilenmez. `AKILLI_KASA_APP_DB_URL`, gercek pilot veritabani
degil `AKILLI_KASA_TEST_POSTGRES_URL` icindeki contract-test veritabanina isaret
edecek sekilde cagiran tarafindan (bkz. scripts/postgres_local.py) turetilir; boylece
bu duman testinin yazma islemleri yalniz contract-test veritabanini etkiler.
"""

import io
import os
import socket
import subprocess
import sys
import time
import uuid
import zipfile
from decimal import Decimal
from pathlib import Path

import httpx
import psycopg
import pytest
from sqlalchemy import select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from akilli_kasa.db.session import engine_olustur
from akilli_kasa.domain.models import IslemKaynagi, KaynakDosya, KaynakIsleme, KaynakKayit
from akilli_kasa.kimlik.models import Kisi, Kullanici
from akilli_kasa.kurum.models import Kurum
from akilli_kasa.mutabakat_hedef.models import (
    IslemKarsiTarafi,
    IslemKategoriAtamasi,
    KarsiTaraf,
    KategoriTanimi,
    KayitMutabakatAdayi,
    MutabakatKarari,
)
from akilli_kasa.rapor_hedef.service import kategori_ozeti as rapor_hedef_kategori_ozeti

ROOT = Path(__file__).resolve().parents[2]

APP_DB_URL = os.getenv("AKILLI_KASA_APP_DB_URL")
SETUP_DB_URL = os.getenv("AKILLI_KASA_TEST_SETUP_DB_URL")
pytestmark = pytest.mark.skipif(
    not APP_DB_URL or not SETUP_DB_URL,
    reason="App ve izole kurulum URL'leri ile PostgreSQL duman testi etkinlestirilmedi",
)


def _bos_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _sunucuyu_bekle(process: subprocess.Popen[str], port: int, *, zaman_asimi: float = 20) -> None:
    bitis = time.monotonic() + zaman_asimi
    while time.monotonic() < bitis:
        if process.poll() is not None:
            cikti = process.stdout.read() if process.stdout else ""
            raise AssertionError(f"Uygulama subprocess'i erken sonlandi:\n{cikti}")
        try:
            yanit = httpx.get(f"http://127.0.0.1:{port}/api/v1/saglik", timeout=0.5)
        except httpx.HTTPError:
            time.sleep(0.2)
            continue
        if yanit.status_code == 200:
            return
        time.sleep(0.2)
    process.kill()
    cikti = process.stdout.read() if process.stdout else ""
    raise AssertionError(f"Uygulama subprocess'i zaman asiminda hazir olmadi:\n{cikti}")


ANALIZ_ENDPOINTLERI = (
    "/api/v1/analiz/ozet",
    "/api/v1/analiz/kategoriler",
    "/api/v1/analiz/aylar",
    "/api/v1/analiz/dashboard",
    "/api/v1/analiz/hareketler",
    "/api/v1/analiz/kisi-borclari",
    "/api/v1/analiz/finansal-urunler",
    "/api/v1/analiz/bordrolar",
    "/api/v1/analiz/banka-dosyalari",
)

KOLEKSIYON_ENDPOINTLERI = (
    "/api/v1/kaynak-dosyalari",
    "/api/v1/kaynak-kayitlari",
    "/api/v1/finansal-adaylar",
    "/api/v1/islemler",
    "/api/v1/hesaplar",
    "/api/v1/kategoriler",
    "/api/v1/isyerleri",
    "/api/v1/mutabakat-adaylari",
    "/api/v1/gelenler",
    "/api/v1/planlar?donem=2026-08",
)


def _yerel_test_aktorunu_hazirla() -> int:
    assert SETUP_DB_URL is not None
    engine = engine_olustur(SETUP_DB_URL)
    try:
        with Session(engine) as session:
            migration = session.scalar(
                select(Kullanici).where(Kullanici.kullanici_adi == "migration")
            )
            assert migration is not None
            owner = session.scalar(
                select(Kullanici).where(Kullanici.kullanici_adi == "local-owner")
            )
            if owner is None:
                person = Kisi(
                    ad="Sentetik",
                    soyad="Yerel Aktor",
                    olusturan_kullanici_id=migration.id,
                    versiyon_no=1,
                )
                session.add(person)
                session.flush()
                owner = Kullanici(
                    kisi_id=person.id,
                    kullanici_adi="local-owner",
                    gorunen_ad="Sentetik Yerel Aktor",
                    kullanici_turu="INSAN",
                    durum="AKTIF",
                    olusturan_kullanici_id=migration.id,
                    versiyon_no=1,
                )
                session.add(owner)
            bank = session.scalar(select(Kurum).where(Kurum.kurum_kodu == "DUMAN_TEST_BANKA"))
            if bank is None:
                bank = Kurum(
                    kurum_kodu="DUMAN_TEST_BANKA",
                    kurum_turu="BANKA",
                    durum="AKTIF",
                    kisa_ad="Duman Test Bankasi",
                    olusturan_kullanici_id=migration.id,
                    versiyon_no=1,
                )
                session.add(bank)
                session.flush()
            karsi_kisi = session.scalar(
                select(Kisi).where(Kisi.ad == "Duman", Kisi.soyad == "Test Kisisi")
            )
            if karsi_kisi is None:
                karsi_kisi = Kisi(
                    ad="Duman",
                    soyad="Test Kisisi",
                    olusturan_kullanici_id=migration.id,
                    versiyon_no=1,
                )
                session.add(karsi_kisi)
                session.flush()
            session.commit()
            return bank.id, owner.kisi_id, karsi_kisi.id
    finally:
        engine.dispose()


def test_akilli_kasa_app_rolu_analiz_ekran_endpointlerini_basariyla_calistirir(
    tmp_path: Path,
) -> None:
    assert APP_DB_URL is not None
    url = make_url(APP_DB_URL)
    assert url.username == "akilli_kasa_app"
    test_banka_id, sahip_kisi_id, karsi_kisi_id = _yerel_test_aktorunu_hazirla()

    sslmode = url.query.get("sslmode", "prefer")
    if isinstance(sslmode, tuple):
        sslmode = sslmode[0]
    with psycopg.connect(
        host=url.host,
        port=url.port,
        dbname=url.database,
        user=url.username,
        password=url.password,
        sslmode=sslmode,
    ) as baglanti:
        with baglanti.cursor() as imlec:
            imlec.execute("SELECT current_user")
            satir = imlec.fetchone()
            assert satir is not None
            assert satir[0] == "akilli_kasa_app"

    port = _bos_port()
    env = os.environ.copy()
    for secret_key in (
        "POSTGRES_PASSWORD",
        "AKILLI_KASA_TEST_SETUP_DB_URL",
        "AKILLI_KASA_TEST_POSTGRES_URL",
        "AKILLI_KASA_MIGRATION_DB_URL",
        "AKILLI_KASA_APP_DB_URL",
        "AKILLI_KASA_READONLY_DB_URL",
    ):
        env.pop(secret_key, None)
    env["AKILLI_KASA_CALISMA_PROFILI"] = "postgres_pilot"
    env["AKILLI_KASA_DB_URL"] = APP_DB_URL
    gelenler_dizini = tmp_path / "gelenler"
    gelenler_dizini.mkdir()
    env["AKILLI_KASA_GELENLER_DIZINI"] = str(gelenler_dizini)

    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "akilli_kasa.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        cwd=ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        _sunucuyu_bekle(process, port)
        kategoriler_endpoint_yaniti = None
        for yol in ANALIZ_ENDPOINTLERI + KOLEKSIYON_ENDPOINTLERI:
            yanit = httpx.get(f"http://127.0.0.1:{port}{yol}", timeout=10)
            assert yanit.status_code == 200, f"{yol} 200 donmedi: {yanit.status_code}"
            if yol == "/api/v1/analiz/kategoriler":
                kategoriler_endpoint_yaniti = yanit

        tarama_yaniti = httpx.post(f"http://127.0.0.1:{port}/api/v1/ice-aktarma/tara", timeout=10)
        assert tarama_yaniti.status_code == 200
        assert tarama_yaniti.json() == {
            "bulunan": 0,
            "islenen": 0,
            "karantina": 0,
            "atlanan": 0,
            "hatali": 0,
        }

        assert kategoriler_endpoint_yaniti is not None
        rapor_hedef_engine = engine_olustur(APP_DB_URL)
        try:
            with Session(rapor_hedef_engine) as rapor_hedef_session:
                beklenen_kategoriler = rapor_hedef_kategori_ozeti(
                    rapor_hedef_session, transaction_type="GIDER", year=2026
                )
        finally:
            rapor_hedef_engine.dispose()
        beklenen_kategoriler_json = [
            {
                "kategori": satir["kategori"],
                "tutar": float(satir["tutar"]),
                "islem_sayisi": satir["islem_sayisi"],
            }
            for satir in beklenen_kategoriler
        ]
        assert kategoriler_endpoint_yaniti.json() == beklenen_kategoriler_json, (
            "/api/v1/analiz/kategoriler cevabi rapor_hedef.service.kategori_ozeti "
            "normalize sonucundan farkli"
        )

        sentetik_ad = f"duman-testi-kategori-{uuid.uuid4().hex}"
        yazma_yaniti = httpx.post(
            f"http://127.0.0.1:{port}/api/v1/kategoriler",
            json={"ad": sentetik_ad, "tur": "GIDER"},
            timeout=10,
        )
        assert yazma_yaniti.status_code == 201, (
            f"POST /api/v1/kategoriler 201 donmedi: {yazma_yaniti.status_code}"
        )

        kategoriler_yaniti = httpx.get(f"http://127.0.0.1:{port}/api/v1/kategoriler", timeout=10)
        assert kategoriler_yaniti.status_code == 200
        kategori_adlari = {kategori["ad"] for kategori in kategoriler_yaniti.json()}
        assert sentetik_ad in kategori_adlari
        kategori_id = next(
            kategori["id"]
            for kategori in kategoriler_yaniti.json()
            if kategori["ad"] == sentetik_ad
        )
        kategori_engine = engine_olustur(APP_DB_URL)
        try:
            with Session(kategori_engine) as kategori_session:
                normalize_kategori = kategori_session.scalar(
                    select(KategoriTanimi).where(KategoriTanimi.id == kategori_id)
                )
                assert normalize_kategori is not None
                assert normalize_kategori.olusturan_kullanici_id is not None
        finally:
            kategori_engine.dispose()

        sentetik_uzanti = uuid.uuid4().hex

        hesap_yaniti = httpx.post(
            f"http://127.0.0.1:{port}/api/v1/hesaplar",
            json={
                "ad": f"duman-testi-hesap-{sentetik_uzanti}",
                "tur": "banka",
                "para_birimi": "TRY",
                "kurum_id": test_banka_id,
                "hesap_turu": "VADESIZ",
            },
            timeout=10,
        )
        assert hesap_yaniti.status_code == 201, (
            f"POST /api/v1/hesaplar 201 donmedi: {hesap_yaniti.status_code}"
        )
        hesap_id = hesap_yaniti.json()["id"]

        sentetik_isyeri_ad = f"duman-testi-isyeri-{sentetik_uzanti}"
        isyeri_yaniti = httpx.post(
            f"http://127.0.0.1:{port}/api/v1/isyerleri",
            json={"ad": sentetik_isyeri_ad},
            timeout=10,
        )
        assert isyeri_yaniti.status_code == 201, (
            f"POST /api/v1/isyerleri 201 donmedi: {isyeri_yaniti.status_code}"
        )

        kisiler_yaniti = httpx.get(f"http://127.0.0.1:{port}/api/v1/kisiler", timeout=10)
        assert kisiler_yaniti.status_code == 200
        kisi_idler = {kisi["id"] for kisi in kisiler_yaniti.json()}
        assert {sahip_kisi_id, karsi_kisi_id} <= kisi_idler

        borc_yaniti = httpx.post(
            f"http://127.0.0.1:{port}/api/v1/kisi-borclari",
            json={
                "alacakli_kisi_id": karsi_kisi_id,
                "borclu_kisi_id": sahip_kisi_id,
                "deger_birimi": "USD",
                "baslangic_tarihi": "2026-01-01",
                "ilk_miktar": "100",
                "aciklama": f"duman-testi-kisi-borcu-{sentetik_uzanti}",
            },
            timeout=10,
        )
        assert borc_yaniti.status_code == 201, (
            f"POST /api/v1/kisi-borclari 201 donmedi: {borc_yaniti.status_code} {borc_yaniti.text}"
        )
        borc_uuid = borc_yaniti.json()["uuid"]
        assert borc_yaniti.json()["kalan_miktar"] == 100.0

        kullandirim_yaniti = httpx.post(
            f"http://127.0.0.1:{port}/api/v1/kisi-borclari/{borc_uuid}/kullandirimlar",
            json={"tarih": "2026-01-15", "miktar": "50"},
            timeout=10,
        )
        assert kullandirim_yaniti.status_code == 201, (
            f"POST kullandirimlar 201 donmedi: {kullandirim_yaniti.status_code}"
        )
        assert kullandirim_yaniti.json()["kalan_miktar"] == 150.0

        odeme_yaniti = httpx.post(
            f"http://127.0.0.1:{port}/api/v1/kisi-borclari/{borc_uuid}/odemeler",
            json={
                "tarih": "2026-02-01",
                "odenen_miktar": "250",
                "odeme_deger_birimi": "TRY",
                "anapara_karsiligi_miktar": "25",
            },
            timeout=10,
        )
        assert odeme_yaniti.status_code == 201, (
            f"POST odemeler 201 donmedi: {odeme_yaniti.status_code}"
        )
        assert odeme_yaniti.json()["kalan_miktar"] == 125.0

        degerleme_yaniti = httpx.post(
            f"http://127.0.0.1:{port}/api/v1/kisi-borclari/{borc_uuid}/degerleme",
            json={"tl_birim_kuru_fiyati": "40", "kur_fiyat_kaynagi": "DUMAN_TESTI"},
            timeout=10,
        )
        assert degerleme_yaniti.status_code == 201, (
            f"POST degerleme 201 donmedi: {degerleme_yaniti.status_code}"
        )
        assert degerleme_yaniti.json()["son_degerleme"]["tl_karsiligi"] == 5000.0

        detay_yaniti = httpx.get(
            f"http://127.0.0.1:{port}/api/v1/kisi-borclari/{borc_uuid}", timeout=10
        )
        assert detay_yaniti.status_code == 200
        assert len(detay_yaniti.json()["odemeler"]) == 1

        iptal_yaniti = httpx.patch(
            f"http://127.0.0.1:{port}/api/v1/kisi-borclari/{borc_uuid}",
            json={"durum": "IPTAL", "aciklama": "Duman testi temizligi"},
            timeout=10,
        )
        assert iptal_yaniti.status_code == 200, (
            f"PATCH kisi-borclari 200 donmedi: {iptal_yaniti.status_code}"
        )
        assert iptal_yaniti.json()["durum"] == "IPTAL"

        acik_kisi_borclari_yaniti = httpx.get(
            f"http://127.0.0.1:{port}/api/v1/analiz/kisi-borclari", timeout=10
        )
        assert acik_kisi_borclari_yaniti.status_code == 200
        assert borc_uuid not in {x["uuid"] for x in acik_kisi_borclari_yaniti.json()}

        sentetik_donem = "2026-08"
        sentetik_plan_ad = f"duman-testi-plan-{sentetik_uzanti}"
        plan_yaniti = httpx.post(
            f"http://127.0.0.1:{port}/api/v1/planlar",
            json={
                "ad": sentetik_plan_ad,
                "donem": sentetik_donem,
                "hedef_tutar": "111.11",
                "para_birimi": "TRY",
                "kategori_id": kategori_id,
            },
            timeout=10,
        )
        assert plan_yaniti.status_code == 201, (
            f"POST /api/v1/planlar 201 donmedi: {plan_yaniti.status_code}"
        )
        plan_id = plan_yaniti.json()["id"]

        sentetik_aciklama = f"duman-testi-islem-{sentetik_uzanti}"
        islem_yaniti = httpx.post(
            f"http://127.0.0.1:{port}/api/v1/islemler",
            json={
                "tur": "GIDER",
                "islem_zamani": "2026-08-01T00:00:00+00:00",
                "tutar": "9.99",
                "para_birimi": "TRY",
                "aciklama": sentetik_aciklama,
                "kaynak_hesap_id": hesap_id,
            },
            timeout=10,
        )
        assert islem_yaniti.status_code == 201, (
            f"POST /api/v1/islemler 201 donmedi: {islem_yaniti.status_code}"
        )
        islem_id = islem_yaniti.json()["id"]

        belge_icerigi = b"Sentetik belge 15 TL"
        belge_yaniti = httpx.post(
            f"http://127.0.0.1:{port}/api/v1/gelenler",
            files={"belge": (f"sentetik-{sentetik_uzanti}.txt", belge_icerigi, "text/plain")},
            timeout=10,
        )
        assert belge_yaniti.status_code == 201, (
            f"POST /api/v1/gelenler 201 donmedi: {belge_yaniti.status_code}"
        )
        kaynak_id = belge_yaniti.json()["kaynak_id"]
        kaynak_detay_yaniti = httpx.get(
            f"http://127.0.0.1:{port}/api/v1/kaynak-dosyalari/{kaynak_id}", timeout=10
        )
        assert kaynak_detay_yaniti.status_code == 200
        assert kaynak_detay_yaniti.json()["id"] == kaynak_id
        kaynak_engine = engine_olustur(APP_DB_URL)
        try:
            with Session(kaynak_engine) as kaynak_session:
                kaynak = kaynak_session.get(KaynakDosya, kaynak_id)
                assert kaynak is not None
                isleme = kaynak_session.scalar(
                    select(KaynakIsleme).where(KaynakIsleme.kaynak_dosya_id == kaynak_id)
                )
                assert isleme is not None
                assert isleme.durum in {"TAMAMLANDI", "KARANTINA"}
                assert isleme.olusturan_kullanici_id is not None
                kaynak_kayitlari = list(
                    kaynak_session.scalars(
                        select(KaynakKayit).where(KaynakKayit.kaynak_dosya_id == kaynak_id)
                    )
                )
                assert len(kaynak_kayitlari) == 1
                assert all(kayit.kaynak_isleme_id == isleme.id for kayit in kaynak_kayitlari)
                kaynak_kayit_id = kaynak_kayitlari[0].id
        finally:
            kaynak_engine.dispose()

        isyeri_engine = engine_olustur(APP_DB_URL)
        try:
            with Session(isyeri_engine) as isyeri_session:
                isyeri = isyeri_session.scalar(
                    select(KarsiTaraf).where(KarsiTaraf.ad == sentetik_isyeri_ad)
                )
                assert isyeri is not None
                isyeri_id = isyeri.id
        finally:
            isyeri_engine.dispose()

        onay_yaniti = httpx.post(
            f"http://127.0.0.1:{port}/api/v1/finansal-adaylar/{kaynak_kayit_id}/onayla",
            json={
                "tur": "GIDER",
                "islem_zamani": "2026-08-19T10:00:00+03:00",
                "kaynak_hesap_id": hesap_id,
                "kategori_id": kategori_id,
                "isyeri_id": isyeri_id,
            },
            timeout=10,
        )
        assert onay_yaniti.status_code == 201, (
            f"POST /api/v1/finansal-adaylar/{{id}}/onayla 201 donmedi: "
            f"{onay_yaniti.status_code} {onay_yaniti.text}"
        )
        onayli_islem_id = onay_yaniti.json()["id"]
        onay_engine = engine_olustur(APP_DB_URL)
        try:
            with Session(onay_engine) as onay_session:
                assert onay_session.scalar(
                    select(IslemKaynagi.id).where(
                        IslemKaynagi.islem_id == onayli_islem_id,
                        IslemKaynagi.kaynak_kayit_id == kaynak_kayit_id,
                    )
                )
                assert onay_session.scalar(
                    select(IslemKategoriAtamasi.id).where(
                        IslemKategoriAtamasi.islem_id == onayli_islem_id,
                        IslemKategoriAtamasi.kategori_tanimi_id == kategori_id,
                    )
                )
                assert onay_session.scalar(
                    select(IslemKarsiTarafi.id).where(
                        IslemKarsiTarafi.islem_id == onayli_islem_id,
                        IslemKarsiTarafi.karsi_taraf_id == isyeri_id,
                    )
                )
        finally:
            onay_engine.dispose()

        zip_akisi = io.BytesIO()
        with zipfile.ZipFile(zip_akisi, "w") as arsiv:
            arsiv.writestr(
                "sentetik.txt",
                "14.08.2026, 09:10 - Kisi A: Sentetik gelir 200 TL\n"
                "14.08.2026, 10:10 - Kisi A: Sentetik gider 50 TL",
            )
        toplu_belge_yaniti = httpx.post(
            f"http://127.0.0.1:{port}/api/v1/gelenler",
            files={
                "belge": (
                    f"sentetik-toplu-{sentetik_uzanti}.zip",
                    zip_akisi.getvalue(),
                    "application/zip",
                )
            },
            timeout=10,
        )
        assert toplu_belge_yaniti.status_code == 201
        assert toplu_belge_yaniti.json()["durum"] == "TAMAMLANDI"
        toplu_kaynak_id = toplu_belge_yaniti.json()["kaynak_id"]

        toplu_yaniti = httpx.post(
            f"http://127.0.0.1:{port}/api/v1/finansal-adaylar/toplu-siniflandir",
            json={"hesap_id": hesap_id, "gelir_tutari": "200.00", "para_birimi": "TRY"},
            timeout=10,
        )
        assert toplu_yaniti.status_code == 200
        assert toplu_yaniti.json() == {"gelir": 1, "gider": 1, "atlanan": 0}

        mutabakat_belge_yaniti = httpx.post(
            f"http://127.0.0.1:{port}/api/v1/gelenler",
            files={
                "belge": (
                    f"sentetik-mutabakat-{sentetik_uzanti}.txt",
                    b"Sentetik mutabakat 99 TL",
                    "text/plain",
                )
            },
            timeout=10,
        )
        assert mutabakat_belge_yaniti.status_code == 201
        mutabakat_kaynak_id = mutabakat_belge_yaniti.json()["kaynak_id"]
        assert SETUP_DB_URL is not None
        mutabakat_engine = engine_olustur(SETUP_DB_URL)
        try:
            with Session(mutabakat_engine) as mutabakat_session:
                yeni_kayit = mutabakat_session.scalar(
                    select(KaynakKayit).where(KaynakKayit.kaynak_dosya_id == mutabakat_kaynak_id)
                )
                owner = mutabakat_session.scalar(
                    select(Kullanici).where(Kullanici.kullanici_adi == "local-owner")
                )
                assert yeni_kayit is not None
                assert owner is not None
                sol_id, sag_id = sorted((kaynak_kayit_id, yeni_kayit.id))
                candidate = KayitMutabakatAdayi(
                    sol_kaynak_kayit_id=sol_id,
                    sag_kaynak_kayit_id=sag_id,
                    tutar_skoru=Decimal("100"),
                    tarih_skoru=Decimal("100"),
                    metin_skoru=Decimal("90"),
                    baglam_skoru=Decimal("80"),
                    toplam_skor=Decimal("95"),
                    gerekceler={"test": True},
                    durum="ADAY",
                    olusturan_kullanici_id=owner.id,
                )
                mutabakat_session.add(candidate)
                mutabakat_session.commit()
                candidate_id = candidate.id
                yeni_kayit_id = yeni_kayit.id
        finally:
            mutabakat_engine.dispose()

        mutabakat_onay_yaniti = httpx.post(
            f"http://127.0.0.1:{port}/api/v1/mutabakat-adaylari/{candidate_id}/onayla",
            timeout=10,
        )
        assert mutabakat_onay_yaniti.status_code == 200
        assert mutabakat_onay_yaniti.json()["durum"] == "ONAYLANDI"
        karar_engine = engine_olustur(APP_DB_URL)
        try:
            with Session(karar_engine) as karar_session:
                assert karar_session.scalar(
                    select(MutabakatKarari.id).where(
                        MutabakatKarari.kayit_mutabakat_adayi_id == candidate_id
                    )
                )
                assert karar_session.scalar(
                    select(IslemKaynagi.id).where(IslemKaynagi.kaynak_kayit_id == yeni_kayit_id)
                )
        finally:
            karar_engine.dispose()

        ret_engine = engine_olustur(SETUP_DB_URL)
        try:
            with Session(ret_engine) as ret_session:
                toplu_kayit = ret_session.scalar(
                    select(KaynakKayit).where(KaynakKayit.kaynak_dosya_id == toplu_kaynak_id)
                )
                owner = ret_session.scalar(
                    select(Kullanici).where(Kullanici.kullanici_adi == "local-owner")
                )
                assert toplu_kayit is not None
                assert owner is not None
                sol_id, sag_id = sorted((yeni_kayit_id, toplu_kayit.id))
                ret_adayi = KayitMutabakatAdayi(
                    sol_kaynak_kayit_id=sol_id,
                    sag_kaynak_kayit_id=sag_id,
                    tutar_skoru=Decimal("30"),
                    tarih_skoru=Decimal("40"),
                    metin_skoru=Decimal("20"),
                    baglam_skoru=Decimal("10"),
                    toplam_skor=Decimal("25"),
                    gerekceler={"test": True},
                    durum="ADAY",
                    olusturan_kullanici_id=owner.id,
                )
                ret_session.add(ret_adayi)
                ret_session.commit()
                ret_adayi_id = ret_adayi.id
        finally:
            ret_engine.dispose()

        mutabakat_ret_yaniti = httpx.post(
            f"http://127.0.0.1:{port}/api/v1/mutabakat-adaylari/{ret_adayi_id}/reddet",
            timeout=10,
        )
        assert mutabakat_ret_yaniti.status_code == 200
        assert mutabakat_ret_yaniti.json()["durum"] == "REDDEDILDI"

        hesaplar_yaniti = httpx.get(f"http://127.0.0.1:{port}/api/v1/hesaplar", timeout=10)
        assert hesaplar_yaniti.status_code == 200
        hesap_idleri = {hesap["id"] for hesap in hesaplar_yaniti.json()}
        assert hesap_id in hesap_idleri

        isyerleri_yaniti = httpx.get(f"http://127.0.0.1:{port}/api/v1/isyerleri", timeout=10)
        assert isyerleri_yaniti.status_code == 200
        isyeri_adlari = {isyeri["ad"] for isyeri in isyerleri_yaniti.json()}
        assert sentetik_isyeri_ad in isyeri_adlari

        planlar_yaniti = httpx.get(
            f"http://127.0.0.1:{port}/api/v1/planlar?donem={sentetik_donem}", timeout=10
        )
        assert planlar_yaniti.status_code == 200
        plan_idleri = {plan["id"] for plan in planlar_yaniti.json()}
        assert plan_id in plan_idleri

        islemler_yaniti = httpx.get(
            f"http://127.0.0.1:{port}/api/v1/islemler?limit=200", timeout=10
        )
        assert islemler_yaniti.status_code == 200
        islem_idleri = {islem["id"] for islem in islemler_yaniti.json()}
        assert islem_id in islem_idleri
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=10)
