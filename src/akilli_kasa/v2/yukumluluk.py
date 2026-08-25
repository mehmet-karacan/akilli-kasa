"""D10 - Butce, yukumluluk ve bildirim.

`butce_plani`/`butce_kalemi` aylik butcedir; YAKLASAN ODEME MODELI OLARAK
KULLANILMAZ. Yaklasan odeme `yukumluluk` ve `yukumluluk_donemi` uzerinde
yasar (karar K-07). Legacy `plan_kalemi` bu iki kavrami karistiriyordu.

Kalan tutar HICBIR KOLONDA SAKLANMAZ; her zaman onaylanmis odeme
dagitimlarindan turetilir (veri modeli 12.2):

    odenen(d) = SUM(eslesen_tutar) WHERE eslesme_durumu = 'ONAYLANDI'
    kalan(d)  = COALESCE(d.toplam_odeme_tutari, 0) - odenen(d)
"""

from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Identity,
    Index,
    String,
    Text,
    Time,
    UniqueConstraint,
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
from akilli_kasa.v2.tipler import KIMLIK, PARA, PARA_BIRIMI, TARIH, ZAMAN, ZAMAN_DILIMI

YUKUMLULUK_TURLERI = (
    "KART_EKSTRESI",
    "KART_TAKSITI",
    "KREDI_TAKSITI",
    "KISI_BORCU",
    "DUZENLI_ODEME",
    "DIGER",
)

YUKUMLULUK_DONEM_DURUMLARI = (
    "BEKLIYOR",
    "KISMI_ODENDI",
    "ODENDI",
    "GECIKMIS",
    "IPTAL",
    "BELIRSIZ",
)


def _kume(degerler: tuple[str, ...]) -> str:
    return ", ".join(f"'{deger}'" for deger in degerler)


class ButcePlani(Base, TamAuditMixin):
    """Bir donem icin butce basligi. Yaklasan odeme DEGILDIR."""

    __tablename__ = "butce_plani"
    __table_args__ = (
        UniqueConstraint("donem_yili", "donem_ayi", name="uq_butce_plani_donem"),
        CheckConstraint("donem_ayi BETWEEN 1 AND 12", name="donem_ayi_gecerli"),
        CheckConstraint("donem_yili BETWEEN 1900 AND 2999", name="donem_yili_gecerli"),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.MUTABLE, "Bir donem icin butce basligi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    donem_yili: Mapped[int] = mapped_column(info=pii(Pii.P1))
    donem_ayi: Mapped[int] = mapped_column(info=pii(Pii.P1))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))
    aciklama: Mapped[str | None] = mapped_column(Text, info=pii(Pii.P2))


class ButceKalemi(Base, TamAuditMixin):
    """Kategori bazli planlanan tutar."""

    __tablename__ = "butce_kalemi"
    __table_args__ = (
        UniqueConstraint("butce_plani_id", "kategori_id", name="uq_butce_kalemi_kategori"),
        CheckConstraint("planlanan_tutar >= 0", name="planlanan_tutar_negatif_degil"),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.MUTABLE, "Kategori bazli planlanan tutar"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    butce_plani_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("butce_plani.id"), index=True, info=pii(Pii.P0)
    )
    kategori_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kategori.id"), index=True, info=pii(Pii.P0)
    )
    planlanan_tutar: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))


class Yukumluluk(Base, TamAuditMixin):
    """Tekrarlayan veya tekil odeme yukumlulugu basligi."""

    __tablename__ = "yukumluluk"
    __table_args__ = (
        CheckConstraint(
            f"yukumluluk_turu IN ({_kume(YUKUMLULUK_TURLERI)})", name="yukumluluk_turu_gecerli"
        ),
        CheckConstraint(
            "tekrar_deseni IN ('TEKIL', 'AYLIK', 'YILLIK', 'DEGISKEN')",
            name="tekrar_deseni_gecerli",
        ),
        CheckConstraint("durum IN ('AKTIF', 'TAMAMLANDI', 'IPTAL')", name="durum_gecerli"),
        CheckConstraint(
            "finansal_urun_id IS NOT NULL OR kisi_borc_iliskisi_id IS NOT NULL",
            name="yukumluluk_hedef_tasir",
        ),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.DURUM_GECISLI, "Tekrarlayan veya tekil odeme yukumlulugu"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    finansal_urun_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("finansal_urun.id"), index=True, info=pii(Pii.P0)
    )
    kisi_borc_iliskisi_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kisi_borc_iliskisi.id"), index=True, info=pii(Pii.P0)
    )
    kaynak_kayit_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kaynak_kayit.id"), info=pii(Pii.P0)
    )
    yukumluluk_turu: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    tekrar_deseni: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    durum: Mapped[str] = mapped_column(String(20), default="AKTIF", info=pii(Pii.P0))
    baslik: Mapped[str] = mapped_column(String(150), info=pii(Pii.P2))


