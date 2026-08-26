"""Kart ekstresi parser testleri (karar K-06, bulgu B-12).

Butun fixture'lar SENTETIKTIR.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from akilli_kasa.v2.ice_aktarma.cikarici import MetinKaynagi, SayfaMetni
from akilli_kasa.v2.ice_aktarma.karantina import KarantinaKodu
from akilli_kasa.v2.ice_aktarma.normalizer import TutarBicimi
from akilli_kasa.v2.parserlar.kart_ekstresi import (
    COZULEMEDI,
    KALITE_KART_BELIRSIZ,
    KALITE_TAM,
    SANAL,
    HalkbankKartEkstresiPdfParserV2,
    IsbankKartEkstresiPdfParserV2,
    TutarKolonu,
    _tutari_coz,
    ana_karti_coz,
    bicimi_kanitla,
    halkbank_baglami_coz,
    isbank_baglami_coz,
    puan_satiri_mi,
    tutar_kolonunu_kanitla,
)


def _sayfa(metin: str, sayfa_no: int = 1) -> SayfaMetni:
    return SayfaMetni(sayfa_no=sayfa_no, metin=metin, kaynak=MetinKaynagi.METIN_KATMANI)


HB_BASLIK = "HALK BANKASI PARAF KART EKSTRESI\nKart Numarası: 4506********1111\n"
ISB_BASLIK = "MAXIMILES KREDİ KARTI HESAP ÖZETİ\nKart Numarası: 4743********1111\n"


# --- Bolum basligi cozumleme -----------------------------------------------


def test_halkbank_bolum_basligi_iki_satirlidir() -> None:
    """Kart numarasi IKI SATIRA bolunur; son dort DEVAM satirindadir.

    Tek satirlik eslesme son dordu HIC goremez ve kart tanimlanamaz.
    """

    baglam = halkbank_baglami_coz("KART NO :4506-12##-", "####-9012/ ORNEK KISI")
    assert baglam is not None
    assert baglam.kart_sonu == "9012"


def test_halkbank_devam_satiri_yoksa_kart_cozulemez() -> None:
    baglam = halkbank_baglami_coz("KART NO :4506-12##-", None)
    assert baglam is not None
    assert not baglam.cozuldu_mu


def test_isbank_bolum_basligi_tek_satirlidir() -> None:
    baglam = isbank_baglami_coz("SANAL KART NO: 4743 **** **** 9012 ORNEK KISI")
    assert baglam is not None
    assert baglam.kart_sonu == "9012"
    assert baglam.kart_formu == SANAL
    assert baglam.hamil_adi_var_mi


def test_ek_kart_hamil_turu_tasinir() -> None:
    baglam = isbank_baglami_coz("EK KART NO: 4743 **** **** 5678 ORNEK KISI")
    assert baglam is not None
    assert baglam.hamil_turu == "EK"


def test_tek_rakam_grubu_son_dort_sayilmaz() -> None:
    """Tek dort rakamli grup ON EKTIR (BIN), son dort DEGILDIR."""

    baglam = isbank_baglami_coz("SANAL KART NO: 4743 **** **** ****")
    assert baglam is not None
    assert not baglam.cozuldu_mu


def test_ana_kart_belge_basligindan_cozulur() -> None:
    """Bolum baslıklarindan ONCEKI satirlar ana karta aittir."""

    baglam = ana_karti_coz([_sayfa(ISB_BASLIK)])
    assert baglam is not None
    assert baglam.kart_sonu == "1111"


def test_ana_kart_yoksa_none_doner() -> None:
    assert ana_karti_coz([_sayfa("MAXIMILES HESAP OZETI\n")]) is None


# --- Tutar bicimi kanitlama -------------------------------------------------


def test_ingilizce_bicim_kanitlanir() -> None:
    """Ayni banka farkli belge ailelerinde farkli bicim kullanir.

    Kart ekstresinde '1,250.00', hesap ekstresinde '1.250,00' yazilir.
    """

    satirlar = ["03/02/2026 ORNEK 1,250.00  0.00", "04/02/2026 ORNEK 41.00  0.00"]
    assert bicimi_kanitla(satirlar) is TutarBicimi.INGILIZCE


def test_turkce_bicim_kanitlanir() -> None:
    satirlar = ["03/02/2026 ORNEK 1.250,00", "04/02/2026 ORNEK 41,00"]
    assert bicimi_kanitla(satirlar) is TutarBicimi.TURKCE


def test_bicim_karari_belge_duzeyindedir() -> None:
    """Karar belge duzeyinde verilir; satir bazinda locale tahmini YOK."""

    karisik = ["03/02/2026 A 1,250.00", "04/02/2026 B 2,300.00", "05/02/2026 C 10,50"]
    assert bicimi_kanitla(karisik) is TutarBicimi.INGILIZCE


# --- Bolum baglami durum makinesi ------------------------------------------


def test_bolum_baglami_sonraki_satirlara_tasinir() -> None:
    """Bulgu B-12 - Bolum basligi sonraki BUTUN satirlara uygulanir."""

    metin = (
        ISB_BASLIK
        + "01/02/2026 ANA KART HARCAMASI 100,00\n"
        + "SANAL KART NO: 4743 **** **** 9012 ORNEK KISI\n"
        + "02/02/2026 SANAL KART HARCAMASI 200,00\n"
        + "03/02/2026 SANAL KART IKINCI 300,00\n"
    )
    sonuc = IsbankKartEkstresiPdfParserV2().parse(Path("o.pdf"), [_sayfa(metin)])

    assert sonuc.gecerli, [i.mesaj for i in sonuc.ihlaller]
    assert len(sonuc.satirlar) == 3
    kartlar = [satir.bolum_baglami["kart_sonu"] for satir in sonuc.satirlar]
    assert kartlar == ["1111", "9012", "9012"], "Bolum baglami tasinmadi"


def test_her_satir_kart_kimligi_tasir() -> None:
    """Karar K-06 - Her satir dogrudan kart kimligi tasimalidir."""

    metin = ISB_BASLIK + "01/02/2026 ORNEK 100,00\n"
    sonuc = IsbankKartEkstresiPdfParserV2().parse(Path("o.pdf"), [_sayfa(metin)])
    satir = sonuc.satirlar[0]
    assert satir.bolum_baglami is not None
    assert satir.bolum_baglami["kart_sonu"] == "1111"
    assert satir.ham_alanlar["kalite_durumu"] == KALITE_TAM


def test_kart_bilinmiyorsa_satir_kaybolmaz() -> None:
    """Karar K-06 - Kart cozulemezse satir ATILMAZ, KART_BELIRSIZ olur."""

    metin = "MAXIMILES HESAP OZETI\n01/02/2026 ORNEK HARCAMA 100,00\n"
    sonuc = IsbankKartEkstresiPdfParserV2().parse(Path("o.pdf"), [_sayfa(metin)])

    assert len(sonuc.satirlar) == 1
    satir = sonuc.satirlar[0]
    assert satir.ham_alanlar["kalite_durumu"] == KALITE_KART_BELIRSIZ
    assert satir.ham_alanlar["kart_cozumleme_yontemi"] == COZULEMEDI
    assert sonuc.ozet_alanlari["kart_belirsiz_satir"] == 1


def test_halkbank_iki_kartli_ekstre_ayrisir() -> None:
    """Coklu kart bolumu olan ekstrede satirlar dogru karta gider."""

    metin = (
        HB_BASLIK
        + "KART NO :4506-12##-\n"
        + "####-1111/ ORNEK KISI\n"
        + "01/02/2026 BIRINCI KART 100.00\n"
        + "KART NO :4506-12##-\n"
        + "####-2222/ IKINCI KISI\n"
        + "02/02/2026 IKINCI KART 200.00\n"
    )
    sonuc = HalkbankKartEkstresiPdfParserV2().parse(Path("o.pdf"), [_sayfa(metin)])

    assert sonuc.gecerli, [i.mesaj for i in sonuc.ihlaller]
    kartlar = [satir.bolum_baglami["kart_sonu"] for satir in sonuc.satirlar]
    assert kartlar == ["1111", "2222"]
    # Farkli kart baglami sayisi: basliktaki ana kart (1111) ile ilk bolum
    # ayni karti gosteriyor, ikinci bolum farkli.
    assert sonuc.ozet_alanlari["kart_baglami_sayisi"] == 2


def test_taksit_bilgisi_cikarilir() -> None:
    metin = ISB_BASLIK + "01/02/2026 ORNEK TAKSITLI (3/12 TK) 250,00\n"
    sonuc = IsbankKartEkstresiPdfParserV2().parse(Path("o.pdf"), [_sayfa(metin)])
    alanlar = sonuc.satirlar[0].ham_alanlar
    assert alanlar["taksit_sirasi"] == 3
    assert alanlar["toplam_taksit"] == 12


def test_sonek_isaretli_tutar_yonu_korur() -> None:
    """Is Bankasi kart belgeleri tutari '476.99-' seklinde yazar.

    Bastaki eksi arayan desen bu satirlarda yonu KAYBEDER.
    """

    metin = "MAXIMILES\nKart Numarası: 4743********1111\n24.08.2026 ORNEK 476.99-\n"
    sonuc = IsbankKartEkstresiPdfParserV2().parse(Path("o.pdf"), [_sayfa(metin)])
    satir = sonuc.satirlar[0]
    assert satir.ham_alanlar["yon"] == "-"
    assert satir.tutar == Decimal("476.99")


def test_uretilen_tutar_pozitiftir() -> None:
    """Karar K-05 - Tutar pozitif; yon ayri alanda."""

    metin = ISB_BASLIK + "01/02/2026 ORNEK 100,00\n"
    sonuc = IsbankKartEkstresiPdfParserV2().parse(Path("o.pdf"), [_sayfa(metin)])
    assert sonuc.satirlar[0].tutar == Decimal("100.00")


def test_kurum_capasi_kart_markasini_da_tanir() -> None:
    """Kart ekstresi banka unvanini HIC gecirmeyebilir."""

    metin = "MAXIMILES KREDİ KARTI HESAP ÖZETİ\n01/02/2026 ORNEK 100,00\n"
    sonuc = IsbankKartEkstresiPdfParserV2().parse(Path("o.pdf"), [_sayfa(metin)])
    assert sonuc.gecerli


def test_kurum_capasi_yoksa_karantina() -> None:
    metin = "BASKA KURUM\n01/02/2026 ORNEK 100,00\n"
    sonuc = IsbankKartEkstresiPdfParserV2().parse(Path("o.pdf"), [_sayfa(metin)])
    assert not sonuc.gecerli
    assert sonuc.ihlaller[0].kod is KarantinaKodu.BELGE_AILESI_BELIRSIZ


def test_hareket_yoksa_karantina() -> None:
    sonuc = IsbankKartEkstresiPdfParserV2().parse(Path("o.pdf"), [_sayfa(ISB_BASLIK)])
    assert not sonuc.gecerli


def test_bos_sayfa_karantina_uretir() -> None:
    sonuc = IsbankKartEkstresiPdfParserV2().parse(Path("o.pdf"), [])
    assert sonuc.ihlaller[0].kod is KarantinaKodu.KAYNAK_DOSYA_BOZUK


def test_gecersiz_tarih_satiri_uretilmez() -> None:
    metin = ISB_BASLIK + "32/13/2026 ORNEK 100,00\n01/02/2026 GECERLI 200,00\n"
    sonuc = IsbankKartEkstresiPdfParserV2().parse(Path("o.pdf"), [_sayfa(metin)])
    assert len(sonuc.satirlar) == 1
    assert sonuc.satirlar[0].islem_tarihi == date(2026, 2, 1)


def test_sayfa_kaniti_tasinir() -> None:
    sonuc = IsbankKartEkstresiPdfParserV2().parse(
        Path("o.pdf"),
        [_sayfa(ISB_BASLIK + "01/02/2026 A 100,00\n", 1), _sayfa("02/02/2026 B 200,00\n", 2)],
    )
    assert [satir.sayfa_no for satir in sonuc.satirlar] == [1, 2]


def test_parser_veritabanina_dokunmaz() -> None:
    import inspect

    from akilli_kasa.v2.parserlar import kart_ekstresi

    kaynak = inspect.getsource(kart_ekstresi)
    for yasak in (".commit(", ".delete(", "session", "engine"):
        assert yasak not in kaynak


@pytest.mark.parametrize("parser", [HalkbankKartEkstresiPdfParserV2, IsbankKartEkstresiPdfParserV2])
def test_parser_kimlik_alanlarini_tasir(parser: type) -> None:
    assert parser.ad and parser.surum and parser.belge_ailesi


class TestTutarKolonuKaniti:
    """Hangi sayi kolonunun PARA oldugu belgeden kanitlanir.

    Olculen gercek durum: Halkbank kart ekstresi satirlarinin sonunda
    ParafPara puani vardir ve son sayi alinirsa tutar 0.00 okunur.
    """

    def test_puan_kolonu_varsa_para_ilk_sayidir(self) -> None:
        baslik = "İşlemTarihi Açıklama TUTAR(TL)KALANBORÇ(TL) /TAKSİT ParafPara"
        assert tutar_kolonunu_kanitla([baslik]) is TutarKolonu.ILK

    def test_puan_kolonu_yoksa_para_son_sayidir(self) -> None:
        baslik = "Tarih Açıklama Tutar"
        assert tutar_kolonunu_kanitla([baslik]) is TutarKolonu.SON

    def test_baslik_yoksa_onceki_davranis_korunur(self) -> None:
        assert tutar_kolonunu_kanitla(["rastgele metin"]) is TutarKolonu.SON

    def test_puan_basligi_tutardan_once_gelirse_son_secilir(self) -> None:
        # Puan kolonu basta ise son sayi hala tutardir; kolon secimi
        # baslik SIRASINA bakar, puan kelimesinin varligina degil.
        assert tutar_kolonunu_kanitla(["ParafPara Açıklama Tutar"]) is TutarKolonu.SON

    def test_ilk_kolon_secimi_puani_tutar_saymaz(self) -> None:
        # Gercek Halkbank satiri: 1.250,00 TL harcama, 0.00 ParafPara.
        kalan = "MERCAN BALIK MANAV ANKARA 1,250.00  0.00"
        cozum = _tutari_coz(kalan, TutarBicimi.INGILIZCE, TutarKolonu.ILK)
        assert cozum is not None
        assert cozum[0] == Decimal("1250.00")

    def test_son_kolon_secimi_eski_davranisi_korur(self) -> None:
        kalan = "ALISVERIS 476.99"
        cozum = _tutari_coz(kalan, TutarBicimi.INGILIZCE, TutarKolonu.SON)
        assert cozum is not None
        assert cozum[0] == Decimal("476.99")


class TestYonSemantigi:
    """Yon KART SAHIBININ bakis acisidir; belgenin isareti degil.

    Ayni bankanin iki belgesi zit isaret gelenegi kullanir; bu yuzden
    "eksi ise gider" kurali belgelerin yarisinda ters sonuc verir.
    """

    def test_ekstrede_onek_arti_alacaktir(self) -> None:
        # Halkbank odeme satiri: tutardan once '+'.
        kalan = "Hesaptan Ödeme - Teşekkür Ederiz - + 2,970.00  0.00"
        cozum = _tutari_coz(kalan, TutarBicimi.INGILIZCE, TutarKolonu.ILK)
        assert cozum is not None
        assert cozum[0] == Decimal("2970.00")
        assert cozum[1] == "+"

    def test_ekstrede_isaretsiz_tutar_harcamadir(self) -> None:
        cozum = _tutari_coz(
            "MERCAN BALIK MANAV ANKARA 1,250.00  0.00",
            TutarBicimi.INGILIZCE,
            TutarKolonu.ILK,
        )
        assert cozum is not None
        assert cozum[1] == "-"

    def test_ekstrede_negatif_tutar_iadedir(self) -> None:
        # Is Bankasi iade satiri: sayi negatif yazilir.
        cozum = _tutari_coz("İADE/WWW.OBILET.COM -500,00", TutarBicimi.TURKCE, TutarKolonu.ILK)
        assert cozum is not None
        assert cozum[0] == Decimal("500.00")
        assert cozum[1] == "+"

    def test_donem_icinde_sonek_eksi_harcamadir(self) -> None:
        # Ayni banka, farkli belge: sonek '-' NORMAL HARCAMADIR.
        cozum = _tutari_coz("YEMEKPAY ISTANBUL TR 476.99-", TutarBicimi.INGILIZCE)
        assert cozum is not None
        assert cozum[1] == "-"

    def test_donem_icinde_sonek_arti_alacaktir(self) -> None:
        cozum = _tutari_coz("HESAPTAN AKTARIM İNTERAKTİF 4,000.00+", TutarBicimi.INGILIZCE)
        assert cozum is not None
        assert cozum[1] == "+"


class TestPuanSatiri:
    """Sadakat degeri PARA DEGILDIR."""

    def test_puan_satiri_tutar_uretmez(self) -> None:
        kalan = "TAKSİDE POS-MAXİPUAN İLAVE:0,35 0,35"
        assert _tutari_coz(kalan, TutarBicimi.TURKCE, TutarKolonu.ILK) is None

    def test_turkce_i_katlanir(self) -> None:
        # 'MAXİMİL' ile 'MAXIMIL' IGNORECASE altinda ESLESMEZ.
        assert puan_satiri_mi("KAZANILAN MAXİMİL: 0,50", len("KAZANILAN MAXİMİL: "))

    def test_gercek_tutar_puan_sayilmaz(self) -> None:
        kalan = "YEMEKPAY ISTANBUL TR KAZANILAN MAXİMİL:2,38 476.99-"
        cozum = _tutari_coz(kalan, TutarBicimi.INGILIZCE)
        assert cozum is not None
        assert cozum[0] == Decimal("476.99")

    def test_bicim_kaniti_puanlardan_etkilenmez(self) -> None:
        """Puanlar sayilirsa bicim kaniti TERSINE doner."""

        satirlar = [
            "24.08.2026 EMEK MARKET ANKARA KAZANILAN MAXİMİL:1,03 MAXİPUAN:0,02 206.90-",
            "23.08.2026 BIM AS. ANKARA KAZANILAN MAXİMİL:0,15 MAXİPUAN:0,01 30.00-",
        ]
        assert bicimi_kanitla(satirlar) is TutarBicimi.INGILIZCE
