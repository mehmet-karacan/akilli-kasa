"""D1 - Kimlik ve denetim.

Faz A incelemesi bu katmani saglam bulmustur (bulgu B-26 olumlu kismi);
tablo sozlesmesi legacy `akilli_kasa.kimlik` modelinden korunur.

Ayri `aktor` tablosu KULLANILMAZ; butun audit baglari dogrudan
`kullanici` kaydina gider.
"""

import uuid as uuid_lib
from datetime import date, datetime

from sqlalchemy import (
    JSON,
    CheckConstraint,
    ForeignKey,
    Identity,
    Index,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from akilli_kasa.v2.temel import (
    Base,
    OlusturmaAuditMixin,
    Pii,
    TamAuditMixin,
    YasamDongusu,
    pii,
    tablo,
)
from akilli_kasa.v2.tipler import KIMLIK, OZET64, TARIH, ZAMAN


class Kisi(Base, TamAuditMixin):
    """Gercek kisi kimligi.

    Kullanici, personel, kart hamili ve borc taraflarinin ortak kokudur.
    Kisi tekilligi ad benzerligiyle OTOMATIK kurulmaz; kisi cozumlemesi
    ilk importta manuel onay kapilidir (import sozlesmesi V-B2).
    """

    __tablename__ = "kisi"
    __table_args__ = (
        CheckConstraint("trim(ad) <> ''", name="ad_bos_degil"),
        CheckConstraint("trim(soyad) <> ''", name="soyad_bos_degil"),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.MUTABLE, "Gercek kisi kimliginin ortak koku"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    ad: Mapped[str] = mapped_column(String(100), info=pii(Pii.P2))
    ikinci_ad: Mapped[str | None] = mapped_column(String(100), info=pii(Pii.P2))
    soyad: Mapped[str] = mapped_column(String(100), info=pii(Pii.P2))
    tercih_edilen_ad: Mapped[str | None] = mapped_column(String(100), info=pii(Pii.P2))
    dogum_tarihi: Mapped[date | None] = mapped_column(TARIH, info=pii(Pii.P2))
    aciklama: Mapped[str | None] = mapped_column(Text, info=pii(Pii.P2))


class Kullanici(Base, TamAuditMixin):
    """Oturum acabilen aktor. Butun audit baglari buraya gider."""

    __tablename__ = "kullanici"
    __table_args__ = (
        CheckConstraint("kullanici_turu IN ('INSAN', 'SISTEM')", name="tur_gecerli"),
        CheckConstraint("durum IN ('AKTIF', 'ASKIDA', 'KAPALI')", name="durum_gecerli"),
        CheckConstraint("trim(kullanici_adi) <> ''", name="kullanici_adi_bos_degil"),
        CheckConstraint(
            "kullanici_turu = 'SISTEM' OR kisi_id IS NOT NULL",
            name="insan_kullanici_kisi_gerektirir",
        ),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.DURUM_GECISLI, "Oturum acabilen aktor ve audit kokusu"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kisi_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kisi.id", use_alter=True), index=True, info=pii(Pii.P0)
    )
    kullanici_adi: Mapped[str] = mapped_column(String(100), unique=True, info=pii(Pii.P2))
    kullanici_turu: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    durum: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    son_giris_zamani: Mapped[datetime | None] = mapped_column(ZAMAN, info=pii(Pii.P1))
    aciklama: Mapped[str | None] = mapped_column(Text, info=pii(Pii.P1))


class KullaniciKimlikSaglayici(Base, TamAuditMixin):
    """Dis kimlik saglayici bagi. Tam subject degeri DEGIL, ozeti saklanir."""

    __tablename__ = "kullanici_kimlik_saglayici"
    __table_args__ = (
        UniqueConstraint("issuer", "subject_hash", name="uq_saglayici_subject"),
        CheckConstraint("trim(issuer) <> ''", name="issuer_bos_degil"),
        CheckConstraint("length(subject_hash) = 64", name="subject_hash_gecerli"),
        CheckConstraint("durum IN ('AKTIF', 'KESILDI')", name="durum_gecerli"),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.DURUM_GECISLI, "Dis kimlik saglayici bagi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kullanici_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kullanici.id"), index=True, info=pii(Pii.P0)
    )
    issuer: Mapped[str] = mapped_column(String(255), info=pii(Pii.P1))
    subject_hash: Mapped[str] = mapped_column(OZET64, info=pii(Pii.P1))
    audience: Mapped[str | None] = mapped_column(String(255), info=pii(Pii.P1))
    durum: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))


