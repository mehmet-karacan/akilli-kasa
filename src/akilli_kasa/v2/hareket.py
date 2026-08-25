"""D7 - Canonical hareket ve mutabakat.

`islem` ekonomik olayin BASLIGIDIR ve TUTAR KOLONU TASIMAZ. Tutar yalniz
`islem_ayagi` uzerinde yasar ve her zaman POZITIFTIR; ekonomik yonu `yon`
kolonu tasir (karar K-05). Bu, transferin gelir/gider olarak iki kez
sayilmasini sema duzeyinde engeller.

`islem_ayagi` uzerindeki uc kolonlu bilesik dis anahtar zinciri, bir
ayagin kart kimliginin gercekten o urune ait olmasini zorunlu kilar
(invariant I-C5):

    islem_ayagi (kart_id, kart_hesabi_id)
        -> kart (id, kart_hesabi_id)
    islem_ayagi (kart_hesabi_id, finansal_urun_id)
        -> kart_hesabi (id, finansal_urun_id)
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

from akilli_kasa.v2.temel import (
    Base,
    OlusturmaAuditMixin,
    Pii,
    TamAuditMixin,
    YasamDongusu,
    pii,
    tablo,
)
from akilli_kasa.v2.tipler import GUVEN, KIMLIK, ORAN, PARA, PARA_BIRIMI, SON_DORT, TARIH, ZAMAN


class Kategori(Base, TamAuditMixin):
    """Kategori agaci. Legacy `kategori` ve `kategori_tanimi` V2'de birlesti."""

    __tablename__ = "kategori"
    __table_args__ = (
        CheckConstraint("trim(kategori_kodu) <> ''", name="kategori_kodu_bos_degil"),
        CheckConstraint("kategori_kodu = upper(kategori_kodu)", name="kategori_kodu_buyuk_harf"),
        CheckConstraint("tur IN ('GELIR', 'GIDER', 'TRANSFER')", name="tur_gecerli"),
        CheckConstraint(
            "ust_kategori_id IS NULL OR ust_kategori_id <> id", name="ust_kategori_kendisi_degil"
        ),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.KATALOG, "Kategori agaci"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    ust_kategori_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kategori.id"), index=True, info=pii(Pii.P0)
    )
    kategori_kodu: Mapped[str] = mapped_column(String(60), unique=True, info=pii(Pii.P0))
    ad: Mapped[str] = mapped_column(String(150), info=pii(Pii.P0))
    tur: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    aciklama: Mapped[str | None] = mapped_column(Text, info=pii(Pii.P0))


class Isyeri(Base, TamAuditMixin):
    """Isyeri/merchant kimligi. `karsi_taraf`tan AYRI bir kavramdir."""

    __tablename__ = "isyeri"
    __table_args__ = (
        CheckConstraint("trim(ad) <> ''", name="ad_bos_degil"),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.MUTABLE, "Isyeri/merchant kimligi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    varsayilan_kategori_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kategori.id"), info=pii(Pii.P0)
    )
    ad: Mapped[str] = mapped_column(String(150), unique=True, info=pii(Pii.P1))
    sehir: Mapped[str | None] = mapped_column(String(100), info=pii(Pii.P1))
    aciklama: Mapped[str | None] = mapped_column(Text, info=pii(Pii.P1))