class YukumlulukDonemi(Base, TamAuditMixin):
    """Yukumlulugun tekil vadesi (occurrence).

    `vade_zamani` kaynakta saat yoksa NULL kalir ve UYDURULMAZ.
    Bildirim saati bir KULLANICI KURALIDIR, belge verisi degildir.
    `asgari_odeme_tutari` ve `toplam_odeme_tutari` AYRI alanlardir.
    """

    __tablename__ = "yukumluluk_donemi"
    __table_args__ = (
        UniqueConstraint("yukumluluk_id", "vade_tarihi", name="uq_yukumluluk_donemi_vade"),
        CheckConstraint(f"durum IN ({_kume(YUKUMLULUK_DONEM_DURUMLARI)})", name="durum_gecerli"),
        CheckConstraint(
            "toplam_odeme_tutari IS NULL OR toplam_odeme_tutari >= 0",
            name="toplam_odeme_negatif_degil",
        ),
        CheckConstraint(
            "asgari_odeme_tutari IS NULL OR asgari_odeme_tutari >= 0",
            name="asgari_odeme_negatif_degil",
        ),
        CheckConstraint(
            "asgari_odeme_tutari IS NULL OR toplam_odeme_tutari IS NULL "
            "OR asgari_odeme_tutari <= toplam_odeme_tutari",
            name="asgari_odeme_toplami_asmaz",
        ),
        CheckConstraint(
            "toplam_odeme_tutari IS NOT NULL OR durum = 'BELIRSIZ'",
            name="tutarsiz_donem_belirsiz",
        ),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.DURUM_GECISLI, "Yukumlulugun tekil vadesi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    yukumluluk_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("yukumluluk.id"), index=True, info=pii(Pii.P0)
    )
    kaynak_kayit_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kaynak_kayit.id"), info=pii(Pii.P0)
    )
    vade_tarihi: Mapped[date] = mapped_column(TARIH, index=True, info=pii(Pii.P2))
    vade_zamani: Mapped[datetime | None] = mapped_column(ZAMAN, info=pii(Pii.P2))
    toplam_odeme_tutari: Mapped[Decimal | None] = mapped_column(PARA, info=pii(Pii.P2))
    asgari_odeme_tutari: Mapped[Decimal | None] = mapped_column(PARA, info=pii(Pii.P2))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))
    durum: Mapped[str] = mapped_column(String(20), default="BEKLIYOR", info=pii(Pii.P0))


class YukumlulukIslemEslesmesi(Base, OlusturmaAuditMixin):
    """Vadenin hangi odemeyle kapandigi.

    Yalnizca `ONAYLANDI` satirlar kalan tutar hesabina girer.
    """

    __tablename__ = "yukumluluk_islem_eslesmesi"
    __table_args__ = (
        UniqueConstraint("yukumluluk_donemi_id", "islem_id", name="uq_yukumluluk_islem_eslesmesi"),
        CheckConstraint("eslesen_tutar > 0", name="eslesen_tutar_pozitif"),
        CheckConstraint(
            "eslesme_yontemi IN ('OTOMATIK_YUKSEK_GUVEN', 'MANUEL_ONAY', 'KAYNAK_BELGESI')",
            name="eslesme_yontemi_gecerli",
        ),
        CheckConstraint(
            "eslesme_durumu IN ('ACIK', 'ONAYLANDI', 'REDDEDILDI')", name="eslesme_durumu_gecerli"
        ),
        tablo(YasamDongusu.APPEND_ONLY, "Vadenin odemeyle eslesmesi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    yukumluluk_donemi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("yukumluluk_donemi.id"), index=True, info=pii(Pii.P0)
    )
    islem_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("islem.id"), index=True, info=pii(Pii.P0)
    )
    eslesen_tutar: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))
    eslesme_yontemi: Mapped[str] = mapped_column(String(30), info=pii(Pii.P0))
    eslesme_durumu: Mapped[str] = mapped_column(String(20), default="ACIK", info=pii(Pii.P0))


