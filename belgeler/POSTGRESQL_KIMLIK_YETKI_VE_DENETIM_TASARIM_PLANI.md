# PostgreSQL Kimlik, Yetki ve Denetim Tasarim Plani

## 1. Amac

Bu belge Akilli Kasa PostgreSQL veri modelinin ilk uygulama dilimini tanimlar. Ilk
dilim kullanicidan baslar; kisi, oturum kimligi, rol, yetki ve denetim zincirini
kurar. Sonraki personel, bordro, banka, hesap, kart, kredi, hareket ve belge
tablolarinin tamami bu omurgaya baglanir.

Etkinlik Yonetim projesindeki tablo disiplini ornek alinmistir. Ancak `AKTIF_MI`,
`SILINDI_MI` veya tam audit blogu her tabloya mekanik olarak eklenmez. Her alan
tablonun gercek yasam dongusu, duzeltme bicimi ve kanit degeri uzerinden secilir.

Bu belge onaylanmis tasarim planidir; fiziksel sema degisikligi ayri Alembic
migration'i, model degisikligi ve testlerle uygulanir.

## 2. Baglayici anahtar karari

Her varlik tablosunda iki farkli kimlik bulunur:

1. `id`: Veritabani ici primary key ve foreign key iliskilerinde kullanilan sayisal
   kimliktir. Fiziksel olarak tablonun ilk kolonudur.
2. `uuid`: Dis sistem aktarimi, API referansi, yedek geri yukleme, sistemler arasi
   eslestirme ve kayit birlestirme icin kullanilan degismez evrensel kimliktir.

Kurallar:

- `id` PostgreSQL'de `BIGINT GENERATED ... AS IDENTITY PRIMARY KEY`, SQLite'ta
  uyumlu integer primary key olur.
- Yeni kayit `uuid` degeri uygulama tarafinda UUIDv4 olarak uretilir. Legacy backfill
  sabit namespace ile deterministik UUIDv5 kullanir.
- `uuid` `UUID NOT NULL UNIQUE` olur ve kayit olusturulduktan sonra DB yetkisi/trigger
  ile degistirilemez.
- Foreign key'ler ayni veritabani icinde `id` kolonuna baglanir.
- Entegrasyon sozlesmeleri ve disa aktarma paketleri `uuid` kullanir; sayisal `id`
  sistem disina kalici kimlik olarak verilmez.
- Kaynak sistemin kendi kimligi `uuid` yerine kullanilmaz; gerekiyorsa ayri
  `dis_sistem_kodu` ve `dis_kayit_referansi` alanlariyla tutulur.
- `uuid`, kolon siralamasinda domain alanlarindan sonra ve `olusturulma_zamani`
  alanindan hemen once yer alir.

Kanonik kolon sirasi:

```text
id
sahiplik ve ust kayit foreign key'leri
diger domain foreign key'leri
dogal anahtarlar ve dis referanslar
tur, durum ve yasam dongusu alanlari
tarih, tutar ve diger domain alanlari
ad, aciklama ve serbest metin alanlari
uuid
olusturulma_zamani
olusturan_kullanici_id
guncellenme_zamani
guncelleyen_kullanici_id
versiyon_no
```

Append-only veya saf bag tablolarinda bu blogun tamami zorunlu degildir. Istisna
tablo sozlugunde acikca gerekcelendirilir.

## 3. Aktor karari

Ayri bir `aktor` tablosu kullanilmayacaktir.

- Kullanici tarafindan yapilan degisiklikler dogrudan `kullanici.id` ile izlenir.
- Sistem, worker, migration ve belge isleyici islemleri icin `kullanici` tablosunda
  parola veya insan profili olmayan, turu `SISTEM` olan ayri teknik kullanici
  kayitlari bulunur: `SYSTEM_BOOTSTRAP`, `WORKER_DOCUMENT`, `MIGRATION`.
- Teknik calisma ayrintisi `denetim_olayi.islem_kaynagi` ve gerekirse
  `kaynak_isleme.calistirici_turu` alaninda tutulur.
