from datetime import datetime
from decimal import Decimal

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from akilli_kasa.domain.models import Islem, IslemKaynagi, KaynakKayit, MutabakatAdayi
from akilli_kasa.mutabakat.skor import AdayKayit, skorla


class MutabakatServisi:
    def __init__(self, session: Session) -> None:
        self.session = session

    def aday_olustur(self, sol: KaynakKayit, sag: KaynakKayit) -> MutabakatAdayi | None:
        a, b = sorted((sol, sag), key=lambda x: x.id)
        mevcut = self.session.scalar(
            select(MutabakatAdayi).where(
                MutabakatAdayi.sol_kaynak_kayit_id == a.id,
                MutabakatAdayi.sag_kaynak_kayit_id == b.id,
            )
        )
        if mevcut:
            return mevcut
        sonuc = skorla(
            AdayKayit(a.id, a.tutar, a.islem_zamani, a.aciklama or "", str(a.kaynak_dosya_id)),
            AdayKayit(b.id, b.tutar, b.islem_zamani, b.aciklama or "", str(b.kaynak_dosya_id)),
        )
        if sonuc["toplam_skor"] < 50:
            return None
        aday = MutabakatAdayi(
            sol_kaynak_kayit_id=a.id,
            sag_kaynak_kayit_id=b.id,
            tutar_skoru=Decimal(str(sonuc["tutar_skoru"])),
            tarih_skoru=Decimal(str(sonuc["tarih_skoru"])),
            metin_skoru=Decimal(str(sonuc["metin_skoru"])),
            baglam_skoru=Decimal(str(sonuc["baglam_skoru"])),
            toplam_skor=Decimal(str(sonuc["toplam_skor"])),
            aciklama=sonuc["nedenler"],
            durum="ADAY",
        )
        self.session.add(aday)
        self.session.commit()
        return aday

    def reddet(self, aday: MutabakatAdayi, notu: str | None = None) -> None:
        aday.durum = "REDDEDILDI"
        aday.karar_zamani = datetime.now().astimezone()
        aday.karar_notu = notu
        self.session.commit()

    def onayla(self, aday: MutabakatAdayi) -> Islem:
        kayitlar = list(
            self.session.scalars(
                select(KaynakKayit).where(
                    or_(
                        KaynakKayit.id == aday.sol_kaynak_kayit_id,
                        KaynakKayit.id == aday.sag_kaynak_kayit_id,
                    )
                )
            )
        )
        if len(kayitlar) != 2:
            raise ValueError("Mutabakat kaynaklari bulunamadi")
        islem = Islem(
            tur="GIDER",
            islem_zamani=min(k.islem_zamani for k in kayitlar),
            tutar=kayitlar[0].tutar,
            para_birimi=kayitlar[0].para_birimi,
            aciklama=kayitlar[0].aciklama or "Mutabakat",
        )
        self.session.add(islem)
        self.session.flush()
        self.session.add_all(
            [
                IslemKaynagi(
                    islem_id=islem.id,
                    kaynak_kayit_id=k.id,
                    bag_turu="MUTABAKAT",
                    guven_skoru=aday.toplam_skor,
                    birincil_mi=i == 0,
                )
                for i, k in enumerate(kayitlar)
            ]
        )
        aday.durum = "ONAYLANDI"
        aday.karar_zamani = datetime.now().astimezone()
        self.session.commit()
        return islem
