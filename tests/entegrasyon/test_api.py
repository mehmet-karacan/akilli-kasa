from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from akilli_kasa.config import ayarlari_al
from akilli_kasa.db.base import Base
from akilli_kasa.db.session import db_oturumu, engine_olustur
from akilli_kasa.main import uygulama_olustur


def test_crud_validation_ve_404(tmp_path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'api.db'}")
    Base.metadata.create_all(engine)
    app = uygulama_olustur()

    def override():
        with Session(engine) as s:
            yield s
            s.commit()

    app.dependency_overrides[db_oturumu] = override
    client = TestClient(app)
    assert client.get("/api/v1/kaynak-dosyalari/99").status_code == 404
    assert (
        client.post("/api/v1/hesaplar", json={"ad": "Sentetik", "tur": "banka"}).status_code == 201
    )
    assert len(client.get("/api/v1/hesaplar").json()) == 1
    assert (
        client.post(
            "/api/v1/islemler",
            json={
                "tur": "GIDER",
                "islem_zamani": "2026-08-14T10:00:00Z",
                "tutar": "0",
                "aciklama": "x",
            },
        ).status_code
        == 422
    )
    assert client.post("/api/v1/ice-aktarma/tara").status_code == 200
    dashboard = client.get("/api/v1/analiz/dashboard")
    assert dashboard.status_code == 200
    assert dashboard.json()["ozet"]["islem_sayisi"] == 0
    assert dashboard.json()["ozet"]["bekleyen_aday_sayisi"] >= 0
    assert dashboard.json()["kisi_borclari"] == []
    assert client.get("/api/v1/analiz/kisi-borclari").json() == []
    assert client.get("/api/v1/analiz/finansal-urunler").json() == [
        {"ad": "Sentetik", "tur": "BANKA_HESABI", "para_birimi": "TRY", "durum": "AKTIF"}
    ]
    assert client.get("/api/v1/analiz/bordrolar").json()["bordrolar"] == []
    assert client.get("/api/v1/analiz/dashboard", params={"yil": 2026, "ay": 8}).status_code == 200
    assert client.get("/api/v1/analiz/dashboard", params={"yil": 2026, "ay": 13}).status_code == 422
    hareketler = client.get(
        "/api/v1/analiz/hareketler",
        params={"yil": 2026, "tur": "GIDER", "kategori": "Sentetik", "limit": 20},
    )
    assert hareketler.status_code == 200
    assert hareketler.json() == []


def test_gelen_belge_not_ve_tekrar_akisi(tmp_path, monkeypatch) -> None:
    gelenler = tmp_path / "gelenler"
    monkeypatch.setenv("AKILLI_KASA_GELENLER_DIZINI", str(gelenler))
    monkeypatch.setenv("AKILLI_KASA_GELEN_BELGE_UST_SINIRI", "1024")
    ayarlari_al.cache_clear()
    engine = engine_olustur(f"sqlite:///{tmp_path / 'gelenler.db'}")
    Base.metadata.create_all(engine)
    app = uygulama_olustur()

    def override():
        with Session(engine) as session:
            yield session
            session.commit()

    app.dependency_overrides[db_oturumu] = override
    client = TestClient(app)
    try:
        belge = {"belge": ("sentetik.txt", b"Sentetik aciklama 10 TL", "text/plain")}
        ilk = client.post("/api/v1/gelenler", files=belge, data={"aciklama": "Test notu"})
        assert ilk.status_code == 201
        assert ilk.json()["durum"] == "KARANTINA"

        tekrar = client.post("/api/v1/gelenler", files=belge)
        assert tekrar.status_code == 201
        assert tekrar.json() == {"durum": "TEKRAR", "islendi": False}

        not_cevabi = client.post("/api/v1/gelenler", data={"aciklama": "Yalniz aciklama"})
        assert not_cevabi.status_code == 201
        assert not_cevabi.json()["durum"] == "TAMAMLANDI"

        liste = client.get("/api/v1/gelenler", params={"yil": 2026})
        assert liste.status_code == 200
        assert len(liste.json()) == 2
        assert all("sha256" not in kayit and "saklanan_yol" not in kayit for kayit in liste.json())
        assert all("aday_sayisi" in kayit for kayit in liste.json())
        assert all("eksik_tarih_sayisi" in kayit for kayit in liste.json())
        assert all("uyari_kodu" in kayit for kayit in liste.json())
        karantina = next(kayit for kayit in liste.json() if kayit["durum"] == "KARANTINA")
        assert karantina["aday_sayisi"] == 1
        assert karantina["eksik_tarih_sayisi"] == 1
        assert karantina["uyari_kodu"] == "FINANSAL_ADAY_TARIHI_EKSIK"
        dashboard = client.get("/api/v1/analiz/dashboard", params={"yil": 2026}).json()
        assert dashboard["ozet"]["karantina_dosya_sayisi"] == 1

        desteklenmeyen = client.post(
            "/api/v1/gelenler",
            files={"belge": ("sentetik.exe", b"icerik", "application/octet-stream")},
        )
        assert desteklenmeyen.status_code == 422
        assert client.post("/api/v1/gelenler", data={}).status_code == 422
    finally:
        ayarlari_al.cache_clear()
