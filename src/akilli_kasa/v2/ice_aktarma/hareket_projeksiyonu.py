"""Canonical hareket projeksiyonu (gecis plani G5 ikinci asama).

Kaynak kayitlardan `islem`, `islem_ayagi` ve `islem_kaynagi` turetir.

Baglayici kurallar (karar K-05):

- `islem` TUTAR TASIMAZ; tutar yalniz `islem_ayagi` uzerindedir.
- `islem_ayagi.tutar` HER ZAMAN POZITIFTIR; ekonomik yon `yon` kolonunda.
- Her `islem` en az bir `islem_kaynagi` tasir: kanitsiz finansal kayit
  URETILEMEZ (karar K-04, kontrol G7.6).
- Finans disi belgeden canonical islem URETILMEZ; bu ayrica veritabani
  tetikleyicisiyle de engellenir.

Transfer tespiti bu asamada YAPILMAZ. Bir hareketin transfer olup
olmadigi tek belgeye bakarak bilinemez; karsi ayagin baska bir belgede
bulunmasi gerekir. Bu, mutabakat motorunun isidir (Faz E devami) ve o
zamana kadar hareketler tek ayakli kalir.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from akilli_kasa.v2 import metadata as _metadata  # noqa: F401
from akilli_kasa.v2.hareket import Islem, IslemAyagi, IslemKaynagi
from akilli_kasa.v2.ice_aktarma.projeksiyon_ortak import guncel_isleme_secimi
from akilli_kasa.v2.ice_aktarma.urun_projeksiyonu import dosya_urun_haritasi
from akilli_kasa.v2.kaynak import (
    FINANSAL_OLMAYAN_POLITIKALAR,
    BelgeSiniflandirma,
    KaynakIsleme,
    KaynakKayit,
)

#: Canonical islem ureten kaynak kayit turleri.
HAREKET_KAYIT_TURLERI: frozenset[str] = frozenset({"HESAP_HAREKETI", "KART_EKSTRESI_SATIRI"})

#: Kaynak satir turu -> canonical olay turu.
#:
#: **Hicbir deger TRANSFER olamaz.** Bir kart odemesi gercekte bir
#: transferdir, ama transferin iki ayagi vardir ve karsi ayak BASKA bir
#: belgededir (odemenin cikti hesap ekstresi). Tek belgeden uretilen
#: islem tek ayaklidir; TRANSFER olarak etiketlenirse invariant I-C2'yi
#: (transferin hem '+' hem '-' ayagi olmali) dogrudan ihlal eder.
#:
#: Bu yuzden odeme satiri burada tek yonlu bir GELIR/HARCAMA olarak
#: kalir; TRANSFER'e yukseltme, karsi ayagi bulan mutabakat motorunun
#: isidir ve iki ayak birlestirildiginde yapilir.
SATIR_TURU_OLAY: dict[str, str] = {
    "HARCAMA": "HARCAMA",
    "IADE": "IADE",
    "FAIZ": "FAIZ",
    "UCRET": "UCRET",
    "VERGI": "VERGI",
}

#: Snapshot politikalari; bunlar canonical islem URETMEZ (kural V-S2).
#:
#: Bir ekran goruntusu ANLIK DURUM bildirir, hareket bildirmez: ayni
#: bakiye ertesi gun tekrar goruntulenirse iki hareket degil ayni
#: durumun iki gozlemi vardir.
SNAPSHOT_POLITIKALARI: frozenset[str] = frozenset({"SNAPSHOT_ONLY", "RECONCILIATION_SNAPSHOT_ONLY"})

#: Canonical islem uretemeyen butun politikalar.
#:
#: Finans disi olanlar SEMADAKI TANIMDAN alinir; burada yeniden
#: yazilirsa iki liste sessizce ayrisir.
ISLEM_URETMEYEN_POLITIKALAR: frozenset[str] = (
    frozenset(FINANSAL_OLMAYAN_POLITIKALAR) | SNAPSHOT_POLITIKALARI
)


@dataclass(frozen=True, slots=True)
class HareketProjeksiyonRaporu:
    """Hareket projeksiyonu sonucu. MASKELIDIR."""

    uretilen: dict[str, int] = field(default_factory=dict)
    zaten_var: int = 0
    urunsuz_kayit: int = 0
    tutarsiz_kayit: int = 0
    iptal_edilen: int = 0

    def toplam_uretilen(self) -> int:
        return sum(self.uretilen.values())


@dataclass(slots=True)
class HareketProjeksiyonu:
    """Kaynak kayitlardan canonical hareket turetir."""

    sistem_kullanici_id: int

    @staticmethod
    def _yon(alanlar: dict[str, object], tutar: Decimal) -> str:
        """Ekonomik yonu belirle.

        Yon parser'in urettigi kanittan gelir; tutarin isaretinden
        TURETILMEZ (karar K-05: ham isaret kanittir, yon ayri alandir).
        """

        ham_yon = alanlar.get("yon")
        if ham_yon in {"+", "-"}:
            return str(ham_yon)
        # Kanit yoksa hareket cikis kabul edilir; bu VARSAYIMDIR ve
        # ham_alanlar'da isaretlenir.
        return "-" if tutar >= 0 else "+"

    @staticmethod
    def _olay_turu(alanlar: dict[str, object], kayit_turu: str) -> str:
        satir_turu = str(alanlar.get("satir_turu", ""))
        if satir_turu in SATIR_TURU_OLAY:
            return SATIR_TURU_OLAY[satir_turu]
        # Kalan durumlarda (kart odemesi dahil) yon gelir/gider
        # ayrimini verir. Kart odemesi TRANSFER'e yukseltilmez;
        # gerekcesi `SATIR_TURU_OLAY` aciklamasindadir.
        del kayit_turu
        return "GELIR" if alanlar.get("yon") == "+" else "HARCAMA"

    def _eskimisleri_iptal_et(self, session: Session) -> int:
        """Eskimis parser surumunden turemis islemleri IPTAL et.

        Bir parser hatasi duzeltildiginde yeni bir `kaynak_isleme`
        acilir; eski isleme ve satirlari APPEND_ONLY oldugu icin
        yerinde kalir. Ama o eski satirlardan zaten CANONICAL ISLEM
        turetilmis olabilir ve o islemler yanlis tutar ya da yanlis
        yon tasir. Hicbir sey yapilmazsa veritabaninda ayni harcama
        iki kez, biri hatali degerle durur.

        Silmek dogru cozum degildir: `islem_ayagi` IMMUTABLE'dir ve
        gecmis kanit yok edilemez. Dogru cozum durum gecisidir; `islem`
        DURUM_GECISLI oldugu icin IPTAL'e alinabilir ve boylece
        canonical akistan cikar, izi kalir.
        """

        eskimis = (
            select(Islem.id)
            .join(IslemKaynagi, IslemKaynagi.islem_id == Islem.id)
            .join(KaynakKayit, KaynakKayit.id == IslemKaynagi.kaynak_kayit_id)
            .where(
                KaynakKayit.kaynak_isleme_id.not_in(guncel_isleme_secimi()),
                Islem.durum != "IPTAL",
            )
        )
        idler = [kimlik for (kimlik,) in session.execute(eskimis).all()]
        if not idler:
            return 0
        session.execute(update(Islem).where(Islem.id.in_(idler)).values(durum="IPTAL"))
        session.flush()
        return len(idler)

    def projele(self, session: Session) -> HareketProjeksiyonRaporu:
        """Kaynak kayitlardan hareket turet. Commit ETMEZ."""

        iptal_edilen = self._eskimisleri_iptal_et(session)
        urun_haritasi = dosya_urun_haritasi(session)

        satirlar = session.execute(
            select(KaynakKayit, KaynakIsleme.kaynak_dosya_id, BelgeSiniflandirma)
            .join(KaynakIsleme, KaynakIsleme.id == KaynakKayit.kaynak_isleme_id)
            .join(
                BelgeSiniflandirma,
                BelgeSiniflandirma.id == KaynakKayit.belge_siniflandirma_id,
            )
            .where(
                KaynakKayit.kayit_turu.in_(HAREKET_KAYIT_TURLERI),
                KaynakIsleme.id.in_(guncel_isleme_secimi()),
            )
            .order_by(KaynakKayit.id)
        ).all()

        uretilen = {"islem": 0, "islem_ayagi": 0, "islem_kaynagi": 0}
        zaten_var = 0
        urunsuz = 0
        tutarsiz = 0

        mevcut_kaynaklar = {
            kaynak_kayit_id
            for (kaynak_kayit_id,) in session.execute(
                select(IslemKaynagi.kaynak_kayit_id).where(
                    IslemKaynagi.kaynak_kayit_id.is_not(None)
                )
            ).all()
        }

        for kayit, dosya_id, siniflandirma in satirlar:
            if kayit.id in mevcut_kaynaklar:
                zaten_var += 1
                continue

            politika = siniflandirma.ice_aktarma_politikasi
            if politika in ISLEM_URETMEYEN_POLITIKALAR:
                # Kural V-S2 ve import sozlesmesi 2.2.
                continue

            if kayit.tutar is None or kayit.para_birimi is None or kayit.tutar == 0:
                # Tutarsiz ya da SIFIR tutarli satir canonical islem
                # uretmez. Sema sifir tutarli ayagi zaten reddeder
                # (`ck_islem_ayagi_tutar_pozitif`); burada sessizce
                # gecilmez, sayilir ve raporlanir.
                tutarsiz += 1
                continue

            urun_id = urun_haritasi.get(dosya_id)
            if urun_id is None:
                urunsuz += 1
                continue

            alanlar: dict[str, object] = kayit.ham_alanlar or {}
            islem = Islem(
                olay_tarihi=kayit.islem_tarihi,
                olay_zamani=kayit.islem_zamani,
                olay_turu=self._olay_turu(alanlar, kayit.kayit_turu),
                durum="TASLAK",
                kaynak_niteligi=(
                    "GECICI_DONEM_ICI" if politika == "PENDING_ACTIVITY_SOURCE" else "KESIN"
                ),
                aciklama=kayit.aciklama,
                olusturan_kullanici_id=self.sistem_kullanici_id,
            )
            session.add(islem)
            session.flush()
            uretilen["islem"] += 1

            session.add(
                IslemAyagi(
                    islem_id=islem.id,
                    finansal_urun_id=urun_id,
                    yon=self._yon(alanlar, kayit.tutar),
                    tutar=abs(kayit.tutar),
                    para_birimi=kayit.para_birimi,
                    olusturan_kullanici_id=self.sistem_kullanici_id,
                )
            )
            uretilen["islem_ayagi"] += 1

            # Karar K-04 - Kanitsiz finansal kayit URETILEMEZ.
            session.add(
                IslemKaynagi(
                    islem_id=islem.id,
                    kaynak_kayit_id=kayit.id,
                    kanit_turu="KAYNAK_KAYIT",
                    olusturan_kullanici_id=self.sistem_kullanici_id,
                )
            )
            uretilen["islem_kaynagi"] += 1
            session.flush()

        return HareketProjeksiyonRaporu(
            uretilen=uretilen,
            iptal_edilen=iptal_edilen,
            zaten_var=zaten_var,
            urunsuz_kayit=urunsuz,
            tutarsiz_kayit=tutarsiz,
        )


def hareket_sayaclari(session: Session) -> dict[str, int]:
    """Hareket tablolarinin satir sayaclarini dondur."""

    return {
        "islem": session.scalar(select(func.count()).select_from(Islem)) or 0,
        "islem_ayagi": session.scalar(select(func.count()).select_from(IslemAyagi)) or 0,
        "islem_kaynagi": session.scalar(select(func.count()).select_from(IslemKaynagi)) or 0,
    }