class IsyeriAliasi(Base, OlusturmaAuditMixin):
    """Isyerinin belge metnindeki ad varyantlari."""

    __tablename__ = "isyeri_alias"
    __table_args__ = (
        UniqueConstraint("normalize_alias", name="uq_isyeri_alias_normalize"),
        CheckConstraint("trim(ham_alias) <> ''", name="ham_alias_bos_degil"),
        CheckConstraint("trim(normalize_alias) <> ''", name="normalize_alias_bos_degil"),
        tablo(YasamDongusu.APPEND_ONLY, "Isyeri ad varyantlari"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    isyeri_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("isyeri.id"), index=True, info=pii(Pii.P0)
    )
    ham_alias: Mapped[str] = mapped_column(String(250), info=pii(Pii.P1))
    normalize_alias: Mapped[str] = mapped_column(String(250), info=pii(Pii.P1))


class KarsiTaraf(Base, TamAuditMixin):
    """Transfer veya odeme karsi tarafi."""

    __tablename__ = "karsi_taraf"
    __table_args__ = (
        CheckConstraint("trim(ad) <> ''", name="ad_bos_degil"),
        CheckConstraint(
            "taraf_turu IN ('KISI', 'KURUM', 'KENDI_HESABIM', 'BILINMIYOR')",
            name="taraf_turu_gecerli",
        ),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.MUTABLE, "Transfer veya odeme karsi tarafi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kisi_id: Mapped[int | None] = mapped_column(KIMLIK, ForeignKey("kisi.id"), info=pii(Pii.P2))
    kurum_id: Mapped[int | None] = mapped_column(KIMLIK, ForeignKey("kurum.id"), info=pii(Pii.P0))
    taraf_turu: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    ad: Mapped[str] = mapped_column(String(200), info=pii(Pii.P2))


class KarsiTarafHesabi(Base, OlusturmaAuditMixin):
    """Karsi tarafin maskeli hesap referansi. Tam referans SAKLANMAZ."""

    __tablename__ = "karsi_taraf_hesabi"
    __table_args__ = (
        UniqueConstraint("referans_hmac", "hmac_anahtar_surumu", name="uq_karsi_taraf_hmac"),
        CheckConstraint("referans_sonu ~ '^[0-9]{4}$'", name="referans_sonu_gecerli"),
        CheckConstraint("length(referans_hmac) = 64", name="referans_hmac_gecerli"),
        CheckConstraint("hmac_anahtar_surumu >= 1", name="anahtar_surumu_pozitif"),
        tablo(YasamDongusu.APPEND_ONLY, "Karsi tarafin maskeli hesap referansi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    karsi_taraf_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("karsi_taraf.id"), index=True, info=pii(Pii.P0)
    )
    kurum_id: Mapped[int | None] = mapped_column(KIMLIK, ForeignKey("kurum.id"), info=pii(Pii.P0))
    referans_sonu: Mapped[str] = mapped_column(SON_DORT, info=pii(Pii.P1))
    referans_hmac: Mapped[str] = mapped_column(String(64), info=pii(Pii.P1))
    hmac_anahtar_surumu: Mapped[int] = mapped_column(default=1, info=pii(Pii.P0))


class KategoriEslemeKurali(Base, TamAuditMixin):
    """Otomatik kategori kurali. Legacy `kural` tablosunun V2 karsiligi."""

    __tablename__ = "kategori_esleme_kurali"
    __table_args__ = (
        CheckConstraint("trim(kural_kodu) <> ''", name="kural_kodu_bos_degil"),
        CheckConstraint(
            "eslesme_turu IN ('ISYERI', 'METIN_ICERIR', 'DESEN', 'KARSI_TARAF')",
            name="eslesme_turu_gecerli",
        ),
        CheckConstraint("oncelik >= 0", name="oncelik_negatif_degil"),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.KATALOG, "Otomatik kategori esleme kurali"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kategori_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kategori.id"), index=True, info=pii(Pii.P0)
    )
    kural_kodu: Mapped[str] = mapped_column(String(80), unique=True, info=pii(Pii.P0))
    eslesme_turu: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    eslesme_degeri: Mapped[str] = mapped_column(String(250), info=pii(Pii.P1))
    oncelik: Mapped[int] = mapped_column(default=100, info=pii(Pii.P0))
    aktif_mi: Mapped[bool] = mapped_column(default=True, info=pii(Pii.P0))


class Islem(Base, TamAuditMixin):
    """Ekonomik olay basligi. TUTAR KOLONU YOKTUR.

    Tutar yalniz `islem_ayagi` uzerinde yasar; bu, transferin iki kez
    sayilmasini sema duzeyinde engeller (karar K-05).
    """

    __tablename__ = "islem"
    __table_args__ = (
        CheckConstraint(
            "olay_turu IN ('HARCAMA', 'GELIR', 'TRANSFER', 'IADE', "
            "'UCRET', 'FAIZ', 'VERGI', 'DUZELTME')",
            name="olay_turu_gecerli",
        ),
        CheckConstraint("durum IN ('TASLAK', 'ONAYLI', 'ITIRAZLI', 'IPTAL')", name="durum_gecerli"),
        CheckConstraint(
            "kaynak_niteligi IN ('KESIN', 'GECICI_DONEM_ICI', 'MANUEL')",
            name="kaynak_niteligi_gecerli",
        ),
        CheckConstraint(
            "olay_zamani IS NULL OR olay_tarihi IS NOT NULL", name="zamanli_olay_tarih_tasir"
        ),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.DURUM_GECISLI, "Ekonomik olay basligi; tutar tasimaz"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kategori_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kategori.id"), index=True, info=pii(Pii.P0)
    )
    isyeri_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("isyeri.id"), index=True, info=pii(Pii.P1)
    )
    karsi_taraf_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("karsi_taraf.id"), index=True, info=pii(Pii.P2)
    )
    olay_tarihi: Mapped[date] = mapped_column(TARIH, index=True, info=pii(Pii.P2))
    olay_zamani: Mapped[datetime | None] = mapped_column(ZAMAN, info=pii(Pii.P2))
    olay_turu: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    durum: Mapped[str] = mapped_column(String(20), default="TASLAK", info=pii(Pii.P0))
    kaynak_niteligi: Mapped[str] = mapped_column(String(30), default="KESIN", info=pii(Pii.P0))
    aciklama: Mapped[str | None] = mapped_column(Text, info=pii(Pii.P2))


class IslemAyagi(Base, OlusturmaAuditMixin):
    """Olayin bir urun uzerindeki etkisi.

    `tutar` HER ZAMAN POZITIFTIR; ekonomik yonu `yon` tasir. Ham belgedeki
    isaret `kaynak_kayit.tutar` icinde kanit olarak korunur.
    """

    __tablename__ = "islem_ayagi"
    __table_args__ = (
        ForeignKeyConstraint(
            ["kart_id", "kart_hesabi_id"],
            ["kart.id", "kart.kart_hesabi_id"],
            name="fk_islem_ayagi_kart_hesabi",
        ),
        ForeignKeyConstraint(
            ["kart_hesabi_id", "finansal_urun_id"],
            ["kart_hesabi.id", "kart_hesabi.finansal_urun_id"],
            name="fk_islem_ayagi_hesap_urun",
        ),
        # Bilesik FK MATCH SIMPLE'dir: kart_hesabi_id NULL oldugunda (banka
        # hesabi ayagi) dogrulanmaz. finansal_urun_id bu yuzden ayrica duz FK
        # tasir; aksi halde kartsiz ayaklarda urun kimligi dogrulanmadan kalir.
        UniqueConstraint("islem_id", "finansal_urun_id", "yon", name="uq_islem_ayagi_urun_yon"),
        CheckConstraint("yon IN ('+', '-')", name="yon_gecerli"),
        CheckConstraint("tutar > 0", name="tutar_pozitif"),
        CheckConstraint(
            "para_birimi = 'TRY' OR (try_karsiligi IS NOT NULL AND kur IS NOT NULL)",
            name="yabanci_para_karsilik_tasir",
        ),
        CheckConstraint("try_karsiligi IS NULL OR try_karsiligi > 0", name="try_karsiligi_pozitif"),
        CheckConstraint("kur IS NULL OR kur > 0", name="kur_pozitif"),
        CheckConstraint(
            "kart_id IS NULL OR kart_hesabi_id IS NOT NULL", name="kartli_ayak_hesap_tasir"
        ),
        tablo(YasamDongusu.IMMUTABLE, "Olayin bir urun uzerindeki isaretli etkisi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    islem_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("islem.id"), index=True, info=pii(Pii.P0)
    )
    finansal_urun_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("finansal_urun.id"), index=True, info=pii(Pii.P0)
    )
    kart_hesabi_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kart_hesabi.id"), info=pii(Pii.P0)
    )
    kart_id: Mapped[int | None] = mapped_column(KIMLIK, info=pii(Pii.P0))
    yon: Mapped[str] = mapped_column(String(1), info=pii(Pii.P2))
    tutar: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))
    para_birimi: Mapped[str] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))
    try_karsiligi: Mapped[Decimal | None] = mapped_column(PARA, info=pii(Pii.P2))
    kur: Mapped[Decimal | None] = mapped_column(ORAN, info=pii(Pii.P2))


