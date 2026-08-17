# PostgreSQL Sema Anayasasi

> **PG2 kimlik karari:** Bu belgedeki `aktor`, `public_id` ve genel audit blogu
> tanimlari, kimlik dilimi icin
> `POSTGRESQL_KIMLIK_YETKI_VE_DENETIM_TASARIM_PLANI.md` ile gecersiz kilinmistir.
> Yeni standartta ilk kolon sayisal `id`, dis/tasinabilir kimlik `uuid` ve audit
> baglari dogrudan `kullanici.id` olur. Anayasanin ilgili bolumleri duzeltme
> migration'iyla birlikte kalici olarak yeniden yazilacaktir. Tum domainlerin tablo
> ayrimi ve uygulama sirasi `POSTGRESQL_NIHAI_TABLO_TASARIM_PLANI.md` dosyasindadir.

## 1. Amac ve kapsam

Bu belge Akilli Kasa'nin local SQLite ve cloud PostgreSQL profillerinde kullanilan
kalici veri semasinin baglayici standardidir. Tablo, kolon, anahtar, constraint,
indeks, audit ve migration kararlarinda bu belge uygulanir. Domain gercegi
`belgeler/FINAL_ARCHITECTURE.md` dosyasinda; saglayici karari ADR-0016'da; hedef tablo
haritasi `POSTGRESQL_HEDEF_VERI_MODELI.md` dosyasinda tanimlidir.

Bu belge fiziksel semayi duzenler; uygulama katmani sinirlarini kaldirmaz. Domain
mantigi route, arayuz veya ORM event'i icine gomulmez.

## 2. Temel ilkeler

1. Her finansal sonuc kaynak belgeden canonical kayda kadar izlenebilir olur.
2. Ham kaynak veri append-only'dir; duzeltme yeni yorum veya yeni canonical bagdir.
3. Para `Decimal` / `NUMERIC` ile tutulur; `float` kullanilmaz.
4. SQLAlchemy modelleri ve Alembic migration'lari sema otoritesidir.
5. Uygulama hem SQLite hem PostgreSQL sozlesme testlerinden gecer.
6. Provider ozellikleri domain modeline sizmaz.
7. Her kolonun anlami, null politikasi, birimi ve kaynagi acikca belgelenir.
8. Kanitsiz finansal veri uretilmez; bilinmeyen deger `0`, bos metin veya tahminle
   doldurulmaz.
9. Soft delete tum tablolara mekanik olarak eklenmez.
10. Fiziksel kolon sirasi migration yazilirken kabul kriteridir.

## 3. Adlandirma standardi

- Tablo ve kolonlar Turkce ASCII `snake_case` kullanir.
- Tekil tablo adi kullanilir: `personel`, `bordro`, `bordro_kalemi`.
- Primary key `id`, foreign key `<hedef_tablo>_id` bicimindedir.
- Boolean alanlari olumlu anlam tasir: `aktif`, `birincil`, `raporlama_disi`.
- Zaman noktasi `_zamani`, takvim tarihi `_tarihi`, donem `_baslangic_tarihi` ve
  `_bitis_tarihi` ile adlandirilir.
- Parasal alan adi anlami tasir: `brut_tutar`, `net_tutar`, `vergi_tutari`.
- Olcusuz `tutar1`, `deger`, `bilgi`, `veri2` gibi adlar kullanilmaz.
- Constraint adlari `pk_`, `fk_`, `uq_`, `ck_`; indeksler `ix_` on eki kullanir.
- PostgreSQL semalari (`core`, `payroll` gibi) ilk geciste kullanilmaz. SQLite
  uyumlulugu korunur; domain sinirlari Python paketleri ve tablo sahipligiyle kurulur.

## 4. Kanonik kolon sirasi

Bir varlik tablosunda kolonlar asagidaki sirayla yazilir:

1. `id`
2. sahiplik ve ust varlik foreign key'leri
3. diger domain foreign key'leri
4. dogal anahtarlar ve dis sistem referanslari
5. tur, durum ve yasam dongusu alanlari
6. is tarihleri ve donemler
7. parasal ve sayisal alanlar
8. ad, aciklama ve degisken icerik
9. audit ve eszamanlilik alanlari

