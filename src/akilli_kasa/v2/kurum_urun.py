"""D2 - Kurum ve finansal urun.

`finansal_urun` butun urunlerin ortak kimligidir; `banka_hesabi`,
`kart_hesabi`, `kredi_sozlesmesi` ve `yatirim_hesabi` bu kimlik uzerinde
ozellesir. Legacy `hesap` tablosunun genel "hesap" kavrami V2'de
urun turune gore AYRISIR (karar K-02).

Tam IBAN, kart, hesap ve kredi referansi hicbir kolonda acik metin
tutulmaz; sunum icin `referans_sonu`, eslestirme icin `referans_hmac`
kullanilir (karar K-09).
"""

from datetime import date
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Identity,
    Index,
    String,
    Text,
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
from akilli_kasa.v2.tipler import (
    ANAHTAR_SURUMU,
    KIMLIK,
    ORAN,
    OZET64,
    PARA,
    PARA_BIRIMI,
    SON_DORT,
    TARIH,
)


class Kurum(Base, TamAuditMixin):
    """Banka, isveren ve diger kurum katalogu."""

    __tablename__ = "kurum"
    __table_args__ = (
        CheckConstraint("trim(kurum_kodu) <> ''", name="kurum_kodu_bos_degil"),
        CheckConstraint("kurum_kodu = upper(kurum_kodu)", name="kurum_kodu_buyuk_harf"),
        CheckConstraint(
            "kurum_turu IN ('BANKA', 'ISVEREN', 'SIGORTA', 'YAN_HAK_SAGLAYICI', "
            "'ODEME_KURULUSU', 'ARACI_KURUM', 'DIGER')",
            name="kurum_turu_gecerli",
        ),
        CheckConstraint("durum IN ('AKTIF', 'PASIF', 'BIRLESTIRILDI')", name="durum_gecerli"),
        CheckConstraint("trim(kisa_ad) <> ''", name="kisa_ad_bos_degil"),
        CheckConstraint(
            "ulke_kodu IS NULL OR (length(ulke_kodu) = 2 AND ulke_kodu = upper(ulke_kodu))",
            name="ulke_kodu_gecerli",
        ),
        CheckConstraint(
            "swift_bic IS NULL OR (length(swift_bic) IN (8, 11) AND swift_bic = upper(swift_bic))",
            name="swift_bic_gecerli",
        ),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.KATALOG, "Banka, isveren ve diger kurum katalogu"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kurum_kodu: Mapped[str] = mapped_column(String(50), unique=True, info=pii(Pii.P0))
    kurum_turu: Mapped[str] = mapped_column(String(30), info=pii(Pii.P0))
    durum: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    hukuki_unvan: Mapped[str | None] = mapped_column(String(250), info=pii(Pii.P0))
    kisa_ad: Mapped[str] = mapped_column(String(150), info=pii(Pii.P0))
    ulke_kodu: Mapped[str | None] = mapped_column(String(2), info=pii(Pii.P0))
    swift_bic: Mapped[str | None] = mapped_column(String(11), info=pii(Pii.P0))
    aciklama: Mapped[str | None] = mapped_column(Text, info=pii(Pii.P0))


class KurumBirimi(Base, TamAuditMixin):
    """Sube, isyeri veya organizasyon birimi."""

    __tablename__ = "kurum_birimi"
    __table_args__ = (
        UniqueConstraint("kurum_id", "birim_kodu", name="uq_kurum_birimi_kurum_kod"),
        CheckConstraint(
            "ust_kurum_birimi_id IS NULL OR ust_kurum_birimi_id <> id",
            name="ust_birim_kendisi_degil",
        ),
        CheckConstraint(
            "birim_turu IN ('SUBE', 'ISYERI', 'GENEL_MUDURLUK', 'ORGANIZASYON', 'DIGER')",
            name="birim_turu_gecerli",
        ),
        CheckConstraint("durum IN ('AKTIF', 'PASIF')", name="durum_gecerli"),
        CheckConstraint("trim(ad) <> ''", name="ad_bos_degil"),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.KATALOG, "Sube, isyeri veya organizasyon birimi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kurum_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kurum.id"), index=True, info=pii(Pii.P0)
    )
    ust_kurum_birimi_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kurum_birimi.id"), index=True, info=pii(Pii.P0)
    )
    birim_kodu: Mapped[str | None] = mapped_column(String(50), info=pii(Pii.P0))
    birim_turu: Mapped[str] = mapped_column(String(30), info=pii(Pii.P0))
    durum: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    ad: Mapped[str] = mapped_column(String(150), info=pii(Pii.P0))
    sehir: Mapped[str | None] = mapped_column(String(100), info=pii(Pii.P0))
    aciklama: Mapped[str | None] = mapped_column(Text, info=pii(Pii.P0))


