import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
HUCRE = re.compile(r"([A-Z]+)\d+")


def xlsx_satirlari(yol: Path) -> list[dict[str, str]]:
    """Tek sayfali banka XLSX dosyasini ek kutuphane olmadan salt-okunur acar."""

    with zipfile.ZipFile(yol) as arsiv:
        paylasilan: list[str] = []
        if "xl/sharedStrings.xml" in arsiv.namelist():
            kok = ET.fromstring(arsiv.read("xl/sharedStrings.xml"))
            paylasilan = [
                "".join(metin.text or "" for metin in oge.findall(".//m:t", NS)) for oge in kok
            ]
        sayfa = ET.fromstring(arsiv.read("xl/worksheets/sheet.xml"))

    sonuc = []
    for satir in sayfa.findall(".//m:sheetData/m:row", NS):
        hucreler = {}
        for hucre in satir.findall("m:c", NS):
            eslesme = HUCRE.match(hucre.get("r", ""))
            if not eslesme:
                continue
            deger = hucre.findtext("m:v", default="", namespaces=NS)
            if hucre.get("t") == "s" and deger:
                deger = paylasilan[int(deger)]
            hucreler[eslesme.group(1)] = deger.strip()
        if hucreler:
            sonuc.append(hucreler)
    return sonuc
