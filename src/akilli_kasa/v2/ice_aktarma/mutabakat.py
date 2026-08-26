"""Mutabakat aday uretimi (gecis plani G5 dorduncu asama).

Iki ayri belgede gorulen AYNI ekonomik olayi eslestirir ve `mutabakat_adayi`
satirlari uretir.

**Bu modul HICBIR ADAYI ONAYLAMAZ.** Ilk importta otomatik onay
KAPALIDIR (risk R-05): esik, gercek eslesme dagilimi olculmeden
secilemez. Modulun gorevi adaylari ve skor dagilimini uretmektir; esigi
secmek ve onaylamak ayri bir karardir ve `mutabakat_karari` uzerinden
kaydedilir.

Uretilen aday turleri:

- `DONEM_ICI_EKSTRE`: Donem ici hareket listesindeki bir harcama, ay
  sonunda ekstrede TEKRAR gorunur. Eslesmezse ayni harcama canonical
  katmanda IKI KEZ sayilir.
- `KART_ODEMESI`: Hesaptan yapilan kart borcu odemesi, hesap ekstresinde
  cikis, kart ekstresinde alacak olarak yazar. Bu iki ayak
  birlestirilene kadar hicbiri TRANSFER olarak etiketlenemez
  (invariant I-C2).
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.v2 import metadata as _metadata  # noqa: F401
from akilli_kasa.v2.hareket import MutabakatAdayi
from akilli_kasa.v2.ice_aktarma.projeksiyon_ortak import guncel_isleme_secimi
from akilli_kasa.v2.ice_aktarma.urun_projeksiyonu import dosya_urun_haritasi
from akilli_kasa.v2.kaynak import BelgeSiniflandirma, KaynakIsleme, KaynakKayit
from akilli_kasa.v2.personel import BordroKalemi, BordroKaydi

#: Donem ici (gecici) hareket bildiren belge ailesi.
DONEM_ICI_AILESI = "KART_DONEM_ICI_HAREKETLER_PDF"

#: Kesinlesmis kart ekstresi ailesi.
KART_EKSTRESI_AILESI = "KART_EKSTRESI_PDF"

#: Hesap ekstresi ailesi.
HESAP_EKSTRESI_AILESI = "BANKA_HESAP_EKSTRESI_PDF"

#: Bordro net odemesinin bankaya yansimasi icin kabul edilen gun
#: penceresi.
#:
#: Maas, donemin son gunuyle sonraki ayin ilk gunleri arasinda yatar.
#: Pencere dar tutulursa gec yatan maas kacar; genis tutulursa ayni
#: tutarli baska bir girisle karisir.
BORDRO_GUN_TOLERANSI = 12

#: Kart odemesinin iki ayagi arasinda kabul edilen azami gun farki.
#:
#: Odeme hesaptan cikar ve karta ayni gun ya da bir sonraki is gunu
#: yansir. Pencere genisletilirse ayni tutarli baska odemelerle
#: karisir; daraltilirsa hafta sonuna denk gelen odemeler kacar.
KART_ODEMESI_GUN_TOLERANSI = 3

#: Tek adayli eslesmenin skoru.
TEKIL_SKOR = Decimal("0.9500")

#: Coklu adayli (belirsiz) eslesmenin skoru.
#:
#: Ayni gun ayni tutarli iki ayri harcama gercekten olur (iki kez toplu
#: tasima gecisi gibi). Boyle bir grupta hangi satirin hangisiyle
#: eslestigi BILINEMEZ; aday yine de uretilir cunku toplam duzeyinde
#: eslesme dogrudur, ama skor bunu soyler.
BELIRSIZ_SKOR = Decimal("0.6000")


@dataclass(frozen=True, slots=True)
class AdayKaydi:
    """Eslesmeye giren tek kaynak kayit."""

    kayit_id: int
    urun_id: int | None
    islem_tarihi: date
    tutar: Decimal
    yon: str


@dataclass(frozen=True, slots=True)
class MutabakatRaporu:
    """Aday uretimi sonucu. MASKELIDIR."""

    uretilen: dict[str, int] = field(default_factory=dict)
    zaten_var: int = 0
    kapatilan_eskimis: int = 0
    skor_dagilimi: dict[str, int] = field(default_factory=dict)
    #: Aday turu -> (sol kayit sayisi, sag kayit sayisi, ortusen gun).
    #:
    #: Sifir aday iki cok farkli sey demek olabilir: eslesme aranmis ama
    #: bulunamamis, ya da eslesecek bir sey ZATEN YOK. Kapsam bu ikisini
    #: ayirir; olcumsuz bir sifir yaniltir.
    kapsam: dict[str, tuple[int, int, int]] = field(default_factory=dict)

    def toplam_uretilen(self) -> int:
        return sum(self.uretilen.values())


def _kayitlari_al(session: Session, aileler: tuple[str, ...]) -> list[AdayKaydi]:
    """Belirtilen ailelerin guncel, tutarli kaynak kayitlarini getir."""

    urun_haritasi = dosya_urun_haritasi(session)
    satirlar = session.execute(
        select(KaynakKayit, KaynakIsleme.kaynak_dosya_id)
        .join(KaynakIsleme, KaynakIsleme.id == KaynakKayit.kaynak_isleme_id)
        .join(BelgeSiniflandirma, BelgeSiniflandirma.kaynak_isleme_id == KaynakIsleme.id)
        .where(
            BelgeSiniflandirma.belge_ailesi.in_(aileler),
            KaynakIsleme.id.in_(guncel_isleme_secimi()),
            KaynakKayit.tutar.is_not(None),
            KaynakKayit.islem_tarihi.is_not(None),
        )
        .order_by(KaynakKayit.id)
    ).all()

    kayitlar: list[AdayKaydi] = []
    for kayit, dosya_id in satirlar:
        if not kayit.tutar or kayit.islem_tarihi is None:
            continue
        alanlar = kayit.ham_alanlar or {}
        kayitlar.append(
            AdayKaydi(
                kayit_id=kayit.id,
                urun_id=urun_haritasi.get(dosya_id),
                islem_tarihi=kayit.islem_tarihi,
                tutar=abs(kayit.tutar),
                yon="+" if alanlar.get("yon") == "+" else "-",
            )
        )
    return kayitlar


def _grupla(
    kayitlar: list[AdayKaydi],
) -> dict[tuple[int | None, date, Decimal, str], list[AdayKaydi]]:
    """Kayitlari (urun, tarih, tutar, yon) anahtariyla grupla."""

    gruplar: dict[tuple[int | None, date, Decimal, str], list[AdayKaydi]] = defaultdict(list)
    for kayit in kayitlar:
        gruplar[(kayit.urun_id, kayit.islem_tarihi, kayit.tutar, kayit.yon)].append(kayit)
    return gruplar


def _bordro_kapsami(session: Session, hesap: list[AdayKaydi]) -> tuple[int, int, int]:
    """Bordro donemleriyle hesap ekstresi tarihlerinin ortusmesi.

    Bordro bir DONEMDIR, tekil bir tarih degil; bu yuzden ortusme
    genel yardimciyla hesaplanamaz. Sifir yazip gecmek ise yaniltir:
    "eslesme bulunamadi" ile "eslesecek donem zaten yok" ayni sey
    degildir.
    """

    girisler = [kayit for kayit in hesap if kayit.yon == "+"]
    donemler = session.execute(select(BordroKaydi.donem_yili, BordroKaydi.donem_ayi)).all()
    if not girisler or not donemler:
        return len(donemler), len(girisler), 0

    bas = min(kayit.islem_tarihi for kayit in girisler)
    bit = max(kayit.islem_tarihi for kayit in girisler)
    ortusen = sum(1 for yil, ay in donemler if bas <= date(yil, ay, 28) <= bit)
    return len(donemler), len(girisler), ortusen


def _ortusen_gun(sol: list[AdayKaydi], sag: list[AdayKaydi]) -> int:
    """Iki kayit kumesinin tarih araliklarinin ortustugu gun sayisi.

    Eslesme ancak ortusen bir donemde MUMKUNDUR. Ortusme sifirsa aday
    uretilmemis olmasi bir eksiklik degil, verinin kendisidir.
    """

    if not sol or not sag:
        return 0
    bas = max(min(k.islem_tarihi for k in sol), min(k.islem_tarihi for k in sag))
    bit = min(max(k.islem_tarihi for k in sol), max(k.islem_tarihi for k in sag))
    return max(0, (bit - bas).days + 1)


@dataclass(slots=True)
class MutabakatMotoru:
    """Kaynak kayitlar arasinda eslesme adayi uretir. ONAY VERMEZ."""

    sistem_kullanici_id: int

    def _eskimisleri_kapat(self, session: Session) -> int:
        """Kaynak kaydi eskimis adaylari kapat.

        Parser surumu ilerledigi zaman ayni belgeden YENI kaynak
        kayitlari uretilir; eski kayitlar yerinde kalir (APPEND_ONLY).
        Onlara bagli adaylar da yerinde kalirsa her import sonrasi aday
        sayisi ikiye katlanir ve kullanici ayni eslesmeyi tekrar tekrar
        gorur.

        Aday DURUM_GECISLI oldugu icin silinmez, REDDEDILDI'ye alinir
        ve gerekcesi yazilir: reddin nedeni eslesmenin yanlisligi degil,
        kanitinin eskimesidir ve bu ayrim gerekcede acikca durur.
        """

        guncel = select(KaynakKayit.id).where(
            KaynakKayit.kaynak_isleme_id.in_(guncel_isleme_secimi())
        )
        eskimis = list(
            session.scalars(
                select(MutabakatAdayi).where(
                    MutabakatAdayi.durum == "ACIK",
                    (MutabakatAdayi.sol_kaynak_kayit_id.not_in(guncel))
                    | (MutabakatAdayi.sag_kaynak_kayit_id.not_in(guncel)),
                )
            )
        )
        for aday in eskimis:
            aday.durum = "REDDEDILDI"
            aday.gerekce = (
                "Kaynak kaydi eskimis parser surumunden; eslesme yanlis oldugu "
                "icin degil KANITI ESKIDIGI icin kapatildi."
            )
        session.flush()
        return len(eskimis)

    def adaylari_uret(self, session: Session) -> MutabakatRaporu:
        """Butun aday turlerini uret. Commit ETMEZ."""

        kapatilan = self._eskimisleri_kapat(session)

        uretilen = {"DONEM_ICI_EKSTRE": 0, "KART_ODEMESI": 0, "BORDRO_BANKA": 0}
        dagilim: dict[str, int] = defaultdict(int)
        zaten_var = 0

        mevcut = {
            (sol, sag)
            for sol, sag in session.execute(
                select(MutabakatAdayi.sol_kaynak_kayit_id, MutabakatAdayi.sag_kaynak_kayit_id)
            ).all()
        }

        gecici = _kayitlari_al(session, (DONEM_ICI_AILESI,))
        kesin = _kayitlari_al(session, (KART_EKSTRESI_AILESI,))
        hesap = _kayitlari_al(session, (HESAP_EKSTRESI_AILESI,))
        kapsam = {
            "DONEM_ICI_EKSTRE": (
                len(gecici),
                len(kesin),
                _ortusen_gun(gecici, kesin),
            ),
            "KART_ODEMESI": (len(hesap), len(kesin), _ortusen_gun(hesap, kesin)),
            # BORDRO_BANKA'da ucuncu deger GUN degil, hesap ekstresi
            # araligina DUSEN BORDRO DONEMI sayisidir.
            "BORDRO_BANKA": _bordro_kapsami(session, hesap),
        }

        for aday_turu, eslesmeler in (
            ("DONEM_ICI_EKSTRE", self._donem_ici_eslesmeleri(session)),
            ("KART_ODEMESI", self._kart_odemesi_eslesmeleri(session)),
            ("BORDRO_BANKA", self._bordro_banka_eslesmeleri(session)),
        ):
            for sol, sag, skor, gerekce in eslesmeler:
                if sol == sag:
                    # Bir kaydin kendisiyle eslesmesi bir eslesme
                    # DEGILDIR. Sema bunu zaten reddeder ama motorun
                    # gecersiz aday uretip veritabanina patlatmasi,
                    # butun import'u sonlandirir.
                    continue
                if (sol, sag) in mevcut or (sag, sol) in mevcut:
                    zaten_var += 1
                    continue
                mevcut.add((sol, sag))
                session.add(
                    MutabakatAdayi(
                        sol_kaynak_kayit_id=sol,
                        sag_kaynak_kayit_id=sag,
                        aday_turu=aday_turu,
                        skor=skor,
                        # Otomatik onay KAPALI (risk R-05); her aday
                        # ACIK dogar ve karar ayri kaydedilir.
                        durum="ACIK",
                        gerekce=gerekce,
                        olusturan_kullanici_id=self.sistem_kullanici_id,
                    )
                )
                uretilen[aday_turu] += 1
                dagilim[str(skor)] += 1
        session.flush()

        return MutabakatRaporu(
            uretilen=dict(uretilen),
            zaten_var=zaten_var,
            skor_dagilimi=dict(dagilim),
            kapsam=kapsam,
            kapatilan_eskimis=kapatilan,
        )

    def _donem_ici_eslesmeleri(self, session: Session) -> list[tuple[int, int, Decimal, str]]:
        """Donem ici hareketi, ekstredeki kesinlesmis satiriyla eslestir.

        Ayni kartin ayni gununde ayni tutarli birden cok harcamasi
        gercekten olur; boyle bir grupta hangi satirin hangisiyle
        eslestigi bilinemez ama TOPLAM duzeyinde eslesme dogrudur.
        Aday yine uretilir, skor belirsizligi bildirir.
        """

        gecici = _grupla(_kayitlari_al(session, (DONEM_ICI_AILESI,)))
        kesin = _grupla(_kayitlari_al(session, (KART_EKSTRESI_AILESI,)))

        eslesmeler: list[tuple[int, int, Decimal, str]] = []
        for anahtar, sol_liste in gecici.items():
            sag_liste = kesin.get(anahtar)
            if not sag_liste:
                continue
            belirsiz = len(sol_liste) > 1 or len(sag_liste) > 1
            skor = BELIRSIZ_SKOR if belirsiz else TEKIL_SKOR
            gerekce = f"Ayni urun, tarih, tutar ve yon; grup {len(sol_liste)}x{len(sag_liste)}"
            for sol, sag in zip(sol_liste, sag_liste, strict=False):
                eslesmeler.append((sol.kayit_id, sag.kayit_id, skor, gerekce))
        return eslesmeler

    def _bordro_banka_eslesmeleri(self, session: Session) -> list[tuple[int, int, Decimal, str]]:
        """Bordro net odemesini bankadaki maas girisiyle eslestir.

        **Bordro bir ODEME KANITI DEGILDIR.** Bordro "su kadar odenecek"
        der; paranin gercekten yattigini yalnizca hesap ekstresi
        gosterir. Iki kanit eslestirilene kadar bordro bir BEKLENTI,
        banka girisi ise KAYNAGI BILINMEYEN bir gelirdir.

        Eslesme, bordronun kaynak kaydi ile hesap hareketinin kaynak
        kaydi arasinda kurulur; iki taraf da HAM KANITTIR.
        """

        bordrolar = session.execute(
            select(BordroKaydi.net_odenen, BordroKaydi.donem_yili, BordroKaydi.donem_ayi).order_by(
                BordroKaydi.donem_yili, BordroKaydi.donem_ayi
            )
        ).all()
        if not bordrolar:
            return []

        # Bordronun kaynak kaydi kalem uzerinden bulunur; donem basina
        # ilk kalem temsilci olarak kullanilir.
        kalem_kayitlari = {
            (yil, ay): kayit_id
            for kayit_id, yil, ay in session.execute(
                select(
                    func.min(BordroKalemi.kaynak_kayit_id),
                    BordroKaydi.donem_yili,
                    BordroKaydi.donem_ayi,
                )
                .join(BordroKaydi, BordroKaydi.id == BordroKalemi.bordro_kaydi_id)
                .where(BordroKalemi.kaynak_kayit_id.is_not(None))
                .group_by(BordroKaydi.donem_yili, BordroKaydi.donem_ayi)
            ).all()
        }

        girisler = [
            kayit for kayit in _kayitlari_al(session, (HESAP_EKSTRESI_AILESI,)) if kayit.yon == "+"
        ]

        kullanilan: set[int] = set()
        eslesmeler: list[tuple[int, int, Decimal, str]] = []
        for net, yil, ay in bordrolar:
            kaynak_id = kalem_kayitlari.get((yil, ay))
            if kaynak_id is None:
                continue
            # Maas donem SONUNDA ya da sonraki ayin basinda yatar.
            donem_sonu = date(yil, ay, 28)
            adaylar = [
                giris
                for giris in girisler
                if giris.kayit_id not in kullanilan
                and giris.tutar == Decimal(str(net))
                and 0 <= (giris.islem_tarihi - donem_sonu).days <= BORDRO_GUN_TOLERANSI
            ]
            if not adaylar:
                continue
            adaylar.sort(key=lambda k: (k.islem_tarihi - donem_sonu).days)
            secilen = adaylar[0]
            kullanilan.add(secilen.kayit_id)
            gun = (secilen.islem_tarihi - donem_sonu).days
            eslesmeler.append(
                (
                    kaynak_id,
                    secilen.kayit_id,
                    TEKIL_SKOR if len(adaylar) == 1 else BELIRSIZ_SKOR,
                    f"Bordro {yil}-{ay:02d} net odemesi, {gun} gun sonra ayni tutarda giris",
                )
            )
        return eslesmeler

    def _kart_odemesi_eslesmeleri(self, session: Session) -> list[tuple[int, int, Decimal, str]]:
        """Hesaptan kart odemesini, kart ekstresindeki alacakla eslestir.

        Iki ayak FARKLI URUNLERDEDIR: cikis banka hesabinda, alacak kart
        hesabinda. Tarihler ayni gun olmayabilir; odeme karta bir sonraki
        is gunu yansiyabilir.
        """

        hesap = [
            kayit for kayit in _kayitlari_al(session, (HESAP_EKSTRESI_AILESI,)) if kayit.yon == "-"
        ]
        kart = [
            kayit
            for kayit in _kayitlari_al(session, (KART_EKSTRESI_AILESI, DONEM_ICI_AILESI))
            if kayit.yon == "+"
        ]

        kart_indeksi: dict[Decimal, list[AdayKaydi]] = defaultdict(list)
        for kayit in kart:
            kart_indeksi[kayit.tutar].append(kayit)

        kullanilan: set[int] = set()
        eslesmeler: list[tuple[int, int, Decimal, str]] = []
        for cikis in hesap:
            adaylar = [
                kayit
                for kayit in kart_indeksi.get(cikis.tutar, ())
                if kayit.kayit_id not in kullanilan
                and abs((kayit.islem_tarihi - cikis.islem_tarihi).days)
                <= KART_ODEMESI_GUN_TOLERANSI
            ]
            if not adaylar:
                continue
            adaylar.sort(key=lambda k: abs((k.islem_tarihi - cikis.islem_tarihi).days))
            secilen = adaylar[0]
            kullanilan.add(secilen.kayit_id)
            gun_farki = abs((secilen.islem_tarihi - cikis.islem_tarihi).days)
            skor = TEKIL_SKOR if len(adaylar) == 1 and gun_farki == 0 else BELIRSIZ_SKOR
            eslesmeler.append(
                (
                    cikis.kayit_id,
                    secilen.kayit_id,
                    skor,
                    f"Ayni tutar, {gun_farki} gun fark, {len(adaylar)} aday",
                )
            )
        return eslesmeler


def mutabakat_sayaclari(session: Session) -> dict[str, int]:
    """Mutabakat tablolarinin satir sayaclarini dondur."""

    return {
        "mutabakat_adayi": session.scalar(select(func.count()).select_from(MutabakatAdayi)) or 0,
    }
