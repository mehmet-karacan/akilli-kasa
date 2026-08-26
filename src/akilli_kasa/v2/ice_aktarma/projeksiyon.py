"""Kaynak kanitindan domain projeksiyonu (gecis plani G5 ikinci asama).

Kanit zinciri once yazilir, domain sonra turetilir. Boylece her finansal
sonuc bir `kaynak_kayit` satirina baglanabilir (karar K-04) ve G7.6
kanitsiz kayit kontrolu anlamli olur.

Baglayici kurallar:

- Projeksiyon YALNIZ yazilmis kanittan turer; belgeye tekrar bakmaz.
- Idempotenttir: ayni kanit ikinci kez projelendiginde yeni domain
  satiri URETMEZ.
- Commit ETMEZ; islem sinirini cagiran yonetir (kural O-05).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.v2 import metadata as _metadata  # noqa: F401
from akilli_kasa.v2.kaynak import BelgeSiniflandirma, KaynakIsleme, KaynakKayit
from akilli_kasa.v2.kimlik import Kisi
from akilli_kasa.v2.kurum_urun import Kurum
from akilli_kasa.v2.personel import (
    BordroKalemi,
    BordroKaydi,
    Istihdam,
    Personel,
)

#: Bordro kalemlerinin tasiyicisi olan kaynak kayit turu.
BORDRO_KAYIT_TURU = "BORDRO_KALEMI"

#: Kanit tasimayan projeksiyon YAPILMAZ; bu tur bilinmiyorsa atlanir.
DESTEKLENEN_TURLER = frozenset({BORDRO_KAYIT_TURU})


@dataclass(frozen=True, slots=True)
class ProjeksiyonRaporu:
    """Projeksiyon sonucu. MASKELIDIR."""

    uretilen: dict[str, int] = field(default_factory=dict)
    atlanan_kayit: int = 0
    zaten_var_donem: int = 0
    #: Belgenin toplam satiri guvenilir okunamadigi icin projelenmeyen
    #: donem sayisi. Bu bir HATA DEGIL, acikca raporlanan bir sinirdir.
    toplam_okunamayan_donem: int = 0

    def toplam_uretilen(self) -> int:
        return sum(self.uretilen.values())


@dataclass(slots=True)
class BordroProjeksiyonu:
    """Bordro kanitlarindan `bordro_kaydi` ve `bordro_kalemi` turetir.

    Kisi, personel ve istihdam kayitlari ilk projeksiyon sirasinda
    olusturulur. **Kisi cozumlemesi otomatik ad benzerligiyle
    YAPILMAZ**; bordro belgeleri tek bir istihdam baglamina aittir ve
    baglam kurumdan gelir (dogrulama V-P1).

    TOPLAM TUTARLAR UYDURULMAZ
    --------------------------
    `bordro_kaydi.brut_kazanc` ve `net_odenen` belgenin BILDIRDIGI
    degerlerdir. Bunlari kalem toplamindan TURETMEK caziptir fakat
    yanlistir:

    - Bordro govdesinde matrah, tesvik ve isveren maliyeti kalemleri de
      bulunur; bunlar ne kazanctir ne kesinti.
    - "Aylik Net Ucret" gibi REFERANS degerler kalem gibi gorunur ve
      toplama katilirsa cift sayilir.
    - Kalem siniflandirmasi kolon konumundan turetiliyor ve dogru
      calisiyor, fakat NET MAAS bir siniflandirma sonucu degil, belgenin
      acikca yazdigi bir sayidir.

    Belgenin toplam satiri su anda GUVENILIR OKUNAMIYOR (Faz D acik
    maddesi: toplam satirinda ondaligi bolunmus sayi tokenleri var).
    Bu yuzden `bordro_kaydi` URETILMEZ ve durum raporlanir. Kalemler
    kaynak kanidi olarak zaten yazilmis durumdadir ve kaybolmaz.

    Uydurma net maas uretmek, karantina sinyalini degersizlestirmekten
    daha kotudur: yanlis sayi rapora girer ve dogru gorunur.
    """

    sistem_kullanici_id: int
    #: Bordro belgelerinin ait oldugu kurum kodu.
    kurum_kodu: str = "ISVEREN"
    #: Bordro sahibi kisinin gosterim adi. Gercek ad P2'dir ve
    #: projeksiyon asamasinda kanittan TURETILMEZ; operator saglar.
    kisi_gorunen_ad: str = "Bordro Sahibi"

    def _kurumu_al(self, session: Session) -> Kurum:
        kurum = session.scalar(select(Kurum).where(Kurum.kurum_kodu == self.kurum_kodu))
        if kurum is not None:
            return kurum
        kurum = Kurum(
            kurum_kodu=self.kurum_kodu,
            kurum_turu="ISVEREN",
            durum="AKTIF",
            kisa_ad=self.kurum_kodu.title(),
            olusturan_kullanici_id=self.sistem_kullanici_id,
        )
        session.add(kurum)
        session.flush()
        return kurum

    def _istihdami_al(self, session: Session, kurum: Kurum) -> Istihdam:
        istihdam = session.scalar(select(Istihdam).where(Istihdam.kurum_id == kurum.id).limit(1))
        if istihdam is not None:
            return istihdam

        kisi = session.scalar(select(Kisi).limit(1))
        if kisi is None:
            kisi = Kisi(
                ad=self.kisi_gorunen_ad,
                soyad="-",
                olusturan_kullanici_id=self.sistem_kullanici_id,
            )
            session.add(kisi)
            session.flush()

        personel = session.scalar(select(Personel).where(Personel.kisi_id == kisi.id))
        if personel is None:
            personel = Personel(kisi_id=kisi.id, olusturan_kullanici_id=self.sistem_kullanici_id)
            session.add(personel)
            session.flush()

        istihdam = Istihdam(
            personel_id=personel.id,
            kurum_id=kurum.id,
            durum="AKTIF",
            baslangic_tarihi=date(1900, 1, 1),
            olusturan_kullanici_id=self.sistem_kullanici_id,
        )
        session.add(istihdam)
        session.flush()
        return istihdam

    def _donem_kayitlari(self, session: Session) -> dict[tuple[int, int], list[KaynakKayit]]:
        """Bordro kaynak kayitlarini doneme gore grupla."""

        kayitlar = session.scalars(
            select(KaynakKayit)
            .join(KaynakIsleme, KaynakIsleme.id == KaynakKayit.kaynak_isleme_id)
            .where(
                KaynakKayit.kayit_turu == BORDRO_KAYIT_TURU,
                KaynakIsleme.durum == "TAMAMLANDI",
            )
            .order_by(KaynakKayit.kaynak_isleme_id, KaynakKayit.sira_no)
        ).all()

        gruplar: dict[tuple[int, int], list[KaynakKayit]] = {}
        for kayit in kayitlar:
            alanlar: dict[str, Any] = kayit.ham_alanlar or {}
            yil, ay = alanlar.get("donem_yili"), alanlar.get("donem_ayi")
            if yil is None or ay is None:
                continue
            gruplar.setdefault((int(yil), int(ay)), []).append(kayit)
        return gruplar

    @staticmethod
    def _belgeden_toplamlar(
        kayitlar: list[KaynakKayit],
    ) -> tuple[Decimal, Decimal] | None:
        """Belgenin BILDIRDIGI brut ve net tutari dondur.

        Toplam kalem toplamindan TURETILMEZ; belgede yazili degerler
        aranir. Bulunamazsa `None` doner ve donem projelenmez.
        """

        for kayit in kayitlar:
            alanlar = kayit.ham_alanlar or {}
            brut_ham = alanlar.get("kazanc_toplami")
            net_ham = alanlar.get("toplam_odenen")
            if brut_ham and net_ham:
                return Decimal(str(brut_ham)), Decimal(str(net_ham))
        return None

    def _kaynak_dosyasi(self, session: Session, kayit: KaynakKayit) -> int:
        isleme = session.get(KaynakIsleme, kayit.kaynak_isleme_id)
        if isleme is None:  # pragma: no cover - FK garanti eder
            raise RuntimeError("Kaynak isleme bulunamadi")
        return isleme.kaynak_dosya_id

    def projele(self, session: Session) -> ProjeksiyonRaporu:
        """Bordro kanitlarini domaine yansit. Commit ETMEZ."""

        kurum = self._kurumu_al(session)
        istihdam = self._istihdami_al(session, kurum)

        uretilen: dict[str, int] = {"bordro_kaydi": 0, "bordro_kalemi": 0}
        zaten_var = 0
        atlanan = 0
        toplam_okunamayan = 0

        for (yil, ay), kayitlar in sorted(self._donem_kayitlari(session).items()):
            mevcut = session.scalar(
                select(BordroKaydi).where(
                    BordroKaydi.istihdam_id == istihdam.id,
                    BordroKaydi.donem_yili == yil,
                    BordroKaydi.donem_ayi == ay,
                )
            )
            if mevcut is not None:
                # Idempotency: ayni donem ikinci kez projelenmez.
                zaten_var += 1
                continue

            toplamlar = self._belgeden_toplamlar(kayitlar)
            if toplamlar is None:
                # Belge toplami guvenilir okunamadi. UYDURULMAZ.
                toplam_okunamayan += 1
                atlanan += len(kayitlar)
                continue

            brut, net = toplamlar
            bordro = BordroKaydi(
                istihdam_id=istihdam.id,
                kaynak_dosya_id=self._kaynak_dosyasi(session, kayitlar[0]),
                donem_yili=yil,
                donem_ayi=ay,
                brut_kazanc=brut,
                net_odenen=net,
                para_birimi="TRY",
                olusturan_kullanici_id=self.sistem_kullanici_id,
            )
            session.add(bordro)
            session.flush()
            uretilen["bordro_kaydi"] += 1

            for sira, kayit in enumerate(kayitlar, start=1):
                alanlar = kayit.ham_alanlar or {}
                session.add(
                    BordroKalemi(
                        bordro_kaydi_id=bordro.id,
                        kaynak_kayit_id=kayit.id,
                        sira_no=sira,
                        kalem_turu=str(alanlar.get("kalem_turu", "BILGI")),
                        kalem_adi=str(alanlar.get("kalem_adi", "kalem"))[:150],
                        tutar=kayit.tutar or Decimal("0"),
                        para_birimi=kayit.para_birimi or "TRY",
                        olusturan_kullanici_id=self.sistem_kullanici_id,
                    )
                )
                uretilen["bordro_kalemi"] += 1
            session.flush()

        return ProjeksiyonRaporu(
            uretilen=uretilen,
            atlanan_kayit=atlanan,
            zaten_var_donem=zaten_var,
            toplam_okunamayan_donem=toplam_okunamayan,
        )


def domain_sayaclari(session: Session) -> dict[str, int]:
    """Domain satir sayaclarini dondur (G5/G6 kabul kaniti)."""

    return {
        "kisi": session.scalar(select(func.count()).select_from(Kisi)) or 0,
        "personel": session.scalar(select(func.count()).select_from(Personel)) or 0,
        "istihdam": session.scalar(select(func.count()).select_from(Istihdam)) or 0,
        "bordro_kaydi": session.scalar(select(func.count()).select_from(BordroKaydi)) or 0,
        "bordro_kalemi": session.scalar(select(func.count()).select_from(BordroKalemi)) or 0,
    }


def siniflandirma_politikasi(session: Session, kayit: KaynakKayit) -> str | None:
    """Bir kaynak kaydinin ice aktarma politikasini dondur."""

    siniflandirma = session.get(BelgeSiniflandirma, kayit.belge_siniflandirma_id)
    return siniflandirma.ice_aktarma_politikasi if siniflandirma else None


def son_projeksiyon_zamani() -> datetime:
    return datetime.now(UTC)
