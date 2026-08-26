"""D3 - Kaynak, belge ve karantina.

Baglayici zincir (karar K-04):

    kaynak_dosya -> kaynak_isleme -> belge_siniflandirma -> kaynak_kayit
                 -> urun/kisi cozumleme -> mutabakat -> canonical sonuc

Faz A'da tespit edilen uc yapisal acik burada kapatilir:

- B-07  `kaynak_kayit` tekilligi `(kaynak_dosya_id, sira_no)` idi ve yeni
        parser surumunun satir eklemesini SEMA DUZEYINDE engelliyordu.
        V2'de tekillik `(kaynak_isleme_id, sira_no)`; yeni surum yeni bir
        isleme acar, eski satirlar yerinde kalir.
- B-06  Sayfa ve konum kaniti yoktu. V2'de `sayfa_no` ve `konum_kaniti`
        zorunlu kanit alanlaridir.
- B-08  Parser kimligi `kaynak_dosya` uzerindeydi ve her yeniden islemede
        uzerine yaziliyordu. V2'de yalniz `kaynak_isleme` uzerinde yasar.
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Identity,
    Index,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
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
    GUVEN,
    KIMLIK,
    OZET64,
    PARA,
    PARA_BIRIMI,
    TARIH,
    ZAMAN,
)

#: `belge_siniflandirma.ice_aktarma_politikasi` kapali kumesi.
#: `NON_FINANCIAL_ARCHIVE` ve `ICE_AKTARILMAYACAK` politikali belgeler
#: canonical akista YER ALMAZ; bu, trigger ile uygulanir.
ICE_AKTARMA_POLITIKALARI = (
    "AUTHORITATIVE_STATEMENT_SOURCE",
    "AUTHORITATIVE_PLAN_SOURCE",
    "AUTHORITATIVE_PAYROLL_SOURCE",
    "PENDING_ACTIVITY_SOURCE",
    "INSTALLMENT_PLAN_EVIDENCE",
    "PERSONAL_DEBT_EVIDENCE",
    "COMPENSATION_EVIDENCE",
    "COMPENSATION_CONTRACT_EVIDENCE",
    "SNAPSHOT_ONLY",
    "RECONCILIATION_SNAPSHOT_ONLY",
    "NON_FINANCIAL_ARCHIVE",
    "ICE_AKTARILMAYACAK",
)

#: Canonical finansal sonuc uretemeyen politikalar.
FINANSAL_OLMAYAN_POLITIKALAR = ("NON_FINANCIAL_ARCHIVE", "ICE_AKTARILMAYACAK")


def _kume(degerler: tuple[str, ...]) -> str:
    return ", ".join(f"'{deger}'" for deger in degerler)


class KaynakDosya(Base, OlusturmaAuditMixin):
    """Fiziksel kaynak belgenin degismez kimligi.

    Gercek dosya adi ve saklama yolu kurum, urun ve donem bilgisi tasir;
    bu yuzden P3 sinifidir ve sifreli saklanir (bulgu B-09).
    Sunumda yalniz turetilmis `gorunen_ad` kullanilir.

    `manifest_yol_hmac`, NFC normalize edilmis goreli yolun HMAC'idir.
    NFC normalizasyonu olmadan macOS APFS uzerinde ayni dosya farkli
    gorunur (bulgu B-31, kural M-01).
    """

    __tablename__ = "kaynak_dosya"
    __table_args__ = (
        CheckConstraint("length(sha256) = 64", name="sha256_gecerli"),
        CheckConstraint("length(manifest_yol_hmac) = 64", name="manifest_yol_hmac_gecerli"),
        CheckConstraint("boyut_bayt > 0", name="boyut_pozitif"),
        CheckConstraint("trim(uzanti) <> ''", name="uzanti_bos_degil"),
        CheckConstraint("uzanti = lower(uzanti)", name="uzanti_kucuk_harf"),
        CheckConstraint("trim(gorunen_ad) <> ''", name="gorunen_ad_bos_degil"),
        tablo(YasamDongusu.IMMUTABLE, "Fiziksel kaynak belgenin degismez kimligi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    sha256: Mapped[str] = mapped_column(OZET64, unique=True, info=pii(Pii.P0))
    manifest_yol_hmac: Mapped[str] = mapped_column(OZET64, unique=True, info=pii(Pii.P1))
    boyut_bayt: Mapped[int] = mapped_column(KIMLIK, info=pii(Pii.P0))
    mime_turu: Mapped[str | None] = mapped_column(String(100), info=pii(Pii.P0))
    uzanti: Mapped[str] = mapped_column(String(10), info=pii(Pii.P0))
    gorunen_ad: Mapped[str] = mapped_column(String(120), info=pii(Pii.P1))
    orijinal_ad_sifreli: Mapped[bytes] = mapped_column(LargeBinary, info=pii(Pii.P3))
    saklanan_yol_sifreli: Mapped[bytes] = mapped_column(LargeBinary, info=pii(Pii.P3))
    ilk_gorulme_zamani: Mapped[datetime] = mapped_column(ZAMAN, info=pii(Pii.P0))


class BelgeKarantinaNedeni(Base, TamAuditMixin):
    """Makine okunur karantina kodu katalogu.

    Serbest metin hata kodu YASAKTIR (kural P-07); `kaynak_isleme.hata_kodu`
    ve `kaynak_karantina.neden_kodu` yalniz bu kumeden deger alir.
    """

    __tablename__ = "belge_karantina_nedeni"
    __table_args__ = (
        CheckConstraint("trim(kod) <> ''", name="kod_bos_degil"),
        CheckConstraint("kod = upper(kod)", name="kod_buyuk_harf"),
        CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        tablo(YasamDongusu.KATALOG, "Makine okunur karantina kodu katalogu"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kod: Mapped[str] = mapped_column(String(60), unique=True, info=pii(Pii.P0))
    aciklama: Mapped[str] = mapped_column(Text, info=pii(Pii.P0))
    cozum_yolu: Mapped[str | None] = mapped_column(Text, info=pii(Pii.P0))
    manuel_cozum_gerekli_mi: Mapped[bool] = mapped_column(default=True, info=pii(Pii.P0))


class KaynakIsleme(Base, OlusturmaAuditMixin):
    """Bir dosyanin bir parser surumuyle bir kez islenmesi.

    Parser kimliginin TEK OTORITESIDIR (bulgu B-08).
    `ozet_hash` determinizm kanididir: ayni dosya + ayni parser surumu
    ayni ozeti uretmelidir; farkli ozet import'u durdurur (G6 katman 3).
    """

    __tablename__ = "kaynak_isleme"
    __table_args__ = (
        UniqueConstraint(
            "kaynak_dosya_id",
            "isleyici_adi",
            "isleyici_surumu",
            "deneme_no",
            name="uq_kaynak_isleme_deneme",
        ),
        CheckConstraint("deneme_no > 0", name="deneme_no_pozitif"),
        CheckConstraint("uretilen_kayit_sayisi >= 0", name="kayit_sayisi_negatif_degil"),
        CheckConstraint(
            "calistirici_turu IN ('MANUEL', 'TOPLU', 'YENIDEN_ISLEME')",
            name="calistirici_turu_gecerli",
        ),
        CheckConstraint(
            "durum IN ('BASLADI', 'TAMAMLANDI', 'BASARISIZ', 'KARANTINA')",
            name="durum_gecerli",
        ),
        CheckConstraint(
            "bitis_zamani IS NULL OR bitis_zamani >= baslama_zamani",
            name="zaman_araligi_gecerli",
        ),
        CheckConstraint(
            "durum <> 'TAMAMLANDI' OR (bitis_zamani IS NOT NULL AND ozet_hash IS NOT NULL)",
            name="tamamlanan_isleme_ozet_tasir",
        ),
        CheckConstraint("ozet_hash IS NULL OR length(ozet_hash) = 64", name="ozet_hash_gecerli"),
        CheckConstraint(
            "onceki_isleme_id IS NULL OR onceki_isleme_id <> id",
            name="onceki_isleme_kendisi_degil",
        ),
        tablo(YasamDongusu.DURUM_GECISLI, "Bir dosyanin bir parser surumuyle islenmesi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kaynak_dosya_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kaynak_dosya.id"), index=True, info=pii(Pii.P0)
    )
    onceki_isleme_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kaynak_isleme.id"), info=pii(Pii.P0)
    )
    isleyici_adi: Mapped[str] = mapped_column(String(100), info=pii(Pii.P0))
    isleyici_surumu: Mapped[str] = mapped_column(String(30), info=pii(Pii.P0))
    desen_registry_surumu: Mapped[str | None] = mapped_column(String(30), info=pii(Pii.P0))
    deneme_no: Mapped[int] = mapped_column(default=1, info=pii(Pii.P0))
    calistirici_turu: Mapped[str] = mapped_column(String(30), info=pii(Pii.P0))
    durum: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    baslama_zamani: Mapped[datetime] = mapped_column(ZAMAN, info=pii(Pii.P0))
    bitis_zamani: Mapped[datetime | None] = mapped_column(ZAMAN, info=pii(Pii.P0))
    uretilen_kayit_sayisi: Mapped[int] = mapped_column(default=0, info=pii(Pii.P0))
    ozet_hash: Mapped[str | None] = mapped_column(OZET64, info=pii(Pii.P0))
    hata_kodu: Mapped[str | None] = mapped_column(
        String(60), ForeignKey("belge_karantina_nedeni.kod"), info=pii(Pii.P0)
    )


class BelgeSiniflandirma(Base, OlusturmaAuditMixin):
    """Isleme sonucu belirlenen belge ailesi ve ice aktarma politikasi.

    `ice_aktarma_politikasi`, finans disi arsivin canonical akistan
    cikarilmasini SEMA DUZEYINDE garanti eder (import sozlesmesi 2.2).
    """

    __tablename__ = "belge_siniflandirma"
    __table_args__ = (
        UniqueConstraint("kaynak_isleme_id", name="uq_belge_siniflandirma_isleme"),
        CheckConstraint("trim(belge_ailesi) <> ''", name="belge_ailesi_bos_degil"),
        CheckConstraint("belge_ailesi = upper(belge_ailesi)", name="belge_ailesi_buyuk_harf"),
        CheckConstraint("guven_skoru BETWEEN 0 AND 1", name="guven_skoru_araliginda"),
        CheckConstraint(
            f"ice_aktarma_politikasi IN ({_kume(ICE_AKTARMA_POLITIKALARI)})",
            name="ice_aktarma_politikasi_gecerli",
        ),
        CheckConstraint(
            "donem_bitisi IS NULL OR donem_baslangici IS NULL OR donem_bitisi >= donem_baslangici",
            name="donem_araligi_gecerli",
        ),
        tablo(YasamDongusu.APPEND_ONLY, "Belge ailesi ve ice aktarma politikasi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kaynak_isleme_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kaynak_isleme.id"), info=pii(Pii.P0)
    )
    kurum_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kurum.id"), index=True, info=pii(Pii.P0)
    )
    belge_ailesi: Mapped[str] = mapped_column(String(60), info=pii(Pii.P1))
    dedektor_adi: Mapped[str] = mapped_column(String(60), info=pii(Pii.P0))
    dedektor_surumu: Mapped[str] = mapped_column(String(30), info=pii(Pii.P0))
    guven_skoru: Mapped[Decimal] = mapped_column(GUVEN, info=pii(Pii.P0))
    ice_aktarma_politikasi: Mapped[str] = mapped_column(String(40), info=pii(Pii.P0))
    donem_baslangici: Mapped[date | None] = mapped_column(TARIH, info=pii(Pii.P1))
    donem_bitisi: Mapped[date | None] = mapped_column(TARIH, info=pii(Pii.P1))


class KaynakKayit(Base, OlusturmaAuditMixin):
    """Belgeden cikan tek ham satir; sayfa ve konum kanitiyla.

    Tekillik `(kaynak_isleme_id, sira_no)`'dur: yeni parser surumu yeni bir
    isleme acar ve kendi satir kumesini uretir; eski satirlar yerinde ve
    DEGISMEDEN kalir (bulgu B-07, karar K-04).

    `islem_zamani` ve `islem_tarihi` AYRIDIR: belgede saat yoksa
    `islem_zamani` NULL kalir ve saat UYDURULMAZ (bulgu B-15).
    """

    __tablename__ = "kaynak_kayit"
    __table_args__ = (
        UniqueConstraint("kaynak_isleme_id", "sira_no", name="uq_kaynak_kayit_isleme_sira"),
        CheckConstraint("sira_no > 0", name="sira_no_pozitif"),
        CheckConstraint("sayfa_no IS NULL OR sayfa_no > 0", name="sayfa_no_pozitif"),
        CheckConstraint(
            "cikarim_guveni IS NULL OR cikarim_guveni BETWEEN 0 AND 1",
            name="cikarim_guveni_araliginda",
        ),
        CheckConstraint(
            "ocr_guveni IS NULL OR ocr_guveni BETWEEN 0 AND 1",
            name="ocr_guveni_araliginda",
        ),
        CheckConstraint(
            "islem_zamani IS NULL OR islem_tarihi IS NOT NULL",
            name="zamanli_kayit_tarih_tasir",
        ),
        CheckConstraint(
            "tutar IS NULL OR para_birimi IS NOT NULL", name="tutarli_kayit_para_birimi_tasir"
        ),
        CheckConstraint("trim(kayit_turu) <> ''", name="kayit_turu_bos_degil"),
        CheckConstraint(
            "metin_kaynagi IN ('METIN_KATMANI', 'TABLO', 'OCR', 'MANUEL')",
            name="metin_kaynagi_gecerli",
        ),
        CheckConstraint(
            "metin_kaynagi <> 'OCR' OR ocr_guveni IS NOT NULL",
            name="ocr_kaydi_guven_tasir",
        ),
        tablo(YasamDongusu.IMMUTABLE, "Belgeden cikan tek ham satir; sayfa ve konum kanitiyla"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kaynak_isleme_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kaynak_isleme.id"), index=True, info=pii(Pii.P0)
    )
    belge_siniflandirma_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("belge_siniflandirma.id"), index=True, info=pii(Pii.P0)
    )
    sira_no: Mapped[int] = mapped_column(info=pii(Pii.P0))
    sayfa_no: Mapped[int | None] = mapped_column(info=pii(Pii.P0))
    konum_kaniti: Mapped[dict[str, object] | None] = mapped_column(JSONB, info=pii(Pii.P1))
    metin_kaynagi: Mapped[str] = mapped_column(String(20), info=pii(Pii.P0))
    ham_metin: Mapped[str] = mapped_column(Text, info=pii(Pii.P3))
    ham_alanlar: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict, info=pii(Pii.P3))
    cikarim_guveni: Mapped[Decimal | None] = mapped_column(GUVEN, info=pii(Pii.P0))
    ocr_guveni: Mapped[Decimal | None] = mapped_column(GUVEN, info=pii(Pii.P0))
    islem_zamani: Mapped[datetime | None] = mapped_column(ZAMAN, info=pii(Pii.P2))
    islem_tarihi: Mapped[date | None] = mapped_column(TARIH, index=True, info=pii(Pii.P2))
    tutar: Mapped[Decimal | None] = mapped_column(PARA, info=pii(Pii.P2))
    para_birimi: Mapped[str | None] = mapped_column(PARA_BIRIMI, info=pii(Pii.P0))
    aciklama: Mapped[str | None] = mapped_column(Text, info=pii(Pii.P2))
    kayit_turu: Mapped[str] = mapped_column(String(30), info=pii(Pii.P0))
    bolum_baglami: Mapped[dict[str, object] | None] = mapped_column(JSONB, info=pii(Pii.P1))


class KaynakKarantina(Base, OlusturmaAuditMixin):
    """Bir isleme veya kaydin karantina kaydi."""

    __tablename__ = "kaynak_karantina"
    __table_args__ = (
        CheckConstraint("durum IN ('ACIK', 'COZULDU', 'YOKSAYILDI')", name="durum_gecerli"),
        CheckConstraint(
            "durum <> 'COZULDU' OR (cozen_kullanici_id IS NOT NULL AND cozum_zamani IS NOT NULL)",
            name="cozulen_karantina_kanit_tasir",
        ),
        tablo(YasamDongusu.APPEND_ONLY, "Isleme veya kayit karantina kaydi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kaynak_isleme_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kaynak_isleme.id"), index=True, info=pii(Pii.P0)
    )
    kaynak_kayit_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kaynak_kayit.id"), index=True, info=pii(Pii.P0)
    )
    neden_kodu: Mapped[str] = mapped_column(
        String(60), ForeignKey("belge_karantina_nedeni.kod"), index=True, info=pii(Pii.P0)
    )
    durum: Mapped[str] = mapped_column(String(20), default="ACIK", info=pii(Pii.P0))
    beklenen: Mapped[str | None] = mapped_column(String(250), info=pii(Pii.P2))
    gorulen: Mapped[str | None] = mapped_column(String(250), info=pii(Pii.P2))
    cozen_kullanici_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kullanici.id"), info=pii(Pii.P0)
    )
    cozum_zamani: Mapped[datetime | None] = mapped_column(ZAMAN, info=pii(Pii.P0))


class KaynakUrunEslesmesi(Base, OlusturmaAuditMixin):
    """Kaynak kaydin hangi finansal urune cozuldugu."""

    __tablename__ = "kaynak_urun_eslesmesi"
    __table_args__ = (
        UniqueConstraint("kaynak_kayit_id", "finansal_urun_id", name="uq_kaynak_urun"),
        CheckConstraint(
            "cozumleme_yontemi IN ('REFERANS_HMAC', 'BOLUM_BAGLAMI', 'MANUEL_ONAY', 'KURUM_TEKIL')",
            name="cozumleme_yontemi_gecerli",
        ),
        CheckConstraint("guven_skoru BETWEEN 0 AND 1", name="guven_skoru_araliginda"),
        CheckConstraint(
            "cozumleme_yontemi <> 'MANUEL_ONAY' "
            "OR (onaylayan_kullanici_id IS NOT NULL AND onay_zamani IS NOT NULL)",
            name="manuel_onay_kanit_tasir",
        ),
        tablo(YasamDongusu.APPEND_ONLY, "Kaynak kaydin finansal urune cozumlenmesi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kaynak_kayit_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kaynak_kayit.id"), index=True, info=pii(Pii.P0)
    )
    finansal_urun_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("finansal_urun.id"), index=True, info=pii(Pii.P0)
    )
    cozumleme_yontemi: Mapped[str] = mapped_column(String(30), info=pii(Pii.P0))
    guven_skoru: Mapped[Decimal] = mapped_column(GUVEN, info=pii(Pii.P0))
    onaylayan_kullanici_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kullanici.id"), info=pii(Pii.P0)
    )
    onay_zamani: Mapped[datetime | None] = mapped_column(ZAMAN, info=pii(Pii.P0))


class KaynakKisiEslesmesi(Base, OlusturmaAuditMixin):
    """Kaynak kaydin hangi kisiye cozuldugu.

    Kisi cozumlemesi ilk importta MANUEL ONAY KAPILIDIR; otomatik ad
    benzerligiyle kisi birlestirilmez (dogrulama V-B2).
    """

    __tablename__ = "kaynak_kisi_eslesmesi"
    __table_args__ = (
        UniqueConstraint("kaynak_kayit_id", "kisi_id", name="uq_kaynak_kisi"),
        CheckConstraint(
            "cozumleme_yontemi IN ('MANUEL_ONAY', 'ALIAS_TEKIL', 'BELGE_BAGLAMI')",
            name="cozumleme_yontemi_gecerli",
        ),
        CheckConstraint("guven_skoru BETWEEN 0 AND 1", name="guven_skoru_araliginda"),
        CheckConstraint(
            "cozumleme_yontemi <> 'MANUEL_ONAY' "
            "OR (onaylayan_kullanici_id IS NOT NULL AND onay_zamani IS NOT NULL)",
            name="manuel_onay_kanit_tasir",
        ),
        tablo(YasamDongusu.APPEND_ONLY, "Kaynak kaydin kisiye cozumlenmesi"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kaynak_kayit_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kaynak_kayit.id"), index=True, info=pii(Pii.P0)
    )
    kisi_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kisi.id"), index=True, info=pii(Pii.P2)
    )
    cozumleme_yontemi: Mapped[str] = mapped_column(String(30), info=pii(Pii.P0))
    guven_skoru: Mapped[Decimal] = mapped_column(GUVEN, info=pii(Pii.P0))
    onaylayan_kullanici_id: Mapped[int | None] = mapped_column(
        KIMLIK, ForeignKey("kullanici.id"), info=pii(Pii.P0)
    )
    onay_zamani: Mapped[datetime | None] = mapped_column(ZAMAN, info=pii(Pii.P0))


class BelgeOzeti(Base, OlusturmaAuditMixin):
    """Belgenin SATIR DISI bildirdigi ozet degerler.

    Bir ekstre yalnizca hareket satirlarindan ibaret degildir: acilis ve
    kapanis bakiyesi, donem araligi, donem ici borc toplami ve asgari
    odeme belgenin OZET bolumunde yazar. Bu degerler satirlardan
    turetilemez ve turetilmeye calisilirsa yanlis olur (bulgu B-16,
    bordroda olculdu).

    Ayrica bu degerler bir MUTABAKAT KANITIDIR: belgenin kendi bildirdigi
    toplam, satirlardan hesaplanan toplamla karsilastirilarak parser'in
    dogru okuyup okumadigi kanitlanir.

    Alanlar serbest bicimlidir cunku her belge ailesi farkli ozet tasir;
    `kaynak_kayit.ham_alanlar` ile ayni yaklasim izlenir. Ham degerler
    METIN olarak da saklanir ki cozumleme hatasi geriye izlenebilsin.
    """

    __tablename__ = "belge_ozeti"
    __table_args__ = (
        UniqueConstraint(
            "kaynak_isleme_id",
            "uretici",
            "uretici_surumu",
            name="uq_belge_ozeti_isleme_uretici_surum",
        ),
        CheckConstraint("uretici IN ('PARSER', 'PLATFORM')", name="uretici_gecerli"),
        tablo(YasamDongusu.APPEND_ONLY, "Belgenin satir disi bildirdigi ozet degerler"),
    )

    id: Mapped[int] = mapped_column(KIMLIK, Identity(), primary_key=True, info=pii(Pii.P0))
    kaynak_isleme_id: Mapped[int] = mapped_column(
        KIMLIK, ForeignKey("kaynak_isleme.id"), info=pii(Pii.P0)
    )
    #: Ozeti kim uretti?
    #:
    #: PARSER: belgenin kendi bildirdigi degerler (bakiye, donem, asgari
    #: odeme). Bunlar `kaynak_isleme.ozet_hash` ile determinizm kapisina
    #: baglidir ve ancak parser surumu degisirse yeniden uretilir.
    #:
    #: PLATFORM: her belge ailesinde ayni sekilde cikarilan kanit (urun
    #: referans HMAC'i gibi). Bu kanit parser'a bagli DEGILDIR ve parser
    #: surumu degismeden de yeniden uretilebilmelidir; ayni satirda
    #: dursaydi bunu yapmak icin sahte bir surum yukseltmesi gerekirdi.
    uretici: Mapped[str] = mapped_column(String(20), default="PARSER", info=pii(Pii.P0))
    #: Ozeti ureten bilesenin surumu.
    #:
    #: PARSER icin parser surumu, PLATFORM icin desen registry surumu.
    #: Bu alan olmadan platform kaniti bir kez yazildiktan sonra
    #: DUZELTILEMEZ: tablo APPEND_ONLY'dir ve desen duzeltilse bile eski
    #: hatali kanit tek satir olarak kilitli kalir.
    uretici_surumu: Mapped[str] = mapped_column(String(30), default="1.0", info=pii(Pii.P0))
    alanlar: Mapped[dict[str, object]] = mapped_column(JSONB, info=pii(Pii.P2))


Index("ix_kaynak_isleme_durum", KaynakIsleme.durum, KaynakIsleme.baslama_zamani)
Index("ix_kaynak_isleme_bitis", KaynakIsleme.bitis_zamani.desc())
Index("ix_kaynak_kayit_tutar", KaynakKayit.tutar)
Index("ix_kaynak_kayit_zaman", KaynakKayit.islem_zamani)
Index("ix_belge_siniflandirma_aile", BelgeSiniflandirma.belge_ailesi)
Index("ix_kaynak_karantina_durum", KaynakKarantina.durum, KaynakKarantina.neden_kodu)
