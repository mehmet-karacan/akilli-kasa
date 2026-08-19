# PostgreSQL Gecis Ana Takip Plani

## 1. Amac ve otorite

Bu belge Akilli Kasa'nin SQLite'tan PostgreSQL'e kontrollu gecisinin tek durum takip
otoritesidir. Mimari kararlar `FINAL_ARCHITECTURE.md`, fiziksel standartlar
`POSTGRESQL_SEMA_ANAYASASI.md`, domain ayrintilari ilgili tablo sozlukleri ve operasyon
adimlari `POSTGRESQL_GECIS_VE_DOGRULAMA_PLANI.md` tarafindan belirlenir. Bu belge ise
hangi dilimin ne durumda oldugunu, hangi kanitla gectigini ve siradaki isi kaydeder.

Ekranlar gecis birimi degildir. Bir ekran birden cok domaini birlestirebildigi icin
gecis; tablo ve domain dilimleriyle yapilir. Her dilim tamamlandiginda o dilimi kullanan
salt-okunur API ve ekranlar SQLite/PostgreSQL golge okuma ile karsilastirilir.

## 2. Durum sozlugu

| Durum | Anlam |
| --- | --- |
| `BEKLIYOR` | Calisma baslamadi veya onceki kapi bekleniyor. |
| `HAZIRLIK` | Sozluk, karar veya test altyapisi hazirlaniyor. |
| `DEVAM EDIYOR` | Kod, migration, ETL ya da dogrulama aktif olarak suruyor. |
| `BLOKE` | Acik bir engel var; engel ve cikis kosulu yazilmak zorunda. |
| `GECTI` | Tum zorunlu kabul kriterleri kanitlariyla tamamlandi. |
| `GERI ALINDI` | Dilim geri alindi; neden ve geri donus kaniti yazildi. |

`GECTI` elle veya yalnizca test kosmus olmakla verilmez. Tablo sozlugu, migration,
SQLite/PostgreSQL kontrati, idempotent aktarim, veri mutabakati ve geri donus kanitlari
dilimin kapsaminda tamamlanmis olmalidir. Kismi ilerleme alt kontrol listesinde
gosterilir; dilimin genel durumu erken `GECTI` yapilmaz.

## 3. Degismez gecis standardi

Her domain dilimi asagidaki ayni sirayi izler:

1. **Kapsam kilidi:** Kaynak tablolar, hedef tablolar, sahip domain, ekran/API
   tuketicileri ve kapsam disi alanlar yazilir.
2. **Tablo sozlugu:** Kolon sirasi, veri tipi, null/default, FK, unique, CHECK, indeks,
   yasam dongusu, duzeltme ve DELETE politikasi tamamlanir.
3. **Kaynak esleme:** Her legacy alanin hedefi; donusturulen, turetilen, karantinaya
   alinan ve tasinmayan alanlar aciklanir.
4. **Sema migration'i:** Alembic revision genisletici ve SQLite batch uyumlu yazilir.
   Bos PostgreSQL, temiz SQLite ve mevcut SQLite kopyasinda denenir.
5. **ETL:** Dry-run, checkpoint, sabit UUIDv5 backfill, tekrar calistirma ve hata
   sonrasinda devam etme desteklenir. Gercek degerler loglanmaz.
6. **Yedek ve geri donus:** Mutasyon oncesi sifreli yedek/manifest alinir. Sema geri
   donusu ve veri yazildiktan sonraki forward-fix veya delta yolu belgelenir.
7. **Yapisal dogrulama:** Satir sayisi, UUID set hash'i, yetim FK, natural-key
   tekrari, constraint ve sequence sonucu kaydedilir.
8. **Domain mutabakati:** Para, bakiye, borc, taksit, bordro veya ilgili domain
   denklemleri Decimal/NUMERIC ile kaynak-hedef karsilastirilir.
9. **Golge okuma:** Ayni salt-okunur service/API sorgusu iki veritabaninda calisir;
   normalize cevap, siralama ve toplamlar karsilastirilir.
10. **Kabul kaydi:** Tarih, migration revision, test komutu/sonucu, manifest kimligi,
    bilinen farklar ve geri donus noktasi ilerleme gunlugune yazilir.

Bir dilim `GECTI` olmadan bagimli sonraki dilimde gercek veri aktarimi yapilmaz. Sema
taslagi ve sentetik testler paralel hazirlanabilir; gercek veri sirasi bozulmaz.

## 4. Her yeni tablo icin zorunlu kart

Her tablo sozlugunde su kart eksiksiz bulunur:

```text
Tablo:
Domain sahibi:
Amac:
Kaynak tablo/belge:
Kullanan service/API/ekran:
Kolon sirasi:
Primary key ve UUID:
Foreign key'ler ve silme davranisi:
Natural key / idempotency anahtari:
CHECK / unique / temporal kurallar:
Indeksler ve sorgu gerekcesi:
Para, birim, tarih ve timezone semantigi:
Yasam dongusu ve izinli durum gecisleri:
Audit / append-only politikasi:
PII sinifi, erisim ve saklama:
Legacy alan eslemesi:
Duzeltme / iptal / anonimlestirme yolu:
Migration / backfill / rollback yolu:
SQLite/PostgreSQL kontrat testleri:
Finansal veya domain mutabakat denklemi:
```

Standart kolon ilkeleri:

- `id` ilk kolondur; PostgreSQL'de BIGINT identity, SQLite'ta uyumlu integer PK'dir.
- Sahiplik ve domain FK'leri alanin basinda, `uuid` audit blogundan hemen oncedir.
- `uuid` yeni kayitta UUIDv4, legacy backfill'de deterministik UUIDv5'tir ve
  degistirilemez.
- `aktif_mi`, `silindi_mi` ve `durum` mekanik eklenmez; yalniz yasam dongusu
  gerektiriyorsa bulunur.
- Para `NUMERIC(18,2)`, doviz/altin miktari `NUMERIC(24,8)`, kur/fiyat
  `NUMERIC(24,10)` ve uygulamada `Decimal`dir.
- Kaynakta olmayan deger sifir, bos metin veya `BILINMIYOR` ile uydurulmaz.
- Sorgulanan foreign key'ler gerekceli indeks alir; PostgreSQL'in otomatik indeks
  olusturmadigi varsayilir.
- Gercek finansal veri, PII ve kaynak belge Git'e, migration'a, fixture'a veya loga
  girmez.

## 5. Dilim sirasi ve bagimliliklar

Eski belgelerdeki `PG` veya `D` numaralari farkli kapsamlar icin kullanildigindan,
ilerleme anahtari olarak asagidaki degismez kodlar kullanilir.

