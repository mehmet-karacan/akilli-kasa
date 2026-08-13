import zipfile
from datetime import datetime

from sqlalchemy.orm import Session

from akilli_kasa.analiz.service import finans_ozeti
from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.domain.canonical import kaynaktan_islem_olustur
from akilli_kasa.domain.models import Hesap, KaynakKayit
from akilli_kasa.ice_aktarma.service import IceAktarmaServisi


def test_import_onay_analiz_akisi(tmp_path) -> None:
    yol = tmp_path / "ornek.zip"
    with zipfile.ZipFile(yol, "w") as z:
        z.writestr("chat.txt", "14.08.2026, 10:00 - Kisi A: Ornek 25 TL")
    engine = engine_olustur(f"sqlite:///{tmp_path / 'u.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        kaynak_dosya, _ = IceAktarmaServisi(s).ice_aktar(yol)
        kaynak = s.query(KaynakKayit).filter_by(kaynak_dosya_id=kaynak_dosya.id).one()
        hesap = Hesap(ad="Sentetik", tur="banka")
        s.add(hesap)
        s.commit()
        kaynaktan_islem_olustur(s, kaynak, "GIDER", datetime(2026, 8, 14), kaynak_hesap_id=hesap.id)
        assert finans_ozeti(s)["gider"] == kaynak.tutar
