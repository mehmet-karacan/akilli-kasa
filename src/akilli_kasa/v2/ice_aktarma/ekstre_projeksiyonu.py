"""Hesap ekstresi projeksiyonu (gecis plani G5 ucuncu asama).

`belge_ozeti` ve `kaynak_kayit` satirlarindan `hesap_ekstresi` ve
`hesap_ekstresi_satiri` turetir.

Bir ekstre yalnizca acilis ve kapanis bakiyesi BILINIYORSA projelenir.
Sema bu iki alani zorunlu tutar ve bu dogrudur: acilis bakiyesi
bilinmeyen bir ekstre, satirlariyla birlikte bir donemi tarif ETMEZ.
Bakiye zinciri kanitlanamamis belgelerde bu degerler UYDURULMAZ;
belge projelenmez, satirlari kaynak kaniti olarak yerinde kalir ve
rapor bunu sayar.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.v2 import metadata as _metadata  # noqa: F401
from akilli_kasa.v2.hesap_kaniti import HesapEkstresi, HesapEkstresiSatiri
from akilli_kasa.v2.ice_aktarma.projeksiyon_ortak import guncel_isleme_secimi
from akilli_kasa.v2.ice_aktarma.urun_projeksiyonu import dosya_urun_haritasi
from akilli_kasa.v2.kaynak import BelgeOzeti, BelgeSiniflandirma, KaynakIsleme, KaynakKayit
from akilli_kasa.v2.kurum_urun import BankaHesabi

#: Hesap ekstresi satirlarini ureten belge ailesi.
HESAP_EKSTRESI_AILESI = "BANKA_HESAP_EKSTRESI_PDF"

#: Aciklama anahtar kelimesi -> satir turu.
#:
#: Siralama ONEMLIDIR: ilk eslesen kazanir. Ozel olan once gelir; ornegin
#: "KREDI KARTI BORC ODEME" hem kart odemesi hem otomatik odeme
#: gorunebilir ve kart odemesi daha bilgilendiricidir.
#:
#: Hicbir kalip eslesmezse tur 'DIGER' kalir. Bu bir BASARISIZLIK
#: DEGILDIR: ham aciklama kaynak kaydinda durur ve siniflandirma
#: sonradan zenginlestirilebilir. Zorlama esleme, yanlis kategorilenmis
#: harcamadan daha kotudur.
SATIR_TURU_KALIPLARI: tuple[tuple[str, str], ...] = (
    ("KART_ODEMESI", r"KRE\.?KART|KREDI\s*KARTI|KART\s*BOR[CÇ]|EKSTRE\s*[OÖ]DEME"),
    ("MAAS", r"MAA[SŞ]|[UÜ]CRET\s*[OÖ]DEMES[Iİ]|BORDRO"),
    ("FAIZ", r"FA[Iİ]Z"),
    ("VERGI", r"VERG[Iİ]|BSMV|KKDF|STOPAJ"),
    ("UCRET", r"[UÜ]CRET|KOM[Iİ]SYON|MASRAF|A[Iİ]DAT"),
    ("FAST", r"\bFAST\b"),
    ("EFT", r"\bEFT\b"),
    ("HAVALE", r"HAVALE|V[Iİ]RMAN|AKTARIM"),
    ("OTOMATIK_ODEME", r"OTO\.?\s*TAH|OTOMAT[Iİ]K\s*[OÖ]DEME|FATURA"),
    ("NAKIT", r"PARA\s*[CÇ]EKME|NAK[Iİ]T|ATM"),
)

_DERLENMIS_KALIPLAR: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (tur, re.compile(kalip, re.IGNORECASE)) for tur, kalip in SATIR_TURU_KALIPLARI
)


def satir_turunu_coz(aciklama: str | None) -> str:
    """Aciklamadan ekstre satir turunu coz. Eslesme yoksa 'DIGER'."""

    if not aciklama:
        return "DIGER"
    for tur, kalip in _DERLENMIS_KALIPLAR:
        if kalip.search(aciklama):
            return tur
    return "DIGER"


@dataclass(frozen=True, slots=True)
class EkstreProjeksiyonRaporu:
    """Ekstre projeksiyonu sonucu. MASKELIDIR."""

    uretilen: dict[str, int] = field(default_factory=dict)
    zaten_var: int = 0
    bakiyesiz_belge: int = 0
    donemsiz_belge: int = 0
    hesapsiz_belge: int = 0

    def toplam_uretilen(self) -> int:
        return sum(self.uretilen.values())


def _tarih(ham: object) -> date | None:
    if not isinstance(ham, str):
        return None
    try:
        return date.fromisoformat(ham)
    except ValueError:
        return None


def _para(ham: object) -> Decimal | None:
    if not isinstance(ham, str):
        return None
    try:
        return Decimal(ham)
    except ArithmeticError:
        return None


@dataclass(slots=True)
class HesapEkstresiProjeksiyonu:
    """Kaynak kanitindan hesap ekstresi ve satirlarini turetir."""

    sistem_kullanici_id: int

    def projele(self, session: Session) -> EkstreProjeksiyonRaporu:
        """Ekstreleri turet. Commit ETMEZ."""

        urun_haritasi = dosya_urun_haritasi(session)
        hesap_haritasi = {
            urun_id: hesap_id
            for hesap_id, urun_id in session.execute(
                select(BankaHesabi.id, BankaHesabi.finansal_urun_id)
            ).all()
        }

        belgeler = session.execute(
            select(BelgeOzeti, KaynakIsleme.id, KaynakIsleme.kaynak_dosya_id)
            .join(KaynakIsleme, KaynakIsleme.id == BelgeOzeti.kaynak_isleme_id)
            .join(
                BelgeSiniflandirma,
                BelgeSiniflandirma.kaynak_isleme_id == KaynakIsleme.id,
            )
            .where(
                BelgeSiniflandirma.belge_ailesi == HESAP_EKSTRESI_AILESI,
                KaynakIsleme.id.in_(guncel_isleme_secimi()),
                # Yalniz PARSER ozeti; PLATFORM satiri urun referans
                # kaniti tasir ve donem/bakiye bildirmez.
                BelgeOzeti.uretici == "PARSER",
            )
            .order_by(KaynakIsleme.id)
        ).all()

        uretilen = {"hesap_ekstresi": 0, "hesap_ekstresi_satiri": 0}
        zaten_var = 0
        bakiyesiz = 0
        donemsiz = 0
        hesapsiz = 0

        for ozet, isleme_id, dosya_id in belgeler:
            alanlar = ozet.alanlar
            donem_bas = _tarih(alanlar.get("donem_baslangici"))
            donem_bit = _tarih(alanlar.get("donem_bitisi"))
            if donem_bas is None or donem_bit is None:
                donemsiz += 1
                continue

            acilis = _para(alanlar.get("acilis_bakiyesi"))
            kapanis = _para(alanlar.get("kapanis_bakiyesi"))
            if acilis is None or kapanis is None:
                # Bakiye zinciri kanitlanamadi; ekstre UYDURULMAZ.
                bakiyesiz += 1
                continue

            celisen = int(alanlar.get("zincir_celisen_satir") or 0)
            if celisen:
                # **Zinciri celisen belgenin acilis/kapanis bakiyesi
                # TURETILEMEZ.** Acilis, kronolojik ilk satirin
                # bakiyesinden geri hesaplanir ve kapanis son satirdan
                # okunur; aradaki zincir kopuksa bu iki ucun arasindaki
                # satirlarin neti farki KAPATMAZ (invariant I-H1).
                #
                # Olculen gercek durum: bir Is Bankasi hesabinin IKI
                # bakiyesi var (vadesiz ve ek hesap/KMH) ve hareketlerin
                # bir kismi ek hesabi hareketlendiriyor. Tek zincirli
                # model bu hesaba UYMUYOR; fark 79.662,80 cikiyor.
                #
                # Ekstre BASLIGI projelenmez ama satirlar KAYBOLMAZ:
                # kaynak kaydi olarak duruyorlar ve canonical `islem`
                # olarak zaten projeleniyorlar. Kaybedilen tek sey,
                # dogrulanamayan bir acilis/kapanis iddiasidir.
                bakiyesiz += 1
                continue

            urun_id = urun_haritasi.get(dosya_id)
            hesap_id = hesap_haritasi.get(urun_id) if urun_id is not None else None
            if hesap_id is None:
                hesapsiz += 1
                continue

            mevcut = session.scalar(
                select(HesapEkstresi.id).where(
                    HesapEkstresi.banka_hesabi_id == hesap_id,
                    HesapEkstresi.donem_baslangici == donem_bas,
                    HesapEkstresi.donem_bitisi == donem_bit,
                    HesapEkstresi.kaynak_dosya_id == dosya_id,
                )
            )
            if mevcut is not None:
                zaten_var += 1
                continue

            ekstre = HesapEkstresi(
                banka_hesabi_id=hesap_id,
                kaynak_dosya_id=dosya_id,
                donem_baslangici=donem_bas,
                donem_bitisi=donem_bit,
                acilis_bakiyesi=acilis,
                kapanis_bakiyesi=kapanis,
                para_birimi=str(alanlar.get("para_birimi") or "TRY")[:3],
                olusturan_kullanici_id=self.sistem_kullanici_id,
            )
            session.add(ekstre)
            session.flush()
            uretilen["hesap_ekstresi"] += 1
            uretilen["hesap_ekstresi_satiri"] += self._satirlari_yaz(session, ekstre, isleme_id)
            session.flush()

        return EkstreProjeksiyonRaporu(
            uretilen=uretilen,
            zaten_var=zaten_var,
            bakiyesiz_belge=bakiyesiz,
            donemsiz_belge=donemsiz,
            hesapsiz_belge=hesapsiz,
        )

    def _satirlari_yaz(self, session: Session, ekstre: HesapEkstresi, isleme_id: int) -> int:
        """Ekstre satirlarini kaynak kayitlardan yaz."""

        kayitlar = session.scalars(
            select(KaynakKayit)
            .where(
                KaynakKayit.kaynak_isleme_id == isleme_id,
                KaynakKayit.kayit_turu == "HESAP_HAREKETI",
            )
            .order_by(KaynakKayit.sira_no)
        ).all()

        adet = 0
        for kayit in kayitlar:
            if kayit.tutar is None or kayit.tutar == 0 or kayit.islem_tarihi is None:
                # Tutarsiz ya da tarihsiz satir ekstre satiri OLAMAZ;
                # kaynak kaydi olarak yerinde kalir.
                continue
            alanlar = kayit.ham_alanlar or {}
            session.add(
                HesapEkstresiSatiri(
                    hesap_ekstresi_id=ekstre.id,
                    kaynak_kayit_id=kayit.id,
                    sira_no=kayit.sira_no,
                    islem_tarihi=kayit.islem_tarihi,
                    islem_zamani=kayit.islem_zamani,
                    satir_turu=satir_turunu_coz(kayit.aciklama),
                    yon="+" if alanlar.get("yon") == "+" else "-",
                    tutar=abs(kayit.tutar),
                    para_birimi=kayit.para_birimi or ekstre.para_birimi,
                    satir_sonrasi_bakiye=_para(alanlar.get("satir_sonrasi_bakiye")),
                    aciklama=kayit.aciklama,
                    olusturan_kullanici_id=self.sistem_kullanici_id,
                )
            )
            adet += 1
        return adet


def ekstre_sayaclari(session: Session) -> dict[str, int]:
    """Ekstre tablolarinin satir sayaclarini dondur."""

    return {
        "hesap_ekstresi": session.scalar(select(func.count()).select_from(HesapEkstresi)) or 0,
        "hesap_ekstresi_satiri": session.scalar(
            select(func.count()).select_from(HesapEkstresiSatiri)
        )
        or 0,
    }