| Sira | Kod | Kapsam | Bagimlilik |
| --- | --- | --- | --- |
| 0 | `TEMEL` | Karar, PII, RPO/RTO, iki DB profili, yedek ve test standardi | Yok |
| 1 | `KIMLIK` | Kisi, kullanici, IdP, temporal rol/yetki, denetim | TEMEL |
| 2 | `KISI_BORCU` | Deger birimi, kisi borcu, kullandirim, odeme, degerleme | KIMLIK |
| 3 | `KURUM` | Banka, isveren, saglayici ve kurum birimi ortak katalogu | KIMLIK |
| 4 | `PERSONEL_BORDRO` | Personel, istihdam, ucret, bordro kalemi, yan hak | KIMLIK, KURUM |
| 5 | `FINANSAL_URUN` | Finansal urun, sahiplik ve maskeli referans | KIMLIK, KURUM |
| 6 | `BANKA_KART` | Banka hesabi, ek hesap, kart hesabi, kart ve urun durum goruntuleri | FINANSAL_URUN |
| 7 | `KREDI` | Kredi, versiyonlu plan, taksit bileseni, odeme ve dagitim | FINANSAL_URUN |
| 8 | `KAYNAK_ISLEM` | Kaynak dosya/isleme/kayit, ekstre/satir, kart taksiti yansimasi, islem, ayak, bilesen ve kaynak bagi | BANKA_KART, KREDI |
| 9 | `KATEGORI_MUTABAKAT` | Kategori, karsi taraf, alias, kural, aday ve karar | KAYNAK_ISLEM |
| 10 | `RAPOR_SNAPSHOT` | Bakiye/borc snapshot, view, dashboard ve tum salt-okunur raporlar | Tum domainler |
| 11 | `CLOUD_PROVA` | Bos cloud, roller, R2, tekrar ETL, golge okuma, restore | Tum yerel dilimler |
| 12 | `CUTOVER` | Freeze, final ETL, salt-okunur kabul, yazma gecisi ve izleme | CLOUD_PROVA |

`KISI_BORCU`, eski PG2 temel sema kaydindaki kisi borcu dilimi ve nihai tablo
planindaki `D5B` kapsaminin tek takip adidir. `PERSONEL_BORDRO`, nihai plandaki `D2`
kapsamidir. Eski numaralar yeni durum satirlarinda kullanilmaz.

## 6. Ana durum panosu

Son guncelleme: 2026-08-19

| Kod | Durum | Tamamlanan | Acik kabul kosulu | Siradaki is |
| --- | --- | --- | --- | --- |
| `TEMEL` | `GECTI` | Neon/Frankfurt ADR'si; sema anayasasi; ayrik SQLite/PG pilot/cloud profilleri; PII matrisi; RPO 5 dk, RTO 60 dk, PITR 30 gun; sifir maliyet onay kapisi | Gercek cloud maliyet ust siniri kaynak olusturmadan once kullanici onayi ister | Cloud kaynagi onayini bekle |
| `KIMLIK` | `GECTI` | Iki asamali bootstrap; teknik/insan ayrimi; temporal RBAC; append-only audit; Access JWT imza/issuer/audience/sure dogrulamasi; varsayilan deny endpoint matrisi; log/audit redaction | Gercek Access issuer/audience ve subject bagi yalniz staging kaynagi acilinca uygulanir | Cloud provada gercek kimligi bagla |
| `KISI_BORCU` | `GECTI` | Bes hedef tablo, sifreli yedek/restore, atomic ve idempotent gercek veri ETL'si, UUID/FK/domain/API golge okuma ve PostgreSQL restore tatbikati | Gecersiz tarihli degerleme tahmin edilmedi; yeni kanit gelirse ayri append-only kayit olacak | `KURUM` sozlugune gec |
| `KURUM` | `GECTI` | Sozluk, ORM, iki DB migration/constraint testi, atomic ve idempotent gercek ETL, UUID/kod/FK mutabakati ve PostgreSQL restore tatbikati | Kaynakta olmayan kurum birimi uretilmedi; sonraki kanit ayri idempotent genisletmedir | `PERSONEL_BORDRO` migration'ina gec |
| `PERSONEL_BORDRO` | `GECTI` | Acik Git disi kisi/isveren eslemesi; personel/istihdam/ucret/yan hak ve normalize bordro kanit semasi; idempotent gercek ETL; UUID/FK/domain mutabakati; bordro API golge okuma ve restore tatbikati | `bordro_odeme_eslesmesi` hedef canonical `islem` kimligine bagimli oldugu icin `KAYNAK_ISLEM` kapsamindadir | `FINANSAL_URUN` sozlugunu ve alt tip butunlugunu kilitle |
| `FINANSAL_URUN` | `GECTI` | Ortak urun, temporal sahiplik ve maskeli referans semasi; iki DB kontrati; atomik/idempotent gercek ETL; API golge okuma ve restore tatbikati | Alt tip ayrintilari bilerek `BEKLIYOR`; banka/kart ve kredi dilimleri kendi detay tablolarinda tamamlayacak | `BANKA_KART` dilimine gec |
| `BANKA_KART` | `GECTI` | Banka/ek hesap/kart hesabi/kart ayrimi, limit ve borc snapshot'lari; iki DB kontrati; atomik/idempotent gercek ETL; golge okuma ve restore tatbikati | Ekstre, satir ve taksit yansimasi hedef kaynak kimligine bagimli olarak `KAYNAK_ISLEM` diliminde kurulacak | `KREDI` dilimine gec |
| `KREDI` | `GECTI` | Kredi sozlesmesi, versiyonlu odeme plani, taksit bilesenleri ve append-only durum kanitlari; iki DB kontrati; atomik/idempotent gercek ETL; golge okuma ve restore tatbikati | Odeme olayi ve taksit dagitimi hedef canonical hareket kimligine bagimli olarak `KAYNAK_ISLEM` diliminde kurulacak | `KAYNAK_ISLEM` dilimine gec |
| `KAYNAK_ISLEM` | `GECTI` | Kaynak/isleme/ham kayit kimligi, cok ayakli hareket, banka-kart ekstresi, kanitli kart taksiti yansimasi ve kart odemesi; iki DB kontrati; atomik/idempotent gercek ETL; canonical katalog mutabakati ve restore tatbikati | Belirsiz kredi odeme adaylari kanitsiz tahsis edilmedi; mutabakat karari sonraki dilimdedir | `KATEGORI_MUTABAKAT` dilimine gec |
| `KATEGORI_MUTABAKAT` | `GECTI` | Kategori/karsi taraf/kural/karar semasi; 1.335 gecerli atama; kanitli kredi odeme eslemeleri; iki DB kontrati, idempotent ETL ve restore tatbikati | Uc eski kredi taksiti icin kaynak hareket kaniti bekleniyor; kanitsiz odeme uretilmedi | `RAPOR_SNAPSHOT` dilimine gec |
| `RAPOR_SNAPSHOT` | `GECTI` | Bes salt-okunur view; append-only borc/bakiye snapshot semasi; dort kaynakli borc kalemi; finans/ay/kategori/borc golge okuma sifir fark; iki DB kontrati ve restore tatbikati | Kaynakta yapilandirilmis hesap bakiyesi olmadigi icin kanitsiz bakiye snapshot'i uretilmedi | Yerel guvenlik ve cloud prova on kosullarini kapat |
| `CLOUD_PROVA` | `DIS ONAY BEKLIYOR` | Tum yerel domainler; cloud sozlesme/probe; migration/app/readonly rol provasi; yerel `akilli_kasa_app` rolu ile gercek uygulama runtime kapisi; PII ve cutover/restore runbook'u hazir | Gercek Neon/R2/Container kaynagi, maliyet ve veri yukleme onayi | Acik kullanici onayi sonrasinda staging olustur |
| `CUTOVER` | `BEKLIYOR` | Cutover sirasi belgeli | PG0-PG8/G0-G7 kapilari ve kullanici bakim penceresi onayi | En son uygulanir |

