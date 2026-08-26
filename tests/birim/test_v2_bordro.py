"""Bordro parser testleri (import sozlesmesi 5.5).

Kapsam yalniz metin katmanli bordrolardir. 2022-09 fotografli bordro
KULLANICI KARARIYLA kapsam disidir ve `SisoftBordroOcrParserV1`
uygulanmamistir.

Butun fixture'lar SENTETIKTIR.
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from akilli_kasa.v2.ice_aktarma.cikarici import MetinKaynagi, SayfaMetni
from akilli_kasa.v2.ice_aktarma.karantina import KarantinaKodu
from akilli_kasa.v2.parserlar.bordro import (
    BordroKalemi,
    BordroToplamlari,
    InnovanceBordroPdfParserV2,
    aritmetigi_dogrula,
    donemi_coz,
)


def _sayfa(metin: str, sayfa_no: int = 1) -> SayfaMetni:
    return SayfaMetni(sayfa_no=sayfa_no, metin=metin, kaynak=MetinKaynagi.METIN_KATMANI)


#: Duzen modunda iki kolonlu bordro govdesi.
BORDRO = (
    "ORNEK ISVEREN A.S.\n"
    "ÜCRET BORDROSU\n"
    "Dönem                              09 / 2022\n"
    "SGK Günleri                        30,00                Gelir Vergisi        1.000,00\n"
    "Normal Gün                         25.000,00            Damga Vergisi          200,00\n"
    "Yemek Yardımı                       1.500,00            SGK İşçi Primi       3.500,00\n"
    "Kazançlar Toplamı                  26.500,00            Yasal Kesintiler     4.700,00\n"
    "TOPLAM ÖDENEN                      21.800,00\n"
)


def _kalem(tur: str, tutar: str) -> BordroKalemi:
    return BordroKalemi(
        sira_no=1,
        sayfa_no=1,
        kalem_adi="ornek",
        kalem_turu=tur,
        tutar=Decimal(tutar),
        ham_metin="ornek",
    )


# --- Donem cozumleme --------------------------------------------------------


def test_donem_belgeden_cozulur() -> None:
    """Donem BELGEDEN okunur; dosya adindan turetilmez."""

    assert donemi_coz([_sayfa(BORDRO)]) == (2022, 9)


def test_alt_tarih_siniri_yoktur() -> None:
    """Dogrulama V-P6 - 2022 ve oncesi donemler gecerlidir."""

    metin = "ÜCRET BORDROSU\nDönem   01 / 2019\n"
    assert donemi_coz([_sayfa(metin)]) == (2019, 1)


def test_donem_yoksa_none_doner() -> None:
    assert donemi_coz([_sayfa("ÜCRET BORDROSU\n")]) is None


def test_birden_fazla_donem_adayi_belirsizdir() -> None:
    """Belirsiz donem TAHMIN EDILMEZ."""

    metin = "ÜCRET BORDROSU\nbir 01 / 2022 iki 02 / 2023\n"
    assert donemi_coz([_sayfa(metin)]) is None


# --- Uctan uca parse --------------------------------------------------------


def test_bordro_cozumlenir() -> None:
    sonuc = InnovanceBordroPdfParserV2().parse(Path("o.pdf"), [_sayfa(BORDRO)])
    assert sonuc.gecerli, [i.mesaj for i in sonuc.ihlaller]
    assert sonuc.ozet_alanlari["donem_yili"] == 2022
    assert sonuc.ozet_alanlari["donem_ayi"] == 9


def test_iki_kolonlu_satirdan_her_iki_cift_de_okunur() -> None:
    """Bordro IKI KOLONLUDUR; tek cift arayan desen sag kolonu kaybeder."""

    sonuc = InnovanceBordroPdfParserV2().parse(Path("o.pdf"), [_sayfa(BORDRO)])
    turler = {satir.ham_alanlar["kalem_turu"] for satir in sonuc.satirlar}
    assert "KAZANC" in turler
    assert "YASAL_KESINTI" in turler, "Sag kolon okunamadi"


def test_kalemler_normalize_satir_olarak_uretilir() -> None:
    """Dogrulama V-P3 - Serbest metin blok SAKLANMAZ."""

    sonuc = InnovanceBordroPdfParserV2().parse(Path("o.pdf"), [_sayfa(BORDRO)])
    for satir in sonuc.satirlar:
        assert satir.ham_alanlar["kalem_adi"]
        assert satir.ham_alanlar["kalem_turu"] in {
            "KAZANC",
            "YASAL_KESINTI",
            "EK_KESINTI",
            "BILGI",
        }
        assert satir.tutar is not None
        assert satir.para_birimi == "TRY"


def test_donem_her_kaleme_tasinir() -> None:
    sonuc = InnovanceBordroPdfParserV2().parse(Path("o.pdf"), [_sayfa(BORDRO)])
    assert all(satir.ham_alanlar["donem_yili"] == 2022 for satir in sonuc.satirlar)


def test_bordro_basligi_yoksa_karantina() -> None:
    sonuc = InnovanceBordroPdfParserV2().parse(
        Path("o.pdf"), [_sayfa("BASKA BELGE\nDönem 09 / 2022\n")]
    )
    assert not sonuc.gecerli
    assert sonuc.ihlaller[0].kod is KarantinaKodu.BELGE_AILESI_BELIRSIZ


def test_donem_yoksa_karantina() -> None:
    """Dogrulama V-P1 - Donem baglami ZORUNLUDUR."""

    metin = "ÜCRET BORDROSU\nNormal Gün    25.000,00\n"
    sonuc = InnovanceBordroPdfParserV2().parse(Path("o.pdf"), [_sayfa(metin)])
    assert not sonuc.gecerli
    assert sonuc.ihlaller[0].kod is KarantinaKodu.TARIH_GECERSIZ


def test_bos_sayfa_karantina_uretir() -> None:
    sonuc = InnovanceBordroPdfParserV2().parse(Path("o.pdf"), [])
    assert sonuc.ihlaller[0].kod is KarantinaKodu.KAYNAK_DOSYA_BOZUK


# --- V-P2 aritmetik kapisi --------------------------------------------------


def test_aritmetik_kapisi_dengeli_bordroyu_gecirir() -> None:
    toplamlar = BordroToplamlari(
        kazanc_toplami=Decimal("26500.00"),
        yasal_kesinti=Decimal("4700.00"),
        toplam_odenen=Decimal("21800.00"),
    )
    assert not aritmetigi_dogrula([_kalem("KAZANC", "26500.00")], toplamlar)


def test_aritmetik_kapisi_dengesiz_bordroyu_yakalar() -> None:
    toplamlar = BordroToplamlari(
        kazanc_toplami=Decimal("26500.00"),
        yasal_kesinti=Decimal("4700.00"),
        toplam_odenen=Decimal("9999.00"),
    )
    ihlaller = aritmetigi_dogrula([_kalem("KAZANC", "26500.00")], toplamlar)
    assert len(ihlaller) == 1
    assert "V-P2" in ihlaller[0].mesaj


def test_eksik_toplam_kapiyi_calistirmaz() -> None:
    """Eksik veri ihlal DEGILDIR; uydurma toplam URETILMEZ."""

    toplamlar = BordroToplamlari(kazanc_toplami=Decimal("26500.00"))
    assert not aritmetigi_dogrula([_kalem("KAZANC", "26500.00")], toplamlar)


def test_guvenilmez_okuma_celiski_sayilmaz() -> None:
    """Bilinen sinirlama: toplam satirinda bozuk sayi tokeni olabilir.

    Yanlis okumayi CELISKI gibi raporlamak bordrolarin cogunu haksiz yere
    karantinaya atar ve karantina sinyalini degersizlestirir.
    """

    toplamlar = BordroToplamlari(
        kazanc_toplami=Decimal("26500.00"),
        yasal_kesinti=Decimal("4700.00"),
        toplam_odenen=Decimal("9999.00"),
        guvenilir=False,
    )
    assert not aritmetigi_dogrula([_kalem("KAZANC", "26500.00")], toplamlar)


def test_bozuk_token_varken_kimlik_okumayi_KURTARIR() -> None:
    """Aritmetik kimlik, "yakinda bozuk token var" sezgisinden GUCLUDUR.

    Toplam satirinda bozuk bir token ("12584,") bulunmasi, okunan
    degerlerin yanlis oldugunu KANITLAMAZ; yalnizca supheli kilar.
    Kimlik saglaniyorsa suphe kalkar: 26.500,00 - 4.700,00 = 21.800,00
    dogru okundugunun kanitidir.

    Eskiden token varligi tek basina okumayi guvenilmez sayiyordu ve
    dogru okunmus bordrolari da bosa dusuruyordu.
    """

    metin = (
        "ÜCRET BORDROSU\n"
        "Dönem                              09 / 2022\n"
        "Normal Gün                         25.000,00\n"
        "Kazançlar Toplamı                  26.500,00   Yasal Kesintiler   12584,   4.700,00\n"
        "TOPLAM ÖDENEN                      21.800,00\n"
    )
    sonuc = InnovanceBordroPdfParserV2().parse(Path("o.pdf"), [_sayfa(metin)])
    assert sonuc.gecerli
    assert sonuc.ozet_alanlari["toplam_okumasi_guvenilir"] is True
    assert sonuc.ozet_alanlari["toplam_odenen"] == "21800.00"


def test_parser_veritabanina_dokunmaz() -> None:
    import inspect

    from akilli_kasa.v2.parserlar import bordro

    kaynak = inspect.getsource(bordro)
    for yasak in (".commit(", ".delete(", "session", "engine"):
        assert yasak not in kaynak


def test_sisoft_ocr_parseri_uygulanmadi() -> None:
    """2022-09 fotografli bordro KULLANICI KARARIYLA kapsam disidir."""

    from akilli_kasa.v2.parserlar import bordro

    assert not hasattr(bordro, "SisoftBordroOcrParserV1")


@pytest.mark.parametrize("alan", ["ad", "surum", "belge_ailesi"])
def test_parser_kimlik_alanlarini_tasir(alan: str) -> None:
    assert getattr(InnovanceBordroPdfParserV2, alan)


# --- Toplam cozumlemesi -----------------------------------------------------


def test_kimlik_saglandiginda_toplam_cozulur() -> None:
    """Toplam satirindaki dogru eslesmeyi ARITMETIK KIMLIK secer.

    Etiketten sonra birden cok sayi adayi bulunur; hangisinin dogru
    oldugu etiket yakinligindan guvenilir sekilde bulunamaz.
    """

    metin = (
        "ÜCRET BORDROSU\n"
        "Dönem   03 / 2026\n"
        "Normal Gün   1.000,00\n"
        "Kazançlar Toplamı   26.500,00   Yasal Kesintiler  99999,  4.700,00  12.345,67\n"
        "TOPLAM ÖDENEN   21.800,00\n"
    )
    sonuc = InnovanceBordroPdfParserV2()._toplamlari_kimlikle_coz([_sayfa(metin)])
    assert sonuc is not None
    assert sonuc.kazanc_toplami == Decimal("26500.00")
    assert sonuc.yasal_kesinti == Decimal("4700.00")
    assert sonuc.toplam_odenen == Decimal("21800.00")
    assert sonuc.guvenilir


def test_kimlik_saglanmazsa_deger_OKUNUR_ama_guvenilmez_isaretlenir() -> None:
    """Etiketli deger, kimlik saglanmadi diye ATILMAZ.

    "Kazanclar Toplami" ve "TOPLAM ODENEN" belgede acikca etiketlidir
    ve okunmustur. Kimligin saglanmamasi bu iki degerin yanlis oldugu
    anlamina gelmez; kesinti KIRILIMININ belirsiz oldugu anlamina gelir.
    Okumayi turetmeye tabi kilmak, gercek veride 10 bordronun tamamen
    kaybolmasina yol aciyordu.
    """

    metin = (
        "ÜCRET BORDROSU\n"
        "Dönem   03 / 2026\n"
        "Kazançlar Toplamı   26.500,00   Yasal Kesintiler  1,00  2,00\n"
        "TOPLAM ÖDENEN   9.999,99\n"
    )
    sonuc = InnovanceBordroPdfParserV2()._toplamlari_kimlikle_coz([_sayfa(metin)])
    assert sonuc is not None
    assert sonuc.kazanc_toplami == Decimal("26500.00")
    assert sonuc.toplam_odenen == Decimal("9999.99")
    assert sonuc.guvenilir is False


def test_tutar_deseni_belgenin_gercek_yazimini_kabul_eder() -> None:
    """Bordro sayiyi TUTARLI BICIMDE YAZMIYOR.

    Ayni belgede uc farkli yazim gecer ve kati desen ikisini tutar
    saymiyordu. Etkisi kucuk degildi: "TOPLAM ODENEN" degeri tek
    ondalikli oldugu icin 44 bordronun HICBIRINDE okunamiyordu.
    """

    from akilli_kasa.v2.parserlar.bordro import TUTAR

    for ham in ("275.044,75", "113778,15", "145.035,6", "5.354,8", "58234,38"):
        assert TUTAR.fullmatch(ham), ham

    # Ondaligi olmayan sayi hala tutar DEGILDIR.
    assert not TUTAR.fullmatch("275044")


def test_etiket_turkce_karakterle_bulunur() -> None:
    """Etiket sozlugu ASCII katlanmis; ham metin Turkce karakter tasir.

    ASCII desenle ham metinde arama YAPILAMAZ.
    """

    from akilli_kasa.v2.parserlar.bordro import _ham_konum_bul

    assert _ham_konum_bul("Kazançlar Toplamı  1.000,00", "kazanclar toplami") > 0
    assert _ham_konum_bul("TOPLAM ÖDENEN  1.000,00", "toplam odenen") > 0
    assert _ham_konum_bul("Yasal Kesintiler 1,00", "yasal kesintiler") > 0


def test_bulunmayan_etiket_negatif_doner() -> None:
    from akilli_kasa.v2.parserlar.bordro import _ham_konum_bul

    assert _ham_konum_bul("Alakasiz metin", "kazanclar toplami") == -1
