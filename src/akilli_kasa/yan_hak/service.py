import hashlib
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from pypdf import PdfReader
from rapidfuzz.fuzz import token_set_ratio
from sqlalchemy import select
from sqlalchemy.orm import Session

from akilli_kasa.domain.models import Islem, YanHakCuzdani, YanHakHareketi
from akilli_kasa.normalizasyon import metin_normalize

TARIH = re.compile(r"(?P<tarih>2026-\d{2}-\d{2})")
SAAT = re.compile(r"(?P<saat>\d{2}:\d{2}:\d{2})")
TUTAR = re.compile(r"(?P<tutar>\d+(?:\.\d+)?)\s*TL\b")


@dataclass(frozen=True)
class MetropolKaydi:
    islem_zamani: datetime
    tur: str
    tutar: Decimal
    isyeri: str
    aciklama: str
    parmak_izi: str


class MetropolCardServisi:
    def __init__(self, baslangic_tarihi: date = date(2026, 1, 1)) -> None:
        self.baslangic_tarihi = baslangic_tarihi

    def parse(self, yol: Path) -> list[MetropolKaydi]:
        kayitlar = []
        for sayfa in PdfReader(yol).pages:
            satirlar = [x.strip() for x in (sayfa.extract_text() or "").splitlines() if x.strip()]
            baslangiclar = [i for i, satir in enumerate(satirlar) if TARIH.search(satir)]
            for konum, sira in enumerate(baslangiclar):
                satir = satirlar[sira]
                tarih = TARIH.search(satir)
                isyeri_parcalari = []
                for onceki in reversed(satirlar[max(0, sira - 2) : sira]):
                    norm = metin_normalize(onceki)
                    if any(x in norm for x in ("islemi", "yukleme", "hareket", "cüzdan")):
                        break
                    if "tl" not in norm and "http" not in norm:
                        isyeri_parcalari.insert(0, onceki)
                on_ek = satir[: tarih.start()].replace("", "").strip()
                if on_ek:
                    isyeri_parcalari.append(on_ek)
                isyeri = " ".join(isyeri_parcalari).strip()
                bitis = baslangiclar[konum + 1] if konum + 1 < len(baslangiclar) else len(satirlar)
                parca = " ".join(satirlar[sira:bitis])
                tutar = TUTAR.search(parca)
                saat = SAAT.search(parca)
                if not isyeri or not tutar or not saat:
                    continue
                zaman = datetime.strptime(f"{tarih['tarih']} {saat['saat']}", "%Y-%m-%d %H:%M:%S")
                if zaman.date() < self.baslangic_tarihi:
                    continue
                hareket = "YUKLEME" if "YUKLEME" in metin_normalize(parca).upper() else "SATIS"
                deger = Decimal(tutar["tutar"])
                ham = f"metropol|{zaman.isoformat()}|{deger}|{metin_normalize(isyeri)}|{hareket}"
                kayitlar.append(
                    MetropolKaydi(
                        islem_zamani=zaman,
                        tur=hareket,
                        tutar=deger,
                        isyeri=isyeri,
                        aciklama=f"MetropolCard {hareket.casefold()}",
                        parmak_izi=hashlib.sha256(ham.encode()).hexdigest(),
                    )
                )
        return kayitlar

    def ice_aktar(
        self,
        session: Session,
        pdf_yolu: Path,
        ekran_yolu: Path,
        referans_sonu: str,
        bakiye: Decimal,
        bakiye_tarihi: datetime,
    ) -> dict[str, int]:
        kaynak_sha256 = hashlib.sha256(pdf_yolu.read_bytes()).hexdigest()
        cuzdan = session.scalar(select(YanHakCuzdani).where(YanHakCuzdani.ad == "MetropolCard"))
        if cuzdan is None:
            cuzdan = YanHakCuzdani(
                ad="MetropolCard",
                saglayici="MetropolCard",
                referans_sonu=referans_sonu,
                aktif=True,
            )
            session.add(cuzdan)
            session.flush()
        cuzdan.bakiye = bakiye
        cuzdan.bakiye_tarihi = bakiye_tarihi
        cuzdan.referans_sonu = referans_sonu
        mevcut = set(session.scalars(select(YanHakHareketi.parmak_izi)))
        eklenen = eslesen = 0
        for kayit in self.parse(pdf_yolu):
            if kayit.parmak_izi in mevcut:
                continue
            hareket = YanHakHareketi(
                cuzdan_id=cuzdan.id,
                islem_zamani=kayit.islem_zamani,
                tur=kayit.tur,
                tutar=kayit.tutar,
                isyeri=kayit.isyeri,
                aciklama=kayit.aciklama,
                parmak_izi=kayit.parmak_izi,
                kaynak_sha256=kaynak_sha256,
            )
            if kayit.tur == "SATIS":
                islem = self._eslestir(session, kayit)
                if islem:
                    islem.raporlama_disi = True
                    hareket.eslesen_islem_id = islem.id
                    eslesen += 1
            session.add(hareket)
            eklenen += 1
        session.flush()
        eslesen += self.mutabakat_yenile(session)
        session.commit()
        return {"eklenen": eklenen, "eslesen": eslesen, "ekran_kaniti": int(ekran_yolu.exists())}

    @staticmethod
    def _eslestir(session: Session, kayit: MetropolKaydi) -> Islem | None:
        gun_basi = datetime.combine(kayit.islem_zamani.date(), datetime.min.time())
        adaylar = list(
            session.scalars(
                select(Islem).where(
                    Islem.tur == "GIDER",
                    Islem.tutar == kayit.tutar,
                    Islem.islem_zamani >= gun_basi,
                    Islem.islem_zamani < gun_basi + timedelta(days=1),
                )
            )
        )
        puanli = sorted(
            (
                token_set_ratio(
                    metin_normalize(kayit.isyeri),
                    metin_normalize(islem.aciklama),
                ),
                islem,
            )
            for islem in adaylar
        )
        if not puanli or puanli[-1][0] < 35:
            if len(adaylar) == 1 and "metropol" in metin_normalize(adaylar[0].aciklama):
                return adaylar[0]
            return None
        if len(puanli) > 1 and puanli[-1][0] == puanli[-2][0]:
            return None
        return puanli[-1][1]

    def mutabakat_yenile(self, session: Session) -> int:
        eslesen = 0
        hareketler = session.scalars(
            select(YanHakHareketi).where(
                YanHakHareketi.tur == "SATIS",
                YanHakHareketi.eslesen_islem_id.is_(None),
            )
        )
        for hareket in hareketler:
            kayit = MetropolKaydi(
                islem_zamani=hareket.islem_zamani,
                tur=hareket.tur,
                tutar=hareket.tutar,
                isyeri=hareket.isyeri,
                aciklama=hareket.aciklama,
                parmak_izi=hareket.parmak_izi,
            )
            if islem := self._eslestir(session, kayit):
                islem.raporlama_disi = True
                hareket.eslesen_islem_id = islem.id
                eslesen += 1
        return eslesen