## 7. Ilk pilot: KISI_BORCU

Amac, en kucuk gercek domainle tekrar kullanilabilir aktarim standardini kanitlamaktir.
Bu pilot cloud'a veri gondermez; yerel veya gecici PostgreSQL hedefinde calisir.

### 7.1 Giris kosullari

- [x] Kaynak SQLite kaydi kanitli ve Git disinda.
- [x] Hedef kisi borcu tablolari Alembic migration zincirinde.
- [x] Para/deger birimi ve Decimal semantigi tanimli.
- [x] Salt-okunur ozet service ve API mevcut.
- [x] Mutasyon oncesi kullanilabilir sifreli yedek ve manifest alindi.
- [x] Pilot PostgreSQL veritabani yalniz test/pilot hedefi olarak dogrulandi.

### 7.2 Uygulama adimlari

- [x] Kaynak snapshot manifestini satir sayisi, schema revision ve dosya hash'leriyle
  gercek degerleri loglamadan olustur.
- [x] Teknik kullanici ve kisi kimliklerini UUID eslemesiyle aktar.
- [x] Deger birimi katalogunu idempotent seed et ve kaynak UUID'leriyle dogrula.
- [x] Borc iliskisi, kullandirim, onayli odeme ve varsa gecerli degerlemeyi aktar.
- [x] ETL'yi ikinci kez calistir; yeni satir olusmadigini kanitla.
- [x] Hata enjeksiyonundan sonra atomic rollback ve temiz tekrar calistirmayi test et.
- [x] Sayisal legacy ID tasinmadigi, hedef identity kullandigi ve sequence ayari
  gerekmedigi dogrulandi; tasinabilir kimlik UUID ile korundu.

### 7.3 Cikis kosullari

- [x] Her hedef tablo icin kaynak/hedef satir sayisi beklenen eslesmede.
- [x] Yetim foreign key ve natural-key tekrari sifir.
- [x] UUID set hash'i tekrar calistirmada ayni.
- [x] Kalan asil borc birimi ve miktari SQLite/PostgreSQL'de ayni.
- [x] Gecerli tarihli TL degerleme varsa iki veritabaninda ayni; yoksa ikisi de
  `degerleme_gerekli` donduruyor.
- [x] `/api/v1/analiz/kisi-borclari` normalize cevabi iki veritabaninda ayni.
- [x] Geri donus/yeniden kurulum tatbikati basarili.
- [x] Kanit satiri ilerleme gunlugune eklendi ve genel durum `GECTI` yapildi.

## 8. Dilim kabul kaydi sablonu

Her tamamlanan veya geri alinan dilim icin asagidaki blok ilerleme gunlugune eklenir:

```text
Tarih:
Dilim kodu:
Onceki durum -> Yeni durum:
Kapsanan migration revision(lar)i:
Kaynak snapshot/manifest kimligi:
Hedef ortam (secret icermeden):
Calistirilan testler:
Satir/UUID/FK sonucu:
Domain ve finans mutabakati:
API golge okuma sonucu:
Yedek ve geri donus noktasi:
Bilinen farklar / karantina:
Onaylayan:
Sonraki adim:
```

## 9. Ilerleme gunlugu

### 2026-08-19 - Yerel PostgreSQL uygulama runtime prova kapisi gecti

- `CLOUD_PROVA` on kosulu genisletildi: gercek FastAPI uygulamasi izole contract-test
  PostgreSQL veritabaninda dogrudan `akilli_kasa_app` uygulama rolu ile calistirilip
  dogrulandi. Bu bir baglanti ve yetki provasidir; kalici yerel sunucu henuz SQLite
  yazma kaynagini kullanir.
- `scripts/postgres_local.py serve --app-port` komutu `postgres_pilot` calisma
  profilinde uygulamayi yalniz `AKILLI_KASA_APP_DB_URL` uygulama rolu baglantisiyla
  baslatir; migration/admin URL runtime surecine hic verilmez.
- Izole contract-test PostgreSQL veritabaninda `SELECT current_user` sorgusu
  `akilli_kasa_app` rolunu dogruladi.
- Gercek uvicorn sureci uzerinden 19 kritik salt-okunur GET endpoint'i (analiz ve
  koleksiyon ekranlari) 200 dondu.
- Ayni izole contract-test veritabaninda sentetik veriyle bes yazma akisi basarili
  oldu: kategori, hesap, isyeri, plan ve islem olusturma; ardindan liste
  endpoint'leri yeni kayitlari dogruladi.
- Gecici yerel PostgreSQL prova sunucusu `127.0.0.1:8000` uzerinde saglik ve dashboard
  endpoint'lerinde 200 dondu; `pg_stat_activity` uygulama baglantisinin
  `akilli_kasa_app` rolunu kullandigini dogruladi.
- `aylik_ozet` ve `plan_durumu` servisleri SQLite'a ozel `strftime` yerine
  motor-bagimsiz `extract(year/month, ...)` kullanacak sekilde guncellendi; bu
  degisiklik ay bazli analiz ve plan sorgularinin PostgreSQL runtime'inda dogru
  calismasini sagladi.
- Tam yerel kalite kapisi 145 test gecti, 3 opsiyonel test atlandi, coverage
  %81,49; Ruff format/check ve strict mypy temizdir.
- SQLite/PostgreSQL canli API karsilastirmasinda finans ozeti, aylik nakit, kisi
  borcu ve kategori ozetleri aynidir. Hareket defteri normalize `rapor_islem_v`,
  `islem_ayagi`, `finansal_urun` ve ekstre/kart odemesi kanitlarindan uretilir;
  yil/tur/kategori filtrelerinde UUID tabanli finansal semantik esittir ve hesabi
  belirsiz satir kalmamistir.
- Finansal urun katalogu, hesap ozeti, bordro liste/detayi, guncel borc ve kurum
  bazli banka/kart/kredi gorunumu normalize PostgreSQL tablolari ve durum
  goruntulerinden uretilir. Urun aciklamalarinin ETL'de atlandigi fark edilip
  idempotent aktarimla tamamlandi. Yillik ve on iki aylik hesap/banka gorunumleri
  SQLite ile bire bir aynidir.