- Bir kullanicinin insan mi teknik hesap mi oldugu `kullanici_turu` ile aciklanir;
  sahte kisi kaydi olusturulmaz.

Ilk bootstrap kullanicisi migration icinde sabit bir UUID ile uretilir. Kendi
`olusturan_kullanici_id` degerine baglanabilmesi icin seed islemi ve foreign key
siralamasi su iki asamali fiziksel migration ile uygulanir:

1. `olusturan_kullanici_id` gecici nullable kurulur.
2. Sabit UUID'li `SYSTEM_BOOTSTRAP` kaydi idempotent eklenir.
3. Bootstrap kaydinin olusturucusu kendi `id` degerine baglanir.
4. Null olusturucu sayisinin sifir oldugu dogrulanir.
5. PostgreSQL'de kolon `NOT NULL` yapilir; SQLite'ta batch rebuild uygulanir.

Upgrade/downgrade/upgrade ve transaction hata enjeksiyonu iki veritabaninda test
edilir. Uygulama calisirken kaynaksiz kullanici kabul edilmez.

## 4. Yasam dongusu alanlarini secme kurali

`aktif_mi`, `silindi_mi` ve `durum` ayni anlamda kullanilmaz.

### 4.1 `aktif_mi` ne zaman kullanilir?

Yalniz kullanici tarafindan acilip kapatilabilen, tarihsel durum dizisine ihtiyac
duymayan basit tanim/configuration kayitlarinda kullanilir. Ornek: kullaniciya ozel
bir filtre tanimi veya siniflandirma kurali.

### 4.2 `silindi_mi` ne zaman kullanilir?

Varsayilan teknik kolon degildir. Yalniz kullanici arayuzunden geri alinabilir
silme gereksinimi kanitlanmis, finansal kanit olmayan tablolarda degerlendirilir.
Kullanici, bordro, banka hareketi, kredi, taksit, ekstre, snapshot ve denetim
tablolarinda genel `silindi_mi` kullanilmaz.

### 4.3 `durum` ne zaman kullanilir?

Birden fazla is durumu olan varliklarda kullanilir. Durumun anlami tabloya ozeldir.
Ornek:

- `kullanici`: `DAVETLI`, `AKTIF`, `ASKIDA`, `KAPALI`
- `kredi`: `PLANLANDI`, `AKTIF`, `ODEMESI_BITTI`, `ERKEN_KAPANDI`, `IPTAL`
- `bordro`: `TASLAK`, `DOGRULANDI`, `REVIZE_EDILDI`, `IPTAL`
- `belge_isi`: `BEKLIYOR`, `CALISIYOR`, `KARANTINA`, `BASARILI`, `HATALI`

Kredi icin yalniz `aktif_mi` kullanmak yasaktir. Baslangic tarihi, planlanan bitis
tarihi, gercek kapanis tarihi, durum ve gerekirse kapanis nedeni birlikte modellenir.

### 4.4 Tarih ile belirlenen iliskiler

Rol atamasi, istihdam, urun sahipligi, ucret sozlesmesi ve benzeri zaman sinirli
iliskilerde genel aktiflik bayragi yerine `gecerlilik_baslangic_tarihi` ve
`gecerlilik_bitis_tarihi` kullanilir. Guncel kayit, tarih araligi ve durumdan
turetilir; ikinci bir boolean ile celiskili durum uretilmez.

## 5. Birinci dilim tablo haritasi

```text
kisi
  \- kullanici
       |- kullanici_kimlik_saglayici
       |- kullanici_rol -> rol -> rol_yetki -> yetki
       \- denetim_olayi
```

Ilk surum tek kullanicili olabilir; buna ragmen tablo iliskileri cok kullanicili
calisabilecek dogru anahtarlarla kurulur. Bu hazirlik `tenant_id`, firma veya kurum
sahipligi eklemek anlamina gelmez.

## 6. Tablo taslaklari

### 6.1 `kisi`

Finans, personel ve kullanici hesaplarindan bagimsiz gercek kisi kaydidir. Bir kisinin
uygulama hesabi olmak zorunda degildir.