def yan_hak_ozeti(
    session: Session,
    baslangic: datetime | None = None,
    bitis: datetime | None = None,
) -> list[dict]:
    sonuc = []
    for cuzdan in session.scalars(select(YanHakCuzdani).order_by(YanHakCuzdani.ad)):
        sorgu = select(YanHakHareketi).where(YanHakHareketi.cuzdan_id == cuzdan.id)
        if baslangic is not None:
            sorgu = sorgu.where(YanHakHareketi.islem_zamani >= baslangic)
        if bitis is not None:
            sorgu = sorgu.where(YanHakHareketi.islem_zamani < bitis)
        hareketler = list(session.scalars(sorgu.order_by(YanHakHareketi.islem_zamani.desc())))
        satislar = [x for x in hareketler if x.tur == "SATIS"]
        yuklemeler = [x for x in hareketler if x.tur == "YUKLEME"]
        sonuc.append(
            {
                "ad": cuzdan.ad,
                "referans_sonu": cuzdan.referans_sonu,
                "bakiye": cuzdan.bakiye,
                "bakiye_tarihi": cuzdan.bakiye_tarihi,
                "ilk_hareket": hareketler[-1].islem_zamani if hareketler else None,
                "son_hareket": hareketler[0].islem_zamani if hareketler else None,
                "satis_toplami": sum((x.tutar for x in satislar), Decimal("0")),
                "yukleme_toplami": sum((x.tutar for x in yuklemeler), Decimal("0")),
                "satis_sayisi": len(satislar),
                "yukleme_sayisi": len(yuklemeler),
                "eslesen_gider_sayisi": sum(x.eslesen_islem_id is not None for x in satislar),
            }
        )
    return sonuc