class FinansalUrun(Base, TamAuditMixin):
    """Butun finansal urunlerin ortak kimligi."""

    __tablename__ = "finansal_urun"
    __table_args__ = (
        CheckConstraint(
            "urun_turu IN ('BANKA_HESABI', 'KART_HESABI', 'KREDI', 'YATIRIM_HESABI')",
            name="urun_turu_gecerli",
        ),
        CheckConstraint("durum IN ('AKTIF', 'KAPALI', 'IPTAL')", name="durum_gecerli"),
        CheckConstraint("trim(gorunen_ad) <> ''", name="gorunen_ad_bos_degil"),
        CheckConstraint(
            "kapanis_tarihi IS NULL OR acilis_tarihi IS NULL OR kapanis_tarihi >= acilis_tarihi",
            name="tarih_araligi_gecerli",
        ),
        CheckConstraint("durum <> 'KAPALI' OR kapanis_tarihi IS NOT NULL", name="kapanis_tarihli"),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.DURUM_GECISLI, "Butun finansal urunlerin ortak kimligi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kurum_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kurum.id"), index=True, info=pii(Pii.P0)
    )
    kurum_birimi_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kurum_birimi.id"), info=pii(Pii.P0)
    )
    urun_turu: Mapped[str] = mapped_column(String(30), info=pii(Pii.P0))
    durum: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    gorunen_ad: Mapped[str] = mapped_column(String(150), info=pii(Pii.P1))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))
    acilis_tarihi: Mapped[date | None] = mapped_column(TARIH, info=pii(Pii.P1))
    kapanis_tarihi: Mapped[date | None] = mapped_column(TARIH, info=pii(Pii.P1))
    aciklama: Mapped[str | None] = mapped_column(Text, info=pii(Pii.P1))


class FinansalUrunSahibi(Base, OlusturmaAuditMixin):
    """Urun-kisi sahiplik bagi, zaman araligiyla."""

    __tablename__ = "finansal_urun_sahibi"
    __table_args__ = (
        CheckConstraint(
            "sahiplik_turu IN ('ASIL', 'ORTAK', 'VEKIL', 'YETKILI')",
            name="sahiplik_turu_gecerli",
        ),
        CheckConstraint(
            "gecerlilik_bitisi IS NULL OR gecerlilik_bitisi >= gecerlilik_baslangici",
            name="gecerlilik_araligi_gecerli",
        ),
        tablo(YasamDongusu.APPEND_ONLY, "Urun-kisi sahiplik bagi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    finansal_urun_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("finansal_urun.id"), index=True, info=pii(Pii.P0)
    )
    kisi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kisi.id"), index=True, info=pii(Pii.P1)
    )
    sahiplik_turu: Mapped[str] = mapped_column(String(20), info=pii(Pii.P1))
    gecerlilik_baslangici: Mapped[date] = mapped_column(TARIH, info=pii(Pii.P1))
    gecerlilik_bitisi: Mapped[date | None] = mapped_column(TARIH, info=pii(Pii.P1))


