from datetime import datetime
from decimal import Decimal

from reportlab.pdfgen import canvas
from sqlalchemy.orm import Session

from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.domain.models import Hesap, Islem
from akilli_kasa.yan_hak.service import MetropolCardServisi, yan_hak_ozeti


def _pdf_yaz(yol) -> None:
    pdf = canvas.Canvas(str(yol))
    satirlar = [
        "RESTOPAY CARSI KART HAREKETLERI",
        "Sentetik Cafe 2026-03-16 12:30:00",
        "125 TL RESTOPAY CARSI",
        "RESTOPAY CARSI - SATIS ISLEMI",
        "METROPOLCARD 2026-04-01 09:00:00 1000 TL RESTO RESTOPAY - YUKLEME",
    ]
    y = 800
    for satir in satirlar:
        pdf.drawString(40, y, satir)
        y -= 20
    pdf.save()


def test_metropol_yan_hak_olur_ve_eslesen_kisisel_gideri_rapordan_cikarir(tmp_path) -> None:
    pdf = tmp_path / "metropol.pdf"
    ekran = tmp_path / "ekran.png"
    ekran.write_bytes(b"sentetik")
    _pdf_yaz(pdf)
    engine = engine_olustur(f"sqlite:///{tmp_path / 'metropol.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        hesap = Hesap(ad="Sentetik hesap", tur="banka")
        session.add(hesap)
        session.flush()
        gider = Islem(
            tur="GIDER",
            islem_zamani=datetime(2026, 3, 16, 14),
            tutar=Decimal("125"),
            aciklama="Sentetik Cafe yemek",
            kaynak_hesap_id=hesap.id,
        )
        session.add(gider)
        session.commit()

        sonuc = MetropolCardServisi().ice_aktar(
            session,
            pdf,
            ekran,
            referans_sonu="9999",
            bakiye=Decimal("500"),
            bakiye_tarihi=datetime(2026, 8, 14),
        )

        assert sonuc == {"eklenen": 2, "eslesen": 1, "ekran_kaniti": 1}
        assert gider.raporlama_disi is True
        ozet = yan_hak_ozeti(session)[0]
        assert ozet["satis_sayisi"] == 1
        assert ozet["yukleme_sayisi"] == 1
        assert ozet["eslesen_gider_sayisi"] == 1
        tekrar = MetropolCardServisi().ice_aktar(
            session,
            pdf,
            ekran,
            referans_sonu="9999",
            bakiye=Decimal("500"),
            bakiye_tarihi=datetime(2026, 8, 14),
        )
        assert tekrar["eklenen"] == 0
