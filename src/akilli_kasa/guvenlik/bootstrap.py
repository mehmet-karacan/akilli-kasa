import hashlib
import uuid as uuid_lib
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from akilli_kasa.guvenlik.denetim import denetim_ozetini_dogrula
from akilli_kasa.kimlik.models import (
    DenetimOlayi,
    Kisi,
    Kullanici,
    KullaniciKimlikSaglayici,
    KullaniciRol,
    Rol,
)

KULLANICI_NAMESPACE = uuid_lib.UUID("66f7ed8b-fabc-5b50-936d-332972999f83")


@dataclass(frozen=True)
class SahipKimligiGirdisi:
    kisi_uuid: uuid_lib.UUID
    kullanici_adi: str
    gorunen_ad: str
    issuer: str
    subject: str
    audience: str
    e_posta: str | None
    baglanma_zamani: datetime


def sahip_kimligini_bagla(session: Session, girdi: SahipKimligiGirdisi) -> dict[str, int]:
    """Tek kasa sahibini Access subject'ine idempotent ve auditli baglar."""

    kisi = session.scalar(select(Kisi).where(Kisi.uuid == girdi.kisi_uuid))
    if kisi is None:
        raise ValueError("Sahip kisi UUID'si hedef veritabaninda bulunamadi")
    migration = session.scalar(select(Kullanici).where(Kullanici.kullanici_adi == "migration"))
    if migration is None or migration.kullanici_turu != "SISTEM":
        raise ValueError("Migration teknik kullanicisi bulunamadi")

    sayilar = {"kullanici": 0, "kimlik_bagi": 0, "rol": 0, "denetim": 0}
    kullanici = session.scalar(select(Kullanici).where(Kullanici.kisi_id == kisi.id))
    if kullanici is None:
        kullanici = Kullanici(
            kisi_id=kisi.id,
            kullanici_adi=girdi.kullanici_adi,
            gorunen_ad=girdi.gorunen_ad,
            e_posta=girdi.e_posta,
            kullanici_turu="INSAN",
            durum="AKTIF",
            uuid=uuid_lib.uuid5(KULLANICI_NAMESPACE, str(kisi.uuid)),
            olusturan_kullanici_id=migration.id,
            versiyon_no=1,
        )
        session.add(kullanici)
        session.flush()
        sayilar["kullanici"] = 1
    elif kullanici.kullanici_turu != "INSAN" or kullanici.durum != "AKTIF":
        raise ValueError("Sahip kullanici etkin insan kullanici degil")

    etkin_bag = session.scalar(
        select(KullaniciKimlikSaglayici).where(
            KullaniciKimlikSaglayici.issuer == girdi.issuer.rstrip("/"),
            KullaniciKimlikSaglayici.subject == girdi.subject,
            KullaniciKimlikSaglayici.baglantiyi_kesme_zamani.is_(None),
        )
    )
    if etkin_bag is not None and etkin_bag.kullanici_id != kullanici.id:
        raise ValueError("Access subject baska etkin kullaniciya bagli")
    if etkin_bag is None:
        etkin_bag = KullaniciKimlikSaglayici(
            kullanici_id=kullanici.id,
            issuer=girdi.issuer.rstrip("/"),
            subject=girdi.subject,
            audience=girdi.audience,
            e_posta=girdi.e_posta,
            baglanma_zamani=girdi.baglanma_zamani,
            uuid=uuid_lib.uuid4(),
            olusturan_kullanici_id=migration.id,
            versiyon_no=1,
        )
        session.add(etkin_bag)
        session.flush()
        sayilar["kimlik_bagi"] = 1

    rol = session.scalar(select(Rol).where(Rol.kod == "SISTEM_YONETICISI"))
    if rol is None:
        raise ValueError("Sistem yoneticisi rolu bulunamadi")
    rol_bagi = session.scalar(
        select(KullaniciRol).where(
            KullaniciRol.kullanici_id == kullanici.id,
            KullaniciRol.rol_id == rol.id,
            KullaniciRol.gecerlilik_baslangic_zamani <= girdi.baglanma_zamani,
            or_(
                KullaniciRol.gecerlilik_bitis_zamani.is_(None),
                KullaniciRol.gecerlilik_bitis_zamani > girdi.baglanma_zamani,
            ),
        )
    )
    if rol_bagi is None:
        session.add(
            KullaniciRol(
                kullanici_id=kullanici.id,
                rol_id=rol.id,
                gecerlilik_baslangic_zamani=girdi.baglanma_zamani,
                atanma_nedeni="Ilk kasa sahibi cloud kimlik baglantisi",
                uuid=uuid_lib.uuid4(),
                olusturan_kullanici_id=migration.id,
                versiyon_no=1,
            )
        )
        sayilar["rol"] = 1

    if sayilar["kimlik_bagi"]:
        ozet = denetim_ozetini_dogrula(
            "KIMLIK_BAGLANDI",
            {
                "issuer": etkin_bag.issuer,
                "subject_hash": hashlib.sha256(girdi.subject.encode()).hexdigest(),
                "audience": girdi.audience,
            },
        )
        session.add(
            DenetimOlayi(
                yuruten_kullanici_id=migration.id,
                tetikleyen_kullanici_id=kullanici.id,
                hedef_turu="KULLANICI",
                hedef_uuid=kullanici.uuid,
                olay_turu="KIMLIK_BAGLANDI",
                islem_kaynagi="MIGRASYON",
                olay_zamani=girdi.baglanma_zamani,
                sonraki_ozet=ozet,
                uuid=uuid_lib.uuid4(),
            )
        )
        sayilar["denetim"] = 1
    session.flush()
    return sayilar
