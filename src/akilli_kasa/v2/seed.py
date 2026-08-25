"""V2 sistem katalogu seed'i (gecis plani G2).

Sistem kataloglari KULLANICI FINANSAL VERISINDEN kesin olarak ayridir
(karar K-01). Seed:

- G2.1  IDEMPOTENTTIR: ikinci calistirma sifir degisiklik uretir.
- G2.2  HICBIR finansal kayit uretmez (islem, islem_ayagi,
        yukumluluk_donemi, bordro_kaydi = 0).
- G2.3  Sonrasinda beklenen satir sayilari dogrulanabilir.

Kurum, isyeri ve kategori alt agaci gibi veri bagimli kataloglar Faz C ve
Faz E'de kaynak kanitlardan uretilir; burada yalniz sabit sistem sozlugu
bulunur.
"""

from datetime import UTC, datetime

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from akilli_kasa.v2.hareket import Kategori
from akilli_kasa.v2.kaynak import BelgeKarantinaNedeni
from akilli_kasa.v2.kimlik import Kullanici, Rol, RolYetki, Yetki
from akilli_kasa.v2.kisi_borcu import DegerBirimi

#: Sistem kullanicisinin sabit adi. Sistem kaynakli butun kayitlarin
#: audit bagi buraya gider; NULL audit YOKTUR.
SISTEM_KULLANICI_ADI = "sistem"

#: Import sozlesmesi bolum 6'daki ortak karantina sozlugu.
KARANTINA_NEDENLERI: tuple[tuple[str, str, str], ...] = (
    ("BELGE_AILESI_BELIRSIZ", "Dedektor guven esigini gecemedi", "Manuel aile atamasi"),
    ("URUN_REFERANSI_BELIRSIZ", "Kaynak kayit finansal urune cozulemedi", "Manuel urun eslesmesi"),
    ("KISI_ESLESMESI_ONAY_GEREKLI", "Kisi cozumlemesi manuel onay bekliyor", "Kullanici onayi"),
    (
        "OCR_GUVENI_DUSUK",
        "OCR veya kritik alan guveni esik altinda",
        "Yeniden tarama veya manuel giris",
    ),
    ("TARIH_GECERSIZ", "Tarih okunamadi veya gecersiz", "Manuel tarih girisi"),
    ("PARA_BIRIMI_BELIRSIZ", "Para birimi belgeden okunamadi", "Manuel secim"),
    ("BIRDEN_FAZLA_TUTAR_BELIRSIZ", "Satirda birden fazla tutar adayi", "Manuel secim"),
    (
        "BAKIYE_ZINCIRI_TUTARSIZ",
        "Acilis, hareket ve kapanis bakiyesi tutmuyor",
        "Belge yeniden okunur",
    ),
    (
        "EKSTRE_OZETI_TUTARSIZ",
        "Ekstre ozeti ile satir toplamlari arasindaki fark aciklanamadi",
        "Fark raporu incelenir",
    ),
    (
        "TAKSIT_ARITMETIGI_TUTARSIZ",
        "Taksit plani aritmetik invariantlarini saglamiyor",
        "Plan yazilmaz",
    ),
    ("KAYNAK_DONEMI_CAKISIYOR", "Ayni urun icin cakisan donem belgesi", "Mutabakat"),
    ("KAYNAK_DOSYA_BOZUK", "Dosya acilamadi veya imza uyusmadi", "Dosya yenilenir"),
    ("DESTEKLENMEYEN_ARSIV", "Arsiv guvenlik limitlerini asti", "Arsiv acilmaz"),
    ("FINANSAL_OLMAYAN_BELGE", "Politika geregi canonical akista yeri yok", "Bilgi; hata degil"),
)

#: RBAC rol katalogu. `sistem_rolu_mu` olan roller silinemez.
ROLLER: tuple[tuple[str, str, bool], ...] = (
    ("SISTEM", "Sistem", True),
    ("SAHIP", "Hesap sahibi", True),
    ("OKUYUCU", "Salt okunur erisim", True),
)

#: Yetki katalogu.
YETKILER: tuple[tuple[str, str], ...] = (
    ("FINANS_OKU", "Finansal veriyi goruntule"),
    ("FINANS_YAZ", "Finansal kayit olustur ve guncelle"),
    ("KAYNAK_OKU", "Kaynak belge ve kanitlari goruntule"),
    ("KAYNAK_ICE_AKTAR", "Kaynak belge ice aktar"),
    ("MUTABAKAT_ONAYLA", "Mutabakat adayini onayla veya reddet"),
    ("KISI_ESLESMESI_ONAYLA", "Kisi cozumlemesini onayla"),
    ("KART_ATAMASI_YAP", "Belirsiz ekstre satirina kart ata"),
    ("YUKUMLULUK_YONET", "Yukumluluk ve hatirlatma kurallarini yonet"),
    ("ONERIM_ONAYLA", "Ajan onerisini onayla veya reddet"),
    ("DENETIM_OKU", "Denetim olaylarini goruntule"),
)

