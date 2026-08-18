from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

from rapidfuzz.fuzz import token_set_ratio
from sqlalchemy import select
from sqlalchemy.orm import Session

from akilli_kasa.domain.canonical import kaynaktan_islem_olustur
from akilli_kasa.domain.models import Hesap, Islem, IslemKaynagi, KaynakKayit
from akilli_kasa.kategorilendirme.service import kategori_karari
from akilli_kasa.normalizasyon import metin_normalize


@dataclass(frozen=True)
class OnaySonucu:
    olusturulan: int = 0
    eslestirilen: int = 0
    atlanan: int = 0


class KaynakTopluOnayServisi:
    def __init__(self, session: Session) -> None:
        self.session = session

    def onayla(self, en_fazla_kayit_id: int) -> OnaySonucu:
        bagli = select(IslemKaynagi.kaynak_kayit_id)
        kayitlar = list(
            self.session.scalars(
                select(KaynakKayit)
                .where(
                    KaynakKayit.id <= en_fazla_kayit_id,
                    KaynakKayit.tutar > 0,
                    KaynakKayit.id.not_in(bagli),
                )
                .order_by(self._onay_onceligi(), KaynakKayit.islem_zamani, KaynakKayit.id)
            )
        )
        kanitli_kart_hesaplari = self._kanitli_kart_hesaplari(kayitlar)
        hesaplar = self._hesaplar(kayitlar)
        olusturulan = eslestirilen = atlanan = 0
        try:
            for kaynak in kayitlar:
                if kaynak.islem_zamani is None or not kaynak.tutar or kaynak.tutar <= 0:
                    atlanan += 1
                    continue
                tur = self._tur(kaynak)
                mevcut = self._eslesen_islem(kaynak, tur)
                if mevcut:
                    self._kaynak_bagla(mevcut, kaynak)
                    self._kart_kanitini_ekle(kanitli_kart_hesaplari, kaynak, mevcut, tur)
                    eslestirilen += 1
                    continue
                kaynak_hesap_id, hedef_hesap_id = self._hesap_yonu(
                    kaynak, tur, hesaplar, kanitli_kart_hesaplari
                )
                kaynaktan_islem_olustur(
                    self.session,
                    kaynak,
                    tur,
                    kaynak.islem_zamani,
                    kaynak_hesap_id=kaynak_hesap_id,
                    hedef_hesap_id=hedef_hesap_id,
                    commit=False,
                )
                self.session.flush()
                olusturulan += 1
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        return OnaySonucu(olusturulan, eslestirilen, atlanan)

    @staticmethod
    def _onay_onceligi():
        from sqlalchemy import case

        return case((KaynakKayit.kayit_turu.like("KART_%"), 0), else_=1)

    def _hesaplar(self, kayitlar: list[KaynakKayit]) -> dict[str, Hesap]:
        isbankasi = self._hesap("İş Bankası vadesiz hesap", "banka")
        halkbank = self._hesap("Halkbank vadesiz hesap", "banka")
        halkbank_hesaplari = {}
        for hesap_sonu in {
            x.ham_veri.get("hesap_sonu") for x in kayitlar if x.ham_veri.get("banka") == "halkbank"
        } - {None, "bilinmiyor"}:
            halkbank_hesaplari[hesap_sonu] = self._hesap(
                f"Halkbank vadesiz hesap •••• {hesap_sonu}", "banka"
            )
        diger_banka = self._hesap("Dış transfer karşı hesabı", "gecis")
        kartlar = {
            x.ad.rsplit(" ", 1)[-1]: x
            for x in self.session.scalars(select(Hesap).where(Hesap.tur == "kredi_karti"))
        }
        for kart_sonu in {x.ham_veri.get("kart_sonu") for x in kayitlar} - {None}:
            if kart_sonu not in kartlar:
                kartlar[kart_sonu] = self._hesap(
                    f"Tanımsız kart karşı hesabı •••• {kart_sonu}", "gecis"
                )
        self.session.flush()
        return {
            "banka:isbankasi": isbankasi,
            "banka:halkbank": halkbank,
            "diger_banka": diger_banka,
            **{f"kart:{son}": hesap for son, hesap in kartlar.items()},
            **{f"banka:halkbank:{son}": hesap for son, hesap in halkbank_hesaplari.items()},
        }

    def _hesap(self, ad: str, tur: str) -> Hesap:
        hesap = self.session.scalar(select(Hesap).where(Hesap.ad == ad))
        if hesap is None:
            hesap = Hesap(ad=ad, tur=tur)
            self.session.add(hesap)
            self.session.flush()
        return hesap

    @staticmethod
    def _tur(kaynak: KaynakKayit) -> str:
        aciklama = metin_normalize(kaynak.aciklama or "")
        if kaynak.kayit_turu == "KART_ALACAK_HAREKETI" and any(
            kalip in aciklama for kalip in ("hesaptan aktarim", "hesaptanaktarim")
        ):
            return "TRANSFER"
        if kaynak.kayit_turu == "KART_ODEMESI":
            return "TRANSFER"
        if kaynak.kayit_turu in {"KART_IADESI", "KART_ALACAK_HAREKETI"}:
            return "IADE"
        if kaynak.kayit_turu == "KART_HARCAMASI":
            return "GIDER"
        temel = "GELIR" if kaynak.ham_veri.get("yon") == "GELIR" else "GIDER"
        return kategori_karari(kaynak.aciklama or "", temel).tur

    @staticmethod
    def _hesap_yonu(
        kaynak: KaynakKayit,
        tur: str,
        hesaplar: dict[str, Hesap],
        kanitli_kart_hesaplari: dict[int, Hesap] | None = None,
    ) -> tuple[int | None, int | None]:
        kart_sonu = kaynak.ham_veri.get("kart_sonu")
        kart = hesaplar.get(f"kart:{kart_sonu}") or (kanitli_kart_hesaplari or {}).get(
            kaynak.kaynak_dosya_id
        )
        banka_adi = kaynak.ham_veri.get("banka", "isbankasi")
        hesap_sonu = kaynak.ham_veri.get("hesap_sonu")
        banka = hesaplar.get(
            f"banka:{banka_adi}:{hesap_sonu}",
            hesaplar.get(f"banka:{banka_adi}", hesaplar["banka:isbankasi"]),
        )
        if tur == "TRANSFER":
            if kart:
                return banka.id, kart.id
            if kaynak.ham_veri.get("yon") == "GELIR":
                return hesaplar["diger_banka"].id, banka.id
            return banka.id, hesaplar["diger_banka"].id
        hesap = kart or banka
        return (None, hesap.id) if tur in {"GELIR", "IADE"} else (hesap.id, None)

    def _kanitli_kart_hesaplari(self, kayitlar: list[KaynakKayit]) -> dict[int, Hesap]:
        adaylar: dict[int, set[int]] = {}
        for kaynak in kayitlar:
            if not kaynak.kayit_turu.startswith("KART_") or kaynak.ham_veri.get("kart_sonu"):
                continue
            tur = self._tur(kaynak)
            mevcut = self._eslesen_islem(kaynak, tur)
            if mevcut is None:
                continue
            hesap_id = mevcut.hedef_hesap_id if tur == "IADE" else mevcut.kaynak_hesap_id
            if hesap_id is None:
                continue
            hesap = self.session.get(Hesap, hesap_id)
            if hesap is not None and hesap.tur == "kredi_karti":
                adaylar.setdefault(kaynak.kaynak_dosya_id, set()).add(hesap.id)
        kanitli: dict[int, Hesap] = {}
        for kaynak_dosya_id, hesap_idleri in adaylar.items():
            if len(hesap_idleri) != 1:
                continue
            hesap = self.session.get(Hesap, next(iter(hesap_idleri)))
            if hesap is not None:
                kanitli[kaynak_dosya_id] = hesap
        return kanitli

    def _kart_kanitini_ekle(
        self,
        kanitli: dict[int, Hesap],
        kaynak: KaynakKayit,
        islem: Islem,
        tur: str,
    ) -> None:
        if not kaynak.kayit_turu.startswith("KART_") or kaynak.ham_veri.get("kart_sonu"):
            return
        hesap_id = islem.hedef_hesap_id if tur == "IADE" else islem.kaynak_hesap_id
        hesap = self.session.get(Hesap, hesap_id) if hesap_id is not None else None
        if hesap is None or hesap.tur != "kredi_karti":
            return
        mevcut = kanitli.get(kaynak.kaynak_dosya_id)
        if mevcut is None or mevcut.id == hesap.id:
            kanitli[kaynak.kaynak_dosya_id] = hesap

    def _eslesen_islem(self, kaynak: KaynakKayit, tur: str) -> Islem | None:
        baslangic = kaynak.islem_zamani - timedelta(days=3)
        bitis = kaynak.islem_zamani + timedelta(days=3)
        adaylar = list(
            self.session.scalars(
                select(Islem).where(
                    Islem.tur == tur,
                    Islem.tutar == kaynak.tutar,
                    Islem.islem_zamani >= baslangic,
                    Islem.islem_zamani <= bitis,
                )
            )
        )
        puanli = []
        kaynak_metin = metin_normalize(kaynak.aciklama or "")
        for islem in adaylar:
            dosyalar = set(
                self.session.scalars(
                    select(KaynakKayit.kaynak_dosya_id)
                    .join(IslemKaynagi, IslemKaynagi.kaynak_kayit_id == KaynakKayit.id)
                    .where(IslemKaynagi.islem_id == islem.id)
                )
            )
            if kaynak.kaynak_dosya_id in dosyalar:
                continue
            oran = Decimal(str(token_set_ratio(kaynak_metin, metin_normalize(islem.aciklama))))
            gun = abs((kaynak.islem_zamani.date() - islem.islem_zamani.date()).days)
            if oran >= Decimal("55") or (gun == 0 and oran >= Decimal("35")):
                puanli.append((oran - Decimal(gun * 5), islem))
        puanli.sort(key=lambda x: (x[0], x[1].id), reverse=True)
        if not puanli or (len(puanli) > 1 and puanli[0][0] == puanli[1][0]):
            return None
        return puanli[0][1]

    def _kaynak_bagla(self, islem: Islem, kaynak: KaynakKayit) -> None:
        self.session.add(
            IslemKaynagi(
                islem_id=islem.id,
                kaynak_kayit_id=kaynak.id,
                bag_turu="OTOMATIK_MUTABAKAT",
                guven_skoru=Decimal("100"),
                birincil_mi=False,
            )
        )
        self.session.flush()