- Ertelenmis yan hak cuzdan dilimi ayri idempotent ETL ile pilot hedefe alindi;
  cuzdan hareketlerinin canonical islem baglari sayisal legacy ID yerine islem UUID'si
  uzerinden kuruldu. Yan haklar gelir/gider toplamlarina katilmadi. Tum dashboard
  cevabi tasinabilir kimlik ve zaman semantigiyle SQLite/PostgreSQL arasinda esittir.
- Finansal urun, bordro, banka dosyasi ve dashboard salt-okunur ekran kapilari
  tamamlandi. Kategori, hesap, isyeri, plan, islem, belge ve onay mutasyon yollari
  normalize hedefe alinmadan kalici yerel runtime veya cloud cutover yapilmaz.
- 19 Agustos 2026 kalite kapisi: `158 passed, 4 skipped`, toplam test kapsami
  `%80,22`; Ruff bicim/lint, mypy, PostgreSQL migration upgrade/downgrade ve
  migration/app/readonly rol kontrati basarili.
- Mutasyon dilimi 1: PostgreSQL pilotunda tek personel sahibiyle bagli `local-owner`
  insan aktoru kuruldu; teknik migration hesabinin interaktif kayit sahibi gibi
  kullanilmasi engellendi. Kategori ve isyeri koleksiyonlari normalize
  `kategori_tanimi`/`karsi_taraf` hedefinden okunup ayni hedefe yazilir. Izole app-rolu
  POST/GET duman testi gecer. Eski `plan_kalemi.kategori_id` baginin normalize kategori
  kimligiyle ayni olmadigi kanitlandi; plan diliminde yeni FK sozlesmesi kurulmadan bu
  kimlikler esdeger kabul edilmez.
- Mutasyon dilimi 2: `plan_kalemi`, legacy `kategori_id` alani korunarak ayri
  `kategori_tanimi_id`, UUID, olusturan/guncelleyen kullanici ve versiyon alanlariyla
  genisletildi. PostgreSQL plan yazma ve okuma akisi normalize kategori kimligini
  kullanir; ayni donem/kategori/ad tekrari servis ve kosullu unique indeksle reddedilir.
  Migration temiz SQLite ile PostgreSQL upgrade-downgrade testlerinden ve gercek
  `akilli_kasa_app` POST/GET duman testinden gecti.
- Pilot PostgreSQL custom dump ve kaynak SQLite sifreli tam yedegi migration oncesinde
  alindi; SQLite yedegi temiz dizine acilarak manifest ve butunluk kontrolu yapildi.
  Iki veritabani `e2f4a6b8c901` head'ine alindiktan sonra kisi borcu, kurum, bordro,
  finansal urun, banka/kart, kredi, kaynak/islem, kategori/mutabakat, rapor snapshot ve
  yan hak pilot verify komutlari yeniden gecti. Yetim foreign key ve finans farki
  sifirdir.
- Bu noktada ana yazma otoritesi degismedi; hesap/finansal urun ve canonical islem
  yazmalarinin normalize hedefe alinmasi siradaki dilim olarak acildi.
- Mutasyon dilimi 3: PostgreSQL `/hesaplar` GET/POST akisi normalize ortak urun ve
  `banka_hesabi` alt turunu kullanir. Yeni hesap icin etkin `BANKA` kurumu zorunludur;
  hesap sahibi `local-owner` insan kullanicisinin kisi bagi ile acik
  `finansal_urun_sahibi` satiridir. Kurumu belirsiz yapay banka hesabi uretilmez.
- PostgreSQL `/islemler` GET/POST akisi legacy hesap foreign key'lerini kullanmaz.
  Canonical islem basligi ve iki `islem_ayagi` ayni transaction'da yazilir. Banka
  varligi, kart/kredi borcu, gelir/gider/iade etkisi ve transferin iki tarafi ayak turu
  ile yonunde acikca ayrilir. API'deki gecis alan adlari geriye uyumluluk icin
  `kaynak_hesap_id/hedef_hesap_id` kalsa da PostgreSQL profilinde degerler normalize
  `finansal_urun.id` kimligidir.
- Bu dilim bir sema degisikligi gerektirmedi. Birim testleri ve temiz contract
  PostgreSQL'de migration/app/readonly rol kontrati ile gercek FastAPI hesap -> hareket
  POST/GET duman testi gecti. Kalici SQLite yazma otoritesi degismedi; siradaki dilim
  belge kabul, finansal aday ve onay mutasyonlaridir.
- Gercek cloud kaynagi olusturulmadi, cutover yapilmadi. `CLOUD_PROVA` durumu
  `DIS ONAY BEKLIYOR`, `CUTOVER` durumu `BEKLIYOR` olarak kalir.

### 2026-08-19 - KAYNAK_ISLEM gecti

- `KAYNAK_ISLEM`: `BEKLIYOR -> GECTI`; hedef yerel Docker PostgreSQL 17 pilotu ve
  Alembic `5c7eb54a7b7c` revision'idir.
- `POSTGRESQL_KAYNAK_ISLEM_SOZLUGU.md` kaynak dosya/isleme/ham kayit, canonical islem,
  ayak/bilesen, banka-kart ekstresi, kart taksiti yansimasi, kart hesabi odemesi,
  kredi odeme/dagitim ve bordro odeme eslesmesi sinirlarini kilitledi.
- Yerel SQLite mutasyonundan once sifreli tam yedek alindi; arsiv ayri dizine acildi,
  manifest ve SQLite butunlugu dogrulandi. Legacy kaynak, isleme, kayit, islem ve
  kaynak baglari deterministik UUIDv5 ile geriye donuk dolduruldu.
- Temiz SQLite ile PostgreSQL 17 upgrade-downgrade-upgrade zinciri gecti. UUID
  degismezligi ve append-only kaynak/kanit tablolari iki DB'de dogrulandi. PostgreSQL
  composite anahtardan identity anahtara geciste sequence/default acigi gercek kuru
  provada yakalanip migration icinde kalici duzeltildi.
- Gercek ETL kuru provasi kalici satir birakmadi; hata enjeksiyonu tam rollback oldu.
  Kalici aktarim 1.695 ham kaydi, 1.335 canonical islemi, 1.635 kaynak bagini ve her
  hareket icin iki ayak olmak uzere 2.670 hareket ayagini mutabik tasidi. Ikinci kosu
  sifir yeni satir uretti; yetim FK sifirdir.
- Yedi banka hesap ekstresi/725 satir ile 14 kart ekstresi/737 satir kuruldu. Yalniz
  ilk taksiti ve ekstre yansimasi gozlenen 12 kart plani, 22 taksit ve 22 yansima
  olusturuldu; gelecek veya orijinal tutar uydurulmadi. 61 kart hesabi odemesi
  canonical transfer olarak baglandi; taksitlere kanitsiz dagitilmadi.
- Dord bordro-banka odemesi ayni donem ve bire bir net tutar kanitiyla eslesti. Birden
  cok esit adayi bulunan kredi odemeleri otomatik secilmedi; karar sonraki
  `KATEGORI_MUTABAKAT` dilimine acik devredildi.
