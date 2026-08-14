from pathlib import Path

from akilli_kasa.ice_aktarma.belgeler import GorselParser, MetinParser, PdfParser, WordParser
from akilli_kasa.ice_aktarma.halkbank import HalkbankHesapOzetiParser
from akilli_kasa.ice_aktarma.halkbank_excel import HalkbankHesapExcelParser
from akilli_kasa.ice_aktarma.halkbank_kart import HalkbankKrediKartiParser
from akilli_kasa.ice_aktarma.isbankasi import IsBankasiHesapOzetiParser
from akilli_kasa.ice_aktarma.isbankasi_donem_ici import IsBankasiDonemIciParser
from akilli_kasa.ice_aktarma.isbankasi_excel import IsBankasiHesapExcelParser
from akilli_kasa.ice_aktarma.isbankasi_kart import IsBankasiKrediKartiParser
from akilli_kasa.ice_aktarma.whatsapp import WhatsAppZipParser


class ParserRegistry:
    def __init__(self) -> None:
        self.parserlar = [
            WhatsAppZipParser(),
            MetinParser(),
            HalkbankHesapExcelParser(),
            IsBankasiHesapExcelParser(),
            HalkbankKrediKartiParser(),
            IsBankasiDonemIciParser(),
            IsBankasiKrediKartiParser(),
            IsBankasiHesapOzetiParser(),
            HalkbankHesapOzetiParser(),
            PdfParser(),
            WordParser(),
            GorselParser(),
        ]

    def sec(self, yol: Path):
        for parser in self.parserlar:
            if parser.destekler_mi(yol):
                return parser
        raise ValueError("Desteklenen parser bulunamadi")
