"""Ortak dogrulayicilar (import sozlesmesi bolum 5).

Kural P-05: regex sonucu bu katmandan gecmeden domain kaydi URETEMEZ.

Bu modul AILE BAGIMSIZ dogrulayicilari tasir. Kuruma ozel invariantlar
(bakiye zinciri, ekstre ozeti mutabakati, bordro aritmetigi) Faz D'de
ayni protokolle eklenir.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Final

from akilli_kasa.v2.ice_aktarma.karantina import (
    DogrulamaSonucu,
    Ihlal,
    KarantinaKodu,
)
from akilli_kasa.v2.ice_aktarma.sozlesme import ParseSonucu

#: Para karsilastirmalarinda kabul edilen tolerans (kurus).
PARA_TOLERANSI: Final[Decimal] = Decimal("0.01")


def iban_mod97_gecerli(iban: str) -> bool:
    """ISO 13616 mod-97 dogrulamasi (dogrulama V-H1).

    Maskeli IBAN'lar dogrulanamaz; cagiran maskeli deger icin bu
    fonksiyonu CAGIRMAZ.
    """

    temiz = "".join(iban.split()).upper()
    # Ulke kodu harf, kontrol basamaklari rakam, BBAN ALFANUMERIKTIR.
    # BBAN'i yalniz rakam kabul etmek gecerli yabanci IBAN'lari reddeder.
    if (
        len(temiz) < 5
        or not temiz[:2].isalpha()
        or not temiz[2:4].isdigit()
        or not temiz[4:].isalnum()
    ):
        return False
    tasinmis = temiz[4:] + temiz[:4]
    rakamlar = "".join(
        str(ord(karakter) - 55) if karakter.isalpha() else karakter for karakter in tasinmis
    )
    return int(rakamlar) % 97 == 1


def tckn_checksum_gecerli(tckn: str) -> bool:
    """TCKN checksum dogrulamasi.

    TCKN adayi yalniz BAGLAM ETIKETIYLE kabul edilir ve loga YAZILMAZ.
    """

    if len(tckn) != 11 or not tckn.isdigit() or tckn[0] == "0":
        return False
    rakamlar = [int(karakter) for karakter in tckn]
    tek_toplam = sum(rakamlar[0:9:2])
    cift_toplam = sum(rakamlar[1:8:2])
    onuncu = (tek_toplam * 7 - cift_toplam) % 10
    onbirinci = sum(rakamlar[:10]) % 10
    return rakamlar[9] == onuncu and rakamlar[10] == onbirinci


def yaklasik_esit(sol: Decimal, sag: Decimal, tolerans: Decimal = PARA_TOLERANSI) -> bool:
    """Iki para degerini tolerans dahilinde karsilastir."""

    return abs(sol - sag) <= tolerans


class SatirButunlugu:
    """Her belge ailesi icin gecerli temel satir kontrolleri.

    Bu validator ATLANAMAZ: parser hangi aileye ait olursa olsun
    urettigi satirlarin temel sozlesmeyi saglamasi gerekir.
    """

    ad = "satir_butunlugu"
    surum = "1.0"
    kod = "satir_butunlugu"

    def dogrula(self, sonuc: ParseSonucu) -> DogrulamaSonucu:
        ihlaller: list[Ihlal] = []

        gorulen_siralar: set[int] = set()
        for satir in sonuc.satirlar:
            if satir.sira_no in gorulen_siralar:
                ihlaller.append(
                    Ihlal(
                        kod=KarantinaKodu.KAYNAK_DONEMI_CAKISIYOR,
                        mesaj="Ayni sira numarasi iki kez uretildi",
                        satir_no=satir.sira_no,
                        sayfa_no=satir.sayfa_no,
                    )
                )
            gorulen_siralar.add(satir.sira_no)

            # Kural P-08: her satir sayfa kaniti tasimalidir.
            if satir.sayfa_no is None:
                ihlaller.append(
                    Ihlal(
                        kod=KarantinaKodu.BELGE_AILESI_BELIRSIZ,
                        mesaj="Satir sayfa kaniti tasimiyor",
                        satir_no=satir.sira_no,
                    )
                )

        return DogrulamaSonucu(tuple(ihlaller))


class TutarParaBirimiButunlugu:
    """Tutar tasiyan satir para birimi tasimak zorundadir (kural N-07)."""

    ad = "tutar_para_birimi"
    surum = "1.0"
    kod = "tutar_para_birimi"

    def dogrula(self, sonuc: ParseSonucu) -> DogrulamaSonucu:
        ihlaller = [
            Ihlal(
                kod=KarantinaKodu.PARA_BIRIMI_BELIRSIZ,
                mesaj="Tutarli satir para birimi tasimiyor",
                satir_no=satir.sira_no,
                sayfa_no=satir.sayfa_no,
            )
            for satir in sonuc.satirlar
            if satir.tutar is not None and not satir.para_birimi
        ]
        return DogrulamaSonucu(tuple(ihlaller))


class OcrGuvenEsigi:
    """OCR guveni esik altindaysa karantina uretir (kural G-03).

    OCR motor guveni ile alan cikarim guveni AYRI olculur (kural P-06);
    ikisi de ayri esik tasir.
    """

    ad = "ocr_guven_esigi"
    surum = "1.0"
    kod = "ocr_guven_esigi"

    def __init__(
        self,
        ocr_esigi: Decimal = Decimal("0.60"),
        alan_esigi: Decimal = Decimal("0.70"),
    ) -> None:
        self.ocr_esigi = ocr_esigi
        self.alan_esigi = alan_esigi

    def dogrula(self, sonuc: ParseSonucu) -> DogrulamaSonucu:
        ihlaller: list[Ihlal] = []
        for satir in sonuc.satirlar:
            if satir.ocr_guveni is not None and satir.ocr_guveni < self.ocr_esigi:
                ihlaller.append(
                    Ihlal(
                        kod=KarantinaKodu.OCR_GUVENI_DUSUK,
                        mesaj="OCR motor guveni esik altinda",
                        satir_no=satir.sira_no,
                        sayfa_no=satir.sayfa_no,
                        beklenen=f">= {self.ocr_esigi}",
                        gorulen=str(satir.ocr_guveni),
                    )
                )
            if satir.cikarim_guveni is not None and satir.cikarim_guveni < self.alan_esigi:
                ihlaller.append(
                    Ihlal(
                        kod=KarantinaKodu.OCR_GUVENI_DUSUK,
                        mesaj="Alan cikarim guveni esik altinda",
                        satir_no=satir.sira_no,
                        sayfa_no=satir.sayfa_no,
                        beklenen=f">= {self.alan_esigi}",
                        gorulen=str(satir.cikarim_guveni),
                    )
                )
        return DogrulamaSonucu(tuple(ihlaller))


class TaksitSirasiTutarli:
    """Taksit sirasi ve toplami tutarli olmalidir (desen INSTALLMENT)."""

    ad = "taksit_sirasi_tutarli"
    surum = "1.0"
    kod = "taksit_sirasi_tutarli"

    def dogrula(self, sonuc: ParseSonucu) -> DogrulamaSonucu:
        ihlaller: list[Ihlal] = []
        for satir in sonuc.satirlar:
            sira = satir.ham_alanlar.get("taksit_sirasi")
            toplam = satir.ham_alanlar.get("toplam_taksit")
            if sira is None and toplam is None:
                continue
            if sira is None or toplam is None:
                ihlaller.append(
                    Ihlal(
                        kod=KarantinaKodu.TAKSIT_ARITMETIGI_TUTARSIZ,
                        mesaj="Taksit sirasi ve toplami birlikte bulunmali",
                        satir_no=satir.sira_no,
                        sayfa_no=satir.sayfa_no,
                    )
                )
                continue
            if not (1 <= int(sira) <= int(toplam)) or int(toplam) < 2:
                ihlaller.append(
                    Ihlal(
                        kod=KarantinaKodu.TAKSIT_ARITMETIGI_TUTARSIZ,
                        mesaj="Taksit sirasi araligin disinda",
                        satir_no=satir.sira_no,
                        sayfa_no=satir.sayfa_no,
                        beklenen=f"1..{toplam}",
                        gorulen=str(sira),
                    )
                )
        return DogrulamaSonucu(tuple(ihlaller))


class FinansalSonucUretilmez:
    """Finans disi belge canonical sonuc URETEMEZ (import sozlesmesi 2.2).

    `NON_FINANCIAL_ARCHIVE` ve `ICE_AKTARILMAYACAK` politikali belgeler
    icin parser satir uretmis olsa bile bu satirlar finansal akisa
    girmez; validator bunu erken yakalar.
    """

    ad = "finansal_sonuc_uretilmez"
    surum = "1.0"
    kod = "finansal_sonuc_uretilmez"

    def dogrula(self, sonuc: ParseSonucu) -> DogrulamaSonucu:
        finansal_satirlar = [satir for satir in sonuc.satirlar if satir.tutar is not None]
        if not finansal_satirlar:
            return DogrulamaSonucu.basarili()
        return DogrulamaSonucu.tek(
            Ihlal(
                kod=KarantinaKodu.FINANSAL_OLMAYAN_BELGE,
                mesaj="Finans disi belge tutarli satir uretti",
                satir_no=finansal_satirlar[0].sira_no,
                sayfa_no=finansal_satirlar[0].sayfa_no,
                gorulen=f"{len(finansal_satirlar)} tutarli satir",
            )
        )


def varsayilan_validatorler() -> list[object]:
    """Her belge ailesi icin gecerli temel validator seti."""

    return [SatirButunlugu(), TutarParaBirimiButunlugu(), OcrGuvenEsigi()]
