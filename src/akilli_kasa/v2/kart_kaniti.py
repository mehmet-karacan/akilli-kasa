"""D5 - Kart kanitlari.

Bu modulun cekirdegi `kart_ekstresi_satiri.kart_id`'dir: Faz A'nin en
somut sema karari ve kabul kriteri (karar K-06, bulgu B-11).

Iki bilesik dis anahtar, satirin YANLIS karta baglanmasini imkansiz kilar:

    kart_ekstresi_satiri (kart_ekstresi_id, kart_hesabi_id)
        -> kart_ekstresi (id, kart_hesabi_id)
    kart_ekstresi_satiri (kart_id, kart_hesabi_id)
        -> kart (id, kart_hesabi_id)

Kart bilinmiyorsa satir ATILMAZ: `kart_id` NULL kalir, `kalite_durumu`
`KART_BELIRSIZ` olur ve satir kart hesabina bagli kalir.
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from akilli_kasa.v2.temel import Base, OlusturmaAuditMixin, Pii, YasamDongusu, pii, tablo
from akilli_kasa.v2.tipler import KIMLIK, PARA, PARA_BIRIMI, TARIH, ZAMAN


class KartEkstresi(Base, OlusturmaAuditMixin):
    """Kart hesabinin bir donem ekstresi.

    `asgari_odeme_tutari` bir ISLEM DEGILDIR (dogrulama V-K7); bilgi
    olarak durur ve `yukumluluk_donemi` icin girdi olusturur.
    """

    __tablename__ = "kart_ekstresi"
    __table_args__ = (
        UniqueConstraint(
            "kart_hesabi_id", "hesap_kesim_tarihi", "kaynak_dosya_id", name="uq_kart_ekstresi"
        ),
        UniqueConstraint("id", "kart_hesabi_id", name="uq_kart_ekstresi_bilesik"),
        CheckConstraint("donem_bitisi >= donem_baslangici", name="donem_araligi_gecerli"),
        CheckConstraint("son_odeme_tarihi > hesap_kesim_tarihi", name="son_odeme_kesimden_sonra"),
        CheckConstraint(
            "asgari_odeme_tutari IS NULL OR asgari_odeme_tutari >= 0",
            name="asgari_odeme_negatif_degil",
        ),
        CheckConstraint(
            "asgari_odeme_tutari IS NULL OR donem_borcu IS NULL "
            "OR asgari_odeme_tutari <= donem_borcu",
            name="asgari_odeme_donem_borcunu_asmaz",
        ),
        tablo(YasamDongusu.APPEND_ONLY, "Kart hesabinin bir donem ekstresi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kart_hesabi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kart_hesabi.id"), index=True, info=pii(Pii.P0)
    )
    kaynak_dosya_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kaynak_dosya.id"), index=True, info=pii(Pii.P0)
    )
    donem_baslangici: Mapped[date] = mapped_column(TARIH, info=pii(Pii.P1))
    donem_bitisi: Mapped[date] = mapped_column(TARIH, info=pii(Pii.P1))
    hesap_kesim_tarihi: Mapped[date] = mapped_column(TARIH, info=pii(Pii.P1))
    son_odeme_tarihi: Mapped[date] = mapped_column(TARIH, index=True, info=pii(Pii.P1))
    donem_borcu: Mapped[Decimal | None] = mapped_column(PARA, info=pii(Pii.P2))
    asgari_odeme_tutari: Mapped[Decimal | None] = mapped_column(PARA, info=pii(Pii.P2))
    onceki_donem_borcu: Mapped[Decimal | None] = mapped_column(PARA, info=pii(Pii.P2))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))


class KartEkstresiSatiri(Base, OlusturmaAuditMixin):
    """Kart ekstresi satiri; DOGRUDAN `kart_id` tasir.

    `kart_cozumleme_yontemi` cozumlemenin kanididir. Is Bankasi
    `SANAL KART NO` / `EK KART NO` bolum basliklari bir durum makinesiyle
    sonraki satirlara tasinir; ham baglam `kaynak_kayit.bolum_baglami`
    icinde saklanir ve yontem `BOLUM_BAGLAMI` bu kanida isaret eder.
    """

    __tablename__ = "kart_ekstresi_satiri"
    __table_args__ = (
        ForeignKeyConstraint(
            ["kart_ekstresi_id", "kart_hesabi_id"],
            ["kart_ekstresi.id", "kart_ekstresi.kart_hesabi_id"],
            name="fk_kart_satiri_ekstre_hesabi",
        ),
        ForeignKeyConstraint(
            ["kart_id", "kart_hesabi_id"],
            ["kart.id", "kart.kart_hesabi_id"],
            name="fk_kart_satiri_kart_hesabi",
        ),
        UniqueConstraint("kaynak_kayit_id", name="uq_kart_satiri_kaynak"),
        UniqueConstraint("kart_ekstresi_id", "sira_no", name="uq_kart_satiri_sira"),
        CheckConstraint("sira_no > 0", name="sira_no_pozitif"),
        CheckConstraint("tutar > 0", name="tutar_pozitif"),
        CheckConstraint("yon IN ('+', '-')", name="yon_gecerli"),
        CheckConstraint(
            "satir_turu IN ('HARCAMA', 'IADE', 'IPTAL', 'ODEME', 'FAIZ', "
            "'UCRET', 'VERGI', 'NAKIT_AVANS', 'PUAN_BILGI')",
            name="satir_turu_gecerli",
        ),
        CheckConstraint(
            "kart_cozumleme_yontemi IN ('BOLUM_BAGLAMI', 'SATIR_KART_SONU', "
            "'TEK_KART', 'MANUEL_ONAY', 'COZULEMEDI')",
            name="kart_cozumleme_yontemi_gecerli",
        ),
        CheckConstraint(
            "kalite_durumu IN ('TAM', 'KART_BELIRSIZ', 'TUTAR_BELIRSIZ', 'TARIH_BELIRSIZ')",
            name="kalite_durumu_gecerli",
        ),
        CheckConstraint(
            "kart_id IS NOT NULL OR kalite_durumu = 'KART_BELIRSIZ'",
            name="kartsiz_satir_belirsiz_isaretlenir",
        ),
        CheckConstraint(
            "kart_id IS NULL OR kart_cozumleme_yontemi <> 'COZULEMEDI'",
            name="cozulen_kart_yontem_tasir",
        ),
        CheckConstraint(
            "(taksit_sirasi IS NULL) = (toplam_taksit IS NULL)",
            name="taksit_alanlari_birlikte",
        ),
        CheckConstraint(
            "toplam_taksit IS NULL OR (toplam_taksit > 1 AND taksit_sirasi BETWEEN 1 "
            "AND toplam_taksit)",
            name="taksit_sirasi_gecerli",
        ),
        tablo(YasamDongusu.IMMUTABLE, "Kart ekstresi satiri; dogrudan kart kimligi tasir"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kart_ekstresi_id: Mapped[int] = mapped_column(KIMLIK, index=True, info=pii(Pii.P0))
    kart_hesabi_id: Mapped[int] = mapped_column(KIMLIK, index=True, info=pii(Pii.P0))
    kart_id: Mapped[int | None] = mapped_column(KIMLIK, info=pii(Pii.P0))
    kaynak_kayit_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kaynak_kayit.id"), info=pii(Pii.P0)
    )
    sira_no: Mapped[int] = mapped_column(info=pii(Pii.P0))
    islem_tarihi: Mapped[date] = mapped_column(TARIH, index=True, info=pii(Pii.P2))
    islem_zamani: Mapped[datetime | None] = mapped_column(ZAMAN, info=pii(Pii.P2))
    satir_turu: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    yon: Mapped[str] = mapped_column(String(1), info=pii(Pii.P2))
    tutar: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))
    taksit_sirasi: Mapped[int | None] = mapped_column(info=pii(Pii.P2))
    toplam_taksit: Mapped[int | None] = mapped_column(info=pii(Pii.P2))
    kart_cozumleme_yontemi: Mapped[str] = mapped_column(String(30), info=pii(Pii.P0))
    kalite_durumu: Mapped[str] = mapped_column(String(20), default="TAM", info=pii(Pii.P0))
    isyeri_metni: Mapped[str | None] = mapped_column(String(250), info=pii(Pii.P2))
    aciklama: Mapped[str | None] = mapped_column(Text, info=pii(Pii.P2))


class KartDurumGoruntusu(Base, OlusturmaAuditMixin):
    """Kart hesabinin limit/borc/kullanilabilir anlik goruntusu."""

    __tablename__ = "kart_durum_goruntusu"
    __table_args__ = (
        UniqueConstraint(
            "kart_hesabi_id", "gozlem_zamani", "kaynak_sistemi", name="uq_kart_durum_kaniti"
        ),
        CheckConstraint("toplam_limit IS NULL OR toplam_limit >= 0", name="limit_negatif_degil"),
        CheckConstraint(
            "kullanilabilir_limit IS NULL OR kullanilabilir_limit >= 0",
            name="kullanilabilir_negatif_degil",
        ),
        CheckConstraint(
            "toplam_limit IS NULL OR kullanilabilir_limit IS NULL "
            "OR kullanilabilir_limit <= toplam_limit",
            name="kullanilabilir_limiti_asmaz",
        ),
        tablo(YasamDongusu.APPEND_ONLY, "Kart hesabinin anlik durum goruntusu"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kart_hesabi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kart_hesabi.id"), index=True, info=pii(Pii.P0)
    )
    kaynak_kayit_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kaynak_kayit.id"), info=pii(Pii.P0)
    )
    gozlem_zamani: Mapped[datetime] = mapped_column(ZAMAN, info=pii(Pii.P0))
    kaynak_sistemi: Mapped[str] = mapped_column(String(50), info=pii(Pii.P0))
    toplam_limit: Mapped[Decimal | None] = mapped_column(PARA, info=pii(Pii.P2))
    kullanilabilir_limit: Mapped[Decimal | None] = mapped_column(PARA, info=pii(Pii.P2))
    guncel_borc: Mapped[Decimal | None] = mapped_column(PARA, info=pii(Pii.P2))
    gelecek_taksit_toplami: Mapped[Decimal | None] = mapped_column(PARA, info=pii(Pii.P2))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))


class KartTaksitPlani(Base, OlusturmaAuditMixin):
    """Taksitli alisverisin plani.

    `orijinal_tutar` ile donem taksidi AYRI tutarlardir ve TOPLANMAZLAR
    (dogrulama V-K5). Rapor katmani yalniz `kart_taksiti.tutar` degerini
    donem giderine yazar.
    """

    __tablename__ = "kart_taksit_plani"
    __table_args__ = (
        CheckConstraint("orijinal_tutar > 0", name="orijinal_tutar_pozitif"),
        CheckConstraint("toplam_taksit > 1", name="toplam_taksit_gecerli"),
        CheckConstraint("durum IN ('AKTIF', 'TAMAMLANDI', 'IPTAL')", name="durum_gecerli"),
        tablo(YasamDongusu.DURUM_GECISLI, "Taksitli alisverisin plani"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kart_hesabi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kart_hesabi.id"), index=True, info=pii(Pii.P0)
    )
    baslatan_satir_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kart_ekstresi_satiri.id"), info=pii(Pii.P0)
    )
    kart_id: Mapped[int | None] = mapped_column(KIMLIK, ForeignKey("kart.id"), info=pii(Pii.P0))
    alisveris_tarihi: Mapped[date] = mapped_column(TARIH, info=pii(Pii.P2))
    orijinal_tutar: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))
    toplam_taksit: Mapped[int] = mapped_column(info=pii(Pii.P2))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))
    durum: Mapped[str] = mapped_column(String(20), default="AKTIF", info=pii(Pii.P0))
    isyeri_metni: Mapped[str | None] = mapped_column(String(250), info=pii(Pii.P2))


class KartTaksiti(Base, OlusturmaAuditMixin):
    """Plan icindeki tekil donem taksidi."""

    __tablename__ = "kart_taksiti"
    __table_args__ = (
        UniqueConstraint("kart_taksit_plani_id", "taksit_sirasi", name="uq_kart_taksiti_sira"),
        CheckConstraint("taksit_sirasi > 0", name="taksit_sirasi_pozitif"),
        CheckConstraint("tutar > 0", name="tutar_pozitif"),
        CheckConstraint(
            "durum IN ('BEKLIYOR', 'YANSIDI', 'ODENDI', 'IPTAL')", name="durum_gecerli"
        ),
        tablo(YasamDongusu.DURUM_GECISLI, "Plan icindeki tekil donem taksidi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kart_taksit_plani_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kart_taksit_plani.id"), index=True, info=pii(Pii.P0)
    )
    taksit_sirasi: Mapped[int] = mapped_column(info=pii(Pii.P2))
    vade_tarihi: Mapped[date | None] = mapped_column(TARIH, index=True, info=pii(Pii.P2))
    tutar: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))
    durum: Mapped[str] = mapped_column(String(20), default="BEKLIYOR", info=pii(Pii.P0))


class KartTaksitYansimasi(Base, OlusturmaAuditMixin):
    """Taksidin hangi ekstre doneminde yansidiginin kaniti.

    Ayni taksidin iki donemde sayilmasini engeller (dogrulama V-K5).
    """

    __tablename__ = "kart_taksit_yansimasi"
    __table_args__ = (
        UniqueConstraint("kart_taksiti_id", name="uq_kart_taksit_yansimasi_taksit"),
        CheckConstraint("yansiyan_tutar > 0", name="yansiyan_tutar_pozitif"),
        tablo(YasamDongusu.APPEND_ONLY, "Taksidin ekstre doneminde yansimasinin kaniti"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kart_taksiti_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kart_taksiti.id"), info=pii(Pii.P0)
    )
    kart_ekstresi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kart_ekstresi.id"), index=True, info=pii(Pii.P0)
    )
    kart_ekstresi_satiri_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kart_ekstresi_satiri.id"), info=pii(Pii.P0)
    )
    yansiyan_tutar: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))


class KartHesabiOdemesi(Base, OlusturmaAuditMixin):
    """Kart hesabina yapilan odeme olayi.

    Kart odemesi gelir/gider DEGIL TRANSFERDIR (karar K-05).
    """

    __tablename__ = "kart_hesabi_odemesi"
    __table_args__ = (
        CheckConstraint("tutar > 0", name="tutar_pozitif"),
        tablo(YasamDongusu.APPEND_ONLY, "Kart hesabina yapilan odeme olayi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kart_hesabi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kart_hesabi.id"), index=True, info=pii(Pii.P0)
    )
    kaynak_kayit_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kaynak_kayit.id"), info=pii(Pii.P0)
    )
    odeme_tarihi: Mapped[date] = mapped_column(TARIH, index=True, info=pii(Pii.P2))
    tutar: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))


class KartEkstresiOdemeDagitimi(Base, OlusturmaAuditMixin):
    """Odemenin ekstrelere dagitimi.

    Dagitim toplaminin odeme tutarini asmadigi ertelenmis trigger ile
    dogrulanir (veri modeli 7.3).
    """

    __tablename__ = "kart_ekstresi_odeme_dagitimi"
    __table_args__ = (
        UniqueConstraint(
            "kart_hesabi_odemesi_id", "kart_ekstresi_id", name="uq_kart_odeme_dagitimi"
        ),
        CheckConstraint("dagitilan_tutar > 0", name="dagitilan_tutar_pozitif"),
        tablo(YasamDongusu.APPEND_ONLY, "Kart odemesinin ekstrelere dagitimi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kart_hesabi_odemesi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kart_hesabi_odemesi.id"), index=True, info=pii(Pii.P0)
    )
    kart_ekstresi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kart_ekstresi.id"), index=True, info=pii(Pii.P0)
    )
    dagitilan_tutar: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))


Index(
    "ix_kart_ekstresi_satiri_kart",
    KartEkstresiSatiri.kart_id,
    KartEkstresiSatiri.islem_tarihi,
)
Index(
    "ix_kart_ekstresi_satiri_kalite",
    KartEkstresiSatiri.kart_hesabi_id,
    KartEkstresiSatiri.kalite_durumu,
)
Index("ix_kart_taksiti_vade", KartTaksiti.vade_tarihi, KartTaksiti.durum)
Index(
    "ix_kart_durum_gozlem",
    KartDurumGoruntusu.kart_hesabi_id,
    KartDurumGoruntusu.gozlem_zamani.desc(),
)