Standart audit blogu:

```text
olusturulma_zamani
olusturan_aktor_id
guncellenme_zamani
guncelleyen_aktor_id
satir_surumu
```

Yalniz kontrollu silinebilen referans/configuration tablolarina su alanlar eklenebilir:

```text
silinme_zamani
silen_aktor_id
```

Saf bag tablolari bu siralama icin belgeli istisnadir. Ornegin `islem_kaynagi`nda iki
foreign key birlikte primary key olarak kalabilir; anlamsiz bir surrogate `id`
eklenmez.

Bire bir uzanti tablolarinda ust varlik foreign key'i ayni zamanda primary key olabilir.
Ornegin `banka_hesabi.finansal_urun_id`; ayrica ikinci bir `id` uretilmez.

## 5. Anahtar standardi

### 5.1 Dahili anahtar

- Yeni varlik tablolarinda `BIGINT GENERATED ALWAYS AS IDENTITY` kullanilir.
- Identity kolonu ayrica `PRIMARY KEY` olur; identity tek basina benzersizlik garantisi
  sayilmaz.
- SQLite profilinde ayni alan SQLAlchemy `BigInteger().with_variant(Integer, "sqlite")`
  ile tekil integer primary key davranisini korur.
- Mevcut integer kimlikler PostgreSQL aktariminda korunur; aktarim sonrasinda sequence
  en buyuk `id` degerinin ilerisine alinir.

### 5.2 Dis kimlik

- API'de tahmin edilemez kimlik gercekten gerekiyorsa ayri `public_id UUID` eklenir.
- Dahili join anahtari sirf cloud'a geciliyor diye UUID'ye cevrilmez.
- Hash, banka referansi veya dosya adi primary key yapilmaz.

### 5.3 Dogal anahtar

- Dogal anahtar ayrica `UNIQUE` constraint ile korunur.
- Kapsam aciktir: bordro icin `(istihdam_id, donem_baslangic_tarihi,
  donem_bitis_tarihi, revizyon_no)` gibi.
- Nullable kolonlara dayali benzersizlikte PostgreSQL/SQLite farki test edilir;
  gerekiyorsa partial unique index kullanilir.

## 6. Foreign key ve silme politikasi

- Foreign key varsayilan olarak `RESTRICT` / `NO ACTION` davranir.
- Yalniz gercek sahiplikte `ON DELETE CASCADE` kullanilir: bordro -> bordro kalemi,
  kaynak dosya -> kaynak kayit gibi.
- Finansal kurum, personel, hesap, kategori veya aktor silinince finansal kanit
  zincirinin yok olmasina izin verilmez.
- Opsiyonel baglar nullable olur; "bilinmeyen" sahte satirla doldurulmaz.
- Her foreign key icin sorgu yuku varsa ayri indeks tanimlanir. PostgreSQL foreign key
  kolonlarini otomatik indekslemez.

## 7. Veri tipi standardi

| Anlam | PostgreSQL | SQLAlchemy | Kural |
| --- | --- | --- | --- |
| Dahili kimlik | `BIGINT IDENTITY` | `BigInteger` | PK |
| Para | `NUMERIC(18,2)` | `Numeric(18, 2)` | `Decimal`, float yok |
| Oran | `NUMERIC(9,6)` | `Numeric(9, 6)` | yuzde mi katsayi mi alan sozlugunde yazilir |
| Skor | `NUMERIC(5,2)` | `Numeric(5, 2)` | 0-100 CHECK |
| Para birimi | `VARCHAR(3)` | `String(3)` | ISO 4217, uppercase CHECK |
| Takvim tarihi | `DATE` | `Date` | saat eklenmez |
| Zaman noktasi | `TIMESTAMPTZ` | `DateTime(timezone=True)` | UTC saklanir |
| Donem | `DATE` araligi | `Date` | `YYYY-MM` metni yeni semada kullanilmaz |
| Degisken ham veri | `JSONB` | PostgreSQL JSONB / SQLite JSON | yalniz esnek kaynak verisi |
| Aciklama | `TEXT` | `Text` | sinir gerekmiyorsa varchar degil |
| Durum/tur | `VARCHAR` + CHECK/ref | `String` | native PG enum ilk geciste yok |
| Hash | `VARCHAR(64)` | `String(64)` | lowercase SHA-256 CHECK |

