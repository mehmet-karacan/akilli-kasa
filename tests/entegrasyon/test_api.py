from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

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
    assert client.get("/api/v1/analiz/dashboard", params={"yil": 2026, "ay": 8}).status_code == 200
    assert client.get("/api/v1/analiz/dashboard", params={"yil": 2026, "ay": 13}).status_code == 422
    hareketler = client.get(
        "/api/v1/analiz/hareketler",
        params={"yil": 2026, "tur": "GIDER", "kategori": "Sentetik", "limit": 20},
    )
    assert hareketler.status_code == 200
    assert hareketler.json() == []
