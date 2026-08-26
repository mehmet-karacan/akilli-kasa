"""Kisi borcu projeksiyonu (gecis plani G5 altinci asama).

**Kisi cozumlemesi MANUEL ONAY KAPISIDIR** (dogrulama V-B2) ve burada
kapinin arkasinda yalnizca kart hamili degil, BASKA BIR INSANIN kimligi
ve borcun YONU vardir. "Kim kime borclu" yanlis kurulursa iki kisinin
mali gecmisi ters cevrilir; bu, ad benzerligiyle otomatik kurulacak bir
sey degildir.

Kaynak kanit `KISI_BORC_OLAYI` satirlaridir ve her biri zaten
`kisi_eslestirmesi_onay_bekliyor` isaretini tasir. Bu modul o isareti
kaldirmaz; kullanici karar verene kadar iliski URETILMEZ.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.v2 import metadata as _metadata  # noqa: F401
from akilli_kasa.v2.ice_aktarma.projeksiyon_ortak import guncel_isleme_secimi
from akilli_kasa.v2.kaynak import BelgeSiniflandirma, KaynakDosya, KaynakIsleme, KaynakKayit
from akilli_kasa.v2.kimlik import DenetimOlayi, Kisi
from akilli_kasa.v2.kisi_borcu import (
    DegerBirimi,
    KisiBorcIliskisi,
    KisiBorcKullandirimi,
)

#: Kisi borcu kaniti ureten belge ailesi.
KISI_BORCU_AILESI = "KISI_BORCU_GORSEL_KANITI"

#: Kanit satirinin kayit turu.
BORC_OLAYI = "KISI_BORC_OLAYI"

#: Denetim olayi turu.
OLAY_BORC_ATANDI = "KISI_BORCU_TARAFLARI_ATANDI"


class BorcAtamaHatasi(RuntimeError):
    """Kisi borcu atamasi yapilamadi."""


@dataclass(frozen=True, slots=True)
class BorcAdayi:
    """Kanittan gorulen, taraflari henuz atanmamis borc.

    `kaynak_gorunen_ad` turetilmis bir etikettir ve gercek dosya adini
    TASIMAZ; karar icin gereken kanit `olay_sayisi` ve tutarlardir.
    """

    kaynak_dosya_id: int
    kaynak_gorunen_ad: str
    olay_sayisi: int
    ilk_olay: date
    son_olay: date
    doviz_birimi: str
    toplam_asil_miktar: Decimal
    toplam_try: Decimal
    atanmis_mi: bool


#: `doviz x kur` ile TRY karsiligi arasinda kabul edilen sapma orani.
#:
#: Belge yuvarlanmis bir toplam gosterebilir; bu bir celiski degil
#: yuvarlamadir.
KUR_TOLERANSI = Decimal("0.01")


def _kur_tutarli(asil: Decimal, kur: Decimal, try_karsiligi: Decimal) -> bool:
    """TRY karsiligi, doviz miktari ile kurun carpimina uyuyor mu?"""

    beklenen = asil * kur
    if beklenen <= 0:
        return False
    return abs(try_karsiligi - beklenen) / beklenen <= KUR_TOLERANSI


def _para(ham: object) -> Decimal | None:
    if ham is None:
        return None
    try:
        return Decimal(str(ham))
    except (InvalidOperation, ValueError):
        return None


def borc_adaylari(session: Session) -> list[BorcAdayi]:
    """Kanittan borc adaylarini cikar. HICBIR SEY YARATMAZ."""

    satirlar = session.execute(
        select(KaynakKayit, KaynakDosya.id, KaynakDosya.gorunen_ad)
        .join(KaynakIsleme, KaynakIsleme.id == KaynakKayit.kaynak_isleme_id)
        .join(KaynakDosya, KaynakDosya.id == KaynakIsleme.kaynak_dosya_id)
        .join(BelgeSiniflandirma, BelgeSiniflandirma.kaynak_isleme_id == KaynakIsleme.id)
        .where(
            BelgeSiniflandirma.belge_ailesi == KISI_BORCU_AILESI,
            KaynakKayit.kayit_turu == BORC_OLAYI,
            KaynakIsleme.id.in_(guncel_isleme_secimi()),
        )
        .order_by(KaynakKayit.id)
    ).all()

    atanmis = {
        dosya_id
        for (dosya_id,) in session.execute(
            select(KisiBorcKullandirimi.kaynak_kayit_id)
            .join(KaynakKayit, KaynakKayit.id == KisiBorcKullandirimi.kaynak_kayit_id)
            .join(KaynakIsleme, KaynakIsleme.id == KaynakKayit.kaynak_isleme_id)
            .with_only_columns(KaynakIsleme.kaynak_dosya_id)
        ).all()
    }

    hane: dict[int, dict[str, object]] = {}
    for kayit, dosya_id, gorunen_ad in satirlar:
        if kayit.islem_tarihi is None:
            continue
        alanlar = kayit.ham_alanlar or {}
        birikim = hane.setdefault(
            dosya_id,
            {
                "ad": gorunen_ad,
                "adet": 0,
                "ilk": kayit.islem_tarihi,
                "son": kayit.islem_tarihi,
                "birim": str(alanlar.get("doviz_birimi") or "TRY"),
                "asil": Decimal("0"),
                "try": Decimal("0"),
            },
        )
        birikim["adet"] = int(birikim["adet"]) + 1  # type: ignore[call-overload]
        ilk = birikim["ilk"]
        son = birikim["son"]
        assert isinstance(ilk, date) and isinstance(son, date)
        birikim["ilk"] = min(ilk, kayit.islem_tarihi)
        birikim["son"] = max(son, kayit.islem_tarihi)
        birikim["asil"] = Decimal(str(birikim["asil"])) + (
            _para(alanlar.get("doviz_miktari")) or Decimal("0")
        )
        birikim["try"] = Decimal(str(birikim["try"])) + (kayit.tutar or Decimal("0"))

    return [
        BorcAdayi(
            kaynak_dosya_id=dosya_id,
            kaynak_gorunen_ad=str(birikim["ad"]),
            olay_sayisi=int(birikim["adet"]),  # type: ignore[call-overload]
            ilk_olay=birikim["ilk"],  # type: ignore[arg-type]
            son_olay=birikim["son"],  # type: ignore[arg-type]
            doviz_birimi=str(birikim["birim"]),
            toplam_asil_miktar=Decimal(str(birikim["asil"])),
            toplam_try=Decimal(str(birikim["try"])),
            atanmis_mi=dosya_id in atanmis,
        )
        for dosya_id, birikim in sorted(hane.items())
    ]


@dataclass(frozen=True, slots=True)
class BorcProjeksiyonRaporu:
    """Kisi borcu projeksiyonu sonucu. MASKELIDIR."""

    uretilen: dict[str, int] = field(default_factory=dict)
    atanmamis_aday: int = 0

    def toplam_uretilen(self) -> int:
        return sum(self.uretilen.values())


@dataclass(slots=True)
class KisiBorcuAtamasi:
    """Kullanici kararini uygular: borcun taraflarini belirler."""

    kullanici_id: int

    def uygula(
        self,
        session: Session,
        *,
        kaynak_dosya_id: int,
        alacakli_kisi_id: int,
        borclu_kisi_id: int,
        deger_birimi_kodu: str,
        aciklama: str | None = None,
    ) -> KisiBorcIliskisi:
        """Iliskiyi kur ve kanit satirlarini kullandirim olarak yaz."""

        if alacakli_kisi_id == borclu_kisi_id:
            raise BorcAtamaHatasi("Alacakli ve borclu ayni kisi olamaz (invariant I-B1).")
        for kisi_id in (alacakli_kisi_id, borclu_kisi_id):
            if session.get(Kisi, kisi_id) is None:
                raise BorcAtamaHatasi("Belirtilen kisi bulunamadi.")

        birim = session.scalar(
            select(DegerBirimi).where(DegerBirimi.birim_kodu == deger_birimi_kodu)
        )
        if birim is None:
            raise BorcAtamaHatasi(f"Deger birimi bulunamadi: {deger_birimi_kodu}")

        kayitlar = self._kanit_satirlari(session, kaynak_dosya_id)
        if not kayitlar:
            raise BorcAtamaHatasi("Bu belgede kisi borcu kaniti bulunamadi.")
        if any(kayit.islem_tarihi is None for kayit in kayitlar):
            raise BorcAtamaHatasi("Tarihsiz borc olayi iliski KURAMAZ.")

        baslangic = min(kayit.islem_tarihi for kayit in kayitlar)  # type: ignore[type-var]
        iliski = KisiBorcIliskisi(
            alacakli_kisi_id=alacakli_kisi_id,
            borclu_kisi_id=borclu_kisi_id,
            deger_birimi_id=birim.id,
            durum="ACIK",
            baslangic_tarihi=baslangic,
            aciklama=aciklama or "Kullanici onayiyla kurulan kisi borcu",
            olusturan_kullanici_id=self.kullanici_id,
        )
        session.add(iliski)
        session.flush()

        for kayit in kayitlar:
            self._kullandirim_yaz(session, iliski, kayit)

        session.add(
            DenetimOlayi(
                olay_turu=OLAY_BORC_ATANDI,
                hedef_tablo="kisi_borc_iliskisi",
                hedef_uuid=iliski.uuid,
                # Denetim ozetinde kisi ADI ve TUTAR yoktur (kural R-05).
                ozet={
                    "olay_sayisi": len(kayitlar),
                    "deger_birimi": deger_birimi_kodu,
                    "karar_zamani": datetime.now(UTC).isoformat(timespec="seconds"),
                },
                olusturan_kullanici_id=self.kullanici_id,
            )
        )
        session.flush()
        return iliski

    @staticmethod
    def _kanit_satirlari(session: Session, kaynak_dosya_id: int) -> list[KaynakKayit]:
        return list(
            session.scalars(
                select(KaynakKayit)
                .join(KaynakIsleme, KaynakIsleme.id == KaynakKayit.kaynak_isleme_id)
                .where(
                    KaynakIsleme.kaynak_dosya_id == kaynak_dosya_id,
                    KaynakKayit.kayit_turu == BORC_OLAYI,
                    KaynakIsleme.id.in_(guncel_isleme_secimi()),
                )
                .order_by(KaynakKayit.sira_no)
            )
        )

    def _kullandirim_yaz(
        self, session: Session, iliski: KisiBorcIliskisi, kayit: KaynakKayit
    ) -> None:
        """Bir borc olayini kullandirim olarak yaz.

        Asil miktar, kur ve TRY karsiligi UCU DE belgeden gelir; hicbiri
        digerinden hesaplanmaz. Hesaplansaydi belgedeki yuvarlama farki
        gorunmez olurdu.
        """

        alanlar = kayit.ham_alanlar or {}
        asil = _para(alanlar.get("doviz_miktari"))
        kur = _para(alanlar.get("kur"))
        try_karsiligi = kayit.tutar
        if asil is None or kur is None or try_karsiligi is None:
            # Eksik kanit kullandirim URETMEZ; sema zaten uculu de
            # zorunlu tutuyor ve uydurma deger yazilmaz.
            return
        if not _kur_tutarli(asil, kur, try_karsiligi):
            # Uc deger de belgeden geliyor ama BIRBIRIYLE CELISIYOR;
            # en az biri sanildigi sey degil. Celiskili bir kullandirim
            # yazmak, yanlis bir borcu dogruymus gibi gostermektir.
            #
            # Gercek veride bu kontrol bir parser hatasini yakaladi:
            # bir goruntude TRY tutari yalniz TOTAL satirindaydi ve
            # parser doviz miktarini TRY sanmisti (886,44 USD borcu
            # 886,44 TL gorunuyordu; dogrusu 13.000,00).
            raise BorcAtamaHatasi(
                "Kullandirim kanidi celiskili: doviz x kur, TRY karsiligini vermiyor."
            )
        assert kayit.islem_tarihi is not None
        session.add(
            KisiBorcKullandirimi(
                kisi_borc_iliskisi_id=iliski.id,
                kaynak_kayit_id=kayit.id,
                olay_tarihi=kayit.islem_tarihi,
                asil_miktar=asil,
                kur=kur,
                try_karsiligi=try_karsiligi,
                aciklama=kayit.aciklama,
                olusturan_kullanici_id=self.kullanici_id,
            )
        )


def kisi_borcu_sayaclari(session: Session) -> dict[str, int]:
    """Kisi borcu tablolarinin satir sayaclarini dondur."""

    return {
        "kisi_borc_iliskisi": session.scalar(select(func.count()).select_from(KisiBorcIliskisi))
        or 0,
        "kisi_borc_kullandirimi": session.scalar(
            select(func.count()).select_from(KisiBorcKullandirimi)
        )
        or 0,
    }
