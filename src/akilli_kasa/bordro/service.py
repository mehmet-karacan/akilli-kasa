import hashlib
import re
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from pypdf import PdfReader
from sqlalchemy import select
from sqlalchemy.orm import Session

from akilli_kasa.domain.models import Bordro, UcretBildirimi

PARA = r"\d{1,3}(?:\.\d{3})*(?:,\d{1,2})?"


def _sha256(yol: Path) -> str:
    ozet = hashlib.sha256()
    with yol.open("rb") as dosya:
        for parca in iter(lambda: dosya.read(1024 * 1024), b""):
            ozet.update(parca)
    return ozet.hexdigest()


def _para(deger: str) -> Decimal:
    tam, _, ondalik = deger.partition(",")
    ondalik = ondalik.ljust(2, "0")[:2]
    return Decimal(f"{tam.replace('.', '')}.{ondalik}")


def _alan(metin: str, etiket: str, sonuncu: bool = False) -> Decimal:
    eslesmeler = re.findall(rf"{etiket}\s+({PARA})", metin, re.IGNORECASE)
    if not eslesmeler:
        raise ValueError(f"Bordro alani bulunamadi: {etiket}")
    return _para(eslesmeler[-1 if sonuncu else 0])


def _tarih(deger: str) -> datetime:
    return datetime.strptime(deger, "%d.%m.%Y")


