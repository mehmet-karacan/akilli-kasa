"""Yukumluluk projeksiyonu (gecis plani G5 dorduncu asama).

Kanittan ODENECEK VADELERI turetir: kredi plan taksitleri
`KREDI_TAKSITI` yukumlulugune, kart ekstreleri `KART_EKSTRESI`
yukumlulugune donusur.

**Yukumluluk bir tahmin degildir.** Yalnizca belgede YAZAN vadeler
uretilir; "her ay ayni gun oder" varsayimiyla ileriye vade
UYDURULMAZ. Bir kredi plani 23 taksit listeliyorsa 23 vade olur, 24
degil.

`vade_zamani` kaynakta saat yoksa NULL kalir. Bildirim saati bir
KULLANICI KURALIDIR, belge verisi degildir.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.v2 import metadata as _metadata  # noqa: F401
from akilli_kasa.v2.kredi_kaniti import KrediOdemePlani, KrediPlanTaksiti
from akilli_kasa.v2.kurum_urun import FinansalUrun, KrediSozlesmesi
from akilli_kasa.v2.yukumluluk import Yukumluluk, YukumlulukDonemi

#: Kredi taksitinden turetilen yukumluluk turu.
KREDI_TAKSITI = "KREDI_TAKSITI"


@dataclass(frozen=True, slots=True)
class YukumlulukProjeksiyonRaporu:
    """Yukumluluk projeksiyonu sonucu. MASKELIDIR."""

    uretilen: dict[str, int] = field(default_factory=dict)
    zaten_var: int = 0
    tutarsiz_taksit: int = 0

    def toplam_uretilen(self) -> int:
        return sum(self.uretilen.values())


@dataclass(slots=True)
class YukumlulukProjeksiyonu:
    """Kredi planlarindan odeme yukumluluklerini turetir."""

    sistem_kullanici_id: int

    def projele(self, session: Session) -> YukumlulukProjeksiyonRaporu:
        """Yukumluluk ve vadelerini turet. Commit ETMEZ."""

        uretilen = {"yukumluluk": 0, "yukumluluk_donemi": 0}
        zaten_var = 0
        tutarsiz = 0

        planlar = session.execute(
            select(KrediOdemePlani, KrediSozlesmesi, FinansalUrun)
            .join(KrediSozlesmesi, KrediSozlesmesi.id == KrediOdemePlani.kredi_sozlesmesi_id)
            .join(FinansalUrun, FinansalUrun.id == KrediSozlesmesi.finansal_urun_id)
            # Yalniz GECERLI revizyon vade uretir; arsivlenmis plan artik
            # odenecek bir sey tarif ETMEZ.
            .where(KrediOdemePlani.durum == "GECERLI")
            .order_by(KrediOdemePlani.id)
        ).all()

        for plan, _sozlesme, urun in planlar:
            yukumluluk, yeni = self._yukumlulugu_al(session, urun)
            if yeni:
                uretilen["yukumluluk"] += 1

            taksitler = session.scalars(
                select(KrediPlanTaksiti)
                .where(KrediPlanTaksiti.kredi_odeme_plani_id == plan.id)
                .order_by(KrediPlanTaksiti.taksit_sirasi)
            ).all()

            for taksit in taksitler:
                if taksit.brut_taksit is None:
                    tutarsiz += 1
                    continue
                mevcut = session.scalar(
                    select(YukumlulukDonemi.id).where(
                        YukumlulukDonemi.yukumluluk_id == yukumluluk.id,
                        YukumlulukDonemi.vade_tarihi == taksit.vade_tarihi,
                    )
                )
                if mevcut is not None:
                    zaten_var += 1
                    continue
                session.add(
                    YukumlulukDonemi(
                        yukumluluk_id=yukumluluk.id,
                        # Vade, taksidin turedigi HAM SATIRA baglanir;
                        # aksi halde kanitsiz vade uretilir (G7.8).
                        kaynak_kayit_id=taksit.kaynak_kayit_id,
                        vade_tarihi=taksit.vade_tarihi,
                        # Belgede saat YOK; uydurulmaz.
                        vade_zamani=None,
                        toplam_odeme_tutari=Decimal(str(taksit.brut_taksit)),
                        # Kredi taksidinde asgari odeme KAVRAMI YOKTUR;
                        # kart ekstresinden farkli olarak tamami odenir.
                        asgari_odeme_tutari=None,
                        para_birimi=taksit.para_birimi,
                        durum="BEKLIYOR",
                        olusturan_kullanici_id=self.sistem_kullanici_id,
                    )
                )
                uretilen["yukumluluk_donemi"] += 1
            session.flush()

        return YukumlulukProjeksiyonRaporu(
            uretilen=uretilen,
            zaten_var=zaten_var,
            tutarsiz_taksit=tutarsiz,
        )

    def _yukumlulugu_al(self, session: Session, urun: FinansalUrun) -> tuple[Yukumluluk, bool]:
        """Urune bagli kredi taksiti yukumlulugunu al; yoksa olustur."""

        mevcut = session.scalar(
            select(Yukumluluk).where(
                Yukumluluk.finansal_urun_id == urun.id,
                Yukumluluk.yukumluluk_turu == KREDI_TAKSITI,
            )
        )
        if mevcut is not None:
            return mevcut, False
        yukumluluk = Yukumluluk(
            finansal_urun_id=urun.id,
            yukumluluk_turu=KREDI_TAKSITI,
            tekrar_deseni="AYLIK",
            durum="AKTIF",
            baslik=f"{urun.gorunen_ad} taksit",
            olusturan_kullanici_id=self.sistem_kullanici_id,
        )
        session.add(yukumluluk)
        session.flush()
        return yukumluluk, True


def yukumluluk_sayaclari(session: Session) -> dict[str, int]:
    """Yukumluluk tablolarinin satir sayaclarini dondur."""

    return {
        "yukumluluk": session.scalar(select(func.count()).select_from(Yukumluluk)) or 0,
        "yukumluluk_donemi": session.scalar(select(func.count()).select_from(YukumlulukDonemi))
        or 0,
    }
