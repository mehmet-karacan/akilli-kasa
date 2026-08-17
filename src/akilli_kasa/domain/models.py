from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from akilli_kasa.db.base import Base


def simdi() -> datetime:
    return datetime.now().astimezone()


class IslemTuru(StrEnum):
    GELIR = "GELIR"
    GIDER = "GIDER"
    IADE = "IADE"
    TRANSFER = "TRANSFER"


class KaynakDosya(Base):
    __tablename__ = "kaynak_dosya"
    id: Mapped[int] = mapped_column(primary_key=True)
    sha256: Mapped[str] = mapped_column(String(64), unique=True)
    orijinal_ad: Mapped[str] = mapped_column(String(255))
    saklanan_yol: Mapped[str] = mapped_column(String(500))
    kaynak_turu: Mapped[str] = mapped_column(String(50))
    mime_turu: Mapped[str | None] = mapped_column(String(100))
    boyut_bayt: Mapped[int] = mapped_column(Integer)
    durum: Mapped[str] = mapped_column(String(20), default="BEKLIYOR")
    parser_adi: Mapped[str | None] = mapped_column(String(100))
    parser_surumu: Mapped[str | None] = mapped_column(String(30))
    olusturulma_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=simdi)
    islenme_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    hata_ozeti: Mapped[str | None] = mapped_column(String(500))


class KaynakKayit(Base):
    __tablename__ = "kaynak_kayit"
    __table_args__ = (UniqueConstraint("kaynak_dosya_id", "sira_no"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    kaynak_dosya_id: Mapped[int] = mapped_column(ForeignKey("kaynak_dosya.id", ondelete="CASCADE"))
    sira_no: Mapped[int] = mapped_column(Integer)
    ham_metin: Mapped[str] = mapped_column(Text)
    ham_veri: Mapped[dict] = mapped_column(JSON, default=dict)
    islem_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    tutar: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), index=True)
    para_birimi: Mapped[str] = mapped_column(String(3), default="TRY")
    aciklama: Mapped[str | None] = mapped_column(Text)
    gonderen: Mapped[str | None] = mapped_column(String(255))
    kaynak_hesap_referansi: Mapped[str | None] = mapped_column(String(255))
    kayit_turu: Mapped[str] = mapped_column(String(30))
    olusturulma_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=simdi)


class Hesap(Base):
    __tablename__ = "hesap"
    id: Mapped[int] = mapped_column(primary_key=True)
    ad: Mapped[str] = mapped_column(String(150))
    tur: Mapped[str] = mapped_column(String(30))
    para_birimi: Mapped[str] = mapped_column(String(3), default="TRY")
    limit_tutari: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    aktif: Mapped[bool] = mapped_column(Boolean, default=True)
    aciklama: Mapped[str | None] = mapped_column(Text)
    olusturulma_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=simdi)


class Isyeri(Base):
    __tablename__ = "isyeri"
    id: Mapped[int] = mapped_column(primary_key=True)
    ad: Mapped[str] = mapped_column(String(200))
    normalize_ad: Mapped[str] = mapped_column(String(200), unique=True)
    aktif: Mapped[bool] = mapped_column(Boolean, default=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=simdi)
    guncellenme_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=simdi)


class IsyeriAlias(Base):
    __tablename__ = "isyeri_alias"
    id: Mapped[int] = mapped_column(primary_key=True)
    isyeri_id: Mapped[int] = mapped_column(ForeignKey("isyeri.id", ondelete="CASCADE"))
    desen: Mapped[str] = mapped_column(String(300))
    desen_turu: Mapped[str] = mapped_column(String(20))
    oncelik: Mapped[int] = mapped_column(Integer, default=100)
    aktif: Mapped[bool] = mapped_column(Boolean, default=True)


class Kategori(Base):
    __tablename__ = "kategori"
    id: Mapped[int] = mapped_column(primary_key=True)
    ad: Mapped[str] = mapped_column(String(150))
    ust_kategori_id: Mapped[int | None] = mapped_column(ForeignKey("kategori.id"))
    tur: Mapped[str] = mapped_column(String(30))
    aktif: Mapped[bool] = mapped_column(Boolean, default=True)
    sira: Mapped[int] = mapped_column(Integer, default=0)


