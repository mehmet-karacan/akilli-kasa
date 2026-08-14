import zipfile
from decimal import Decimal

import pytest

from akilli_kasa.ice_aktarma.service import dosya_sha256
from akilli_kasa.ice_aktarma.whatsapp import WhatsAppZipParser, tutar_adaylari


def zip_yaz(tmp_path, metin: str, ikinci: bool = False):
    yol = tmp_path / "sentetik.zip"
    with zipfile.ZipFile(yol, "w") as arsiv:
        arsiv.writestr("chat.txt", metin)
        arsiv.writestr("medya.jpg", b"sentetik")
        if ikinci:
            arsiv.writestr("chat2.txt", metin)
    return yol


@pytest.mark.parametrize(
    "metin", ["1170", "1.170", "1.170,00", "1170₺", "1170 TL", "5,29 USD", "150,31"]
)
def test_tutar_bicimleri(metin) -> None:
    assert tutar_adaylari(metin)


def test_dort_haneli_tutar_kesilmez() -> None:
    assert tutar_adaylari("Ilaclar 1170 TL")[0]["deger"] == "1170"


def test_mesaj_cok_satir_sistem_ve_tutar(tmp_path) -> None:
    yol = zip_yaz(
        tmp_path,
        "14.08.2026, 09:10 - Kisi A: Ornek Market 1.170,00 TL\n"
        "devam\n14/08/2026, 09:11 - sistem mesaji",
    )
    sonuc = WhatsAppZipParser().parse(yol)
    assert len(sonuc.kayitlar) == 2
    assert sonuc.kayitlar[0].tutar == Decimal("1170.00")
    assert "devam" in sonuc.kayitlar[0].aciklama
    assert sonuc.kayitlar[1].kayit_turu == "SISTEM"
    assert len(dosya_sha256(yol)) == 64


def test_birden_fazla_chat_reddedilir(tmp_path) -> None:
    with pytest.raises(ValueError):
        WhatsAppZipParser().parse(zip_yaz(tmp_path, "x", ikinci=True))
