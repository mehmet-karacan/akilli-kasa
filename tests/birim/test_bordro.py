from decimal import Decimal

from sqlalchemy.orm import Session

from akilli_kasa.bordro.service import BordroServisi
from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur


class _Sayfa:
    def __init__(self, metin: str) -> None:
        self.metin = metin

    def extract_text(self) -> str:
        return self.metin


class _Okuyucu:
    metin = ""

    def __init__(self, _yol) -> None:
        self.pages = [_Sayfa(self.metin)]


def test_bordro_yapilandirilir_ve_ayni_dosya_tekrar_islenmez(tmp_path, monkeypatch) -> None:
    _Okuyucu.metin = """
SENTETİK İŞVEREN
ÜCRET BORDROSU
Dönem 03 / 2026
Aylık Net Ücret 100.000,00
Aylık NB 150.000,00
Özel Ödül Ödemesi Net 20.000,00
Yemek Yardımı Kart Net 5.000,00
Kazançlar Toplamı 175.000,00
Yasal Kesintiler 1.000,00 2.000,00 40.000,00
Ek Kesintiler 5.000,00
TOPLAM ÖDENEN 130.000,00
"""
    monkeypatch.setattr("akilli_kasa.bordro.service.PdfReader", _Okuyucu)
    yol = tmp_path / "sentetik-bordro.pdf"
    yol.write_bytes(b"sentetik")
    engine = engine_olustur(f"sqlite:///{tmp_path / 'bordro.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        servis = BordroServisi(session)
        bordro, eklendi = servis.bordro_aktar(yol)
        _, ikinci_kez_eklendi = servis.bordro_aktar(yol)

        assert eklendi is True
        assert ikinci_kez_eklendi is False
        assert bordro.donem == "2026-03"
        assert bordro.toplam_odenen == Decimal("130000.00")
        assert bordro.kalemler["ozel_odul_net"] == "20000.00"


def test_ucret_artisi_ve_prim_bildirimi_hareket_olusturmadan_kaydedilir(
    tmp_path, monkeypatch
) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'bildirim.db'}")
    Base.metadata.create_all(engine)
    monkeypatch.setattr("akilli_kasa.bordro.service.PdfReader", _Okuyucu)
    with Session(engine) as session:
        servis = BordroServisi(session)
        artis = tmp_path / "sentetik-artis.pdf"
        artis.write_bytes(b"artis")
        _Okuyucu.metin = """
02.02.2026 Konu: Ücret Artışı
yeni ücretiniz %25 artış oranıyla Net 100.000 TL
01.01.2026 itibariyle geçerlidir
"""
        artis_kaydi, _ = servis.bildirim_aktar(artis)
        prim = tmp_path / "sentetik-prim.pdf"
        prim.write_bytes(b"prim")
        _Okuyucu.metin = "Konu: Özel Ödül hesabınıza yatırılacak tutarın net 20.000 TL"
        prim_kaydi, _ = servis.bildirim_aktar(prim)

        assert artis_kaydi.tur == "UCRET_ARTISI"
        assert artis_kaydi.oran == Decimal("25.0000")
        assert prim_kaydi.tur == "PRIM_OZEL_ODUL"
        assert prim_kaydi.net_tutar == Decimal("20000.00")
