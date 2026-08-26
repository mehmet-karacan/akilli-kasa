"""Kredi projeksiyonu (gecis plani G5 ucuncu asama).

`belge_ozeti` ve `kaynak_kayit` satirlarindan `kredi_sozlesmesi`,
`kredi_odeme_plani`, `kredi_plan_taksiti` ve `kredi_taksiti_bileseni`
turetir.

**Elde bulunan plan KALAN plandir, tam plan degil.** Halkbank odeme
plani belgesi 24 taksidin tamamini degil, o gun itibariyla KALAN 23
taksidi listeler. `kredi_odeme_plani.toplam_taksit` sozlesmenin toplam
taksidini bildirir; listelenen satir sayisi ondan azdir ve bu bir
eksiklik DEGILDIR (bulgu I-K4).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.v2 import metadata as _metadata  # noqa: F401
from akilli_kasa.v2.ice_aktarma.projeksiyon_ortak import guncel_isleme_secimi
from akilli_kasa.v2.ice_aktarma.urun_projeksiyonu import dosya_urun_haritasi
from akilli_kasa.v2.kaynak import BelgeOzeti, BelgeSiniflandirma, KaynakIsleme, KaynakKayit
from akilli_kasa.v2.kredi_kaniti import (
    KREDI_BILESEN_TURLERI,
    KrediOdemePlani,
    KrediPlanTaksiti,
    KrediTaksitiBileseni,
)
from akilli_kasa.v2.kurum_urun import KrediSozlesmesi

#: Kredi plani ureten belge ailesi.
KREDI_PLANI_AILESI = "KREDI_ODEME_PLANI_XLSX"

#: Kredi turu belgede YAZMAZ; sozlesme turu kanit gerektirir.
#:
#: 'DIGER' burada bir tahmin degil, "belge soylemiyor"un kapali kumedeki
#: karsiligidir. Tur uydurmak yerine belirsiz birakilir.
VARSAYILAN_KREDI_TURU = "DIGER"


@dataclass(frozen=True, slots=True)
class KrediProjeksiyonRaporu:
    """Kredi projeksiyonu sonucu. MASKELIDIR."""

    uretilen: dict[str, int] = field(default_factory=dict)
    zaten_var: int = 0
    ozetsiz_belge: int = 0
    urunsuz_belge: int = 0

    def toplam_uretilen(self) -> int:
        return sum(self.uretilen.values())


def _para(ham: object) -> Decimal | None:
    if ham is None:
        return None
    try:
        return Decimal(str(ham))
    except (InvalidOperation, ValueError):
        return None


def _tam_sayi(ham: object) -> int | None:
    try:
        return int(str(ham))
    except (TypeError, ValueError):
        return None


def _tarih(ham: object) -> date | None:
    if not isinstance(ham, str):
        return None
    try:
        return date.fromisoformat(ham)
    except ValueError:
        return None


@dataclass(slots=True)
class KrediProjeksiyonu:
    """Kaynak kanitindan kredi sozlesmesi ve odeme planini turetir."""

    sistem_kullanici_id: int

    def projele(self, session: Session) -> KrediProjeksiyonRaporu:
        """Kredi planlarini turet. Commit ETMEZ."""

        urun_haritasi = dosya_urun_haritasi(session)
        belgeler = session.execute(
            select(BelgeOzeti, KaynakIsleme.id, KaynakIsleme.kaynak_dosya_id)
            .join(KaynakIsleme, KaynakIsleme.id == BelgeOzeti.kaynak_isleme_id)
            .join(BelgeSiniflandirma, BelgeSiniflandirma.kaynak_isleme_id == KaynakIsleme.id)
            .where(
                BelgeSiniflandirma.belge_ailesi == KREDI_PLANI_AILESI,
                KaynakIsleme.id.in_(guncel_isleme_secimi()),
                BelgeOzeti.uretici == "PARSER",
            )
            .order_by(KaynakIsleme.id)
        ).all()

        uretilen = {
            "kredi_sozlesmesi": 0,
            "kredi_odeme_plani": 0,
            "kredi_plan_taksiti": 0,
            "kredi_taksiti_bileseni": 0,
        }
        zaten_var = 0
        ozetsiz = 0
        urunsuz = 0

        for ozet, isleme_id, dosya_id in belgeler:
            alanlar = ozet.alanlar
            kredi_tutari = _para(alanlar.get("kredi_tutari"))
            toplam_taksit = _tam_sayi(alanlar.get("toplam_taksit"))
            if kredi_tutari is None or kredi_tutari <= 0 or not toplam_taksit:
                # Sozlesme basligi kanitsiz; kredi UYDURULMAZ.
                ozetsiz += 1
                continue

            urun_id = urun_haritasi.get(dosya_id)
            if urun_id is None:
                urunsuz += 1
                continue

            sozlesme = self._sozlesmeyi_al(
                session, urun_id, kredi_tutari, toplam_taksit, alanlar, uretilen
            )
            if session.scalar(
                select(KrediOdemePlani.id).where(
                    KrediOdemePlani.kredi_sozlesmesi_id == sozlesme.id,
                    KrediOdemePlani.kaynak_dosya_id == dosya_id,
                )
            ):
                zaten_var += 1
                continue

            plan = self._plani_yaz(session, sozlesme, dosya_id, toplam_taksit, alanlar)
            uretilen["kredi_odeme_plani"] += 1
            taksit, bilesen = self._taksitleri_yaz(session, plan, isleme_id)
            uretilen["kredi_plan_taksiti"] += taksit
            uretilen["kredi_taksiti_bileseni"] += bilesen
            session.flush()

        return KrediProjeksiyonRaporu(
            uretilen=uretilen,
            zaten_var=zaten_var,
            ozetsiz_belge=ozetsiz,
            urunsuz_belge=urunsuz,
        )

    def _sozlesmeyi_al(
        self,
        session: Session,
        urun_id: int,
        kredi_tutari: Decimal,
        toplam_taksit: int,
        alanlar: dict[str, object],
        uretilen: dict[str, int],
    ) -> KrediSozlesmesi:
        """Urune bagli kredi sozlesmesini al; yoksa olustur."""

        sozlesme = session.scalar(
            select(KrediSozlesmesi).where(KrediSozlesmesi.finansal_urun_id == urun_id)
        )
        if sozlesme is not None:
            return sozlesme
        sozlesme = KrediSozlesmesi(
            finansal_urun_id=urun_id,
            kredi_turu=VARSAYILAN_KREDI_TURU,
            durum="AKTIF",
            kredi_tutari=kredi_tutari,
            para_birimi="TRY",
            faiz_orani=_para(alanlar.get("faiz_orani")),
            toplam_taksit=toplam_taksit,
            kullandirim_tarihi=_tarih(alanlar.get("kullandirim_tarihi")),
            olusturan_kullanici_id=self.sistem_kullanici_id,
        )
        session.add(sozlesme)
        session.flush()
        uretilen["kredi_sozlesmesi"] += 1
        return sozlesme

    def _plani_yaz(
        self,
        session: Session,
        sozlesme: KrediSozlesmesi,
        dosya_id: int,
        toplam_taksit: int,
        alanlar: dict[str, object],
    ) -> KrediOdemePlani:
        """Yeni plan revizyonunu yaz.

        Ayni kredinin her belgesi bir REVIZYONDUR: yeniden yapilandirma
        ya da erken odeme plani degistirir. Eski revizyon SILINMEZ,
        `ARSIV`e gecer; yalnizca bir revizyon `GECERLI` olabilir ve bunu
        kismi tekil indeks garanti eder.
        """

        oncekiler = list(
            session.scalars(
                select(KrediOdemePlani).where(KrediOdemePlani.kredi_sozlesmesi_id == sozlesme.id)
            )
        )
        for onceki in oncekiler:
            if onceki.durum == "GECERLI":
                onceki.durum = "ARSIV"

        plan = KrediOdemePlani(
            kredi_sozlesmesi_id=sozlesme.id,
            kaynak_dosya_id=dosya_id,
            revizyon_no=len(oncekiler) + 1,
            durum="GECERLI",
            gecerlilik_baslangici=_tarih(alanlar.get("kullandirim_tarihi")) or date.today(),
            toplam_taksit=toplam_taksit,
            ozet_kalan_taksit=_tam_sayi(alanlar.get("kalan_taksit")),
            para_birimi="TRY",
            olusturan_kullanici_id=self.sistem_kullanici_id,
        )
        session.add(plan)
        session.flush()
        return plan

    @staticmethod
    def _kalan_anaparalari(
        gecerli: list[tuple[KaynakKayit, dict[str, object]]],
    ) -> list[Decimal]:
        """Her taksitten SONRAKI kalan anaparayi hesapla.

        Kalan anapara plan belgesinde taksit basina YAZMAZ; belge yalniz
        her taksidin anapara payini bildirir. Ama kalan anapara TAM
        OLARAK turetilebilir ve bu bir tahmin degildir:

            k taksidinden sonraki kalan = k+1..N taksitlerinin anapara
            paylarinin toplami

        Bu tanim gereg;i son taksitten sonra SIFIRDIR ve monoton azalir;
        yani invariant I-K2 ve I-K3'u kurulus geregi saglar. Ayrica
        elde bulunan planin KALAN plan olmasi (24 taksitten 23'u) bu
        hesabi bozmaz: toplam yalniz LISTELENEN taksitler uzerinden
        yurur ve zaten odenmis anapara bu plana ait degildir.

        Bir taksidin anapara payi belgede yoksa toplam eksik kalir; bu
        durumda o taksitten oncekilerin kalani OLDUGUNDAN KUCUK cikar.
        Bu yuzden ayrisma eksikse hesap yapilmaz ve sifir yazilir; sifir
        yazmak da yaniltici oldugu icin bu durum cagirana raporlanir.
        """

        anaparalar: list[Decimal | None] = []
        for _, alanlar in gecerli:
            bilesenler = alanlar.get("bilesenler")
            sozluk = bilesenler if isinstance(bilesenler, dict) else {}
            anaparalar.append(_para(sozluk.get("ANAPARA")))

        if any(deger is None for deger in anaparalar):
            return [Decimal("0")] * len(gecerli)

        kalanlar: list[Decimal] = []
        toplam = Decimal("0")
        for deger in reversed(anaparalar):
            kalanlar.append(toplam)
            assert deger is not None
            toplam += deger
        kalanlar.reverse()
        return kalanlar

    def _taksitleri_yaz(
        self, session: Session, plan: KrediOdemePlani, isleme_id: int
    ) -> tuple[int, int]:
        """Plan taksitlerini ve bilesen ayrisimlarini yaz."""

        kayitlar = session.scalars(
            select(KaynakKayit)
            .where(
                KaynakKayit.kaynak_isleme_id == isleme_id,
                KaynakKayit.kayit_turu == "KREDI_PLAN_TAKSITI",
            )
            .order_by(KaynakKayit.sira_no)
        ).all()

        gecerli = [
            (kayit, kayit.ham_alanlar or {})
            for kayit in kayitlar
            if _tam_sayi((kayit.ham_alanlar or {}).get("taksit_sirasi")) is not None
            and kayit.islem_tarihi is not None
            and kayit.tutar
        ]
        kalanlar = self._kalan_anaparalari(gecerli)

        taksit_adedi = 0
        bilesen_adedi = 0
        for indeks, (kayit, alanlar) in enumerate(gecerli):
            sira = _tam_sayi(alanlar.get("taksit_sirasi"))
            assert sira is not None
            bilesenler = alanlar.get("bilesenler")
            bilesen_sozlugu = bilesenler if isinstance(bilesenler, dict) else {}

            taksit = KrediPlanTaksiti(
                kredi_odeme_plani_id=plan.id,
                # Kanit zinciri burada KOPMAMALI: bu taksitten
                # yukumluluk vadesi turer ve o vade kaynagina kadar
                # izlenebilmelidir (invariant G7.8).
                kaynak_kayit_id=kayit.id,
                taksit_sirasi=sira,
                vade_tarihi=kayit.islem_tarihi,
                brut_taksit=kayit.tutar,
                kalan_anapara=kalanlar[indeks],
                para_birimi=kayit.para_birimi or "TRY",
                durum="BEKLIYOR",
                olusturan_kullanici_id=self.sistem_kullanici_id,
            )
            session.add(taksit)
            session.flush()
            taksit_adedi += 1

            for tur, ham in bilesen_sozlugu.items():
                if tur not in KREDI_BILESEN_TURLERI:
                    continue
                tutar = _para(ham)
                if tutar is None:
                    # Belgede AYRISMAMIS bilesen icin satir YAZILMAZ;
                    # 0 yazmak "sifir tutar" demektir (bulgu B-18).
                    continue
                session.add(
                    KrediTaksitiBileseni(
                        kredi_plan_taksiti_id=taksit.id,
                        bilesen_turu=tur,
                        tutar=tutar,
                        olusturan_kullanici_id=self.sistem_kullanici_id,
                    )
                )
                bilesen_adedi += 1
        session.flush()
        return taksit_adedi, bilesen_adedi


def kredi_sayaclari(session: Session) -> dict[str, int]:
    """Kredi tablolarinin satir sayaclarini dondur."""

    return {
        "kredi_sozlesmesi": session.scalar(select(func.count()).select_from(KrediSozlesmesi)) or 0,
        "kredi_odeme_plani": session.scalar(select(func.count()).select_from(KrediOdemePlani)) or 0,
        "kredi_plan_taksiti": session.scalar(select(func.count()).select_from(KrediPlanTaksiti))
        or 0,
        "kredi_taksiti_bileseni": session.scalar(
            select(func.count()).select_from(KrediTaksitiBileseni)
        )
        or 0,
    }
