import re
from dataclasses import dataclass, field


@dataclass
class KuralHedefi:
    aciklama: str
    kaynak_turu: str = ""
    hesap_id: int | None = None
    isyeri_id: int | None = None
    kategori_id: int | None = None
    raporlama_disi: bool = False
    etiketler: list[str] = field(default_factory=list)


def kurallari_uygula(hedef: KuralHedefi, kurallar: list[dict]) -> list[dict]:
    audit = []
    for kural in sorted((k for k in kurallar if k.get("aktif", True)), key=lambda k: k["oncelik"]):
        if not all(_kosul(hedef, k) for k in kural["kosullar"]):
            continue
        once = _ozet(hedef)
        for eylem in kural["eylemler"]:
            alan, deger = eylem["tur"], eylem.get("deger")
            if alan == "aciklama_duzelt":
                hedef.aciklama = str(deger)
            elif alan == "isyeri_ata":
                hedef.isyeri_id = int(deger)
            elif alan == "kategori_ata":
                hedef.kategori_id = int(deger)
            elif alan == "raporlama_disi":
                hedef.raporlama_disi = bool(deger)
            elif alan == "etiket_ekle" and str(deger) not in hedef.etiketler:
                hedef.etiketler.append(str(deger))
            else:
                raise ValueError("Desteklenmeyen kural eylemi")
        audit.append({"kural_id": kural.get("id"), "once": once, "sonra": _ozet(hedef)})
        if kural.get("stop_processing"):
            break
    return audit


def _kosul(hedef: KuralHedefi, kosul: dict) -> bool:
    tur, deger = kosul["tur"], kosul.get("deger")
    if tur == "aciklama_esit":
        return hedef.aciklama == deger
    if tur == "aciklama_icerir":
        return str(deger) in hedef.aciklama
    if tur == "regex":
        try:
            return re.search(str(deger), hedef.aciklama) is not None
        except re.error as exc:
            raise ValueError("Gecersiz kural regex'i") from exc
    if tur == "kaynak_turu":
        return hedef.kaynak_turu == deger
    if tur == "hesap":
        return hedef.hesap_id == deger
    if tur == "isyeri":
        return hedef.isyeri_id == deger
    raise ValueError("Desteklenmeyen kural kosulu")


def _ozet(hedef: KuralHedefi) -> dict:
    return {
        "isyeri_id": hedef.isyeri_id,
        "kategori_id": hedef.kategori_id,
        "raporlama_disi": hedef.raporlama_disi,
        "etiket_sayisi": len(hedef.etiketler),
    }
