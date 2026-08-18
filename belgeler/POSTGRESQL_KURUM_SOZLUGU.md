# PostgreSQL Kurum Sozlugu

## 1. Amac ve kapsam

Bu belge banka, isveren, sigorta sirketi, yan hak saglayicisi ve benzeri kuruluslarin
tek ortak katalogda nasil tutulacagini belirler. `KURUM`, personel/bordro ile finansal
urun domainlerinin ortak on kosuludur. Bu dilim finansal urun veya personel kaydi
olusturmaz; yalniz `kurum` ve `kurum_birimi` tablolarini kapsar.

Fiziksel standart `POSTGRESQL_SEMA_ANAYASASI.md`, gecis durumu
`POSTGRESQL_GECIS_ANA_TAKIP_PLANI.md` tarafindan belirlenir. Kaynakta kanitlanmayan
hukuki unvan, vergi numarasi, SWIFT/BIC, ulke veya birim kodu uydurulmaz.

## 2. Kavram kararlari

- `kurum`, tek bir hukuki veya operasyonel kurulusu temsil eder.
- `kurum_birimi`, kurumun sube, isyeri veya organizasyon birimidir.
- Isveren, banka ve saglayici icin ayri ana tablolar kurulmaz; roller `kurum_turu`
  degerleriyle ifade edilir.
- Bir kurum birden cok role sahipse ayni satir korunur; rol listesi virgullu metinde
  tutulmaz, `kurum_turu` ana faaliyet sinifini gosterir. Ikinci roller ancak gercek
  sorgu ihtiyaci kanitlanirsa sonraki genisletmede bag tablosuna alinir.
- Serbest kaynak adlari otomatik olarak yeni kurum sayilmaz. Normalize ad eslesmesi
  guvenli degilse kayit karantinaya gider.
- Finansal veya bordro kaniti baglanan kurum ve birim fiziksel olarak silinmez.

## 3. Tablo karti: `kurum`

**Domain sahibi:** Ortak referans katalogu.

**Amac:** Banka, isveren, sigorta ve saglayici ana kimligini tekrar kullanilabilir,
izlenebilir ve tasinabilir bicimde tutmak.

**Kaynak:** Legacy `bordro.isveren`, banka/hesap/kart/kredi tanimlari, yan hak
saglayici adlari ve kanitli belge ust bilgileri.

**Kolon sirasi:**

```text
id
kurum_kodu
kurum_turu
durum
hukuki_unvan
kisa_ad
ulke_kodu
swift_bic
aciklama
uuid
olusturulma_zamani
olusturan_kullanici_id
guncellenme_zamani
guncelleyen_kullanici_id
versiyon_no
```

**Tip ve null kararlari:**

| Kolon | Tip | Null | Kural |
| --- | --- | --- | --- |
| `id` | BIGINT / SQLite INTEGER | Hayir | Ilk kolon, identity PK |
| `kurum_kodu` | VARCHAR(50) | Hayir | Uygulama tarafindan verilen stabil ASCII kod |
| `kurum_turu` | VARCHAR(30) | Hayir | `BANKA`, `ISVEREN`, `SIGORTA`, `YAN_HAK_SAGLAYICI`, `ODEME_KURULUSU`, `DIGER` |
| `durum` | VARCHAR(20) | Hayir | `AKTIF`, `PASIF`, `BIRLESTIRILDI` |
| `hukuki_unvan` | VARCHAR(250) | Evet | Yalniz kanitliysa |
| `kisa_ad` | VARCHAR(150) | Hayir | UI ve esleme icin bos olmayan ad |
| `ulke_kodu` | VARCHAR(2) | Evet | ISO 3166-1 alpha-2 uppercase |
| `swift_bic` | VARCHAR(11) | Evet | Kanitli 8 veya 11 karakterli BIC |
| `aciklama` | TEXT | Evet | Hassas olmayan operasyon notu |
| `uuid` | UUID / CHAR(36) | Hayir | Unique, immutable |
| Audit blogu | TIMESTAMPTZ/FK/INTEGER | Hayir | Sema anayasasi |

**Foreign key:** Audit kullanici FK'leri `kullanici.id`, `ON DELETE RESTRICT`.

**Natural key ve idempotency:** `UNIQUE (kurum_kodu)`. `kurum_kodu` normalize adin
hash'i degildir; yonetilen stabil katalog kodudur. `swift_bic` doluysa katalogda
tekrar edemez. `kisa_ad` tek basina kimlik anahtari degildir.

**CHECK ve unique kurallari:**

- Kod ve ad `btrim(...) <> ''`.
- `kurum_kodu = upper(kurum_kodu)` ve izinli ASCII kod bicimi.
- `ulke_kodu` doluysa iki uppercase harf.
- `swift_bic` doluysa 8 veya 11 uppercase alfanumerik karakter.
- `BIRLESTIRILDI` durumu tek basina hedefi gostermeye yetmez; birlestirme sonraki
  `kurum_birlestirme` genisletmesi veya denetim olayi olmadan kullanilmaz.

**Indeksler:**

- `uq_kurum_kurum_kodu`
- `uq_kurum_uuid`
- `ix_kurum_tur_durum (kurum_turu, durum)` katalog filtreleri icin
- `ix_kurum_kisa_ad` ad aramasi icin; case-insensitive davranis iki DB kontratinda
  normalize arama anahtariyla saglanir

