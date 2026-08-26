"""Finansal urun projeksiyonu (gecis plani G5 ikinci asama).

Kaynak kanitindan `kurum`, `finansal_urun`, `finansal_urun_referansi`,
`banka_hesabi` ve `kart_hesabi` turetir.

**Urun kimligi DOSYADAN DEGIL, MASKELI REFERANSTAN gelir.** Ayni kartin
bes aylik ekstresi tek bir urundur; dosya basina urun uretilirse ayni
kart bes ayri "finansal urun" gorunur, donemler birbirine baglanamaz ve
mutabakat imkansizlasir.

Referans, belgenin BASLIGINDA etiketle bildirilen degerden uretilmis
anahtarli HMAC'tir (karar K-09). Tam referans hicbir kolonda saklanmaz;
sunum icin yalniz son dort hane tutulur.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.v2 import metadata as _metadata  # noqa: F401
from akilli_kasa.v2.ice_aktarma.projeksiyon_ortak import guncel_isleme_secimi
from akilli_kasa.v2.ice_aktarma.urun_referansi import KURUM_ANAHTARI, REFERANS_ANAHTARI
from akilli_kasa.v2.kaynak import BelgeOzeti, BelgeSiniflandirma, KaynakDosya, KaynakIsleme
from akilli_kasa.v2.kurum_urun import (
    BankaHesabi,
    FinansalUrun,
    FinansalUrunReferansi,
    KartHesabi,
    Kurum,
)
from akilli_kasa.v2.parserlar.kayit import PROFIL_KURUM

#: Belge ailesi -> urun turu eslemesi.
#:
#: Bir dosyanin urun turu ailesinden belirlidir; dosya adindan veya
#: klasor adindan TURETILMEZ (import sozlesmesi global kural).
AILE_URUN_TURU: dict[str, str] = {
    "BANKA_HESAP_EKSTRESI_PDF": "BANKA_HESABI",
    "BANKA_HESAP_DURUM_GORUNTUSU": "BANKA_HESABI",
    "KART_EKSTRESI_PDF": "KART_HESABI",
    "KART_DONEM_ICI_HAREKETLER_PDF": "KART_HESABI",
    "KART_DURUM_GORUNTUSU": "KART_HESABI",
    "KART_TAKSIT_GORUNTUSU": "KART_HESABI",
    "KREDI_ODEME_PLANI_XLSX": "KREDI",
    "KREDI_DURUM_GORUNTUSU": "KREDI",
}

#: Kurum kodlarinin gosterim adlari.
KURUM_ADLARI: dict[str, str] = {
    "HALKBANK": "Halkbank",
    "ISBANK": "Turkiye Is Bankasi",
    "BILINMEYEN": "Bilinmeyen Kurum",
}

#: Urun turune gore beklenen referans turu.
#:
#: Bir kart hesabinin kimligi kart son dordudur, bir banka hesabininki
#: hesap son dordudur. Yanlis turden referansla birlestirme yapilirsa
#: farkli urunler ayni kimlige duser.
URUN_TURU_REFERANS: dict[str, tuple[str, ...]] = {
    "BANKA_HESABI": ("HESAP_SONU", "IBAN_SONU"),
    "KART_HESABI": ("KART_SONU",),
    "KREDI": ("KREDI_SONU",),
}


@dataclass(frozen=True, slots=True)
class UrunProjeksiyonRaporu:
    """Urun projeksiyonu sonucu. MASKELIDIR."""

    uretilen: dict[str, int] = field(default_factory=dict)
    zaten_var: int = 0
    urunsuz_dosya: int = 0
    referanssiz_dosya: int = 0

    def toplam_uretilen(self) -> int:
        return sum(self.uretilen.values())


@dataclass(frozen=True, slots=True)
class DosyaBaglami:
    """Bir kaynak dosyanin urun cozumlemesi icin gereken kanit."""

    dosya_id: int
    urun_turu: str
    kurum_kodu: str
    referanslar: tuple[dict[str, Any], ...]

    @property
    def referans(self) -> dict[str, Any] | None:
        """Gosterim adinda kullanilan birincil referans."""

        return self.referanslar[0] if self.referanslar else None


def _platform_ozetleri(session: Session) -> dict[int, dict[str, Any]]:
    """Her isleme icin EN GUNCEL platform ozetini dondur.

    Desen registry surumu ilerledikce ayni isleme icin birden cok
    platform ozeti birikir; kimlik cozumlemesi en guncelini kullanir.
    """

    satirlar = session.execute(
        select(BelgeOzeti.kaynak_isleme_id, BelgeOzeti.alanlar, BelgeOzeti.uretici_surumu)
        .where(BelgeOzeti.uretici == "PLATFORM")
        .order_by(BelgeOzeti.kaynak_isleme_id, BelgeOzeti.id)
    ).all()
    # Artan `id` sirasinda son yazilan kazanir.
    return {isleme_id: alanlar for isleme_id, alanlar, _ in satirlar}


def dosya_baglamlari(session: Session) -> tuple[list[DosyaBaglami], int]:
    """Guncel islemelerden dosya basina urun cozumleme baglami uret.

    Ikinci deger urun URETMEYEN dosya sayisidir (bordro, kisi borcu,
    bildirim); bunlar bir eksiklik degil, beklenen durumdur.
    """

    ozetler = _platform_ozetleri(session)
    satirlar = session.execute(
        select(
            KaynakDosya.id,
            BelgeSiniflandirma.belge_ailesi,
            KaynakIsleme.isleyici_adi,
            KaynakIsleme.id,
        )
        .join(KaynakIsleme, KaynakIsleme.kaynak_dosya_id == KaynakDosya.id)
        .join(BelgeSiniflandirma, BelgeSiniflandirma.kaynak_isleme_id == KaynakIsleme.id)
        .where(KaynakIsleme.id.in_(guncel_isleme_secimi()))
        .order_by(KaynakDosya.id)
    ).all()

    baglamlar: list[DosyaBaglami] = []
    urunsuz = 0
    for dosya_id, aile, isleyici_adi, isleme_id in satirlar:
        urun_turu = AILE_URUN_TURU.get(aile)
        if urun_turu is None:
            urunsuz += 1
            continue
        alanlar = ozetler.get(isleme_id) or {}
        baglamlar.append(
            DosyaBaglami(
                dosya_id=dosya_id,
                urun_turu=urun_turu,
                kurum_kodu=(
                    PROFIL_KURUM.get(isleyici_adi)
                    or str(alanlar.get(KURUM_ANAHTARI) or "")
                    or "BILINMEYEN"
                ),
                referanslar=urun_referanslarini_sec(alanlar, urun_turu),
            )
        )
    return baglamlar, urunsuz


def urun_referanslarini_sec(alanlar: dict[str, Any], urun_turu: str) -> tuple[dict[str, Any], ...]:
    """Belgenin KENDI urununu isaret eden referanslari sec.

    Iki ayri durum vardir ve karistirilirsa urunler yanlis birlesir:

    - **Banka hesabinda ayni kimlik BIRDEN COK BICIMDE yazilir.** Bir
      belge "Hesap No :****0964" der, digeri tam IBAN yazar. Ikisinin
      HMAC'i farklidir; yalnizca biri kaydedilirse ayni hesabin iki
      belgesi birlesemez. Bu yuzden ikisi de urunun referansidir.
    - **Kart ekstresinde ana kartin yaninda EK KARTLAR da bildirilir.**
      Ek kart ayni hesabin altindaki baska bir `kart`tir, ayri bir urun
      DEGILDIR; ama hesabin kimligi de DEGILDIR. Ana kart belgenin
      basliginda yazar ve ilk sirada gelir; yalnizca o alinir. Ek
      kartlar da urun referansi sayilirsa bagimsiz bir kart hesabi,
      ek kart olarak gorundugu her belge uzerinden yanlis hesaba
      baglanir.
    """

    beklenen = URUN_TURU_REFERANS.get(urun_turu, ())
    adaylar = [
        ham
        for ham in alanlar.get(REFERANS_ANAHTARI) or []
        if isinstance(ham, dict) and ham.get("referans_turu") in beklenen
    ]
    if urun_turu == "BANKA_HESABI":
        return tuple(adaylar)
    return tuple(adaylar[:1])


@dataclass(slots=True)
class UrunProjeksiyonu:
    """Kaynak kanitindan finansal urun ve alt turlerini turetir."""

    sistem_kullanici_id: int

    def _kurumu_al(self, session: Session, kurum_kodu: str) -> Kurum:
        kurum = session.scalar(select(Kurum).where(Kurum.kurum_kodu == kurum_kodu))
        if kurum is not None:
            return kurum
        kurum = Kurum(
            kurum_kodu=kurum_kodu,
            kurum_turu="BANKA",
            durum="AKTIF",
            kisa_ad=KURUM_ADLARI.get(kurum_kodu, kurum_kodu.title()),
            olusturan_kullanici_id=self.sistem_kullanici_id,
        )
        session.add(kurum)
        session.flush()
        return kurum

    @staticmethod
    def _gorunen_ad(urun_turu: str, referans: dict[str, Any] | None, dosya_id: int) -> str:
        """Urunun gosterim adi. GERCEK numara TASIMAZ, son dort tasir."""

        if referans is not None:
            return f"{urun_turu} *{referans['referans_sonu']}"
        return f"{urun_turu} #{dosya_id}"

    def _alt_turu_olustur(self, session: Session, urun: FinansalUrun, urun_turu: str) -> str | None:
        if urun_turu == "BANKA_HESABI":
            session.add(
                BankaHesabi(
                    finansal_urun_id=urun.id,
                    hesap_turu="VADESIZ",
                    durum="AKTIF",
                    olusturan_kullanici_id=self.sistem_kullanici_id,
                )
            )
            return "banka_hesabi"
        if urun_turu == "KART_HESABI":
            session.add(
                KartHesabi(
                    finansal_urun_id=urun.id,
                    durum="AKTIF",
                    olusturan_kullanici_id=self.sistem_kullanici_id,
                )
            )
            return "kart_hesabi"
        return None

    def _referansla_bul(
        self, session: Session, referanslar: tuple[dict[str, Any], ...]
    ) -> int | None:
        """Referanslardan HERHANGI biriyle urunu bul. Birlestirme BURADA olur."""

        for referans in referanslar:
            urun_id = session.scalar(
                select(FinansalUrunReferansi.finansal_urun_id).where(
                    FinansalUrunReferansi.referans_hmac == referans["referans_hmac"],
                    FinansalUrunReferansi.hmac_anahtar_surumu == referans["hmac_anahtar_surumu"],
                )
            )
            if urun_id is not None:
                return urun_id
        return None

    def _referanslari_yaz(
        self, session: Session, urun_id: int, referanslar: tuple[dict[str, Any], ...]
    ) -> int:
        """Eksik referans satirlarini urune ekle.

        `referans_hmac` GLOBAL tekildir: ayni HMAC ikinci kez
        yazilamaz. Bu, birlestirmenin garantisidir ama ayni zamanda
        eklemeden once kontrol etmeyi zorunlu kilar.
        """

        yazilan = 0
        for referans in referanslar:
            varsa = session.scalar(
                select(FinansalUrunReferansi.id).where(
                    FinansalUrunReferansi.referans_hmac == referans["referans_hmac"],
                    FinansalUrunReferansi.hmac_anahtar_surumu == referans["hmac_anahtar_surumu"],
                )
            )
            if varsa is not None:
                continue
            session.add(
                FinansalUrunReferansi(
                    finansal_urun_id=urun_id,
                    referans_turu=referans["referans_turu"],
                    referans_sonu=referans["referans_sonu"],
                    referans_hmac=referans["referans_hmac"],
                    hmac_anahtar_surumu=referans["hmac_anahtar_surumu"],
                    kaynak_sistemi=referans["kaynak_sistemi"],
                    olusturan_kullanici_id=self.sistem_kullanici_id,
                )
            )
            yazilan += 1
        session.flush()
        return yazilan

    def _kurumu_yukselt(self, session: Session, urun_id: int, kurum_kodu: str) -> bool:
        """Urunun kurumu BILINMEYEN ise ve yeni kanit kurum bildiriyorsa guncelle.

        Ayni urunun belgeleri farkli kanit gucunde gelir: bir ekran
        goruntusu kurum adi tasimayabilir ama ayni hesabin ekstresi
        tasir. Belgeler hangi sirada islenirse islensin sonuc ayni
        olmalidir; yoksa urunun kurumu, o urune ait ILK dosyanin
        kimligine bagli bir tesaduf olur.

        Bilinen bir kurum ASLA BILINMEYEN'e dusurulmez.
        """

        if kurum_kodu == "BILINMEYEN":
            return False
        mevcut_kod = session.scalar(
            select(Kurum.kurum_kodu)
            .join(FinansalUrun, FinansalUrun.kurum_id == Kurum.id)
            .where(FinansalUrun.id == urun_id)
        )
        if mevcut_kod != "BILINMEYEN":
            return False
        urun = session.get(FinansalUrun, urun_id)
        if urun is None:
            return False
        urun.kurum_id = self._kurumu_al(session, kurum_kodu).id
        session.flush()
        return True

    def coz(self, session: Session) -> dict[int, int]:
        """Dosya -> finansal urun eslemesini coz. Yeni urun URETMEZ."""

        harita: dict[int, int] = {}
        baglamlar, _ = dosya_baglamlari(session)
        for baglam in baglamlar:
            if baglam.referanslar:
                urun_id = self._referansla_bul(session, baglam.referanslar)
            else:
                urun_id = session.scalar(
                    select(FinansalUrun.id).where(
                        FinansalUrun.gorunen_ad
                        == self._gorunen_ad(baglam.urun_turu, None, baglam.dosya_id)
                    )
                )
            if urun_id is not None:
                harita[baglam.dosya_id] = urun_id
        return harita

    def projele(self, session: Session) -> UrunProjeksiyonRaporu:
        """Kanittan urun turet. Commit ETMEZ."""

        uretilen: dict[str, int] = {
            "kurum": 0,
            "finansal_urun": 0,
            "finansal_urun_referansi": 0,
            "banka_hesabi": 0,
            "kart_hesabi": 0,
            "kurum_yukseltme": 0,
        }
        zaten_var = 0
        referanssiz = 0
        onceki_kurum = session.scalar(select(func.count()).select_from(Kurum)) or 0
        baglamlar, urunsuz = dosya_baglamlari(session)

        for baglam in baglamlar:
            if not baglam.referanslar:
                # Referans yoksa urun DOSYA BASINA ayrilir. Bu bir
                # eksikligin durust kaydidir: iki belge ayni urune ait
                # olabilir ama kanit bunu SOYLEMIYOR ve varsayilmaz.
                referanssiz += 1

            mevcut_id = self._referansla_bul(session, baglam.referanslar)
            if mevcut_id is not None:
                zaten_var += 1
                # Ayni urunun baska bir belgesi kimligi FARKLI BICIMDE
                # yazmis olabilir; eksik bicim simdi eklenir.
                uretilen["finansal_urun_referansi"] += self._referanslari_yaz(
                    session, mevcut_id, baglam.referanslar
                )
                if self._kurumu_yukselt(session, mevcut_id, baglam.kurum_kodu):
                    uretilen["kurum_yukseltme"] += 1
                continue

            gorunen_ad = self._gorunen_ad(baglam.urun_turu, baglam.referans, baglam.dosya_id)
            if not baglam.referanslar and session.scalar(
                select(FinansalUrun.id).where(FinansalUrun.gorunen_ad == gorunen_ad)
            ):
                # Referanssiz yolda tekillik gosterim adiyla saglanir.
                # Referansli yolda ADA BAKILMAZ: ayni son dorde sahip
                # iki farkli urun olabilir ve gosterim adi cakismasi
                # onlari SESSIZCE birlestirir. Kimlik yalniz HMAC'tir.
                zaten_var += 1
                continue

            kurum = self._kurumu_al(session, baglam.kurum_kodu)
            urun = FinansalUrun(
                kurum_id=kurum.id,
                urun_turu=baglam.urun_turu,
                durum="AKTIF",
                gorunen_ad=gorunen_ad[:150],
                para_birimi="TRY",
                olusturan_kullanici_id=self.sistem_kullanici_id,
            )
            session.add(urun)
            session.flush()
            uretilen["finansal_urun"] += 1

            uretilen["finansal_urun_referansi"] += self._referanslari_yaz(
                session, urun.id, baglam.referanslar
            )

            alt_tur = self._alt_turu_olustur(session, urun, baglam.urun_turu)
            if alt_tur:
                uretilen[alt_tur] += 1
            session.flush()

        sonraki_kurum = session.scalar(select(func.count()).select_from(Kurum)) or 0
        uretilen["kurum"] = sonraki_kurum - onceki_kurum

        return UrunProjeksiyonRaporu(
            uretilen=uretilen,
            zaten_var=zaten_var,
            urunsuz_dosya=urunsuz,
            referanssiz_dosya=referanssiz,
        )


def dosya_urun_haritasi(session: Session) -> dict[int, int]:
    """Kaynak dosya kimligi -> finansal urun kimligi eslemesi.

    Bag, urunun `gorunen_ad`i ya da referans HMAC'i uzerinden degil,
    URUN PROJEKSIYONUNUN KENDI cozumleme yoluyla kurulur; boylece
    projeksiyon ile harita ayrisamaz.
    """

    return UrunProjeksiyonu(sistem_kullanici_id=0).coz(session)


def urun_sayaclari(session: Session) -> dict[str, int]:
    """Urun tablolarinin satir sayaclarini dondur."""

    return {
        "kurum": session.scalar(select(func.count()).select_from(Kurum)) or 0,
        "finansal_urun": session.scalar(select(func.count()).select_from(FinansalUrun)) or 0,
        "finansal_urun_referansi": session.scalar(
            select(func.count()).select_from(FinansalUrunReferansi)
        )
        or 0,
        "banka_hesabi": session.scalar(select(func.count()).select_from(BankaHesabi)) or 0,
        "kart_hesabi": session.scalar(select(func.count()).select_from(KartHesabi)) or 0,
    }
