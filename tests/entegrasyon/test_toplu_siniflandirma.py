from datetime import datetime
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from akilli_kasa.db.base import Base
from akilli_kasa.db.session import db_oturumu, engine_olustur
from akilli_kasa.domain.models import Hesap, KaynakDosya, KaynakKayit
from akilli_kasa.main import uygulama_olustur


def test_iki_yuz_gelir_digerleri_gider(tmp_path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'toplu.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        dosya = KaynakDosya(
            sha256="t" * 64,
            orijinal_ad="x",
            saklanan_yol="x",
            kaynak_turu="test",
            boyut_bayt=1,
        )
        hesap = Hesap(ad="Sentetik", tur="banka")
        session.add_all([dosya, hesap])
        session.flush()
        session.add_all(
            KaynakKayit(
                kaynak_dosya_id=dosya.id,
                sira_no=sira,
                ham_metin="Sentetik",
                ham_veri={},
                islem_zamani=datetime(2026, 8, 14),
                tutar=tutar,
                para_birimi="TRY",
                aciklama="Sentetik",
                kayit_turu="TEST",
            )
            for sira, tutar in enumerate((Decimal("200"), Decimal("50")), 1)
        )
        session.commit()
        hesap_id = hesap.id
    app = uygulama_olustur()

    def override():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[db_oturumu] = override
    yanit = TestClient(app).post(
        "/api/v1/finansal-adaylar/toplu-siniflandir", json={"hesap_id": hesap_id}
    )
    assert yanit.status_code == 200
    assert yanit.json() == {"gelir": 1, "gider": 1, "atlanan": 0}