class Islem(Base):
    __tablename__ = "islem"
    id: Mapped[int] = mapped_column(primary_key=True)
    tur: Mapped[str] = mapped_column(String(20), index=True)
    islem_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    tutar: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    para_birimi: Mapped[str] = mapped_column(String(3), default="TRY")
    aciklama: Mapped[str] = mapped_column(Text)
    kaynak_hesap_id: Mapped[int | None] = mapped_column(ForeignKey("hesap.id"))
    hedef_hesap_id: Mapped[int | None] = mapped_column(ForeignKey("hesap.id"))
    isyeri_id: Mapped[int | None] = mapped_column(ForeignKey("isyeri.id"))
    kategori_id: Mapped[int | None] = mapped_column(ForeignKey("kategori.id"))
    raporlama_disi: Mapped[bool] = mapped_column(Boolean, default=False)
    olusturulma_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=simdi)
    guncellenme_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=simdi)
    kaynaklar: Mapped[list["IslemKaynagi"]] = relationship(cascade="all, delete-orphan")


class IslemKaynagi(Base):
    __tablename__ = "islem_kaynagi"
    __table_args__ = (UniqueConstraint("kaynak_kayit_id"),)
    islem_id: Mapped[int] = mapped_column(
        ForeignKey("islem.id", ondelete="CASCADE"), primary_key=True
    )
    kaynak_kayit_id: Mapped[int] = mapped_column(ForeignKey("kaynak_kayit.id"), primary_key=True)
    bag_turu: Mapped[str] = mapped_column(String(30))
    guven_skoru: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    birincil: Mapped[bool] = mapped_column(Boolean, default=False)
    olusturulma_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=simdi)


class Kural(Base):
    __tablename__ = "kural"
    id: Mapped[int] = mapped_column(primary_key=True)
    ad: Mapped[str] = mapped_column(String(150))
    kosullar: Mapped[list] = mapped_column(JSON)
    eylemler: Mapped[list] = mapped_column(JSON)
    oncelik: Mapped[int] = mapped_column(default=100)
    aktif: Mapped[bool] = mapped_column(default=True)
    stop_processing: Mapped[bool] = mapped_column(default=False)
    olusturulma_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=simdi)
    guncellenme_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=simdi)


class KuralUygulama(Base):
    __tablename__ = "kural_uygulama"
    id: Mapped[int] = mapped_column(primary_key=True)
    kural_id: Mapped[int] = mapped_column(ForeignKey("kural.id"))
    hedef_turu: Mapped[str] = mapped_column(String(30))
    hedef_id: Mapped[int] = mapped_column(Integer)
    onceki_ozet: Mapped[dict] = mapped_column(JSON)
    sonraki_ozet: Mapped[dict] = mapped_column(JSON)
    uygulama_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=simdi)
    geri_alindi: Mapped[bool] = mapped_column(default=False)


