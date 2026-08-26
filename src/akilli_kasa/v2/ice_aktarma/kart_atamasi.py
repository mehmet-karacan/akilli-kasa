"""Kart adaylari ve kart atamasi (dogrulama V-B2).

**Kisi cozumlemesi MANUEL ONAY KAPISIDIR.** Kart hamili adi belgede
yazar ama iki belgedeki ayni adin ayni kisi oldugu OTOMATIK KABUL
EDILEMEZ; ad benzerligiyle kisi birlestirmek, farkli iki insanin mali
gecmisini birbirine karistirmanin en kolay yoludur.

Bu modul o kapinin iki yanini saglar:

- `kart_adaylari`: kanittan gorulen kartlari ve KANITINI listeler.
  Hicbir sey yaratmaz.
- `KartAtamasi`: kullanici karar verdiginde `kart` (ve gerekiyorsa
  `kisi`) satirini yazar ve denetim olayi uretir.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from akilli_kasa.v2 import metadata as _metadata  # noqa: F401
from akilli_kasa.v2.ice_aktarma.projeksiyon_ortak import guncel_isleme_secimi
from akilli_kasa.v2.ice_aktarma.urun_projeksiyonu import dosya_urun_haritasi
from akilli_kasa.v2.kaynak import KaynakIsleme, KaynakKayit
from akilli_kasa.v2.kimlik import DenetimOlayi, Kisi
from akilli_kasa.v2.kurum_urun import Kart, KartHesabi

#: Denetim olayi turu.
OLAY_KART_ATANDI = "KART_KISIYE_ATANDI"

#: Kart adayinin gecerli hamil turleri.
HAMIL_TURLERI = frozenset({"ASIL", "EK"})

#: Kart adayinin gecerli formlari.
KART_FORMLARI = frozenset({"FIZIKSEL", "SANAL"})


class AtamaHatasi(RuntimeError):
    """Kart atamasi yapilamadi."""


@dataclass(frozen=True, slots=True)
class KartAdayi:
    """Kanitta gorulen, henuz kimliklendirilmemis kart."""

    kart_hesabi_id: int
    kart_sonu: str
    kart_formu: str
    hamil_turu: str
    #: Kanitta gecen ham bolum basligi. Maskeli olarak sunulur.
    ham_baglam: str | None
    satir_sayisi: int
    atanmis_mi: bool


@dataclass(slots=True)
class _AdayBirikimi:
    """Aday sayimi sirasinda biriken alanlar."""

    kart_formu: str
    hamil_turu: str
    ham_baglam: str | None
    adet: int = 0


def kart_adaylari(session: Session) -> list[KartAdayi]:
    """Kaynak kanitindan kart adaylarini cikar. HICBIR SEY YARATMAZ."""

    urun_haritasi = dosya_urun_haritasi(session)
    hesap_haritasi = {
        urun_id: hesap_id
        for hesap_id, urun_id in session.execute(
            select(KartHesabi.id, KartHesabi.finansal_urun_id)
        ).all()
    }
    mevcut_kartlar = {
        (hesap_id, sonu)
        for hesap_id, sonu in session.execute(select(Kart.kart_hesabi_id, Kart.kart_sonu)).all()
    }

    satirlar = session.execute(
        select(KaynakKayit.bolum_baglami, KaynakIsleme.kaynak_dosya_id)
        .join(KaynakIsleme, KaynakIsleme.id == KaynakKayit.kaynak_isleme_id)
        .where(
            KaynakKayit.kayit_turu == "KART_EKSTRESI_SATIRI",
            KaynakKayit.bolum_baglami.is_not(None),
            KaynakIsleme.id.in_(guncel_isleme_secimi()),
        )
    ).all()

    sayaclar: dict[tuple[int, str], _AdayBirikimi] = {}
    for baglam, dosya_id in satirlar:
        if not isinstance(baglam, dict):
            continue
        kart_sonu = baglam.get("kart_sonu")
        urun_id = urun_haritasi.get(dosya_id)
        hesap_id = hesap_haritasi.get(urun_id) if urun_id is not None else None
        if not kart_sonu or hesap_id is None:
            continue
        anahtar = (hesap_id, str(kart_sonu))
        ham_baglam = baglam.get("ham_baglam")
        hane = sayaclar.setdefault(
            anahtar,
            _AdayBirikimi(
                kart_formu=str(baglam.get("kart_formu") or "FIZIKSEL"),
                hamil_turu=str(baglam.get("hamil_turu") or "ASIL"),
                ham_baglam=ham_baglam if isinstance(ham_baglam, str) else None,
            ),
        )
        hane.adet += 1

    return [
        KartAdayi(
            kart_hesabi_id=hesap_id,
            kart_sonu=sonu,
            kart_formu=hane.kart_formu,
            hamil_turu=hane.hamil_turu,
            ham_baglam=hane.ham_baglam,
            satir_sayisi=hane.adet,
            atanmis_mi=(hesap_id, sonu) in mevcut_kartlar,
        )
        for (hesap_id, sonu), hane in sorted(sayaclar.items())
    ]


@dataclass(slots=True)
class KartAtamasi:
    """Kullanici kararini uygular: karti bir kisiye baglar."""

    kullanici_id: int

    def uygula(
        self,
        session: Session,
        *,
        kart_hesabi_id: int,
        kart_sonu: str,
        kisi_id: int | None,
        yeni_kisi_ad: str | None,
        yeni_kisi_soyad: str | None,
        kart_formu: str,
        hamil_turu: str,
        gorunen_ad: str,
    ) -> Kart:
        """Karti olustur ve kisiye bagla. Commit ETMEZ.

        `kisi_id` verilirse MEVCUT kisiye baglanir; verilmezse yeni kisi
        yaratilir. Ikisi arasindaki secim KULLANICININDIR: ayni adi
        tasiyan iki belgenin ayni kisiye ait oldugu otomatik kabul
        edilemez (dogrulama V-B2).
        """

        if hamil_turu not in HAMIL_TURLERI:
            raise AtamaHatasi(f"Gecersiz hamil turu: {hamil_turu}")
        if kart_formu not in KART_FORMLARI:
            raise AtamaHatasi(f"Gecersiz kart formu: {kart_formu}")
        if not kart_sonu.isdigit() or len(kart_sonu) != 4:
            raise AtamaHatasi("Kart sonu dort rakam olmalidir.")

        if session.get(KartHesabi, kart_hesabi_id) is None:
            raise AtamaHatasi("Kart hesabi bulunamadi.")

        mevcut = session.scalar(
            select(Kart).where(Kart.kart_hesabi_id == kart_hesabi_id, Kart.kart_sonu == kart_sonu)
        )
        if mevcut is not None:
            raise AtamaHatasi("Bu kart zaten atanmis.")

        kisi = self._kisiyi_coz(session, kisi_id, yeni_kisi_ad, yeni_kisi_soyad)
        kart = Kart(
            kart_hesabi_id=kart_hesabi_id,
            kart_hamili_kisi_id=kisi.id,
            kart_sonu=kart_sonu,
            kart_turu="KREDI",
            kart_formu=kart_formu,
            hamil_turu=hamil_turu,
            durum="AKTIF",
            gorunen_ad=gorunen_ad[:150],
            olusturan_kullanici_id=self.kullanici_id,
        )
        session.add(kart)
        session.flush()

        session.add(
            DenetimOlayi(
                olay_turu=OLAY_KART_ATANDI,
                hedef_tablo="kart",
                hedef_uuid=kart.uuid,
                # Denetim ozetinde kisi ADI YOKTUR; yalniz karar ve
                # etkisi (kural R-05).
                ozet={
                    "kart_sonu": kart_sonu,
                    "hamil_turu": hamil_turu,
                    "kart_formu": kart_formu,
                    "yeni_kisi": kisi_id is None,
                },
                olusturan_kullanici_id=self.kullanici_id,
            )
        )
        session.flush()
        return kart

    def _kisiyi_coz(
        self,
        session: Session,
        kisi_id: int | None,
        ad: str | None,
        soyad: str | None,
    ) -> Kisi:
        if kisi_id is not None:
            kisi = session.get(Kisi, kisi_id)
            if kisi is None:
                raise AtamaHatasi("Belirtilen kisi bulunamadi.")
            return kisi
        if not ad or not soyad:
            raise AtamaHatasi("Yeni kisi icin ad ve soyad zorunludur; kisi ADSIZ yaratilmaz.")
        kisi = Kisi(
            ad=ad.strip(),
            soyad=soyad.strip(),
            aciklama=f"Kart atamasiyla olusturuldu ({datetime.now(UTC).date().isoformat()})",
            olusturan_kullanici_id=self.kullanici_id,
        )
        session.add(kisi)
        session.flush()
        return kisi
