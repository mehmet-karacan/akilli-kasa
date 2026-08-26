"""Finansal urun projeksiyonu (gecis plani G5 ikinci asama).

Kaynak kanitindan `kurum`, `finansal_urun`, `banka_hesabi` ve
`kart_hesabi` turetir. Urun kimligi DOSYA ADINDAN DEGIL, kanit
zincirindeki belge ailesi ve kurum capasindan gelir.

Bir kaynak dosyanin urunu, o dosyadan turemis butun kayitlar icin
aynidir: bir hesap ekstresi tek bir hesaba, bir kart ekstresi tek bir
kart hesabina aittir. Bu yuzden urun DOSYA DUZEYINDE cozumlenir.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.v2 import metadata as _metadata  # noqa: F401
from akilli_kasa.v2.ice_aktarma.projeksiyon_ortak import guncel_isleme_secimi
from akilli_kasa.v2.kaynak import BelgeSiniflandirma, KaynakDosya, KaynakIsleme
from akilli_kasa.v2.kurum_urun import (
    BankaHesabi,
    FinansalUrun,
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


@dataclass(frozen=True, slots=True)
class UrunProjeksiyonRaporu:
    """Urun projeksiyonu sonucu. MASKELIDIR."""

    uretilen: dict[str, int] = field(default_factory=dict)
    zaten_var: int = 0
    urunsuz_dosya: int = 0

    def toplam_uretilen(self) -> int:
        return sum(self.uretilen.values())


@dataclass(slots=True)
class UrunProjeksiyonu:
    """Kaynak dosyalardan finansal urun ve alt turlerini turetir.

    **Urun DOSYA BASINA bir kez cozumlenir.** Ayni dosyadan turemis
    butun kayitlar ayni urune aittir; bu kural bir hesap ekstresinin tek
    hesaba, bir kart ekstresinin tek kart hesabina ait olmasindan gelir.
    """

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
    def _kurum_kodu(isleyici_adi: str) -> str:
        """Kurum kodunu ISLEYEN PARSER PROFILINDEN coz.

        Kurum, `gorunen_ad`dan cikarilamaz: `gorunen_ad` turetilmis bir
        etikettir (aile + sha256 onodu) ve kurum adi TASIMAZ. Gercek
        kanit, dosyanin hangi profille islendigidir; metin tabanli
        profillerde bu, kurum dedektorunun belge metninde eslesmis
        olmasi demektir (bkz. `PROFIL_KURUM`).

        Profil kurum bildirmiyorsa `BILINMEYEN` kalir ve TAHMIN EDILMEZ.
        """

        return PROFIL_KURUM.get(isleyici_adi) or "BILINMEYEN"

    def _urun_anahtari(self, dosya: KaynakDosya, aile: str) -> str:
        """Bir dosyanin urun kimligi anahtari.

        Ayni urune ait birden cok belge ayni anahtari uretmelidir.
        Su asamada dosya bazinda ayrilir; gercek referans eslesmesi
        `finansal_urun_referansi` uzerinden Faz E'nin ilerleyen
        adiminda kurulur.
        """

        return f"{aile}:{dosya.manifest_yol_hmac[:16]}"

    def _urunu_olustur(
        self, session: Session, kurum: Kurum, urun_turu: str, gorunen_ad: str
    ) -> FinansalUrun:
        urun = FinansalUrun(
            kurum_id=kurum.id,
            urun_turu=urun_turu,
            durum="AKTIF",
            gorunen_ad=gorunen_ad[:150],
            para_birimi="TRY",
            olusturan_kullanici_id=self.sistem_kullanici_id,
        )
        session.add(urun)
        session.flush()
        return urun

    def _alt_turu_olustur(self, session: Session, urun: FinansalUrun, urun_turu: str) -> str | None:
        """Urun turune gore alt tablo satirini olustur."""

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

    def projele(self, session: Session) -> UrunProjeksiyonRaporu:
        """Kaynak dosyalardan urun turet. Commit ETMEZ."""

        satirlar = session.execute(
            select(
                KaynakDosya,
                BelgeSiniflandirma.belge_ailesi,
                KaynakIsleme.isleyici_adi,
            )
            .join(KaynakIsleme, KaynakIsleme.kaynak_dosya_id == KaynakDosya.id)
            .join(
                BelgeSiniflandirma,
                BelgeSiniflandirma.kaynak_isleme_id == KaynakIsleme.id,
            )
            .where(KaynakIsleme.id.in_(guncel_isleme_secimi()))
            .order_by(KaynakDosya.id)
        ).all()

        uretilen: dict[str, int] = {
            "kurum": 0,
            "finansal_urun": 0,
            "banka_hesabi": 0,
            "kart_hesabi": 0,
        }
        zaten_var = 0
        urunsuz = 0
        gorulen_anahtarlar: set[str] = set()

        onceki_kurum = session.scalar(select(func.count()).select_from(Kurum)) or 0

        for dosya, aile, isleyici_adi in satirlar:
            urun_turu = AILE_URUN_TURU.get(aile)
            if urun_turu is None:
                # Bu aile urun uretmez (bordro, kisi borcu, bildirim).
                urunsuz += 1
                continue

            anahtar = self._urun_anahtari(dosya, aile)
            if anahtar in gorulen_anahtarlar:
                zaten_var += 1
                continue
            gorulen_anahtarlar.add(anahtar)

            kurum_kodu = self._kurum_kodu(isleyici_adi)
            kurum = self._kurumu_al(session, kurum_kodu)

            mevcut = session.scalar(
                select(FinansalUrun).where(
                    FinansalUrun.kurum_id == kurum.id,
                    FinansalUrun.gorunen_ad == dosya.gorunen_ad[:150],
                    FinansalUrun.urun_turu == urun_turu,
                )
            )
            if mevcut is not None:
                zaten_var += 1
                continue

            urun = self._urunu_olustur(session, kurum, urun_turu, dosya.gorunen_ad)
            uretilen["finansal_urun"] += 1
            alt_tur = self._alt_turu_olustur(session, urun, urun_turu)
            if alt_tur:
                uretilen[alt_tur] += 1
            session.flush()

        sonraki_kurum = session.scalar(select(func.count()).select_from(Kurum)) or 0
        uretilen["kurum"] = sonraki_kurum - onceki_kurum

        return UrunProjeksiyonRaporu(uretilen=uretilen, zaten_var=zaten_var, urunsuz_dosya=urunsuz)


def urun_sayaclari(session: Session) -> dict[str, int]:
    """Urun tablolarinin satir sayaclarini dondur."""

    return {
        "kurum": session.scalar(select(func.count()).select_from(Kurum)) or 0,
        "finansal_urun": session.scalar(select(func.count()).select_from(FinansalUrun)) or 0,
        "banka_hesabi": session.scalar(select(func.count()).select_from(BankaHesabi)) or 0,
        "kart_hesabi": session.scalar(select(func.count()).select_from(KartHesabi)) or 0,
    }


def dosya_urun_haritasi(session: Session) -> dict[int, int]:
    """Kaynak dosya kimligi -> finansal urun kimligi eslemesi.

    Bag, urunun `gorunen_ad`i uzerinden kurulur: urun projeksiyonu
    urunu dosyanin turetilmis gosterim adiyla olusturur ve bu ad
    `<aile> [<sha256 onodu>]` bicimindedir; yani DOSYA BASINA TEKILDIR
    ve gercek dosya adi TASIMAZ.

    Bu esleme gecicidir. Ayni gercek hesabin farkli aylara ait
    ekstreleri su an AYRI urun uretir; bunlarin tek urunde
    birlestirilmesi `finansal_urun_referansi` uzerinden yapilacaktir ve
    o adim bu fonksiyonu degil, urun projeksiyonunu degistirir.
    """

    satirlar = session.execute(
        select(KaynakDosya.id, FinansalUrun.id).join(
            FinansalUrun, FinansalUrun.gorunen_ad == KaynakDosya.gorunen_ad
        )
    ).all()
    return {dosya_id: urun_id for dosya_id, urun_id in satirlar}