`NUMERIC(18,2)` mevcut TRY belgeleri icin kanonik karardir. Ileride iki ondaliktan
fazla alt birimi olan para birimi desteklenecekse kolonlar topluca degil, para
hassasiyeti ADR'siyle ele alinir.

PostgreSQL `money`, `real`, `double precision`, limitsiz `numeric`, saat dilimsiz audit
timestamp'i ve core alanlarda serbest JSON kullanilmaz.

## 8. Null, default ve bilinmeyen deger

- Bir alan domain geregi zorunluysa `NOT NULL` olur.
- Kaynak belgede bulunmayan bilgi nullable kalir; `BILINMIYOR`, `0` veya bos string
  uydurulmaz.
- Bos string kabul edilmeyen alanlarda `CHECK (btrim(ad) <> '')` kullanilir.
- Para birimi gibi gercek domain default'lari olabilir; belge kaynakli degerler default
  ile sessizce tamamlanmaz.
- Audit zamanlari veritabani `CURRENT_TIMESTAMP` default'u alir. Aktor kimligi uygulama
  islem baglamindan zorunlu olarak verilir.
- `guncellenme_zamani` veritabani trigger'iyle gizlice degil, repository/application
  katmaninda acikca guncellenir.

## 9. Aktor ve audit standardi

`kullanici` oturum kimligidir; `aktor` bir degisikligi yapan ozneyi temsil eder.
Aktor turleri en az `KULLANICI`, `SISTEM`, `WORKER` ve `MIGRASYON`dur. Otomatik
ice aktarma kayitlarina sahte kullanici kimligi yazilmaz.

Audit seviyeleri:

1. Kaynak kaniti: `kaynak_dosya`, `kaynak_kayit`, parser ve hash bilgisi.
2. Satir sahipligi: olusturan/guncelleyen aktor ve zamanlar.
3. Domain karari: onay, mutabakat, kategori degisikligi gibi olaylar
   `denetim_olayi`nda append-only kayit olur.
4. Teknik iz: request/correlation kimligi hassas veri icermeyen loglarda tutulur.

`denetim_olayi` finansal tablonun kopyasi degildir. Yalniz anlamli domain degisiklikleri
icin onceki/sonraki ozet JSONB'si tutar; ham belge veya tam PII loglanmaz.

## 10. Yasam dongusu ve silme

- Ham kaynak, canonical islem, bordro, kredi, borc goruntusu ve audit olaylari hard
  delete edilmez.
- Yanlis canonical kayit `IPTAL`/`GECERSIZ` durumu ve duzeltme olayi ile korunur.
- Kategori, kural, isyeri alias'i gibi kullanici yonetimli referanslar `aktif=false`
  ile kapatilir.
- PII silme ihtiyaci ileride dogarsa finansal kanit ile kimlik verisi ayrilarak anonim
  hale getirme plani uygulanir; referans butunlugu bozulmaz.

## 11. Constraint standardi

Asgari constraint'ler:

- para birimi: `^[A-Z]{3}$`
- SHA-256: `^[0-9a-f]{64}$`
- tutar semantigi: isleme gore pozitif magnitude; yon `tur` ve kaynak/hedef bagindan
  gelir
- transfer: kaynak ve hedef urun ikisi de dolu ve birbirinden farkli
- gelir/gider: ilgili kaynak/hedef bag kurali domain constraint veya service invariant'i
  ile korunur
- donem baslangici <= donem bitisi
- kredi taksit sira no > 0
- skorlar 0 ile 100 arasinda
- oran ve gun sayilari belgelenmis aralikta
- `satir_surumu >= 1`

Veritabaninin tek satirda dogrulayabildigi kurallar CHECK/FK/UNIQUE ile, tablolar arasi
finansal kurallar application service ve invariant testleriyle korunur.

