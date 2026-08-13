from fastapi.testclient import TestClient

from akilli_kasa.main import app


def test_uygulama_import_edilir() -> None:
    assert app.title == "Akilli Kasa"


def test_saglik_endpointi() -> None:
    yanit = TestClient(app).get("/api/v1/saglik")
    assert yanit.status_code == 200
    assert yanit.json() == {
        "durum": "saglikli",
        "uygulama": "Akilli Kasa",
        "surum": "0.1.0",
    }
