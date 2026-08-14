import hashlib
import json
import re
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import BinaryIO
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from akilli_kasa.domain.models import KaynakDosya
from akilli_kasa.ice_aktarma.service import dosya_sha256

DESTEKLENEN_UZANTILAR = {
    ".docx",
    ".jpeg",
    ".jpg",
    ".md",
    ".pdf",
    ".png",
    ".tif",
    ".tiff",
    ".txt",
    ".webp",
    ".xls",
    ".xlsx",
    ".zip",
}


class GelenBelgeHatasi(ValueError):
    """Kullanici girdisi guvenli bicimde kaydedilemediginde olusur."""


class GelenKayitServisi:
    def __init__(self, session: Session, dizin: Path, boyut_siniri: int) -> None:
        self.session = session
        self.dizin = dizin
        self.boyut_siniri = boyut_siniri

    def kaydet(
        self,
        *,
        dosya_adi: str | None,
        akis: BinaryIO | None,
        aciklama: str | None,
    ) -> tuple[Path, bool]:
        aciklama = (aciklama or "").strip()
        if not akis and not aciklama:
            raise GelenBelgeHatasi("Belge veya aciklama gerekli")
        if len(aciklama) > 4000:
            raise GelenBelgeHatasi("Aciklama 4000 karakteri gecemez")

        self.dizin.mkdir(parents=True, exist_ok=True)
        if akis:
            return self._belge_kaydet(dosya_adi or "belge", akis, aciklama)
        return self._not_kaydet(aciklama)

    def _belge_kaydet(self, dosya_adi: str, akis: BinaryIO, aciklama: str) -> tuple[Path, bool]:
        guvenli_ad = self._guvenli_ad(dosya_adi)
        uzanti = Path(guvenli_ad).suffix.lower()
        if uzanti not in DESTEKLENEN_UZANTILAR:
            raise GelenBelgeHatasi("Belge turu desteklenmiyor")

        kimlik = uuid4().hex
        gecici = self.dizin / f".{kimlik}.yukleniyor"
        ozet = hashlib.sha256()
        boyut = 0
        try:
            with gecici.open("xb") as hedef:
                while parca := akis.read(1024 * 1024):
                    boyut += len(parca)
                    if boyut > self.boyut_siniri:
                        raise GelenBelgeHatasi("Belge boyut sinirini asiyor")
                    ozet.update(parca)
                    hedef.write(parca)
            if boyut == 0:
                raise GelenBelgeHatasi("Bos belge kaydedilemez")
            if self._tekrar_mi(ozet.hexdigest(), gecici):
                gecici.unlink(missing_ok=True)
                return self.dizin / guvenli_ad, False

            hedef = self.dizin / self._saklanan_ad(guvenli_ad, kimlik)
            gecici.replace(hedef)
            if aciklama:
                self._aciklama_yaz(kimlik, hedef.name, aciklama)
            return hedef, True
        except Exception:
            gecici.unlink(missing_ok=True)
            raise

    def _not_kaydet(self, aciklama: str) -> tuple[Path, bool]:
        veri = (aciklama.rstrip() + "\n").encode("utf-8")
        ozet = hashlib.sha256(veri).hexdigest()
        if self._tekrar_mi(ozet):
            return self.dizin / "aciklama.md", False
        kimlik = uuid4().hex
        hedef = self.dizin / self._saklanan_ad("aciklama.md", kimlik)
        hedef.write_bytes(veri)
        return hedef, True

    def _tekrar_mi(self, sha256: str, gecici: Path | None = None) -> bool:
        if self.session.scalar(select(KaynakDosya.id).where(KaynakDosya.sha256 == sha256)):
            return True
        for yol in self.dizin.rglob("*"):
            gizli = any(parca.startswith(".") for parca in yol.parts)
            if yol == gecici or not yol.is_file() or gizli:
                continue
            try:
                if dosya_sha256(yol) == sha256:
                    return True
            except OSError:
                continue
        return False

    @staticmethod
    def _guvenli_ad(dosya_adi: str) -> str:
        yalniz_ad = Path(dosya_adi.replace("\\", "/")).name
        sade = unicodedata.normalize("NFKC", yalniz_ad)
        sade = re.sub(r"[\x00-\x1f\x7f]", "", sade).strip().strip(".")
        if not sade or len(sade) > 180:
            raise GelenBelgeHatasi("Belge adi gecersiz")
        return sade

    @staticmethod
    def _saklanan_ad(guvenli_ad: str, kimlik: str) -> str:
        damga = datetime.now().astimezone().strftime("%Y%m%d_%H%M%S")
        return f"{damga}_{kimlik[:8]}_{guvenli_ad}"

    def _aciklama_yaz(self, kimlik: str, belge_adi: str, aciklama: str) -> None:
        metadata = self.dizin / ".aciklamalar"
        metadata.mkdir(exist_ok=True)
        hedef = metadata / f"{kimlik}.json"
        gecici = metadata / f".{kimlik}.json.tmp"
        gecici.write_text(
            json.dumps(
                {"belge": belge_adi, "aciklama": aciklama},
                ensure_ascii=False,
                separators=(",", ":"),
            ),
            encoding="utf-8",
        )
        gecici.replace(hedef)