```text
id                           BIGINT PK
ad                           VARCHAR(100) NOT NULL
ikinci_ad                    VARCHAR(100) NULL
soyad                        VARCHAR(100) NOT NULL
tercih_edilen_ad             VARCHAR(100) NULL
dogum_tarihi                 DATE NULL
aciklama                     TEXT NULL
uuid                         UUID NOT NULL UNIQUE
olusturulma_zamani           TIMESTAMPTZ NOT NULL
olusturan_kullanici_id       BIGINT NULL FK -> kullanici.id
guncellenme_zamani           TIMESTAMPTZ NULL
guncelleyen_kullanici_id     BIGINT NULL FK -> kullanici.id
versiyon_no                  INTEGER NOT NULL DEFAULT 1
```

Kararlar:

- `aktif_mi`, `silindi_mi` ve genel `durum` yoktur.
- TCKN ve tam kimlik belgesi bilgisi varsayilan semada yoktur.
- Kisi bir domain olayi nedeniyle gecersizlesirse fiziksel silme yerine ayri
  birlestirme/anonimlestirme proseduru uygulanir.

### 6.2 `kullanici`

Uygulamaya erisebilen insan veya kontrollu teknik hesaptir. Parola tutmaz.

```text
id                           BIGINT PK
kisi_id                      BIGINT NULL FK -> kisi.id
kullanici_adi                VARCHAR(100) NOT NULL UNIQUE
gorunen_ad                   VARCHAR(150) NOT NULL
e_posta                      VARCHAR(320) NULL
telefon                      VARCHAR(30) NULL
kullanici_turu               VARCHAR(20) NOT NULL
durum                        VARCHAR(20) NOT NULL
son_giris_zamani             TIMESTAMPTZ NULL
kapatilma_zamani             TIMESTAMPTZ NULL
kapatilma_nedeni             TEXT NULL
uuid                         UUID NOT NULL UNIQUE
olusturulma_zamani           TIMESTAMPTZ NOT NULL
olusturan_kullanici_id       BIGINT NOT NULL FK -> kullanici.id
guncellenme_zamani           TIMESTAMPTZ NULL
guncelleyen_kullanici_id     BIGINT NULL FK -> kullanici.id
versiyon_no                  INTEGER NOT NULL DEFAULT 1
```

Kurallar:

- `kullanici_turu`: `INSAN | SISTEM`.
- `durum`: `DAVETLI | AKTIF | ASKIDA | KAPALI`.
- `INSAN` kullanici icin `kisi_id` zorunlu, `SISTEM` kullanici icin bos olur.
- `KAPALI` durumda `kapatilma_zamani` zorunludur.
- `aktif_mi` ve `silindi_mi` yoktur; yasam dongusu `durum` ile yonetilir.
- E-posta oturumun kalici anahtari degildir ve degisebilir.

### 6.3 `kullanici_kimlik_saglayici`

Cloudflare Access veya ileride baska bir IdP ile kullanici eslesmesini tutar. Bir
kullanici birden fazla kimlik saglayicisiyla baglanabilir.

```text
id                           BIGINT PK
kullanici_id                 BIGINT NOT NULL FK -> kullanici.id
issuer                       VARCHAR(500) NOT NULL
subject                      VARCHAR(255) NOT NULL
audience                     VARCHAR(255) NOT NULL
e_posta                      VARCHAR(320) NULL
baglanma_zamani              TIMESTAMPTZ NOT NULL
baglantiyi_kesme_zamani      TIMESTAMPTZ NULL
son_dogrulama_zamani         TIMESTAMPTZ NULL
uuid                         UUID NOT NULL UNIQUE
olusturulma_zamani           TIMESTAMPTZ NOT NULL
olusturan_kullanici_id       BIGINT NOT NULL FK -> kullanici.id
guncellenme_zamani           TIMESTAMPTZ NULL
guncelleyen_kullanici_id     BIGINT NULL FK -> kullanici.id
versiyon_no                  INTEGER NOT NULL DEFAULT 1
```

Kurallar:

- `(issuer, subject)` icin yalniz bir etkin bag bulunur; kapanmis baglar
  `(issuer, subject, baglanma_zamani)` tarihcesi olarak korunur. `audience` uygulama
  allowlist'iyle dogrulanir.
- `baglantiyi_kesme_zamani` doluysa bag etkin degildir; ayrica `aktif_mi` tutulmaz.
- Token, parola, OTP ve Access cookie degeri saklanmaz.
- Teknik kullaniciya kimlik saglayici bagi kurulamaz ve interaktif login verilemez.
- JWT imzasi ile `iss`, `aud`, `iat`, `exp`, `sub` ve varsa `nbf` dogrulanmadan bu
  tabloya guvenilmez.

### 6.4 `rol`

Yetkilerin kullaniciya tek tek dagitilmasini engelleyen is roludur.

```text
id                           BIGINT PK
kod                          VARCHAR(80) NOT NULL UNIQUE
ad                           VARCHAR(150) NOT NULL
aciklama                     TEXT NULL
sistem_rolu_mu               BOOLEAN NOT NULL DEFAULT FALSE
durum                        VARCHAR(20) NOT NULL
uuid                         UUID NOT NULL UNIQUE
olusturulma_zamani           TIMESTAMPTZ NOT NULL
olusturan_kullanici_id       BIGINT NOT NULL FK -> kullanici.id
guncellenme_zamani           TIMESTAMPTZ NULL
guncelleyen_kullanici_id     BIGINT NULL FK -> kullanici.id
versiyon_no                  INTEGER NOT NULL DEFAULT 1
```

`durum`: `AKTIF | KAPALI`. Sistem rolu silinmez; kapatilabilirlik politikasi ayrica
uygulama servisinde korunur. `silindi_mi` yoktur.

### 6.5 `yetki`

API veya uygulama eylemini temsil eden sabit yetki katalogudur.

```text
id                           BIGINT PK
kod                          VARCHAR(100) NOT NULL UNIQUE
modul_kodu                   VARCHAR(80) NOT NULL
ad                           VARCHAR(150) NOT NULL
aciklama                     TEXT NULL
uuid                         UUID NOT NULL UNIQUE
olusturulma_zamani           TIMESTAMPTZ NOT NULL
olusturan_kullanici_id       BIGINT NOT NULL FK -> kullanici.id
```

Yetki katalogu uygulama surumuyle birlikte yonetilir. Kullanici arayuzunden silme,
pasiflestirme veya serbest yetki olusturma ilk fazda yoktur. Bu nedenle `aktif_mi`,
`silindi_mi`, guncelleme alanlari ve `versiyon_no` eklenmez.

### 6.6 `rol_yetki`

```text
id                           BIGINT PK
rol_id                       BIGINT NOT NULL FK -> rol.id
yetki_id                     BIGINT NOT NULL FK -> yetki.id
gecerlilik_baslangic_zamani  TIMESTAMPTZ NOT NULL
gecerlilik_bitis_zamani      TIMESTAMPTZ NULL
uuid                         UUID NOT NULL UNIQUE
olusturulma_zamani           TIMESTAMPTZ NOT NULL
olusturan_kullanici_id       BIGINT NOT NULL FK -> kullanici.id
```

Tarihli bag tablosudur; kendi `id` ve `uuid` kimlikleri vardir. Ayni rol/yetki icin
gecerlilik araliklari cakismayacak bicimde korunur. Yetki kaldirma fiziksel silme
degil `gecerlilik_bitis_zamani` ile yapilir ve ayni transaction'da denetim olayi
uretilir.

### 6.7 `kullanici_rol`

```text
id                           BIGINT PK
kullanici_id                 BIGINT NOT NULL FK -> kullanici.id
rol_id                       BIGINT NOT NULL FK -> rol.id
gecerlilik_baslangic_zamani  TIMESTAMPTZ NOT NULL
gecerlilik_bitis_zamani      TIMESTAMPTZ NULL
atanma_nedeni                TEXT NULL
sona_erme_nedeni             TEXT NULL
uuid                         UUID NOT NULL UNIQUE
olusturulma_zamani           TIMESTAMPTZ NOT NULL
olusturan_kullanici_id       BIGINT NOT NULL FK -> kullanici.id
guncellenme_zamani           TIMESTAMPTZ NULL
guncelleyen_kullanici_id     BIGINT NULL FK -> kullanici.id
versiyon_no                  INTEGER NOT NULL DEFAULT 1
```