- PostgreSQL custom dump ayri restore test veritabanina acildi; UUID kapsami,
  canonical katalog, iki-ayak denklemi ve yetim FK kontrolu tekrar gecti.
- Yazma otoritesi degismedi; SQLite ana uygulamanin tek yazma kaynagidir. Cloud'a veri
  cikmadi.

### 2026-08-19 - KATEGORI_MUTABAKAT gecti

- `KATEGORI_MUTABAKAT`: `DEVAM EDIYOR -> GECTI`; `74aa0d36cdaa` migration'i ile
  kategori, karsi taraf, alias, kural, atama, mutabakat karari ve kredi odeme esleme
  kuyrugu kuruldu.
- Gercek ETL 74 kategoriyi ve 1.335 hareket atamasini tasidi; 43 mevcut metin kurali
  versiyonlu katalog oldu. Kaynakta bulunmayan isyeri/alias/mutabakat satiri
  uydurulmadi.
- Sekiz odenmis kredi taksidinden ayni banka+tarih+tutar kanitiyla tekillestirilen besi
  odeme olayi/dagitimi oldu; uc kayit acik `KANIT_BEKLIYOR` gorevi olarak korundu.
- Dry-run, hata enjeksiyonu, ikinci sifir-yazim, SQLite/PostgreSQL constraint testleri,
  sifreli SQLite restore ve PostgreSQL dump/restore mutabakati basarili oldu.
- `POSTGRESQL_KATEGORI_MUTABAKAT_SOZLUGU.md` dilim otoritesidir. Sonraki domain
  `RAPOR_SNAPSHOT`tir.

### 2026-08-19 - RAPOR_SNAPSHOT gecti

- `RAPOR_SNAPSHOT`: `DEVAM EDIYOR -> GECTI`; `b560477d4835` migration'i ile dort
  append-only snapshot tablosu ve bes salt-okunur rapor view'i kuruldu.
- Dord aktif kaynakli borc kalemi tek kesitte ve uc kaynak dosya bagiyla tasindi.
  Header toplami kalem toplamina esit; kredi plani, gelecek taksit, kart harcamasi ve
  odeme ikinci kez borca eklenmedi.
- 2026 finans, aylik nakit, gider/gelir kategori dagilimi ve borc ozetleri
  SQLite/PostgreSQL golge okumada bire bir aynidir. Kaynakta yapilandirilmis hesap
  bakiyesi olmadigi icin bakiye satiri uydurulmadi.
- Dry-run, hata enjeksiyonu, ikinci sifir-yazim, iki DB constraint testi, sifreli
  SQLite restore ve PostgreSQL dump/restore mutabakati basarilidir.
- `POSTGRESQL_RAPOR_SNAPSHOT_SOZLUGU.md` dilim otoritesidir. Tum yerel finans domain
  dilimleri tamamlandi; sonraki is guvenlik/operasyon kabul kapilari ve cloud prova
  on kosullaridir.

### 2026-08-19 - Yerel guvenlik ve cloud on kosullari gecti

- `TEMEL`: `HAZIRLIK -> GECTI`; PII/saklama matrisi, RPO 5 dakika, RTO 60 dakika,
  PITR 30 gun, haftalik 12 sifreli geri donus noktasi ve gercek cloud maliyeti icin
  sifir harcama/onay kapisi kesinlesti.
- `KIMLIK`: `DEVAM EDIYOR -> GECTI`; `c6d9e2f4a781` ile IdP rebind tarihcesi, etkin
  subject tekilligi, temporal aralik cakisma ve fiziksel silme korumalari;
  `d8a4f6c2b913` ile rol-yetki katalogu ve sistem rolu degismezligi eklendi.
  Access JWT imza/issuer/audience/sure dogrulamasi ve tum API endpoint'leri icin
  varsayilan deny yetki matrisi testlidir.
- Yerel PostgreSQL pilot profili gercek cloud profilinden ayrildi. Migration/app/
  readonly rollerinin DDL/DML ve append-only grant kontrati PostgreSQL 17'de gecti.
- Deterministik RBAC katalogunda sistem yoneticisi 15, finans yoneticisi 11,
  goruntuleyici 4 yetkiye sahiptir. Cloud sahip kimligi araci ilk kosuda auditli bag,
  ikinci kosuda sifir yeni satir uretir.
- Secret/tam IBAN log redaction'i ve audit JSON alan/boyut allowlist'i testlidir.
  Kaynak SQLite migration oncesi sifreli yedeklendi ve temiz hedefe restore edildi.
- Dokuz PostgreSQL domain pilotunun tamami yeni head'de yeniden dogrulandi; yetim FK
  sifir, golge okuma ve mutabakatlar aynidir.
- Final custom dump ayri PostgreSQL restore veritabanina yuklendi ve dokuz domain
  verify restore kopyasinda da gecti. 143 testten 141.i gecti, iki cloud-opsiyonel test
  atlandi; coverage %81,51, dependency audit temizdir.
- `CLOUD_PROVA`: gercek cloud mutasyonu disinda yerel olarak hazirdir. Neon/R2/
  Container yaratma, maliyet ve gercek veri yukleme acik kullanici onayi bekler.

### 2026-08-18 - Baslangic standardi

- `TEMEL`: `HAZIRLIK`. Saglayici, mimari, sema ve iki DB uyumlulugu hazir; operasyon
  kararlari tamamlanmadigi icin `GECTI` degil.
- `KIMLIK`: `DEVAM EDIYOR`. D1 fiziksel sema ve sentetik iki DB testleri mevcut;
  guvenlik ve pilot manifest kabul kosullari acik.
- `KISI_BORCU`: `DEVAM EDIYOR`. Sema ve uygulama okuma yolu hazir, gercek kayit yerel
  SQLite'ta; PostgreSQL pilot ETL ve golge okuma henuz yapilmadi.
- Yerel PostgreSQL 17 Compose ortami ayri pilot/test veritabanlari ve `0600` izinli Git
  disi env ile baslatildi. SSH tunelinin kullandigi porta dokunulmadan pilot bos porta
  tasindi. Container saglikli, pilot sema `f19b2d4c6e80` head revision'inda ve 33 public
  tablo mevcut; PostgreSQL sema ile migration kontrat testleri `2 passed` sonucuyla
  gecti. Bu altyapi kanitidir; gercek kisi borcu ETL'si henuz yapilmadi.
- Diger domainler: `BEKLIYOR`. Legacy uygulamanin calismasi hedef PostgreSQL diliminin
  gectigi anlamina gelmez.
- Cloud'a gercek finans verisi tasinmadi; SQLite halen tek yazma otoritesidir.

### 2026-08-18 - KISI_BORCU gecti

- Dilim: `KISI_BORCU`, `DEVAM EDIYOR -> GECTI`.
- Hedef: Yerel Docker PostgreSQL 17 pilotu; Alembic `f19b2d4c6e80`.
- Guvenlik: Mutasyon oncesi AES-256-CBC/PBKDF2 sifreli yerel yedek alindi, restore ve
  manifest butunlugu ayri gecici dizinde dogrulandi. Secret ve manifestler Git disinda.
