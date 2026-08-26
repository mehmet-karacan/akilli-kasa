"""Ucret artisi ve prim bildirim parser testleri (import sozlesmesi 13).

Butun fixture'lar SENTETIKTIR.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from akilli_kasa.v2.ice_aktarma.cikarici import MetinKaynagi, SayfaMetni
from akilli_kasa.v2.ice_aktarma.karantina import KarantinaKodu
from akilli_kasa.v2.parserlar.ucret_bildirimi import (
    BildirimAlanlari,
    PrimOzelOdulBildirimParserV2,
    UcretArtisiBildirimParserV2,
    alanlari_coz,
    bildirim_turunu_coz,
    zorunlu_alanlari_dogrula,
)


def _sayfa(metin: str) -> SayfaMetni:
    return SayfaMetni(sayfa_no=1, metin=metin, kaynak=MetinKaynagi.METIN_KATMANI)


ARTIS_UZUN = (
    "01.01.2026\n"
    "Konu:  Ücret Artışınız Hakkında\n"
    "Sayın Örnek Kişi,\n"
    "01.02.2026 tarihinden itibaren geçerli olmak üzere artış oranınız 25% "
    "olarak belirlenmiştir.\n"
    "Yeni ücretiniz aylık 45.000TLNet olacaktır.\n"
)

ARTIS_KISA = (
    "01.01.2026\n"
    "Konu:    Ücret Artışı\n"
    "Değerli Örnek Kişi,\n"
    "yeni ücretiniz 25% artış oranıyla Net 45.000TL belirlenmiştir.\n"
    "Ücret artışları 01.02.2026 itibariyle geçerli olup Ocak dönem bordronuza "
    "yansıtılacaktır.\n"
)

PRIM = (
    "01.03.2026\n"
    "Konu:  Prim Ödemesi Hakkında\n"
    "Sayın Örnek Kişi,\n"
    "hesabınıza yatırılacak tutarın 12.500TL olduğunu paylaşmak isteriz.\n"
)


# --- Tur cozumleme ----------------------------------------------------------


def test_uzun_form_konu_taninir() -> None:
    assert bildirim_turunu_coz(ARTIS_UZUN) == "UCRET_ARTISI"


def test_kisa_form_konu_taninir() -> None:
    """Etiket alias'lari YILLAR ARASINDA degisir.

    Yalniz uzun form aranirsa belgelerin bir kismi taninmaz.
    """

    assert bildirim_turunu_coz(ARTIS_KISA) == "UCRET_ARTISI"


def test_prim_konusu_taninir() -> None:
    assert bildirim_turunu_coz(PRIM) == "PRIM"


def test_alakasiz_belge_taninmaz() -> None:
    assert bildirim_turunu_coz("Konu: Yillik Izin Talebi\n") is None


# --- Alan cozumleme ---------------------------------------------------------


def test_uzun_form_gecerlilik_tarihi_cozulur() -> None:
    alanlar = alanlari_coz(ARTIS_UZUN, "UCRET_ARTISI")
    assert alanlar.gecerlilik_tarihi == date(2026, 2, 1)


def test_kisa_form_gecerlilik_tarihi_cozulur() -> None:
    """'itibariyle gecerli' varyasyonu da desteklenir."""

    alanlar = alanlari_coz(ARTIS_KISA, "UCRET_ARTISI")
    assert alanlar.gecerlilik_tarihi == date(2026, 2, 1)


def test_gecerlilik_tarihi_baglam_etiketiyle_aranir() -> None:
    """Baglamsiz herhangi bir tarih gecerlilik SAYILMAZ."""

    metin = "01.01.2026\nKonu: Ücret Artışı\nbir yerde 09.09.2029 yaziyor\n"
    alanlar = alanlari_coz(metin, "UCRET_ARTISI")
    assert alanlar.gecerlilik_tarihi is None


def test_bildirim_tarihi_ilk_tarihtir() -> None:
    alanlar = alanlari_coz(ARTIS_UZUN, "UCRET_ARTISI")
    assert alanlar.bildirim_tarihi == date(2026, 1, 1)


def test_ondaliksiz_tutar_cozulur() -> None:
    """Bildirimlerde tutar ondaliksiz ve 'TL'ye YAPISIK yazilabilir."""

    alanlar = alanlari_coz(PRIM, "PRIM")
    assert alanlar.net_tutar == Decimal("12500")


def test_artis_orani_cozulur() -> None:
    alanlar = alanlari_coz(ARTIS_UZUN, "UCRET_ARTISI")
    assert alanlar.artis_orani == Decimal("25.00")


# --- Zorunlu alan kapisi ----------------------------------------------------


def test_ucret_artisi_gecerlilik_tarihi_zorunlu() -> None:
    ihlaller = zorunlu_alanlari_dogrula(BildirimAlanlari(bildirim_turu="UCRET_ARTISI"))
    assert len(ihlaller) == 1
    assert ihlaller[0].kod is KarantinaKodu.TARIH_GECERSIZ


def test_prim_net_tutar_zorunlu() -> None:
    ihlaller = zorunlu_alanlari_dogrula(BildirimAlanlari(bildirim_turu="PRIM"))
    assert len(ihlaller) == 1
    assert ihlaller[0].kod is KarantinaKodu.BIRDEN_FAZLA_TUTAR_BELIRSIZ


def test_zorunlu_alanlar_saglaninca_gecer() -> None:
    artis = BildirimAlanlari(bildirim_turu="UCRET_ARTISI", gecerlilik_tarihi=date(2026, 2, 1))
    prim = BildirimAlanlari(bildirim_turu="PRIM", net_tutar=Decimal("12500"))
    assert not zorunlu_alanlari_dogrula(artis)
    assert not zorunlu_alanlari_dogrula(prim)


# --- Uctan uca parse --------------------------------------------------------


def test_ucret_artisi_cozumlenir() -> None:
    sonuc = UcretArtisiBildirimParserV2().parse(Path("o.pdf"), [_sayfa(ARTIS_UZUN)])
    assert sonuc.gecerli, [i.mesaj for i in sonuc.ihlaller]
    assert sonuc.ozet_alanlari["bildirim_turu"] == "UCRET_ARTISI"


def test_prim_cozumlenir() -> None:
    sonuc = PrimOzelOdulBildirimParserV2().parse(Path("o.pdf"), [_sayfa(PRIM)])
    assert sonuc.gecerli
    assert sonuc.ozet_alanlari["bildirim_turu"] == "PRIM"


def test_bildirim_bagimsiz_gelir_kaydi_uretmez() -> None:
    """Import sozlesmesi 13 - Bildirim kaniti bordro veya banka hareketi DEGILDIR."""

    sonuc = PrimOzelOdulBildirimParserV2().parse(Path("o.pdf"), [_sayfa(PRIM)])
    satir = sonuc.satirlar[0]
    assert satir.kayit_turu == "UCRET_BILDIRIMI_KANITI"
    assert satir.ham_alanlar["gelir_kaydi_uretmez"] is True


def test_parser_kendi_turu_disini_reddeder() -> None:
    """Prim parser'i ucret artisini, artis parser'i primi kabul etmez."""

    sonuc = UcretArtisiBildirimParserV2().parse(Path("o.pdf"), [_sayfa(PRIM)])
    assert not sonuc.gecerli
    assert sonuc.ihlaller[0].kod is KarantinaKodu.BELGE_AILESI_BELIRSIZ


def test_bos_sayfa_karantina_uretir() -> None:
    sonuc = UcretArtisiBildirimParserV2().parse(Path("o.pdf"), [])
    assert sonuc.ihlaller[0].kod is KarantinaKodu.KAYNAK_DOSYA_BOZUK


def test_parser_veritabanina_dokunmaz() -> None:
    import inspect

    from akilli_kasa.v2.parserlar import ucret_bildirimi

    kaynak = inspect.getsource(ucret_bildirimi)
    for yasak in (".commit(", ".delete(", "session", "engine"):
        assert yasak not in kaynak


@pytest.mark.parametrize("parser", [UcretArtisiBildirimParserV2, PrimOzelOdulBildirimParserV2])
def test_parser_kimlik_alanlarini_tasir(parser: type) -> None:
    assert parser.ad and parser.surum and parser.belge_ailesi
