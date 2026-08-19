from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from akilli_kasa.guvenlik.access import AccessKimligi
from akilli_kasa.kimlik.models import (
    Kullanici,
    KullaniciKimlikSaglayici,
    KullaniciRol,
    Rol,
    RolYetki,
    Yetki,
)


class YetkilendirmeHatasi(ValueError):
    """Kimlik eslesmesi veya gerekli yetki bulunamadiginda uretilir."""


@dataclass(frozen=True)
class KullaniciBaglami:
    kullanici_id: int
    kullanici_uuid: UUID
    yetkiler: frozenset[str]


def kullanici_baglamini_bul(
    session: Session, kimlik: AccessKimligi, *, simdi: datetime
) -> KullaniciBaglami:
    kullanici = session.execute(
        select(Kullanici.id, Kullanici.uuid)
        .join(
            KullaniciKimlikSaglayici,
            KullaniciKimlikSaglayici.kullanici_id == Kullanici.id,
        )
        .where(
            KullaniciKimlikSaglayici.issuer == kimlik.issuer,
            KullaniciKimlikSaglayici.subject == kimlik.subject,
            KullaniciKimlikSaglayici.audience == kimlik.audience,
            KullaniciKimlikSaglayici.baglantiyi_kesme_zamani.is_(None),
            Kullanici.kullanici_turu == "INSAN",
            Kullanici.durum == "AKTIF",
        )
    ).one_or_none()
    if kullanici is None:
        raise YetkilendirmeHatasi("Access kimligi etkin bir kullaniciya bagli degil")

    yetkiler = frozenset(
        session.scalars(
            select(Yetki.kod)
            .join(RolYetki, RolYetki.yetki_id == Yetki.id)
            .join(Rol, Rol.id == RolYetki.rol_id)
            .join(KullaniciRol, KullaniciRol.rol_id == Rol.id)
            .where(
                KullaniciRol.kullanici_id == kullanici.id,
                KullaniciRol.gecerlilik_baslangic_zamani <= simdi,
                or_(
                    KullaniciRol.gecerlilik_bitis_zamani.is_(None),
                    KullaniciRol.gecerlilik_bitis_zamani > simdi,
                ),
                RolYetki.gecerlilik_baslangic_zamani <= simdi,
                or_(
                    RolYetki.gecerlilik_bitis_zamani.is_(None),
                    RolYetki.gecerlilik_bitis_zamani > simdi,
                ),
                Rol.durum == "AKTIF",
            )
        )
    )
    return KullaniciBaglami(
        kullanici_id=kullanici.id,
        kullanici_uuid=kullanici.uuid,
        yetkiler=yetkiler,
    )


def yetkiyi_dogrula(baglam: KullaniciBaglami, gerekli_yetki: str) -> None:
    if gerekli_yetki not in baglam.yetkiler:
        raise YetkilendirmeHatasi("Bu islem icin yetki bulunmuyor")


def yerel_kullanici_baglamini_bul(session: Session, kullanici_adi: str) -> KullaniciBaglami:
    """PostgreSQL pilotunda tek ve acikca ayarlanmis yerel insan aktoru dondur."""

    kullanici = session.execute(
        select(Kullanici.id, Kullanici.uuid).where(
            Kullanici.kullanici_adi == kullanici_adi,
            Kullanici.kullanici_turu == "INSAN",
            Kullanici.durum == "AKTIF",
        )
    ).one_or_none()
    if kullanici is None:
        raise YetkilendirmeHatasi("Yerel PostgreSQL kullanicisi bulunamadi")
    return KullaniciBaglami(
        kullanici_id=kullanici.id,
        kullanici_uuid=kullanici.uuid,
        yetkiler=frozenset(),
    )