- ETL: Dry-run kalici satir birakmadi. Hata enjeksiyonu tam transaction rollback'i
  uretti. Ilk gercek aktarim tamamlandi; ikinci aktarim sifir yeni domain satiri uretti.
- Yapisal kabul: Kaynak/hedef sayilari ve UUID set hash'leri ayni, yetim FK sifir.
- Domain kabul: Asil birim bakiyesi ve `degerleme_gerekli` sonucu ayni. Gecersiz tarihli
  degerleme tahmin edilmedi ve tasinmadi.
- Golge okuma: Service sonucu ve `/api/v1/analiz/kisi-borclari` REST cevabi iki
  veritabaninda ayni.
- Geri donus: PostgreSQL custom dump ayri restore test veritabanina acildi; ilgili UUID
  setleri ayni bulundu ve gecici restore hedefi kaldirildi.
- Yazma otoritesi: Degismedi; SQLite ana uygulama icin tek yazma otoritesidir.
- Sonraki adim: Personel diliminin ortak bagimliligi olan `KURUM` katalogunu gecir.

### 2026-08-18 - KURUM gecti ve PERSONEL_BORDRO sozlugu kilitlendi

- Bagimlilik sirasi duzeltildi: ortak `KURUM`, `PERSONEL_BORDRO` ve
  `FINANSAL_URUN` dilimlerinden once gelir; eski `KURUM_URUN` birlesik adimi kaldirildi.
- `POSTGRESQL_KURUM_SOZLUGU.md` kurum/birim kolon, constraint, indeks, yasam dongusu,
  legacy esleme ve kabul kosullarini kilitledi.
- `POSTGRESQL_PERSONEL_BORDRO_SOZLUGU.md` personel, istihdam, ucret sozlesmesi,
  bildirim, revizyonlu bordro, tipli kalem, yan hak ve banka odeme mutabakatini
  tanimladi. Legacy JSON ust seviye kopyalari ikinci finansal kalem uretmez.
- `a8c2d91e4f70` migration'i kurum ve kurum birimi tablolarini yerel SQLite ve
  PostgreSQL'e ekledi. Upgrade-downgrade-upgrade, UUID degismezligi ve farkli kuruma
  ait ust birim reddi iki veritabaninda gecti.
- Pilot PostgreSQL sema ve veri mutasyonlarindan once ayri local custom dump'lar
  alindi. Sema genisletmesi mevcut kisi borcu satir sayilarini ve UUID set hash'lerini
  degistirmedi.
- Kurum ETL'si yalniz legacy yapisal isveren, banka ve yan hak saglayici alanlarini
  okur; hesap adindan kurum tahmin etmez. Dry-run kalici satir birakmadi, hata
  enjeksiyonu tum transaction'i geri aldi. Ilk temiz aktarim hedef katalogu doldurdu,
  ikinci aktarim sifir yeni satir uretti; UUID, kod, tur ve yetim FK mutabakati gecti.
- Ilk denemede buyuk/kucuk harf farkli esit gorunen adlarin deterministik secim kusuru
  yakalandi. Baska kayda baglanmamis pilot satirlari kapsami dogrulanarak geri alindi;
  tam siralama anahtariyla tekrar aktarildi. Geri alinan satirlar ETL oncesi custom
  dump'tan kurtarilabilir.
- ETL sonrasi PostgreSQL custom dump ayri restore test veritabanina acildi; kurum
  satir sayisi ile UUID ve kod set hash'leri pilotla ayni bulundu. Gecici hedef
  kaldirildi.
- `KURUM`: `DEVAM EDIYOR -> GECTI`. Kaynakta kanitli birim olmadigi icin
  `kurum_birimi` satiri uydurulmadi.
- Yazma otoritesi degismedi; SQLite ana uygulamanin tek yazma kaynagidir.

### 2026-08-18 - PERSONEL_BORDRO cekirdek semasi kuruldu

- `c4d7e2a9b610` migration'i `personel`, `istihdam`, `ucret_sozlesmesi` ve
  `yan_hak_tanimi` tablolarini hedef kolon sirasiyla ekledi.
- UUID degismezligi, isveren-birim butunlugu, istihdam ve gecerlilik araligi
  cakismalari ile ucret revizyonunun ayni istihdama ait olmasi SQLite ve gecici
  PostgreSQL 17 kontrat testlerinde dogrulandi.
- Pilot mutasyonu oncesi Git disi PostgreSQL custom dump alindi. Migration sonrasi
  dort yeni tablo bostur; mevcut kurum ve kisi borcu satir sayilari ile UUID set
  hash'leri degismedi.
- Legacy `bordro` ve `ucret_bildirimi` adlari halen calisan SQLite modeline ait oldugu
  icin erken yeniden adlandirma yapilmadi. Normalize hedef tablolar kalici
  `bordro_kaydi` ve `ucret_bildirimi_kaniti` adlariyla yan yana kurulur; atomik kesimde
  yeniden adlandirma gerekmez.
- Gercek kaynakta birden cok kisi olmasina karsin bordronun sahibiyle acik kullanici
  bagi yoktur. Kisi sahipligi tahmin edilmedi; gercek ETL oncesinde yerel, Git disi
  acik esleme karari zorunludur.
- Yazma otoritesi degismedi; SQLite ana uygulamanin tek yazma kaynagidir.

### 2026-08-18 - PERSONEL_BORDRO normalize kanit semasi kuruldu

- Legacy `bordro` ve `ucret_bildirimi` tablolarinin calismasi korunarak hedef tablolar
  kalici `bordro_kaydi` ve `ucret_bildirimi_kaniti` adlariyla ayrildi.
- `d5e8f3b0c721` migration'i bordro ust kaydi, tipli kalem, yan hak tahakkuku, ucret
  bildirimi kaniti ve ayri karar/eslesme tablosunu SQLite ile PostgreSQL'e ekledi.
- Donemin ay basi olmasi, tek onayli revizyon, kalem deger XOR'u, UUID degismezligi,
  append-only kanit ve istihdamla uyumlu eslesme kurallari iki DB kontratinda gecti.
- Canonical hedef `islem` kimligi henuz kurulmadigi icin `bordro_odeme_eslesmesi`
  legacy `islem.id` degerine baglanmadi; `KAYNAK_ISLEM` dilimine ertelendi.
- Pilot mutation oncesi Git disi, okunabilirligi dogrulanmis custom dump alindi. Bes
  yeni tablo bos; mevcut kurum, kisi borcu ve personel satir/UUID ozetleri degismedi.
- Gercek bordro ETL'si yapilmadi. Siradaki kabul kapisi, bordro sahibini acik ve Git
  disi kisi UUID eslemesiyle belirleyip dry-run yapmaktir.
- SQLite ana uygulamanin tek yazma kaynagi olmaya devam eder.