class IslemBileseni(Base, OlusturmaAuditMixin):
    """Ayagin komisyon/vergi/kur kirilimi."""

    __tablename__ = "islem_bileseni"
    __table_args__ = (
        UniqueConstraint("islem_ayagi_id", "bilesen_turu", name="uq_islem_bileseni"),
        CheckConstraint(
            "bilesen_turu IN ('ANA_TUTAR', 'KOMISYON', 'VERGI', 'KUR_FARKI', 'PUAN', 'DIGER')",
            name="bilesen_turu_gecerli",
        ),
        CheckConstraint("tutar >= 0", name="tutar_negatif_degil"),
        tablo(YasamDongusu.IMMUTABLE, "Ayagin komisyon/vergi/kur kirilimi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    islem_ayagi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("islem_ayagi.id"), index=True, info=pii(Pii.P0)
    )
    bilesen_turu: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    tutar: Mapped[Decimal] = mapped_column(PARA, info=pii(Pii.P2))


class IslemKaynagi(Base, OlusturmaAuditMixin):
    """Islemin kaynak kanit bagi.

    Her finansal sonuc ya bir `kaynak_kayit` referansi ya da acik bir
    manuel kanit tasir; kanitsiz finansal kayit URETILEMEZ (karar K-04).
    """

    __tablename__ = "islem_kaynagi"
    __table_args__ = (
        UniqueConstraint("islem_id", "kaynak_kayit_id", name="uq_islem_kaynagi"),
        CheckConstraint(
            "kanit_turu IN ('KAYNAK_KAYIT', 'MANUEL_GIRIS')", name="kanit_turu_gecerli"
        ),
        CheckConstraint(
            "(kanit_turu = 'KAYNAK_KAYIT') = (kaynak_kayit_id IS NOT NULL)",
            name="kanit_turu_referans_tutarli",
        ),
        CheckConstraint(
            "kanit_turu <> 'MANUEL_GIRIS' OR manuel_gerekce IS NOT NULL",
            name="manuel_kanit_gerekce_tasir",
        ),
        tablo(YasamDongusu.APPEND_ONLY, "Islemin kaynak kanit bagi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    islem_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("islem.id"), index=True, info=pii(Pii.P0)
    )
    kaynak_kayit_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kaynak_kayit.id"), index=True, info=pii(Pii.P0)
    )
    kanit_turu: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    manuel_gerekce: Mapped[str | None] = mapped_column(Text, info=pii(Pii.P2))


class MutabakatAdayi(Base, TamAuditMixin):
    """Iki kanit arasindaki eslesme adayi.

    Ilk importta OTOMATIK ONAY KAPALIDIR; esik G5 ciktisindaki gercek
    eslesme dagilimi olculdukten sonra secilir (risk R-05).
    """

    __tablename__ = "mutabakat_adayi"
    __table_args__ = (
        UniqueConstraint("sol_kaynak_kayit_id", "sag_kaynak_kayit_id", name="uq_mutabakat_cift"),
        CheckConstraint("sol_kaynak_kayit_id <> sag_kaynak_kayit_id", name="taraflar_farkli"),
        CheckConstraint("skor BETWEEN 0 AND 1", name="skor_araliginda"),
        CheckConstraint("durum IN ('ACIK', 'ONAYLANDI', 'REDDEDILDI')", name="durum_gecerli"),
        CheckConstraint(
            "aday_turu IN ('DONEM_ICI_EKSTRE', 'BORDRO_BANKA', 'KREDI_ODEMESI', "
            "'KART_ODEMESI', 'DIGER')",
            name="aday_turu_gecerli",
        ),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.DURUM_GECISLI, "Iki kanit arasindaki eslesme adayi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    sol_kaynak_kayit_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kaynak_kayit.id"), index=True, info=pii(Pii.P0)
    )
    sag_kaynak_kayit_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kaynak_kayit.id"), index=True, info=pii(Pii.P0)
    )
    aday_turu: Mapped[str] = mapped_column(String(30), info=pii(Pii.P0))
    skor: Mapped[Decimal] = mapped_column(GUVEN, info=pii(Pii.P0))
    durum: Mapped[str] = mapped_column(String(20), default="ACIK", info=pii(Pii.P0))
    gerekce: Mapped[str | None] = mapped_column(Text, info=pii(Pii.P1))