Guncel rol atamasi `gecerlilik_bitis_zamani IS NULL` ile bulunur. Ayni kullanici ve
rol icin cakisan gecerlilik araligi kabul edilmez. `aktif_mi` veya `silindi_mi` yoktur.

### 6.8 `denetim_olayi`

Anlamli domain degisikliklerinin append-only kaydidir.

```text
id                           BIGINT PK
yuruten_kullanici_id         BIGINT NOT NULL FK -> kullanici.id
tetikleyen_kullanici_id      BIGINT NULL FK -> kullanici.id
kaynak_dosya_id              BIGINT NULL FK -> kaynak_dosya.id
hedef_turu                   VARCHAR(80) NOT NULL
hedef_uuid                   UUID NOT NULL
olay_turu                    VARCHAR(80) NOT NULL
islem_kaynagi                VARCHAR(20) NOT NULL
olay_zamani                  TIMESTAMPTZ NOT NULL
correlation_uuid             UUID NULL
onceki_ozet                  JSONB NULL
sonraki_ozet                 JSONB NULL
aciklama                     TEXT NULL
uuid                         UUID NOT NULL UNIQUE
```

Kurallar:

- `islem_kaynagi`: `KULLANICI | SISTEM | WORKER | MIGRASYON`.
- Worker bir insan eylemiyle basladiysa insan `tetikleyen_kullanici_id`, teknik hesap
  `yuruten_kullanici_id` olur.
- Append-only oldugu icin genel guncelleme, silme ve versiyon kolonlari yoktur.
- `hedef_uuid`, dis aktarim ve tablo kimligi degisse bile olay bagini korur.
- Ham belge, parola, token, tam kart, tam IBAN ve gereksiz PII JSON alanlarina yazilmaz.
- Uygulama DB rolu bu tabloda `UPDATE` ve `DELETE` yapamaz; JSON ozetleri olay bazli
  alan allowlist'i ve boyut siniriyla uretilir.

## 7. Ilk rol ve yetki katalogu

Ilk uygulama icin asgari roller:

- `SISTEM_YONETICISI`: kullanici, rol, belge, finans ve ayar yonetimi.
- `FINANS_YONETICISI`: finansal belge, hareket, kategori ve mutabakat yonetimi.
- `GORUNTULEYICI`: onayli finansal raporlari salt-okunur goruntuleme.

Yetkiler eylem bazli ve modul on ekli olur:

```text
KULLANICI_GORUNTULE
KULLANICI_YONET
ROL_GORUNTULE
ROL_YONET
BELGE_YUKLE
BELGE_ISLE
BELGE_ONAYLA
HAREKET_GORUNTULE
HAREKET_SINIFLANDIR
HAREKET_ONAYLA
FINANSAL_URUN_GORUNTULE
FINANSAL_URUN_YONET
BORDRO_GORUNTULE
BORDRO_YONET
RAPOR_GORUNTULE
```

Cloudflare Access kimlik dogrulama yapar; bu tablolar uygulama ici yetkilendirmeyi
yapar. Access e-postasi tek basina rol vermez.

## 8. Sonraki domainlere baglanti sirasi

Kimlik omurgasi kabul edildikten sonra tablolar su sirayla tasarlanir ve uygulanir:

1. Kisi, personel, istihdam ve isveren kurumu.
2. Bordro, bordro kalemi, ucret sozlesmesi ve yan haklar.
3. Finansal kurum, sube ve finansal urun ana kaydi.
4. Banka hesabi, ek hesap, kart hesabi, kart ve kart sahipligi.
5. Kredi, kredi taksiti ve kredi odeme/maliyet bilesenleri.
6. Kaynak dosya, belge isleme, ekstre ve kaynak satirlari.
7. Canonical hareket, hareket ayaklari, kategori ve karsi taraf.
8. Bakiye, borc ve limit snapshot'lari.
9. Mutabakat, onay, duzeltme ve raporlama gorunumleri.