### 2026-08-18 - PERSONEL_BORDRO gecti

- `PERSONEL_BORDRO`: `DEVAM EDIYOR -> GECTI`; hedef yerel Docker PostgreSQL 17
  pilotu ve Alembic `d5e8f3b0c721` revision'idir.
- Bordro sahibinin kisi UUID'si ile isveren kurum UUID'si kullanici onayi ve mevcut
  kanitli kisi-borcu rolu uzerinden Git disi, `0600` izinli acik esleme manifestine
  kaydedildi. Ad veya serbest metin ETL natural key'i yapilmadi.
- Yedi aylik bordro ile iki ucret bildiriminin dokuz kaynak belgesi yerel kasada
  SHA-256 ile eksiksiz bulundu. Kaynakta olmayan personel kodu, unvan, gercek ise giris
  tarihi veya kurum birimi uydurulmadi; istihdam baslangici yalniz bilinen ilk bordro
  donemi olarak aciklandi.
- Eski parserin ust uyumluluk yemek alaninda mekanik sifir biraktigi donemler tespit
  edildi. Grup icindeki kaynakli kalem korundu, sifir ikinci finansal deger sayilmadi;
  sifirdan farkli celiski halen karantina nedenidir.
- Dry-run kalici satir birakmadi. Hata enjeksiyonu personel/istihdam transaction'ini
  tamamen geri aldi. Ilk aktarim tamamlandi; ikinci aktarim sifir yeni satir uretti ve
  bagimsiz verify kosusu gecti.
- Personel, istihdam, ucret sozlesmesi, yan hak tanimi, bordro kaydi, tipli kalem,
  bordro yan hak tahakkuku ve ucret bildirimi kanit/eslesmelerinin beklenen satir
  sayilari, UUID set hash'leri ve foreign key'leri dogrulandi. Bilinmeyen kalem ve yetim
  FK sifirdir; bordro aktarimi canonical `islem` sayisini degistirmedi.
- Legacy bordro servisi ile normalize PostgreSQL bordro liste/detay cevabi yil bazinda
  bire bir aynidir. `/api/v1/analiz/bordrolar` ayri salt-okunur endpoint olarak eklendi;
  Dashboard ayni ozet servisini kullanmaya devam eder.
- Mutasyon oncesi ve sonrasi Git disi PostgreSQL custom dump alindi. Sonraki dump ayri
  restore veritabanina acildi, ayni personel/bordro verify ve API mutabakati tekrar
  gecti; gecici restore hedefi kaldirildi.
- `bordro_odeme_eslesmesi` bu dilimin eksigi degildir: hedef cok ayakli canonical
  `islem` kimligi kurulmadan legacy `islem.id` degerine gecici bag verilmeyecek ve
  `KAYNAK_ISLEM` diliminde eklenecektir.
- Cloud'a veri cikmadi ve uygulamanin yazma otoritesi degismedi; SQLite tek yazma
  kaynagidir. Sonraki bagimli domain `FINANSAL_URUN`dur.

### 2026-08-18 - FINANSAL_URUN gecti

- `FINANSAL_URUN`: `BEKLIYOR -> GECTI`; hedef yerel Docker PostgreSQL 17 pilotu ve
  Alembic `2ad38a7b42e4` revision'idir.
- Ortak urun, temporal sahiplik ve maskeli referans tablolari iki veritabaninda ayni
  constraint, indeks ve UUID/append-only korumalarina sahiptir. Alt tur satiri varmis
  gibi gosterilmez; 10 urun `detay_durumu = BEKLIYOR` durumunda, sonraki `BANKA_KART`
  ve `KREDI` dilimleri icin olculebilir girdi olarak aktarildi.
- Git disi esleme manifesti kisi UUID'sini ve her legacy hesap icin kanitli banka
  UUID'sini tutar. Uc gecis hesabi urun olmadi. Tam IBAN, kart veya hesap numarasi
  tasinmadi; yalniz dort haneli maskeli referans kaniti saklandi.
- Dry-run kalici satir birakmadi; hata enjeksiyonu transaction'i tamamen geri aldi.
  Ilk aktarim 10 urunu sahiplik ve referanslariyla olusturdu, ikinci kosu sifir yeni
  satir uretti. Yetim FK ve tam referans sizintisi sifir; canonical hareket farki
  sifirdir.
- `/api/v1/analiz/finansal-urunler` ile PostgreSQL hedef katalog sorgusunun normalize
  cevap, siralama, durum, tur ve para birimi bire bir aynidir.
- Custom dump ayri PostgreSQL restore veritabanina acildi; ayni verify ve golge okuma
  tekrar gecti, gecici hedef kaldirildi. Cloud'a veri cikmadi ve SQLite tek uygulama
  yazma otoritesidir. Sonraki domain `BANKA_KART`tir.

### 2026-08-18 - BANKA_KART cekirdegi gecti

- `BANKA_KART`: `BEKLIYOR -> GECTI`; hedef yerel Docker PostgreSQL 17 pilotu ve
  Alembic `c1a0b95abf10` revision'idir.
- Banka hesabi, ek hesap, kart hesabi ve fiziksel kart farkli alt tip tablolarina
  ayrildi. Kart limiti ve ek hesap borcu canonical hareket degil, kaynak zamanli ve
  append-only durum goruntusudur. UUID degismezligi ve urun-alt tur uyumu iki DB'de
  tetikleyiciyle korunur.
- Gercek aktarimda uc banka hesabi, bes kart hesabi/kart ve bes kart limit goruntusu
  ile bir ek hesap/borc goruntusu olustu. Uc eski yonlendirme/placeholder hesabi ortak
  urun ve alt tip kapsamindan cikarildi; FINANSAL_URUN sayisi 13'ten dogru deger olan
  10'a duzeltildi.
- Dry-run kalici satir birakmadi. Hata enjeksiyonu transaction'i geri aldi, ikinci
  gercek kosu sifir yeni satir uretti. Yetim FK ve canonical hareket farki sifir;
  maskeli banka/kart katalogu golge okumada bire birdir.
- Custom dump ayri PostgreSQL restore veritabanina acildi; ayni verify tekrar gecti ve
  gecici hedef kaldirildi. Cloud'a veri cikmadi; SQLite tek uygulama yazma otoritesidir.
- Ekstre, ekstre satiri ve kart taksiti yansimasi hedef `kaynak_dosya/kaynak_kayit`
  UUID'lerine bagimlidir. Legacy sayisal ID'lere gecici FK uretilmedi; bu tablolar
  kaynak kimligi ve cok ayakli hareketle ayni transaction sinirini kuracak
  `KAYNAK_ISLEM` dilimine tasindi. Sonraki domain `KREDI`dir.

### 2026-08-19 - KREDI cekirdegi gecti

- `KREDI`: `BEKLIYOR -> GECTI`; hedef yerel Docker PostgreSQL 17 pilotu ve Alembic
  `c1a3b9963d25` revision'idir.