class FinansalUrunReferansi(Base, OlusturmaAuditMixin):
    """Maskeli referans kaniti ve anahtarli cozumleme anahtari.

    `referans_hmac` gizli anahtarla uretilir; anahtar veritabaninda ve
    repository'de BULUNMAZ (karar K-09, risk R-02). Tam referans hicbir
    kolonda saklanmaz.
    """

    __tablename__ = "finansal_urun_referansi"
    __table_args__ = (
        UniqueConstraint(
            "finansal_urun_id",
            "referans_turu",
            "referans_sonu",
            "kaynak_sistemi",
            name="uq_finansal_urun_referans_kaniti",
        ),
        UniqueConstraint("referans_hmac", "hmac_anahtar_surumu", name="uq_referans_hmac"),
        CheckConstraint(
            "referans_turu IN ('HESAP_SONU', 'KART_SONU', 'KREDI_SONU', "
            "'IBAN_SONU', 'DIGER_MASKELI')",
            name="referans_turu_gecerli",
        ),
        CheckConstraint("referans_sonu ~ '^[0-9]{4}$'", name="referans_sonu_gecerli"),
        CheckConstraint("length(referans_hmac) = 64", name="referans_hmac_gecerli"),
        CheckConstraint("hmac_anahtar_surumu >= 1", name="anahtar_surumu_pozitif"),
        CheckConstraint("trim(kaynak_sistemi) <> ''", name="kaynak_sistemi_bos_degil"),
        CheckConstraint(
            "gecerlilik_bitis_tarihi IS NULL OR gecerlilik_baslangic_tarihi IS NULL "
            "OR gecerlilik_bitis_tarihi >= gecerlilik_baslangic_tarihi",
            name="tarih_araligi_gecerli",
        ),
        tablo(YasamDongusu.APPEND_ONLY, "Maskeli referans kaniti ve HMAC cozumleme anahtari"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    finansal_urun_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("finansal_urun.id"), index=True, info=pii(Pii.P0)
    )
    referans_turu: Mapped[str] = mapped_column(String(30), info=pii(Pii.P0))
    referans_sonu: Mapped[str] = mapped_column(SON_DORT, info=pii(Pii.P1))
    referans_hmac: Mapped[str] = mapped_column(OZET64, info=pii(Pii.P1))
    hmac_anahtar_surumu: Mapped[int] = mapped_column(ANAHTAR_SURUMU, default=1, info=pii(Pii.P0))
    kaynak_sistemi: Mapped[str] = mapped_column(String(50), info=pii(Pii.P0))
    gecerlilik_baslangic_tarihi: Mapped[date | None] = mapped_column(TARIH, info=pii(Pii.P1))
    gecerlilik_bitis_tarihi: Mapped[date | None] = mapped_column(TARIH, info=pii(Pii.P1))


class BankaHesabi(Base, TamAuditMixin):
    """Vadesiz veya vadeli hesap sozlesmesi."""

    __tablename__ = "banka_hesabi"
    __table_args__ = (
        CheckConstraint(
            "hesap_turu IN ('VADESIZ', 'VADELI', 'BIRIKIM', 'DIGER')",
            name="hesap_turu_gecerli",
        ),
        CheckConstraint("durum IN ('AKTIF', 'KAPALI', 'DONDURULDU')", name="durum_gecerli"),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.DURUM_GECISLI, "Vadesiz veya vadeli hesap sozlesmesi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    finansal_urun_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("finansal_urun.id"), unique=True, info=pii(Pii.P0)
    )
    hesap_turu: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    durum: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    hesap_numarasi_sonu: Mapped[str | None] = mapped_column(SON_DORT, info=pii(Pii.P1))
    iban_sonu: Mapped[str | None] = mapped_column(SON_DORT, info=pii(Pii.P1))


class EkHesap(Base, TamAuditMixin):
    """Hesaba bagli kredili mevduat (ek hesap) sozlesmesi.

    Ek hesap limiti ve bakiyesi ISLEM DEGILDIR; yalniz
    `ek_hesap_durum_goruntusu` uretir (dogrulama V-H5).
    """

    __tablename__ = "ek_hesap"
    __table_args__ = (
        CheckConstraint("durum IN ('AKTIF', 'KAPALI', 'DONDURULDU')", name="durum_gecerli"),
        CheckConstraint("limit_tutari IS NULL OR limit_tutari >= 0", name="limit_negatif_degil"),
        CheckConstraint("faiz_orani IS NULL OR faiz_orani >= 0", name="faiz_negatif_degil"),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.DURUM_GECISLI, "Hesaba bagli kredili mevduat sozlesmesi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    banka_hesabi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("banka_hesabi.id"), unique=True, info=pii(Pii.P0)
    )
    durum: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    limit_tutari: Mapped[Decimal | None] = mapped_column(PARA, info=pii(Pii.P2))
    faiz_orani: Mapped[Decimal | None] = mapped_column(ORAN, info=pii(Pii.P2))
    acilis_tarihi: Mapped[date | None] = mapped_column(TARIH, info=pii(Pii.P1))


class KartHesabi(Base, TamAuditMixin):
    """Kart borc ve ekstre sozlesmesi.

    Kart hesabi bir SOZLESMEDIR; fiziksel/sanal ve asil/ek ayrimi
    `kart` tablosunda yasar (karar K-06).
    """

    __tablename__ = "kart_hesabi"
    __table_args__ = (
        UniqueConstraint("id", "finansal_urun_id", name="uq_kart_hesabi_bilesik"),
        CheckConstraint("durum IN ('AKTIF', 'KAPALI', 'DONDURULDU')", name="durum_gecerli"),
        CheckConstraint("toplam_limit IS NULL OR toplam_limit >= 0", name="limit_negatif_degil"),
        CheckConstraint(
            "kesim_gunu IS NULL OR kesim_gunu BETWEEN 1 AND 31", name="kesim_gunu_gecerli"
        ),
        CheckConstraint(
            "son_odeme_gunu IS NULL OR son_odeme_gunu BETWEEN 1 AND 31",
            name="son_odeme_gunu_gecerli",
        ),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.DURUM_GECISLI, "Kart borc ve ekstre sozlesmesi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    finansal_urun_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("finansal_urun.id"), unique=True, info=pii(Pii.P0)
    )
    durum: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    urun_ailesi: Mapped[str | None] = mapped_column(String(60), info=pii(Pii.P1))
    toplam_limit: Mapped[Decimal | None] = mapped_column(PARA, info=pii(Pii.P2))
    kesim_gunu: Mapped[int | None] = mapped_column(info=pii(Pii.P1))
    son_odeme_gunu: Mapped[int | None] = mapped_column(info=pii(Pii.P1))


class Kart(Base, TamAuditMixin):
    """Fiziksel/sanal, asil/ek kart ve kart hamili kimligi.

    `(id, kart_hesabi_id)` uzerindeki tekillik, `kart_ekstresi_satiri`
    bilesik dis anahtarinin hedefidir: bir kart hesabinin ekstre satiri
    baska bir kart hesabinin kartina BAGLANAMAZ (karar K-06).
    """

    __tablename__ = "kart"
    __table_args__ = (
        UniqueConstraint("id", "kart_hesabi_id", name="uq_kart_hesabi_bilesik"),
        UniqueConstraint("kart_hesabi_id", "kart_sonu", name="uq_kart_hesabi_kart_sonu"),
        CheckConstraint("kart_sonu ~ '^[0-9]{4}$'", name="kart_sonu_gecerli"),
        CheckConstraint("kart_turu IN ('KREDI', 'BANKA')", name="kart_turu_gecerli"),
        CheckConstraint("kart_formu IN ('FIZIKSEL', 'SANAL')", name="kart_formu_gecerli"),
        CheckConstraint("hamil_turu IN ('ASIL', 'EK')", name="hamil_turu_gecerli"),
        CheckConstraint("durum IN ('AKTIF', 'KAPALI', 'IPTAL')", name="durum_gecerli"),
        CheckConstraint(
            "son_kullanma_ayi IS NULL OR son_kullanma_ayi BETWEEN 1 AND 12",
            name="son_kullanma_ayi_gecerli",
        ),
        CheckConstraint("durum <> 'KAPALI' OR kapama_tarihi IS NOT NULL", name="kapama_tarihli"),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.DURUM_GECISLI, "Fiziksel/sanal, asil/ek kart ve hamil kimligi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kart_hesabi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kart_hesabi.id"), index=True, info=pii(Pii.P0)
    )
    kart_hamili_kisi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kisi.id"), index=True, info=pii(Pii.P1)
    )
    yeniledigi_kart_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kart.id"), unique=True, info=pii(Pii.P0)
    )
    kart_sonu: Mapped[str] = mapped_column(SON_DORT, info=pii(Pii.P1))
    kart_turu: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    kart_formu: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    hamil_turu: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    durum: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    gorunen_ad: Mapped[str] = mapped_column(String(150), info=pii(Pii.P1))
    marka: Mapped[str | None] = mapped_column(String(50), info=pii(Pii.P0))
    verilis_tarihi: Mapped[date | None] = mapped_column(TARIH, info=pii(Pii.P1))
    son_kullanma_ayi: Mapped[int | None] = mapped_column(info=pii(Pii.P1))
    son_kullanma_yili: Mapped[int | None] = mapped_column(info=pii(Pii.P1))
    kapama_tarihi: Mapped[date | None] = mapped_column(TARIH, info=pii(Pii.P1))
    kapama_nedeni: Mapped[str | None] = mapped_column(String(150), info=pii(Pii.P1))