#: Rol - yetki bagi.
ROL_YETKILERI: dict[str, tuple[str, ...]] = {
    "SISTEM": tuple(kod for kod, _ in YETKILER),
    "SAHIP": tuple(kod for kod, _ in YETKILER),
    "OKUYUCU": ("FINANS_OKU", "KAYNAK_OKU", "DENETIM_OKU"),
}

#: Deger birimi katalogu. Kisi borclari TL disi birimlerde tutulabilir.
DEGER_BIRIMLERI: tuple[tuple[str, str, str, int], ...] = (
    ("TRY", "Turk lirasi", "PARA", 2),
    ("USD", "ABD dolari", "PARA", 2),
    ("EUR", "Euro", "PARA", 2),
    ("XAU_GRAM", "Gram altin", "KIYMETLI_MADEN", 4),
    ("CEYREK_ALTIN", "Ceyrek altin", "KIYMETLI_MADEN", 4),
)

#: Ust seviye kategori agaci. Alt kategoriler Faz E'de veriden turetilir.
KATEGORILER: tuple[tuple[str, str, str], ...] = (
    ("GELIR_MAAS", "Maas", "GELIR"),
    ("GELIR_PRIM", "Prim ve odul", "GELIR"),
    ("GELIR_DIGER", "Diger gelir", "GELIR"),
    ("GIDER_MARKET", "Market", "GIDER"),
    ("GIDER_FATURA", "Fatura", "GIDER"),
    ("GIDER_ULASIM", "Ulasim", "GIDER"),
    ("GIDER_SAGLIK", "Saglik", "GIDER"),
    ("GIDER_DIGER", "Diger gider", "GIDER"),
    ("TRANSFER_KART_ODEMESI", "Kart borcu odemesi", "TRANSFER"),
    ("TRANSFER_KREDI_ODEMESI", "Kredi taksidi odemesi", "TRANSFER"),
    ("TRANSFER_HESAPLAR_ARASI", "Hesaplar arasi transfer", "TRANSFER"),
)


#: Sistem kullanicisinin sabit kimligi. Ilk kullanici KENDI audit bagini
#: tasimak zorundadir (NULL audit yoktur), bu yuzden id'si ORM'den once
#: bilinmelidir; IDENTITY degeri acikca verilir ve dizi sonra ilerletilir.
SISTEM_KULLANICI_ID = 1


def sistem_kullanicisini_al(session: Session) -> Kullanici:
    """Sistem kullanicisini bul veya bootstrap et.

    Butun seed kayitlarinin audit bagi bu kullaniciya gider.

    `kullanici.olusturan_kullanici_id` NOT NULL'dur ve `kullanici.id`'ye
    isaret eder; ilk satir bu yuzden ORM ile eklenemez. Kendi kimligine
    isaret eden tek bir INSERT ile kurulur, ardindan IDENTITY dizisi
    sonraki degere ilerletilir.
    """

    kullanici = session.scalar(
        select(Kullanici).where(Kullanici.kullanici_adi == SISTEM_KULLANICI_ADI)
    )
    if kullanici is not None:
        return kullanici

    session.execute(
        text(
            "INSERT INTO kullanici "
            "(id, kullanici_adi, kullanici_turu, durum, aciklama, versiyon_no, uuid, "
            " olusturulma_zamani, olusturan_kullanici_id) "
            "OVERRIDING SYSTEM VALUE VALUES "
            "(:id, :ad, 'SISTEM', 'AKTIF', :aciklama, 1, gen_random_uuid(), "
            " CURRENT_TIMESTAMP, :id)"
        ),
        {
            "id": SISTEM_KULLANICI_ID,
            "ad": SISTEM_KULLANICI_ADI,
            "aciklama": "Sistem kaynakli kayitlarin audit bagi.",
        },
    )
    session.execute(
        text(
            "SELECT setval(pg_get_serial_sequence('kullanici', 'id'), "
            "GREATEST((SELECT max(id) FROM kullanici), :id))"
        ),
        {"id": SISTEM_KULLANICI_ID},
    )
    session.flush()

    bulunan = session.scalar(
        select(Kullanici).where(Kullanici.kullanici_adi == SISTEM_KULLANICI_ADI)
    )
    if bulunan is None:  # pragma: no cover - bootstrap basarisiz olamaz
        raise RuntimeError("Sistem kullanicisi bootstrap edilemedi")
    return bulunan