- Kredi sozlesmesi, kaynak kanitli ve revizyonlu odeme plani, plan taksiti, taksit
  bileseni ile append-only durum goruntusu ayri tablolardir. Tek gecerli plan, UUID
  degismezligi, urun-alt tur uyumu ve durum kanitinin degismezligi iki DB'de korunur.
- Gercek iki kredi ve 35 plan taksiti tasindi. Kaynakta toplamdan cikarilan finansman
  maliyeti acik `CIKAR` etkili bilesen olarak saklandi; tutarlar uydurulmadi veya
  sessizce yeniden siniflandirilmadi. Dört kaynak zamanli durum kaniti olustu.
- Dry-run kalici satir birakmadi. Hata enjeksiyonu transaction'i geri aldi, tekrar
  kosusu sifir yeni satir uretti. Yetim FK ve canonical hareket farki sifir; kredi
  katalogu golge okumada bire birdir.
- Custom dump ayri PostgreSQL restore veritabanina acildi; ayni verify tekrar gecti ve
  gecici hedef kaldirildi. Cloud'a veri cikmadi; SQLite tek uygulama yazma otoritesidir.
- Legacy odeme tarihleri canonical hesap hareketi ve kaynak kaydi ile kanitli bag
  kurulmadan taksitlere atanmayacak. Kredi odeme olayi/dagitimi `KAYNAK_ISLEM` diliminde
  ayni transaction sinirinda kurulacaktir. Sonraki domain `KAYNAK_ISLEM`dir.

### 2026-08-19 - YEREL_RUNTIME PostgreSQL'e gecti

- Eski, prova verileri bulunan `akilli_kasa_pilot` geri donus icin korundu. Bos
  `akilli_kasa_runtime_pilot` ayri olusturuldu ve Alembic `e2f4a6b8c901` head'ine
  getirildi.
- KISI_BORCU, KURUM, PERSONEL_BORDRO, FINANSAL_URUN, BANKA_KART, KREDI,
  KAYNAK_ISLEM, KATEGORI_MUTABAKAT, YAN_HAK, RAPOR_SNAPSHOT ve PLAN dilimleri sirali
  uygulandi. Ikinci uygulama sifir yeni satir uretti; on bir bagimsiz verify kosusu
  gecti.
- Hedefte 1.695 ham kayit, 1.335 canonical islem, 2.670 islem ayagi, 74 kategori,
  1.335 kategori atamasi, 36 plan, 100 yan hak hareketi ve tek guncel borc snapshot'i
  vardir. Yetim foreign key sifirdir.
- Temiz prova, uc kaynak kanitinin bordro/kredi ETL'si tarafindan hash ile daha once
  olusturulmasinda UUID cakismasi yakaladi. Kaniti hangi domain once olusturursa
  olustursun kaynak `KaynakDosya.uuid` degerini koruyan duzeltme ve uc regresyon testi
  eklendi. Temiz tekrar aktarimindan sonra kaynak kanit UUID kapsami gecti.
- Plan ETL'si kaynak UUID'sini ve legacy kategori -> normalize kategori bagini korur.
  Tum 36 plan tasindi; Agustos 2026 API'sindeki uc plan SQLite/PostgreSQL golge okumada
  bire birdir.
- Ayri contract veritabaninda PostgreSQL 17 migration upgrade/downgrade ve migration/
  app/readonly rol kontrati gecti. Gercek uvicorn surecinde 20 okuma ve 11 yazma
  route'unun tamami `akilli_kasa_app` rolu ile calisti. Yazma kaniti katalog, hesap,
  plan, canonical islem, belge kabul/dizin tarama, tekil/toplu aday onayi ile mutabakat
  onay/red akisini kapsar. Tam kalite kapisi 191 basarili, dort kosullu atlanan test ve
  `%80,90` kapsamdir.
- Kalici macOS LaunchAgent dogrudan uvicorn yerine `scripts/postgres_local.py serve`
  kullanir. Runtime sureci yalniz `akilli_kasa_app` URL'sini alir; migration/admin ve
  readonly secret'lari ortamdan cikarilir. `pg_stat_activity` hedef veritabaninda bir
  app baglantisi ve sifir yuksek yetkili runtime baglantisi gostermistir. Serve komutu
  `exec` ile uvicorn surecine donusur; LaunchAgent stop testinde port temiz birakildi.
  PostgreSQL container yeniden baslatma tatbikatindan sonra uygulama eski havuz
  baglantisini atip finans ozetini yeniden 200 dondurdu.
- On iki kritik yerel endpoint 200 dondu. Tunnel calisir ve dis adres Cloudflare Access
  girisine 302 ile yonlenir. Gecici 8001/8002 prova sunuculari kapatildi.
- Kesim oncesi kaynak SQLite sifreli yedegi korunmustur. Kesim hedefinin 0600 izinli,
  okunabilirligi dogrulanmis custom dump'i
  `veriler/yedekler/postgresql-runtime-cutover-20260819.dump` yolundadir. Eski SQLite,
  eski PostgreSQL pilot ve bu dump geri donus kaynaklaridir. Dump ayri
  `akilli_kasa_runtime_restore_pilot` veritabanina geri yuklendi; on bir domain verify
  kosusu yeniden gectikten sonra gecici restore veritabani ve env kopyasi kaldirildi.
- Yerel uygulama yazma otoritesi PostgreSQL'dir. Bu yerel kesim cloud cutover degildir;
  Neon/R2/Container kaynagi ve gercek cloud veri aktarimi halen acik onay kapisindadir.
- App rolu artik tum tablolara genel INSERT/UPDATE/DELETE alamaz. API'nin gercek yazma
  yuzeyindeki 16 tablo icin INSERT, yalniz `kaynak_dosya` ve `kaynak_isleme` icin UPDATE
  ve gerekli identity dizileri verilir; DELETE verilmez. `kisi`, `kullanici`, `rol`,
  `yetki`, `rol_yetki` ve `kullanici_rol` yazmalari kontrat seviyesinde reddedilir.
  Fixture kimligi ve mutabakat adaylari izole test yonetici baglantisiyla hazirlanir;
  uvicorn alt surecinden admin, migration, readonly ve test URL'leri temizlenir. Bu
  dar yetkiyle 20 okuma ve 11 yazma route'u yeniden gecti; ayni rol kontrati canli
  yerel veritabanina uygulanip saglik/ozet okumasi dogrulandi.

## 10. Raporlama kurali

Her calisma sonunda `AKTIF_GOREV.md` yalniz o anki ozet durumu ve bu belgeye referansi
tutar. Ayrintili checkbox ve gecmis bu dosyada kalir. Kullaniciya verilen durum raporu
su dort bilgiyi her zaman ayri soyler:

1. Sema hazir mi?
2. Gercek veri aktarildi mi?
3. Iki veritabani mutabakati gecti mi?
4. Uygulamanin yazma otoritesi degisti mi?

Bu ayrim yapilmadan "PostgreSQL'e gecildi" veya "tamamlandi" denmez.