class Rol(Base, TamAuditMixin):
    """RBAC rol katalogu."""

    __tablename__ = "rol"
    __table_args__ = (
        CheckConstraint("trim(rol_kodu) <> ''", name="rol_kodu_bos_degil"),
        CheckConstraint("rol_kodu = upper(rol_kodu)", name="rol_kodu_buyuk_harf"),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.KATALOG, "RBAC rol katalogu"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    rol_kodu: Mapped[str] = mapped_column(String(50), unique=True, info=pii(Pii.P0))
    ad: Mapped[str] = mapped_column(String(150), info=pii(Pii.P0))
    sistem_rolu_mu: Mapped[bool] = mapped_column(default=False, info=pii(Pii.P0))
    aciklama: Mapped[str | None] = mapped_column(Text, info=pii(Pii.P0))


class Yetki(Base, TamAuditMixin):
    """Yetki kodu katalogu."""

    __tablename__ = "yetki"
    __table_args__ = (
        CheckConstraint("trim(yetki_kodu) <> ''", name="yetki_kodu_bos_degil"),
        CheckConstraint("yetki_kodu = upper(yetki_kodu)", name="yetki_kodu_buyuk_harf"),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.KATALOG, "Yetki kodu katalogu"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    yetki_kodu: Mapped[str] = mapped_column(String(80), unique=True, info=pii(Pii.P0))
    ad: Mapped[str] = mapped_column(String(150), info=pii(Pii.P0))
    aciklama: Mapped[str | None] = mapped_column(Text, info=pii(Pii.P0))


class RolYetki(Base, OlusturmaAuditMixin):
    """Rol-yetki bagi."""

    __tablename__ = "rol_yetki"
    __table_args__ = (
        UniqueConstraint("rol_id", "yetki_id", name="uq_rol_yetki"),
        tablo(YasamDongusu.KATALOG, "Rol-yetki bagi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    rol_id: Mapped[int] = mapped_column(KIMLIK, ForeignKey("rol.id"), index=True, info=pii(Pii.P0))
    yetki_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("yetki.id"), index=True, info=pii(Pii.P0)
    )


class KullaniciRol(Base, OlusturmaAuditMixin):
    """Zaman araligi tasiyan rol atamasi.

    Append-only'dir: rol sonlandirmak icin satir SILINMEZ, kapanis
    tasiyan yeni satir yazilir.
    """

    __tablename__ = "kullanici_rol"
    __table_args__ = (
        CheckConstraint(
            "gecerlilik_bitisi IS NULL OR gecerlilik_bitisi > gecerlilik_baslangici",
            name="gecerlilik_araligi_gecerli",
        ),
        tablo(YasamDongusu.APPEND_ONLY, "Zaman araligi tasiyan rol atamasi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kullanici_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kullanici.id"), index=True, info=pii(Pii.P0)
    )
    rol_id: Mapped[int] = mapped_column(KIMLIK, ForeignKey("rol.id"), index=True, info=pii(Pii.P0))
    gecerlilik_baslangici: Mapped[datetime] = mapped_column(ZAMAN, info=pii(Pii.P1))
    gecerlilik_bitisi: Mapped[datetime | None] = mapped_column(ZAMAN, info=pii(Pii.P1))
    neden: Mapped[str | None] = mapped_column(String(250), info=pii(Pii.P1))


class DenetimOlayi(Base, OlusturmaAuditMixin):
    """Alan allowlist'li denetim gunlugu.

    `ozet` alani `akilli_kasa.guvenlik.denetim` allowlist'inden gecmeden
    yazilamaz; `ham_metin`, `ham_veri`, `iban`, `kart_numarasi`, `token`
    ve `parola` anahtar parcalari YASAKLIDIR (kural R-05).
    """

    __tablename__ = "denetim_olayi"
    __table_args__ = (
        CheckConstraint("trim(olay_turu) <> ''", name="olay_turu_bos_degil"),
        CheckConstraint("olay_turu = upper(olay_turu)", name="olay_turu_buyuk_harf"),
        tablo(YasamDongusu.IMMUTABLE, "Alan allowlist'li denetim gunlugu"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    olay_turu: Mapped[str] = mapped_column(String(60), info=pii(Pii.P0))
    hedef_tablo: Mapped[str | None] = mapped_column(String(60), info=pii(Pii.P0))
    hedef_uuid: Mapped[uuid_lib.UUID | None] = mapped_column(Uuid, info=pii(Pii.P0))
    olay_zamani: Mapped[datetime] = mapped_column(
        ZAMAN, server_default=func.current_timestamp(), info=pii(Pii.P0)
    )
    ozet: Mapped[dict[str, object] | None] = mapped_column(JSON, info=pii(Pii.P1))


Index("ix_kullanici_rol_gecerlilik", KullaniciRol.kullanici_id, KullaniciRol.gecerlilik_bitisi)
Index("ix_denetim_olayi_tur_zaman", DenetimOlayi.olay_turu, DenetimOlayi.olay_zamani)
Index("ix_denetim_olayi_hedef", DenetimOlayi.hedef_tablo, DenetimOlayi.hedef_uuid)