## 12. Indeks standardi

- Indeks sorgu ve rapor ihtiyacindan dogar; her kolona otomatik indeks konmaz.
- Composite indekste esitleme kolonlari, sonra aralik/siralama kolonu gelir.
- Sik donem sorgulari icin `(hesap_id, islem_zamani)` ve
  `(istihdam_id, donem_baslangic_tarihi)` gibi indeksler kullanilir.
- Aktif en guncel goruntuler icin partial index degerlendirilir.
- JSONB GIN indeksi ancak olculmus sorgu ihtiyaci varsa eklenir.
- Case-insensitive arama ilk geciste normalize kolon veya fonksiyonel indeksle yapilir;
  rastgele `ILIKE '%...%'` indeks stratejisi sayilmaz.
- Her indeks migration aciklamasinda destekledigi sorguyu belirtir.

## 13. Guvenlik ve PII

- TCKN, tam IBAN, kart numarasi, adres ve bordro kimlik bilgileri varsayilan olarak
  saklanmaz; is gereksinimi varsa alan bazli PII envanterine eklenir.
- Kartta yalniz maskeli gorunum ve son dort hane saklanir.
- Kullanici parolasi uygulama veritabaninda tutulmaz; kimlik Cloudflare Access veya
  ileride secilecek IdP tarafindan dogrulanir.
- Baglanti TLS zorunludur. Uygulama, migration ve salt-okunur roller ayridir.
- Gercek finans verisi fixture, log, Git, migration SQL'i veya hata metnine yazilmaz.
- Backup sifreli, restore denemesi yapilmis ve saklama suresi belirlenmis olur.

## 14. Migration standardi

- Uretimde `Base.metadata.create_all()` kullanilmaz.
- Her sema degisikligi ileri ve geri donus etkisi yazili Alembic revision'idir.
- SQLite migration'lari batch uyumlu kalir.
- PostgreSQL'e ilk geciste fiziksel kolon sirasi icin temiz kanonik baseline uretilir;
  eski `ADD COLUMN` sirasi cloud semasinin otoritesi yapilmaz.
- Destructive degisiklikler genislet -> doldur -> dogrula -> daralt sirasi izler.
- Migration ile veri donusumu ayrilir; buyuk/finansal ETL tekrar calistirilabilir script
  olur.
- Her migration bos PostgreSQL, mevcut SQLite kopyasi ve test fixture'i uzerinde denenir.
- Lock suresi ve rollback plani migration review'un parcasidir.

## 15. Tablo siniflari ve zorunlu alanlar

| Sinif | Ornek | Audit | Silme |
| --- | --- | --- | --- |
| Kimlik/config | `kullanici`, `kategori`, `kural` | tam audit | pasiflestirme |
| Kaynak/ham | `kaynak_dosya`, `kaynak_kayit` | olusturma + isleme denemeleri | append-only |
| Canonical finans | `islem`, `kredi`, `bordro` | tam audit + domain olayi | iptal/duzeltme |
| Bag | `islem_kaynagi` | olusturma | sahiplikle cascade |
| Snapshot | `borc_goruntusu`, `hesap_bakiye_goruntusu` | kaynak + durum zamani | append-only |
| Teknik kuyruk | `belge_isi` | deneme ve correlation | retention politikasi |

## 16. Kabul kontrol listesi

Yeni veya degisen her tablo icin:

- [ ] Domain sahibi ve amaci yazili.
- [ ] Kolonlar kanonik sirada.
- [ ] PK ve gerekli FK'ler tanimli.
- [ ] Null/default kararlari gerekceli.
- [ ] Para ve zaman tipi standarda uygun.
- [ ] UNIQUE/CHECK/FK constraint'leri tanimli.
- [ ] Sorguya dayali indeksler belirli.
- [ ] Audit aktoru ve zamanlari mevcut veya belgeli istisna.
- [ ] Silme/yasam dongusu politikasi belirli.
- [ ] PII sinifi ve loglama siniri belirli.
- [ ] SQLite ve PostgreSQL testleri mevcut.
- [ ] Migration, veri doldurma, dogrulama ve geri donus yolu yazili.