class KrediSozlesmesi(Base, TamAuditMixin):
    """Kredi sozlesmesi basligi.

    Kalan borc ve sonraki taksit gibi OZET degerler bu tabloda KOLON
    DEGILDIR; `kredi_durum_goruntusu` ve turetilmis gorunumlerden okunur
    (karar K-02, legacy `kredi` tablosunun ozet alanlari kaldirildi).
    """

    __tablename__ = "kredi_sozlesmesi"
    __table_args__ = (
        CheckConstraint(
            "kredi_turu IN ('IHTIYAC', 'TASIT', 'KONUT', 'TICARI', 'DIGER')",
            name="kredi_turu_gecerli",
        ),
        CheckConstraint("durum IN ('AKTIF', 'KAPANDI', 'IPTAL')", name="durum_gecerli"),
        CheckConstraint("kredi_tutari > 0", name="kredi_tutari_pozitif"),
        CheckConstraint("toplam_taksit > 0", name="toplam_taksit_pozitif"),
        CheckConstraint("faiz_orani IS NULL OR faiz_orani >= 0", name="faiz_negatif_degil"),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.DURUM_GECISLI, "Kredi sozlesmesi basligi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    finansal_urun_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("finansal_urun.id"), unique=True, info=pii(Pii.P0)
    )
    kredi_turu: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    durum: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    kredi_tutari: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))
    faiz_orani: Mapped[Decimal | None] = mapped_column(ORAN, info=pii(Pii.P2))
    toplam_taksit: Mapped[int] = mapped_column(info=pii(Pii.P1))
    kullandirim_tarihi: Mapped[date | None] = mapped_column(TARIH, info=pii(Pii.P1))


Index("ix_kurum_tur_durum", Kurum.kurum_turu, Kurum.durum)
Index("ix_finansal_urun_kurum_tur", FinansalUrun.kurum_id, FinansalUrun.urun_turu)
Index("ix_finansal_urun_durum", FinansalUrun.durum)
Index(
    "ix_finansal_urun_referansi_son",
    FinansalUrunReferansi.referans_turu,
    FinansalUrunReferansi.referans_sonu,
)
Index("ix_finansal_urun_referansi_hmac", FinansalUrunReferansi.referans_hmac)
Index("ix_kart_hesabi_durum", Kart.kart_hesabi_id, Kart.durum)
Index("ix_kart_hamil", Kart.kart_hamili_kisi_id, Kart.durum)