class MutabakatKarari(Base, OlusturmaAuditMixin):
    """Aday hakkinda verilen karar. Karar DEGISTIRILMEZ, yeni karar yazilir."""

    __tablename__ = "mutabakat_karari"
    __table_args__ = (
        CheckConstraint("karar IN ('ONAYLANDI', 'REDDEDILDI')", name="karar_gecerli"),
        CheckConstraint(
            "karar_yontemi IN ('MANUEL_ONAY', 'OTOMATIK_YUKSEK_GUVEN')",
            name="karar_yontemi_gecerli",
        ),
        CheckConstraint(
            "karar_yontemi <> 'MANUEL_ONAY' OR karar_veren_kullanici_id IS NOT NULL",
            name="manuel_karar_kullanici_tasir",
        ),
        tablo(YasamDongusu.IMMUTABLE, "Mutabakat adayi hakkinda verilen karar"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    mutabakat_adayi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("mutabakat_adayi.id"), index=True, info=pii(Pii.P0)
    )
    karar: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    karar_yontemi: Mapped[str] = mapped_column(String(30), info=pii(Pii.P0))
    karar_veren_kullanici_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kullanici.id"), info=pii(Pii.P0)
    )
    karar_zamani: Mapped[datetime] = mapped_column(ZAMAN, info=pii(Pii.P0))
    gerekce: Mapped[str | None] = mapped_column(Text, info=pii(Pii.P1))


Index("ix_islem_tarih_tur", Islem.olay_tarihi, Islem.olay_turu)
Index("ix_islem_durum", Islem.durum, Islem.olay_tarihi)
Index("ix_islem_ayagi_urun", IslemAyagi.finansal_urun_id, IslemAyagi.islem_id)
Index("ix_islem_ayagi_kart", IslemAyagi.kart_id)
Index("ix_mutabakat_adayi_durum", MutabakatAdayi.durum, MutabakatAdayi.skor.desc())