class MutabakatAdayi(Base):
    __tablename__ = "mutabakat_adayi"
    __table_args__ = (UniqueConstraint("sol_kaynak_kayit_id", "sag_kaynak_kayit_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    sol_kaynak_kayit_id: Mapped[int] = mapped_column(ForeignKey("kaynak_kayit.id"))
    sag_kaynak_kayit_id: Mapped[int] = mapped_column(ForeignKey("kaynak_kayit.id"))
    tutar_skoru: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    tarih_skoru: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    metin_skoru: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    baglam_skoru: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    toplam_skor: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    aciklama: Mapped[dict] = mapped_column(JSON)
    durum: Mapped[str] = mapped_column(String(20), default="ADAY")
    olusturulma_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=simdi)
    karar_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    karar_notu: Mapped[str | None] = mapped_column(String(500))


class PlanKalemi(Base):
    __tablename__ = "plan_kalemi"
    __table_args__ = (UniqueConstraint("donem", "kategori_id", "ad"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    ad: Mapped[str] = mapped_column(String(150))
    donem: Mapped[str] = mapped_column(String(7), index=True)
    hedef_tutar: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    para_birimi: Mapped[str] = mapped_column(String(3), default="TRY")
    kategori_id: Mapped[int | None] = mapped_column(ForeignKey("kategori.id"))
    aktif: Mapped[bool] = mapped_column(Boolean, default=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=simdi)


class Kredi(Base):
    __tablename__ = "kredi"
    id: Mapped[int] = mapped_column(primary_key=True)
    hesap_id: Mapped[int] = mapped_column(ForeignKey("hesap.id"), unique=True)
    banka: Mapped[str] = mapped_column(String(100))
    referans_sonu: Mapped[str] = mapped_column(String(4))
    acilis_tarihi: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    kredi_tutari: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    kalan_toplam_borc: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    faiz_orani: Mapped[Decimal] = mapped_column(Numeric(8, 4))
    toplam_taksit: Mapped[int] = mapped_column(Integer)
    odenen_taksit: Mapped[int] = mapped_column(Integer)
    kaynak_sha256: Mapped[str] = mapped_column(String(64), unique=True)
    taksit_tutari: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    sonraki_taksit_tarihi: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    bitis_tarihi: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    blokeli_tutar: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    bloke_cozulme_tarihi: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    kapama_tutari: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    aktif: Mapped[bool] = mapped_column(Boolean, default=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=simdi)


class KrediTaksiti(Base):
    __tablename__ = "kredi_taksiti"
    __table_args__ = (UniqueConstraint("kredi_id", "sira_no", name="uq_kredi_taksiti_sira"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    kredi_id: Mapped[int] = mapped_column(ForeignKey("kredi.id"))
    sira_no: Mapped[int] = mapped_column(Integer)
    taksit_tarihi: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    taksit_tutari: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    anapara: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    faiz: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    kkdf: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    bsmv: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    finansman_maliyeti: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    kalan_anapara: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    odeme_tarihi: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    odeme_tutari: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    durum: Mapped[str] = mapped_column(String(20))


class BorcKalemi(Base):
    __tablename__ = "borc_kalemi"
    __table_args__ = (UniqueConstraint("kaynak_dosya_id", "banka", "tur"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    kaynak_dosya_id: Mapped[int] = mapped_column(ForeignKey("kaynak_dosya.id", ondelete="CASCADE"))
    banka: Mapped[str] = mapped_column(String(100))
    tur: Mapped[str] = mapped_column(String(30))
    tutar: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    para_birimi: Mapped[str] = mapped_column(String(3), default="TRY")
    durum_tarihi: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    aciklama: Mapped[str | None] = mapped_column(Text)
    aktif: Mapped[bool] = mapped_column(Boolean, default=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=simdi)


class Bordro(Base):
    __tablename__ = "bordro"
    __table_args__ = (UniqueConstraint("donem", name="uq_bordro_donem"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    donem: Mapped[str] = mapped_column(String(7), index=True)
    isveren: Mapped[str] = mapped_column(String(200))
    aylik_net_ucret: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    aylik_brut_ucret: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    kazanc_toplami: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    yasal_kesintiler: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    ek_kesintiler: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    toplam_odenen: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    kalemler: Mapped[dict] = mapped_column(JSON, default=dict)
    kaynak_sha256: Mapped[str] = mapped_column(String(64), unique=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=simdi)


class UcretBildirimi(Base):
    __tablename__ = "ucret_bildirimi"
    id: Mapped[int] = mapped_column(primary_key=True)
    tur: Mapped[str] = mapped_column(String(30))
    belge_tarihi: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    gecerlilik_tarihi: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    oran: Mapped[Decimal | None] = mapped_column(Numeric(8, 4))
    net_tutar: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    para_birimi: Mapped[str] = mapped_column(String(3), default="TRY")
    kaynak_sha256: Mapped[str] = mapped_column(String(64), unique=True)
    aciklama: Mapped[str | None] = mapped_column(Text)
    olusturulma_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=simdi)


class YanHakCuzdani(Base):
    __tablename__ = "yan_hak_cuzdani"
    id: Mapped[int] = mapped_column(primary_key=True)
    ad: Mapped[str] = mapped_column(String(150), unique=True)
    saglayici: Mapped[str] = mapped_column(String(100))
    referans_sonu: Mapped[str] = mapped_column(String(4))
    bakiye: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    bakiye_tarihi: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    aktif: Mapped[bool] = mapped_column(Boolean, default=True)
    olusturulma_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=simdi)


class YanHakHareketi(Base):
    __tablename__ = "yan_hak_hareketi"
    id: Mapped[int] = mapped_column(primary_key=True)
    cuzdan_id: Mapped[int] = mapped_column(ForeignKey("yan_hak_cuzdani.id", ondelete="CASCADE"))
    islem_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    tur: Mapped[str] = mapped_column(String(20))
    tutar: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    para_birimi: Mapped[str] = mapped_column(String(3), default="TRY")
    isyeri: Mapped[str] = mapped_column(String(200))
    aciklama: Mapped[str] = mapped_column(Text)
    parmak_izi: Mapped[str] = mapped_column(String(64), unique=True)
    kaynak_sha256: Mapped[str] = mapped_column(String(64))
    eslesen_islem_id: Mapped[int | None] = mapped_column(ForeignKey("islem.id"))
    olusturulma_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=simdi)