Her dilimde tabloya ozel yasam dongusu matrisi cikartilmadan `aktif_mi`, `silindi_mi`
veya genel `durum` kolonu eklenmez.

## 9. Mevcut PG2 semasini duzeltme plani

Yayimlanmis Git gecmisi yeniden yazilmaz ve force push yapilmaz. Henuz bos olan PG2
tablolari kontrollu takip migration'i ile duzeltilir.

1. Yerel SQLite sifreli yedegi ve satir sayisi baseline'i alinir.
2. Yeni PG2 tablolarinda gercek kayit bulunmadigi tekrar dogrulanir.
3. Mevcut `aktor` baglari ve yeni PG2 tablolarinin bagimlilik sirasi cikartilir.
4. Duzeltme migration'i mevcut yanlis PG2 tablolarini guvenli sirayla kaldirir.
5. Bu plandaki kimlik tablolarini dogru kolon sirasi ve constraint'lerle yeniden kurar.
6. Teknik kullanicilar, ilk insan kullanici ve ilk rol/yetki katalogu idempotent seed
   servisiyle eklenir; gercek kimlik veya finans verisi migration SQL'ine yazilmaz.
7. `aktor_id`, `olusturan_aktor_id` ve `guncelleyen_aktor_id` kullanimlari tamamen
   kaldirilir.
8. Bos PostgreSQL 17, mevcut SQLite kopyasi ve temiz SQLite uzerinde
   upgrade-downgrade-upgrade testi yapilir.
9. Kolon sirasi, UUID degismezligi, FK, unique, CHECK, rol gecerlilik araligi ve
   append-only denetim testleri yazilir.
10. Bu dilim kabul edilmeden personel/bordro veya banka/kart/kredi tablolari yeni
    semaya eklenmez.

## 10. Kabul kriterleri

- `aktor` tablosu ve aktor foreign key'leri kalmamistir.
- Ilk dilimdeki her tabloda ilk kolon `id`, audit blogundan hemen once `uuid` vardir.
- Ayni UUID bir tabloda iki kez kullanilamaz ve normal update ile degistirilemez.
- Audit baglari dogrudan `kullanici.id` alanina gider.
- Teknik kullanici icin sahte `kisi` kaydi yoktur.
- `aktif_mi` veya `silindi_mi` gerekcesiz hicbir ilk dilim tablosunda yoktur.
- Kullanici kapatma, kimlik saglayici bagini kesme ve rol sona erdirme tarihsel bilgi
  kaybetmeden calisir.
- Cloudflare Access subject'i ile yerel kullanici eslesmesi tekrar calistirildiginda
  ikinci kayit uretmez.
- Yanlis issuer/audience, gecersiz imza ve suresi gecmis token reddedilir.
- Rol/yetki kontrolu varsayilan olarak reddeder; yetkisiz kullanici finansal veriyi
  degistiremez.
- Belirli bir tarih icin kullanici ve rolun etkin yetkileri yeniden hesaplanabilir.
- Denetim olaylari append-only'dir ve hedefi `hedef_uuid` ile tasinabilir bicimde
  izler.
- SQLite ve PostgreSQL semalari ayni domain constraint testlerinden gecer.
- Gercek finans veya kimlik verisi Git'e, loga, migration'a veya fixture'a girmez.

## 11. Bu planin sistem genelindeki yeri

Bu belge kimlik, yetki ve denetim cekirdeginin kolon sozlesmesidir. Sistemin personel,
bordro, banka, hesap, kart, kredi, taksit, hareket, belge ve snapshot alanlarini
kapsayan ust plani `POSTGRESQL_NIHAI_TABLO_TASARIM_PLANI.md` dosyasidir. Her domain
bu ortak standarda uyar fakat kendi tablo ve yasam dongusu sozlugunu ayrica tamamlar.
