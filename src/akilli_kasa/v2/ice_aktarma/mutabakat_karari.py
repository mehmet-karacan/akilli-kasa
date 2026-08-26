"""Mutabakat karari uygulama (gecis plani G5, risk R-05).

Bir aday ONAYLANDIGINDA, iki belgede ayri ayri gorunen tek ekonomik
olay BIRLESTIRILIR. Kart borcu odemesi bunun tipik ornegidir: hesap
ekstresinde bir cikis, kart ekstresinde bir alacak olarak yazar ve iki
ayak birlestirilene kadar hicbiri TRANSFER olamaz (invariant I-C2).

**Birlestirme, mevcut ayaklari TASIYARAK yapilamaz.** `islem_ayagi`
IMMUTABLE'dir; bir ayagi baska bir isleme baglamak yasaktir ve dogru
olan da budur, cunku o ayak bir kanittan turemistir ve kanit
degismemistir. Bunun yerine:

1. Iki ayakli YENI bir TRANSFER islemi yazilir.
2. Her iki kaynak kayit ona kanit olarak baglanir.
3. Eski tek ayakli islemler IPTAL edilir; silinmez, izleri kalir.

Karar geri alinamaz degildir ama DEGISTIRILEMEZ: `mutabakat_karari`
IMMUTABLE'dir ve fikir degisirse YENI bir karar yazilir.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from akilli_kasa.v2 import metadata as _metadata  # noqa: F401
from akilli_kasa.v2.hareket import (
    Islem,
    IslemAyagi,
    IslemKaynagi,
    MutabakatAdayi,
    MutabakatKarari,
)
from akilli_kasa.v2.kimlik import DenetimOlayi
from akilli_kasa.v2.personel import BordroKalemi, BordroOdemeEslesmesi

#: Onaylanmis eslesmeden dogan olay turu.
TRANSFER = "TRANSFER"

#: Bordro-banka aday turu; transfer URETMEZ.
BORDRO_BANKA = "BORDRO_BANKA"

#: Denetim olayi turleri.
OLAY_ONAY = "MUTABAKAT_ADAYI_ONAYLANDI"
OLAY_RED = "MUTABAKAT_ADAYI_REDDEDILDI"


class KararHatasi(RuntimeError):
    """Karar uygulanamadi."""


@dataclass(frozen=True, slots=True)
class KararSonucu:
    """Bir kararin sonucu. MASKELIDIR."""

    aday_uuid: str
    karar: str
    uretilen_islem_uuid: str | None
    iptal_edilen_islem: int


@dataclass(slots=True)
class MutabakatKarariUygulayici:
    """Aday kararini uygular ve denetim olayi yazar."""

    kullanici_id: int

    def uygula(
        self,
        session: Session,
        aday: MutabakatAdayi,
        karar: str,
        *,
        gerekce: str | None = None,
    ) -> KararSonucu:
        """Karari uygula. Commit ETMEZ."""

        if karar not in {"ONAYLANDI", "REDDEDILDI"}:
            raise KararHatasi("Karar ONAYLANDI ya da REDDEDILDI olmalidir.")
        if aday.durum != "ACIK":
            raise KararHatasi(f"Aday zaten karara baglanmis: {aday.durum}")

        session.add(
            MutabakatKarari(
                mutabakat_adayi_id=aday.id,
                karar=karar,
                # Karar bir INSANIN kararidir; otomatik onay ilk
                # importta kapalidir (risk R-05).
                karar_yontemi="MANUEL_ONAY",
                karar_veren_kullanici_id=self.kullanici_id,
                karar_zamani=datetime.now(UTC),
                gerekce=gerekce,
                olusturan_kullanici_id=self.kullanici_id,
            )
        )
        aday.durum = karar

        uretilen: str | None = None
        iptal = 0
        if karar == "ONAYLANDI":
            # Onayin ANLAMI aday turune gore degisir. Kart odemesinin
            # iki ayagi tek bir transferdir; bordro ise bir transfer
            # DEGILDIR: bordro odenecek tutari bildirir, banka girisi
            # o odemenin gerceklestigini gosterir ve ikisi ayri
            # nesnelerdir. Ikisini transfer gibi birlestirmek, bordroyu
            # bir hesap gibi ele almak olurdu.
            if aday.aday_turu == BORDRO_BANKA:
                self._bordro_odemesini_bagla(session, aday)
            else:
                uretilen, iptal = self._transferi_yaz(session, aday)

        session.add(
            DenetimOlayi(
                olay_turu=OLAY_ONAY if karar == "ONAYLANDI" else OLAY_RED,
                hedef_tablo="mutabakat_adayi",
                hedef_uuid=aday.uuid,
                # Denetim ozetinde ham metin ya da tutar YOKTUR; yalniz
                # kararin kendisi ve etkisi (kural R-05).
                ozet={
                    "aday_turu": aday.aday_turu,
                    "skor": str(aday.skor),
                    "uretilen_islem": uretilen,
                    "iptal_edilen_islem": iptal,
                },
                olusturan_kullanici_id=self.kullanici_id,
            )
        )
        session.flush()

        return KararSonucu(
            aday_uuid=str(aday.uuid),
            karar=karar,
            uretilen_islem_uuid=uretilen,
            iptal_edilen_islem=iptal,
        )

    def _bordro_odemesini_bagla(self, session: Session, aday: MutabakatAdayi) -> None:
        """Bordro donemini, bankadaki maas girisiyle BAGLA.

        Transfer uretilmez ve hicbir islem IPTAL edilmez: bordro
        kaydi ile banka islemi ayri nesnelerdir ve ikisi de dogrudur.
        Kurulan sey aralarindaki KANIT BAGIDIR.
        """

        bordro_id = session.scalar(
            select(BordroKalemi.bordro_kaydi_id).where(
                BordroKalemi.kaynak_kayit_id == aday.sol_kaynak_kayit_id
            )
        )
        banka = self._islemi_bul(session, aday.sag_kaynak_kayit_id)
        if bordro_id is None or banka is None:
            raise KararHatasi("Bordro kaydi ya da banka islemi bulunamadi; baglanti kurulamaz.")
        islem, ayak = banka

        mevcut = session.scalar(
            select(BordroOdemeEslesmesi.id).where(
                BordroOdemeEslesmesi.bordro_kaydi_id == bordro_id,
                BordroOdemeEslesmesi.islem_id == islem.id,
            )
        )
        if mevcut is None:
            session.add(
                BordroOdemeEslesmesi(
                    bordro_kaydi_id=bordro_id,
                    islem_id=islem.id,
                    eslesen_tutar=ayak.tutar,
                    eslesme_yontemi="MANUEL_ONAY",
                    eslesme_durumu="ONAYLANDI",
                    olusturan_kullanici_id=self.kullanici_id,
                )
            )
        # Kaynagi artik BILINEN bir gelir: genel gelir degil maas.
        islem.olay_turu = "GELIR"
        islem.durum = "ONAYLI"
        session.flush()

    def _transferi_yaz(self, session: Session, aday: MutabakatAdayi) -> tuple[str | None, int]:
        """Iki tek ayakli islemi, iki ayakli bir TRANSFER'e birlestir."""

        sol = self._islemi_bul(session, aday.sol_kaynak_kayit_id)
        sag = self._islemi_bul(session, aday.sag_kaynak_kayit_id)
        if sol is None or sag is None:
            raise KararHatasi(
                "Adayin iki tarafindan biri canonical islem uretmemis; birlestirme yapilamaz."
            )

        sol_islem, sol_ayak = sol
        sag_islem, sag_ayak = sag
        if sol_ayak.yon == sag_ayak.yon:
            raise KararHatasi("Transferin iki ayagi ZIT YONLU olmalidir (invariant I-C2).")
        if sol_ayak.tutar != sag_ayak.tutar:
            raise KararHatasi(
                "Tek para birimli transferde iki ayagin tutari esit olmalidir (invariant I-C3)."
            )

        transfer = Islem(
            # Tarih, hesaptan cikisin tarihidir: para once oradan cikar.
            olay_tarihi=min(sol_islem.olay_tarihi, sag_islem.olay_tarihi),
            olay_zamani=sol_islem.olay_zamani or sag_islem.olay_zamani,
            olay_turu=TRANSFER,
            durum="ONAYLI",
            kaynak_niteligi="KESIN",
            aciklama=sol_islem.aciklama or sag_islem.aciklama,
            olusturan_kullanici_id=self.kullanici_id,
        )
        session.add(transfer)
        session.flush()

        for ayak in (sol_ayak, sag_ayak):
            session.add(
                IslemAyagi(
                    islem_id=transfer.id,
                    finansal_urun_id=ayak.finansal_urun_id,
                    yon=ayak.yon,
                    tutar=ayak.tutar,
                    para_birimi=ayak.para_birimi,
                    olusturan_kullanici_id=self.kullanici_id,
                )
            )
        for kayit_id in (aday.sol_kaynak_kayit_id, aday.sag_kaynak_kayit_id):
            session.add(
                IslemKaynagi(
                    islem_id=transfer.id,
                    kaynak_kayit_id=kayit_id,
                    kanit_turu="KAYNAK_KAYIT",
                    olusturan_kullanici_id=self.kullanici_id,
                )
            )

        # Eski tek ayakli islemler SILINMEZ; canonical akistan cikar.
        iptal = 0
        for islem in (sol_islem, sag_islem):
            if islem.durum != "IPTAL":
                islem.durum = "IPTAL"
                iptal += 1
        session.flush()
        return str(transfer.uuid), iptal

    @staticmethod
    def _islemi_bul(session: Session, kaynak_kayit_id: int) -> tuple[Islem, IslemAyagi] | None:
        """Bir kaynak kayittan turemis GECERLI islemi ve ayagini bul."""

        satir = session.execute(
            select(Islem, IslemAyagi)
            .join(IslemKaynagi, IslemKaynagi.islem_id == Islem.id)
            .join(IslemAyagi, IslemAyagi.islem_id == Islem.id)
            .where(
                IslemKaynagi.kaynak_kayit_id == kaynak_kayit_id,
                Islem.durum != "IPTAL",
            )
            .limit(1)
        ).one_or_none()
        return (satir[0], satir[1]) if satir is not None else None