**Yasam dongusu:** `AKTIF -> PASIF`; kanitli birlestirmede `AKTIF/PASIF ->
BIRLESTIRILDI`. Geri acma denetim olayi ve versiyon artisi gerektirir. Hard delete yok.

**PII:** Kurum verisi kural olarak PII degildir. Serbest aciklama alanina kisi, hesap,
IBAN veya kart bilgisi yazilmaz.

**Duzeltme:** Yazim veya unvan duzeltmesi satiri gunceller, audit ve versiyon artirir.
Yanlis tekillestirme bagli kanitlari sessizce tasimaz; kontrollu birlestirme islemi ve
denetim olayi gerekir.

## 4. Tablo karti: `kurum_birimi`

**Domain sahibi:** Ortak referans katalogu.

**Amac:** Banka subesi, isveren isyeri veya kanitli organizasyon birimini kurumdan
ayri tutmak.

**Kolon sirasi:**

```text
id
kurum_id
ust_kurum_birimi_id
birim_kodu
birim_turu
durum
ad
sehir
ulke_kodu
aciklama
uuid
olusturulma_zamani
olusturan_kullanici_id
guncellenme_zamani
guncelleyen_kullanici_id
versiyon_no
```

**Temel kurallar:**

- `kurum_id NOT NULL -> kurum.id ON DELETE RESTRICT`.
- `ust_kurum_birimi_id NULL -> kurum_birimi.id ON DELETE RESTRICT`; ust ve alt birim
  ayni `kurum_id` altinda olmak zorundadir. Bu aggregate invariant service ve iki DB
  reconciliation testiyle korunur.
- `birim_turu`: `SUBE`, `ISYERI`, `GENEL_MUDURLUK`, `ORGANIZASYON`, `DIGER`.
- `durum`: `AKTIF`, `PASIF`.
- `ad` bos olamaz. `birim_kodu` kaynakta yoksa nullable kalir.
- `UNIQUE (kurum_id, birim_kodu)` yalniz `birim_kodu IS NOT NULL` satirlarinda.
- Kod yoksa idempotency, kaynak kayit UUID'si ve onayli esleme manifestiyle saglanir;
  yalniz ad benzerligiyle otomatik birlestirme yapilmaz.
- Ust birim kendi kendisini gosteremez; dongu service testinde reddedilir.

**Indeksler:** `kurum_id`, `ust_kurum_birimi_id`, `(kurum_id, durum)`, normalize ad
aramasi ve `uuid` unique indeksleri.

**Yasam dongusu ve DELETE:** `AKTIF <-> PASIF`; hard delete yok. Kaynak yanlisligi
durum ve denetim olayi ile duzeltilir.

## 5. Legacy kaynak eslemesi

| Legacy alan | Hedef | Kural |
| --- | --- | --- |
| `bordro.isveren` | `kurum.kisa_ad` / kanitliysa `hukuki_unvan` | Tek isveren katalog kaydina onayli esleme; serbest metin hedefte tekrar tutulmaz |
| `yan_hak_cuzdani.saglayici` | `kurum` | `YAN_HAK_SAGLAYICI`; banka ile ayni hukuki kurum oldugu kanitlanmadikca birlestirilmez |
| `hesap.banka` ve parser banka adi | `kurum` | Yonetilen banka kodu + alias eslemesi |
| Belgedeki sube kodu/adi | `kurum_birimi` | Kaynakta varsa; yoksa varsayilan sube uydurulmaz |
| `kredi.banka` / kart programi | `kurum` veya sonraki urun alani | Banka kuruma gider; kart programi kurum degildir |

Kaynak metin alias'lari ilk migration'da core tabloya JSON olarak gomulmez. Tekrarli
esleme ihtiyaci kanitlanirsa `kurum_alias` ayri configuration tablosu olarak eklenir.

## 6. Migration ve kabul kapisi

1. Sentetik fixture'larla `kurum` ve `kurum_birimi` migration'i yazilir.
2. Yonetilen kurum kodu manifesti gercek ad/deger loglamadan Git disinda uretilir.
3. Dry-run; eslesen, yeni, belirsiz ve karantina sayilarini verir.
4. Belirsiz adlar otomatik birlestirilmez; kullanici onayi olmadan hedef FK uretilmez.
5. ETL UUIDv5 ile idempotenttir; ikinci kosuda yeni satir olusmaz.
6. Yetim FK, kod tekrari, UUID set hash'i ve service sorgu siralamasi iki DB'de ayni
   olur.
7. Personel/bordro gercek ETL'si, isveren kurum UUID'si kilitlenmeden baslamaz.
8. Finansal urun gercek ETL'si, banka/saglayici kurum UUID'leri kilitlenmeden baslamaz.

## 7. Acik olmayan kararlar

- Vergi numarasi ve tam adres ilk dilimde tutulmaz; mevcut tuketici ihtiyaci yoktur.
- Kurum rol bag tablosu ilk dilimde kurulmaz; coklu rol sorgusu kanitlanirsa genisletilir.
- Fuzzy/LLM kurum eslemesi kabul edilmez; deterministik alias veya insan onayi gerekir.