class HatirlatmaKurali(Base, TamAuditMixin):
    """Kullanicinin bildirim tercihi.

    `bildirim_saati` BELGEDEN GELMEZ; kullanici kuralidir (karar K-07).
    Ilk surumde yalniz `UYGULAMA_ICI` kanali etkindir (risk R-04).
    """

    __tablename__ = "hatirlatma_kurali"
    __table_args__ = (
        CheckConstraint(
            "kapsam_turu IN ('TUM', 'YUKUMLULUK_TURU', 'TEKIL_YUKUMLULUK')",
            name="kapsam_turu_gecerli",
        ),
        CheckConstraint("kanal IN ('UYGULAMA_ICI', 'EPOSTA', 'TAKVIM')", name="kanal_gecerli"),
        CheckConstraint(
            "kapsam_turu <> 'YUKUMLULUK_TURU' OR kapsam_yukumluluk_turu IS NOT NULL",
            name="tur_kapsami_deger_tasir",
        ),
        CheckConstraint(
            "kapsam_turu <> 'TEKIL_YUKUMLULUK' OR yukumluluk_id IS NOT NULL",
            name="tekil_kapsam_yukumluluk_tasir",
        ),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.MUTABLE, "Kullanicinin bildirim tercihi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    yukumluluk_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("yukumluluk.id"), info=pii(Pii.P0)
    )
    kapsam_turu: Mapped[str] = mapped_column(String(30), info=pii(Pii.P0))
    kapsam_yukumluluk_turu: Mapped[str | None] = mapped_column(String(20), info=pii(Pii.P0))
    gun_offseti: Mapped[int] = mapped_column(default=-3, info=pii(Pii.P1))
    bildirim_saati: Mapped[time] = mapped_column(Time, info=pii(Pii.P1))
    zaman_dilimi: Mapped[str] = mapped_column(String(40), default=ZAMAN_DILIMI, info=pii(Pii.P0))
    kanal: Mapped[str] = mapped_column(String(20), default="UYGULAMA_ICI", info=pii(Pii.P0))
    aktif_mi: Mapped[bool] = mapped_column(default=True, info=pii(Pii.P0))


class BildirimTeslimati(Base, OlusturmaAuditMixin):
    """Uretilen tekil bildirim.

    Tekillik `(yukumluluk_donemi_id, hatirlatma_kurali_id, planlanan_zaman)`
    uzerindedir; bu, bildirimlerin occurrence + kural icin IDEMPOTENT
    olmasini sema duzeyinde garanti eder (karar K-07).
    """

    __tablename__ = "bildirim_teslimati"
    __table_args__ = (
        UniqueConstraint(
            "yukumluluk_donemi_id",
            "hatirlatma_kurali_id",
            "planlanan_zaman",
            name="uq_bildirim_idempotency",
        ),
        CheckConstraint(
            "durum IN ('PLANLANDI', 'TESLIM_EDILDI', 'BASARISIZ', 'IPTAL')",
            name="durum_gecerli",
        ),
        CheckConstraint(
            "durum <> 'TESLIM_EDILDI' OR teslim_zamani IS NOT NULL",
            name="teslim_edilen_bildirim_zamanli",
        ),
        tablo(YasamDongusu.APPEND_ONLY, "Uretilen tekil bildirim"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    yukumluluk_donemi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("yukumluluk_donemi.id"), index=True, info=pii(Pii.P0)
    )
    hatirlatma_kurali_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("hatirlatma_kurali.id"), index=True, info=pii(Pii.P0)
    )
    planlanan_zaman: Mapped[datetime] = mapped_column(ZAMAN, index=True, info=pii(Pii.P1))
    teslim_zamani: Mapped[datetime | None] = mapped_column(ZAMAN, info=pii(Pii.P1))
    kanal: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    durum: Mapped[str] = mapped_column(String(20), default="PLANLANDI", info=pii(Pii.P0))


Index("ix_yukumluluk_donemi_vade", YukumlulukDonemi.vade_tarihi, YukumlulukDonemi.durum)
Index("ix_yukumluluk_tur_durum", Yukumluluk.yukumluluk_turu, Yukumluluk.durum)
Index("ix_bildirim_teslimati_durum", BildirimTeslimati.durum, BildirimTeslimati.planlanan_zaman)
