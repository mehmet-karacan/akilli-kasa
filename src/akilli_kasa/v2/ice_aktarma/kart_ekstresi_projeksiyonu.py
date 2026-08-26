"""Kart ekstresi projeksiyonu (gecis plani G5 besinci asama).

`belge_ozeti` ve `kaynak_kayit` satirlarindan `kart_ekstresi` ve
`kart_ekstresi_satiri` turetir.

**Donem araligi kart ekstresinde YAZMAZ**; yalnizca hesap kesim tarihi
yazar. Donem baslangici iki kaynaktan gelebilir ve ikisi de KANITTIR:

1. Belgenin kendisi onceki kesim tarihini bildirir (Halkbank onu
   onceki donem borcunun yaninda parantez icinde yazar).
2. Ayni kart hesabinin bir onceki ekstresi vardir ve o ekstrenin
   donem borcu, bu ekstrenin onceki donem borcuna ESITTIR. Bakiye
   zinciri iki belgeyi birbirine baglar.

Hicbiri yoksa donem UYDURULMAZ ve ekstre projelenmez.

Kart kimligi ATANMAMISSA satir `KART_BELIRSIZ` isaretlenir. Bu bir
hata degil, kapinin kendisidir: kart hamili kisi cozumlemesi manuel
onay gerektirir (dogrulama V-B2).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.v2 import metadata as _metadata  # noqa: F401
from akilli_kasa.v2.ice_aktarma.projeksiyon_ortak import guncel_isleme_secimi
from akilli_kasa.v2.ice_aktarma.urun_projeksiyonu import dosya_urun_haritasi
from akilli_kasa.v2.kart_kaniti import KartEkstresi, KartEkstresiSatiri
from akilli_kasa.v2.kaynak import BelgeOzeti, BelgeSiniflandirma, KaynakIsleme, KaynakKayit
from akilli_kasa.v2.kurum_urun import Kart, KartHesabi

#: Kart ekstresi ureten belge ailesi.
#:
#: Donem ici hareketler DAHIL DEGILDIR: onlar kesinlesmemis bir
#: ekstre tarif eder ve ayri bir donem olusturmaz.
KART_EKSTRESI_AILESI = "KART_EKSTRESI_PDF"

#: Aciklama kalibi -> satir turu. Ilk eslesen kazanir.
SATIR_TURU_KALIPLARI: tuple[tuple[str, str], ...] = (
    ("ODEME", r"HESAPTAN\s*[OÖ]DEME|BOR[CÇ]\s*[OÖ]DEME|TE[SŞ]EKK[UÜ]R"),
    ("IADE", r"\b[Iİ]ADE\b|REFUND"),
    ("IPTAL", r"[Iİ]PTAL"),
    ("FAIZ", r"FA[Iİ]Z"),
    ("VERGI", r"VERG[Iİ]|BSMV|KKDF"),
    ("UCRET", r"[UÜ]CRET|A[Iİ]DAT|KOM[Iİ]SYON"),
    ("NAKIT_AVANS", r"NAK[Iİ]T\s*AVANS"),
    ("PUAN_BILGI", r"PUAN\s*KULLANIM|PARAFPARA|MAX[Iİ]PUAN"),
)

_DERLENMIS = tuple((tur, re.compile(kalip, re.IGNORECASE)) for tur, kalip in SATIR_TURU_KALIPLARI)


def satir_turunu_coz(aciklama: str | None, yon: str) -> str:
    """Aciklamadan kart satir turunu coz.

    Eslesme yoksa yon karar verir: alacak bir odeme, cikis bir
    harcamadir. Bu bir tahmin degil, kart hesabinin tanimidir.
    """

    if aciklama:
        for tur, kalip in _DERLENMIS:
            if kalip.search(aciklama):
                return tur
    return "ODEME" if yon == "+" else "HARCAMA"


@dataclass(frozen=True, slots=True)
class KartEkstresiRaporu:
    """Kart ekstresi projeksiyonu sonucu. MASKELIDIR."""

    uretilen: dict[str, int] = field(default_factory=dict)
    zaten_var: int = 0
    donemsiz_belge: int = 0
    hesapsiz_belge: int = 0
    kart_belirsiz_satir: int = 0

    def toplam_uretilen(self) -> int:
        return sum(self.uretilen.values())


def _tarih(ham: object) -> date | None:
    if not isinstance(ham, str):
        return None
    parcalar = re.split(r"[./]", ham.strip())
    if len(parcalar) != 3:
        return None
    try:
        return date(int(parcalar[2]), int(parcalar[1]), int(parcalar[0]))
    except ValueError:
        return None


def _para(ham: object) -> Decimal | None:
    if ham is None:
        return None
    try:
        return Decimal(str(ham))
    except (InvalidOperation, ValueError):
        return None


@dataclass(slots=True)
class KartEkstresiProjeksiyonu:
    """Kaynak kanitindan kart ekstresi ve satirlarini turetir."""

    sistem_kullanici_id: int

    def projele(self, session: Session) -> KartEkstresiRaporu:
        """Kart ekstrelerini turet. Commit ETMEZ."""

        urun_haritasi = dosya_urun_haritasi(session)
        hesap_haritasi = {
            urun_id: hesap_id
            for hesap_id, urun_id in session.execute(
                select(KartHesabi.id, KartHesabi.finansal_urun_id)
            ).all()
        }
        kart_haritasi = {
            (hesap_id, sonu): kart_id
            for kart_id, hesap_id, sonu in session.execute(
                select(Kart.id, Kart.kart_hesabi_id, Kart.kart_sonu)
            ).all()
        }

        belgeler = [
            (ozet, isleme_id, dosya_id)
            for ozet, isleme_id, dosya_id in session.execute(
                select(BelgeOzeti, KaynakIsleme.id, KaynakIsleme.kaynak_dosya_id)
                .join(KaynakIsleme, KaynakIsleme.id == BelgeOzeti.kaynak_isleme_id)
                .join(BelgeSiniflandirma, BelgeSiniflandirma.kaynak_isleme_id == KaynakIsleme.id)
                .where(
                    BelgeSiniflandirma.belge_ailesi == KART_EKSTRESI_AILESI,
                    KaynakIsleme.id.in_(guncel_isleme_secimi()),
                    BelgeOzeti.uretici == "PARSER",
                )
                .order_by(KaynakIsleme.id)
            )
        ]

        # Onceki kesim tarihi bilinmiyorsa bakiye zinciriyle bulunur:
        # bu ekstrenin onceki donem borcu, oncekinin donem borcuna esittir.
        kesimler = self._kesim_dizini(belgeler, urun_haritasi, hesap_haritasi)

        uretilen = {"kart_ekstresi": 0, "kart_ekstresi_satiri": 0}
        zaten_var = 0
        donemsiz = 0
        hesapsiz = 0
        belirsiz = 0

        for ozet, isleme_id, dosya_id in belgeler:
            alanlar = ozet.alanlar
            kesim = _tarih(alanlar.get("hesap_kesim_tarihi"))
            son_odeme = _tarih(alanlar.get("son_odeme_tarihi"))
            if kesim is None or son_odeme is None or son_odeme <= kesim:
                donemsiz += 1
                continue

            urun_id = urun_haritasi.get(dosya_id)
            hesap_id = hesap_haritasi.get(urun_id) if urun_id is not None else None
            if hesap_id is None:
                hesapsiz += 1
                continue

            onceki_kesim = _tarih(alanlar.get("onceki_kesim_tarihi")) or kesimler.get(
                (hesap_id, str(alanlar.get("onceki_donem_borcu")))
            )
            if onceki_kesim is None or onceki_kesim >= kesim:
                donemsiz += 1
                continue

            mevcut = session.scalar(
                select(KartEkstresi.id).where(
                    KartEkstresi.kart_hesabi_id == hesap_id,
                    KartEkstresi.hesap_kesim_tarihi == kesim,
                    KartEkstresi.kaynak_dosya_id == dosya_id,
                )
            )
            if mevcut is not None:
                zaten_var += 1
                continue

            ekstre = KartEkstresi(
                kart_hesabi_id=hesap_id,
                kaynak_dosya_id=dosya_id,
                donem_baslangici=onceki_kesim + timedelta(days=1),
                donem_bitisi=kesim,
                hesap_kesim_tarihi=kesim,
                son_odeme_tarihi=son_odeme,
                donem_borcu=_para(alanlar.get("donem_borcu")),
                asgari_odeme_tutari=_para(alanlar.get("asgari_odeme")),
                onceki_donem_borcu=_para(alanlar.get("onceki_donem_borcu")),
                para_birimi="TRY",
                olusturan_kullanici_id=self.sistem_kullanici_id,
            )
            session.add(ekstre)
            session.flush()
            uretilen["kart_ekstresi"] += 1

            adet, belirsiz_adet = self._satirlari_yaz(
                session, ekstre, isleme_id, hesap_id, kart_haritasi
            )
            uretilen["kart_ekstresi_satiri"] += adet
            belirsiz += belirsiz_adet
            session.flush()

        return KartEkstresiRaporu(
            uretilen=uretilen,
            zaten_var=zaten_var,
            donemsiz_belge=donemsiz,
            hesapsiz_belge=hesapsiz,
            kart_belirsiz_satir=belirsiz,
        )

    @staticmethod
    def _kesim_dizini(
        belgeler: list[tuple[BelgeOzeti, int, int]],
        urun_haritasi: dict[int, int],
        hesap_haritasi: dict[int, int],
    ) -> dict[tuple[int, str], date]:
        """(hesap, donem borcu) -> kesim tarihi dizini.

        Bir ekstrenin donem borcu, bir SONRAKI ekstrenin onceki donem
        borcudur. Bu dizin o baglantiyi kurar ve boylece onceki kesim
        tarihini bildirmeyen belgelerin donemi de KANITTAN cikarilir.
        """

        dizin: dict[tuple[int, str], date] = {}
        for ozet, _isleme_id, dosya_id in belgeler:
            kesim = _tarih(ozet.alanlar.get("hesap_kesim_tarihi"))
            borc = ozet.alanlar.get("donem_borcu")
            urun_id = urun_haritasi.get(dosya_id)
            hesap_id = hesap_haritasi.get(urun_id) if urun_id is not None else None
            if kesim is None or borc is None or hesap_id is None:
                continue
            dizin[(hesap_id, str(borc))] = kesim
        return dizin

    def _satirlari_yaz(
        self,
        session: Session,
        ekstre: KartEkstresi,
        isleme_id: int,
        hesap_id: int,
        kart_haritasi: dict[tuple[int, str], int],
    ) -> tuple[int, int]:
        """Ekstre satirlarini yaz; kart kimligi cozulemezse isaretle."""

        kayitlar = session.scalars(
            select(KaynakKayit)
            .where(
                KaynakKayit.kaynak_isleme_id == isleme_id,
                KaynakKayit.kayit_turu == "KART_EKSTRESI_SATIRI",
            )
            .order_by(KaynakKayit.sira_no)
        ).all()

        adet = 0
        belirsiz = 0
        for kayit in kayitlar:
            if kayit.tutar is None or kayit.tutar == 0 or kayit.islem_tarihi is None:
                continue
            alanlar = kayit.ham_alanlar or {}
            baglam = kayit.bolum_baglami if isinstance(kayit.bolum_baglami, dict) else {}
            kart_sonu = baglam.get("kart_sonu")
            kart_id = kart_haritasi.get((hesap_id, str(kart_sonu))) if kart_sonu else None
            yon = "+" if alanlar.get("yon") == "+" else "-"

            if kart_id is None:
                belirsiz += 1
            session.add(
                KartEkstresiSatiri(
                    kart_ekstresi_id=ekstre.id,
                    kart_hesabi_id=hesap_id,
                    kart_id=kart_id,
                    kaynak_kayit_id=kayit.id,
                    sira_no=kayit.sira_no,
                    islem_tarihi=kayit.islem_tarihi,
                    islem_zamani=kayit.islem_zamani,
                    satir_turu=satir_turunu_coz(kayit.aciklama, yon),
                    yon=yon,
                    tutar=abs(kayit.tutar),
                    para_birimi=kayit.para_birimi or "TRY",
                    taksit_sirasi=alanlar.get("taksit_sirasi"),
                    toplam_taksit=alanlar.get("toplam_taksit"),
                    kart_cozumleme_yontemi=(
                        "BOLUM_BAGLAMI" if kart_id is not None else "COZULEMEDI"
                    ),
                    kalite_durumu="TAM" if kart_id is not None else "KART_BELIRSIZ",
                    aciklama=kayit.aciklama,
                    olusturan_kullanici_id=self.sistem_kullanici_id,
                )
            )
            adet += 1
        return adet, belirsiz


def kart_ekstresi_sayaclari(session: Session) -> dict[str, int]:
    """Kart ekstresi tablolarinin satir sayaclarini dondur."""

    return {
        "kart_ekstresi": session.scalar(select(func.count()).select_from(KartEkstresi)) or 0,
        "kart_ekstresi_satiri": session.scalar(select(func.count()).select_from(KartEkstresiSatiri))
        or 0,
    }