def seed_uygula(session: Session) -> dict[str, int]:
    """Sistem kataloglarini idempotent bicimde uygula.

    Dondurulen sozluk her katalog icin EKLENEN satir sayisidir; ikinci
    calistirmada butun degerler 0 olmalidir (G2.1).
    """

    sistem = sistem_kullanicisini_al(session)
    sayaclar: dict[str, int] = {}

    def _ekle(anahtar: str, adet: int) -> None:
        sayaclar[anahtar] = sayaclar.get(anahtar, 0) + adet

    mevcut_nedenler = set(session.scalars(select(BelgeKarantinaNedeni.kod)))
    for kod, aciklama, cozum in KARANTINA_NEDENLERI:
        if kod in mevcut_nedenler:
            continue
        session.add(
            BelgeKarantinaNedeni(
                kod=kod,
                aciklama=aciklama,
                cozum_yolu=cozum,
                manuel_cozum_gerekli_mi=kod != "FINANSAL_OLMAYAN_BELGE",
                olusturan_kullanici_id=sistem.id,
            )
        )
        _ekle("belge_karantina_nedeni", 1)

    mevcut_roller = {r.rol_kodu: r for r in session.scalars(select(Rol))}
    for kod, ad, sistem_rolu in ROLLER:
        if kod in mevcut_roller:
            continue
        rol = Rol(rol_kodu=kod, ad=ad, sistem_rolu_mu=sistem_rolu, olusturan_kullanici_id=sistem.id)
        session.add(rol)
        mevcut_roller[kod] = rol
        _ekle("rol", 1)

    mevcut_yetkiler = {y.yetki_kodu: y for y in session.scalars(select(Yetki))}
    for kod, ad in YETKILER:
        if kod in mevcut_yetkiler:
            continue
        yetki = Yetki(yetki_kodu=kod, ad=ad, olusturan_kullanici_id=sistem.id)
        session.add(yetki)
        mevcut_yetkiler[kod] = yetki
        _ekle("yetki", 1)

    session.flush()

    mevcut_baglar = {(ry.rol_id, ry.yetki_id) for ry in session.scalars(select(RolYetki))}
    for rol_kodu, yetki_kodlari in ROL_YETKILERI.items():
        rol = mevcut_roller[rol_kodu]
        for yetki_kodu in yetki_kodlari:
            yetki = mevcut_yetkiler[yetki_kodu]
            if (rol.id, yetki.id) in mevcut_baglar:
                continue
            session.add(
                RolYetki(rol_id=rol.id, yetki_id=yetki.id, olusturan_kullanici_id=sistem.id)
            )
            _ekle("rol_yetki", 1)

    mevcut_birimler = set(session.scalars(select(DegerBirimi.birim_kodu)))
    for kod, ad, tur, ondalik in DEGER_BIRIMLERI:
        if kod in mevcut_birimler:
            continue
        session.add(
            DegerBirimi(
                birim_kodu=kod,
                ad=ad,
                birim_turu=tur,
                ondalik_basamak=ondalik,
                olusturan_kullanici_id=sistem.id,
            )
        )
        _ekle("deger_birimi", 1)

    mevcut_kategoriler = set(session.scalars(select(Kategori.kategori_kodu)))
    for kod, ad, tur in KATEGORILER:
        if kod in mevcut_kategoriler:
            continue
        session.add(Kategori(kategori_kodu=kod, ad=ad, tur=tur, olusturan_kullanici_id=sistem.id))
        _ekle("kategori", 1)

    session.flush()
    return sayaclar


def beklenen_satir_sayilari() -> dict[str, int]:
    """G2.3 dogrulamasi icin beklenen katalog satir sayilari."""

    return {
        "belge_karantina_nedeni": len(KARANTINA_NEDENLERI),
        "rol": len(ROLLER),
        "yetki": len(YETKILER),
        "rol_yetki": sum(len(k) for k in ROL_YETKILERI.values()),
        "deger_birimi": len(DEGER_BIRIMLERI),
        "kategori": len(KATEGORILER),
        "kullanici": 1,
    }


def son_seed_zamani() -> datetime:
    """Seed calistirma zamani (denetim olayi icin)."""

    return datetime.now(UTC)