class BordroServisi:
    def __init__(self, session: Session) -> None:
        self.session = session

    def bordro_aktar(self, yol: Path) -> tuple[Bordro, bool]:
        sha = _sha256(yol)
        metin = "\n".join(s.extract_text() or "" for s in PdfReader(yol).pages)
        mevcut = self.session.scalar(select(Bordro).where(Bordro.kaynak_sha256 == sha))
        if mevcut:
            mevcut.kalemler = self._kalemler(metin)
            self.session.commit()
            return mevcut, False
        donem = re.search(r"\b(\d{2})\s*/\s*(20\d{2})\b", metin)
        if not donem or "ÜCRET BORDROSU" not in metin.upper():
            raise ValueError("Bordro donemi veya basligi bulunamadi")
        kazanc = _alan(metin, r"Kazançlar Toplamı")
        ek = _alan(metin, r"Ek Kesintiler")
        toplam = _alan(metin, r"TOPLAM\s+ÖDENEN")
        yasal = kazanc - ek - toplam
        bordro = Bordro(
            donem=f"{donem[2]}-{donem[1]}",
            isveren=(metin.splitlines()[0].strip() or "Bilinmeyen işveren")[:200],
            aylik_net_ucret=_alan(metin, r"Aylık Net Ücret"),
            aylik_brut_ucret=_alan(metin, r"Aylık NB"),
            kazanc_toplami=kazanc,
            yasal_kesintiler=yasal,
            ek_kesintiler=ek,
            toplam_odenen=toplam,
            kalemler=self._kalemler(metin),
            kaynak_sha256=sha,
        )
        ayni_donem = self.session.scalar(select(Bordro).where(Bordro.donem == bordro.donem))
        if ayni_donem:
            raise ValueError("Bu donem icin bordro zaten kayitli")
        self.session.add(bordro)
        self.session.commit()
        return bordro, True

    def bildirim_aktar(self, yol: Path) -> tuple[UcretBildirimi, bool]:
        sha = _sha256(yol)
        mevcut = self.session.scalar(
            select(UcretBildirimi).where(UcretBildirimi.kaynak_sha256 == sha)
        )
        if mevcut:
            return mevcut, False
        metin = "\n".join(s.extract_text() or "" for s in PdfReader(yol).pages)
        ucret_artisi = "Ücret Artışı" in metin
        tur = "UCRET_ARTISI" if ucret_artisi else "PRIM_OZEL_ODUL"
        tarihler = re.findall(r"\b\d{2}\.\d{2}\.\d{4}\b", metin)
        net = re.search(rf"(?:Net|net)\s+({PARA})\s*TL", metin)
        if not net:
            raise ValueError("Ucret bildirimindeki net tutar bulunamadi")
        oran = re.search(r"%(\d+(?:,\d+)?)", metin)
        bildirim = UcretBildirimi(
            tur=tur,
            belge_tarihi=_tarih(tarihler[0]) if tarihler else None,
            gecerlilik_tarihi=_tarih(tarihler[-1]) if ucret_artisi and tarihler else None,
            oran=_para(oran[1]) if oran else None,
            net_tutar=_para(net[1]),
            kaynak_sha256=sha,
            aciklama=(
                "Aylik ucret degisikligi bildirimi"
                if ucret_artisi
                else "Bordroda yer alan ozel odulun dogrulayici bildirimi"
            ),
        )
        self.session.add(bildirim)
        self.session.commit()
        return bildirim, True

    @staticmethod
    def _opsiyonel_alan(metin: str, etiket: str) -> Decimal:
        eslesme = re.search(rf"{etiket}\s+({PARA})", metin, re.IGNORECASE)
        return _para(eslesme[1]) if eslesme else Decimal("0")

    @classmethod
    def _kalemler(cls, metin: str) -> dict:
        """Bordroda gorunen finansal kalemleri yeniden acilabilir gruplarda saklar."""

        gruplar = {
            "kazanclar": {
                "Aylık Net Ücret": r"Aylık Net Ücret",
                "Aylık Brüt Ücret": r"Aylık NB",
                "Özel Ödül": r"Özel Ödül Ödemesi Net",
            },
            "calisma": {
                "SGK Günleri": r"SGK Günleri",
                "Genel Tatil Günü": r"Genel Tatil Günü",
                "Normal Gün": r"Normal Gün",
                "Hafta Sonu": r"Haftasonu gün sayısı",
            },
            "yan_haklar": {
                "Yol Desteği": r"Yol Desteği Net",
                "İnternet Desteği": r"İnternet Desteği(?! Brüt)",
                "Yemek Kartı": r"Yemek Yardımı Kart Net(?:\d+(?:,\d+)?\s+)?",
                "Sağlık Vakfı": r"TT Sağlık Vakfı Net",
            },
            "matrah_ve_kesintiler": {
                "SGK Matrahı": r"SGK Matrahı",
                "Gelir Vergisi Matrahı": r"Gelir Vergisi Matr\.?",
                "Damga Vergisi Matrahı": r"Damga Vergisi Matr\.?",
                "SGK İşçi Primi": r"SGK İşçi Primi",
                "SGK İşçi İşsizlik Primi": r"SGK İşçi İşsizlik Primi",
                "Gelir Vergisi": r"Gelir Vergisi İndirimli",
                "Damga Vergisi": r"Damga vergisi",
                "SGK İşveren Primi": r"SGK İşveren Primi",
                "SGK İşveren İşsizlik Primi": r"SGK İşveren İşsz\. Primi",
                "Ödenecek SGK İşveren Primi": r"Ödenecek SGK İşv\. Primi",
                "Hazine Teşviği": r"Hazine Teşviği-5510",
                "Asgari Ücret Gelir Vergisi İndirimi": r"AÜ GV İnd\.",
                "Asgari Ücret Damga Vergisi İndirimi": r"AÜ DV İnd\.",
                "Özel Sağlık Sigortası": r"Ö\. Sağlık Sigortası Tut\.",
            },
            "ek_kesintiler": {
                "İnternet Desteği Kesintisi": r"İnternet Desteği Kesin",
                "Yemek Kartı Ayni": r"Yemek Yrd\. Kart Ayni",
                "Sağlık Vakfı Ayni": r"TT Sağlık Vakfı Ayni",
                "Birikim": r"TT Biriktirme",
            },
        }
        sonuc = {
            grup: {
                ad: str(deger)
                for ad, etiket in alanlar.items()
                if (deger := cls._opsiyonel_alan(metin, etiket)) != 0
            }
            for grup, alanlar in gruplar.items()
        }
        sonuc["ozel_odul_net"] = str(cls._opsiyonel_alan(metin, r"Özel Ödül Ödemesi Net"))
        sonuc["yemek_yardimi_net"] = str(cls._opsiyonel_alan(metin, r"Yemek Yardımı Kart Net"))
        return sonuc
