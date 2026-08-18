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
| 3 | `PERSONEL_BORDRO` | Personel, istihdam, ucret, bordro kalemi, yan hak | KIMLIK |
| 4 | `KURUM_URUN` | Kurum, sube, finansal urun, sahiplik, maskeli referans | KIMLIK |
| 5 | `BANKA_KART` | Banka hesabi, ek hesap, kart hesabi, kart, ekstre, taksit yansimasi | KURUM_URUN |
| 6 | `KREDI` | Kredi, versiyonlu plan, taksit bileseni, odeme ve dagitim | KURUM_URUN |
| 7 | `KAYNAK_ISLEM` | Kaynak dosya/isleme/kayit, islem, ayak, bilesen ve kaynak bagi | BANKA_KART, KREDI |
| 8 | `KATEGORI_MUTABAKAT` | Kategori, karsi taraf, alias, kural, aday ve karar | KAYNAK_ISLEM |
| 9 | `RAPOR_SNAPSHOT` | Bakiye/borc snapshot, view, dashboard ve tum salt-okunur raporlar | Tum domainler |
| 10 | `CLOUD_PROVA` | Bos cloud, roller, R2, tekrar ETL, golge okuma, restore | Tum yerel dilimler |
| 11 | `CUTOVER` | Freeze, final ETL, salt-okunur kabul, yazma gecisi ve izleme | CLOUD_PROVA |

`KISI_BORCU`, eski PG2 temel sema kaydindaki kisi borcu dilimi ve nihai tablo
planindaki `D5B` kapsaminin tek takip adidir. `PERSONEL_BORDRO`, nihai plandaki `D2`
kapsamidir. Eski numaralar yeni durum satirlarinda kullanilmaz.

## 6. Ana durum panosu

Son guncelleme: 2026-08-18

| Kod | Durum | Tamamlanan | Acik kabul kosulu | Siradaki is |
| --- | --- | --- | --- | --- |
| `TEMEL` | `HAZIRLIK` | Neon/Frankfurt ve baglanti ADR'si; sema anayasasi; SQLite/PostgreSQL profil; Git disi secret ureten yerel Docker PostgreSQL 17 tanimi | PII matrisi, RPO, RTO, yedek saklama ve maliyet siniri karari | Yerel Docker'i kullanici oturumunda baslat ve operasyon karar kaydini tamamla |
| `KIMLIK` | `DEVAM EDIYOR` | Hedef tablolar, iki asamali teknik kullanici bootstrap'i, UUID ve append-only korumalari; iki DB migration testi | Gercek veri pilotu icin bootstrap manifesti, endpoint yetki matrisi ve Access JWT kontrati | Pilot ETL manifestini hazirla |
| `KISI_BORCU` | `DEVAM EDIYOR` | Bes hedef tablo, ozet service/API, SQLite ve gecici PostgreSQL sema testleri; yerel kaynak kaydi | Yerel PostgreSQL'e idempotent gercek veri pilotu, gecerli tarihli degerleme ve iki DB golge okuma | Ilk pilot aktarimi yap |
| `PERSONEL_BORDRO` | `BEKLIYOR` | Mevcut parser ve legacy bordro ozeti var | Normalize tablo kartlari ve JSON-kalem eslemesi | Tablo sozlugunu yaz |
| `KURUM_URUN` | `BEKLIYOR` | Hedef domain sozlugu taslagi var | Alt tip butunlugu, sahiplik temporal kurali ve indeks matrisi | Tablo sozlugunu kilitle |
| `BANKA_KART` | `BEKLIYOR` | Legacy hesap/kart/ekstre verisi ve parser'lar var | Kart hesabi-kart ayrimi, ekstre ve taksit yansimasi migration'i | KURUM_URUN sonrasinda basla |
| `KREDI` | `BEKLIYOR` | Legacy kredi/taksit modeli ve kaynaklar var | Versiyonlu plan, odeme olayi/dagitimi ve erken kapama kurallari | KURUM_URUN sonrasinda basla |
| `KAYNAK_ISLEM` | `BEKLIYOR` | Legacy kaynak ve canonical islem zinciri calisiyor | Cok ayakli islem modeli ve idempotent kaynak eslemesi | Urun/kredi dilimleri sonrasinda basla |
| `KATEGORI_MUTABAKAT` | `BEKLIYOR` | Legacy kategori, kural ve mutabakat servisleri calisiyor | Hedef tablo kartlari ve alias/karsi taraf ayrimi | KAYNAK_ISLEM sonrasinda basla |
| `RAPOR_SNAPSHOT` | `BEKLIYOR` | Mevcut Dashboard/API SQLite'ta calisiyor | Tum domainlerden sifir farkli view ve API parity | Domain gecisleri sonrasinda basla |
| `CLOUD_PROVA` | `BEKLIYOR` | Saglayici ve hedef mimari secili | Yerel dilimler, gercek cloud kaynagi onayi, roller, restore tatbikati | Kullanici onayi sonrasinda basla |
| `CUTOVER` | `BEKLIYOR` | Cutover sirasi belgeli | PG0-PG8/G0-G7 kapilari ve kullanici bakim penceresi onayi | En son uygulanir |

## 7. Ilk pilot: KISI_BORCU

Amac, en kucuk gercek domainle tekrar kullanilabilir aktarim standardini kanitlamaktir.
Bu pilot cloud'a veri gondermez; yerel veya gecici PostgreSQL hedefinde calisir.

### 7.1 Giris kosullari

- [x] Kaynak SQLite kaydi kanitli ve Git disinda.
- [x] Hedef kisi borcu tablolari Alembic migration zincirinde.
- [x] Para/deger birimi ve Decimal semantigi tanimli.
- [x] Salt-okunur ozet service ve API mevcut.
- [ ] Mutasyon oncesi kullanilabilir sifreli yedek ve manifest alindi.
- [x] Pilot PostgreSQL veritabani yalniz test/pilot hedefi olarak dogrulandi.

### 7.2 Uygulama adimlari

- [ ] Kaynak snapshot manifestini satir sayisi, schema revision ve dosya hash'leriyle
  gercek degerleri loglamadan olustur.
- [ ] Teknik kullanici ve kisi kimliklerini deterministik UUID eslemesiyle aktar.
- [ ] Deger birimi katalogunu idempotent seed et.
- [ ] Borc iliskisi, kullandirim, onayli odeme ve varsa gecerli degerlemeyi aktar.
- [ ] ETL'yi ikinci kez calistir; yeni satir olusmadigini kanitla.
- [ ] Hata enjeksiyonundan sonra checkpoint'ten devam etmeyi test et.
- [ ] PostgreSQL identity sequence'lerini hedef max `id` sonrasina ayarla.

### 7.3 Cikis kosullari

- [ ] Her hedef tablo icin kaynak/hedef satir sayisi beklenen eslesmede.
- [ ] Yetim foreign key ve natural-key tekrari sifir.
- [ ] UUID set hash'i tekrar calistirmada ayni.
- [ ] Kalan asil borc birimi ve miktari SQLite/PostgreSQL'de ayni.
- [ ] Gecerli tarihli TL degerleme varsa iki veritabaninda ayni; yoksa ikisi de
  `degerleme_gerekli` donduruyor.
- [ ] `/api/v1/analiz/kisi-borclari` normalize cevabi iki veritabaninda ayni.
- [ ] Geri donus/yeniden kurulum tatbikati basarili.
- [ ] Kanit satiri ilerleme gunlugune eklendi ve genel durum `GECTI` yapildi.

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

## 10. Raporlama kurali

Her calisma sonunda `AKTIF_GOREV.md` yalniz o anki ozet durumu ve bu belgeye referansi
tutar. Ayrintili checkbox ve gecmis bu dosyada kalir. Kullaniciya verilen durum raporu
su dort bilgiyi her zaman ayri soyler:

1. Sema hazir mi?
2. Gercek veri aktarildi mi?
3. Iki veritabani mutabakati gecti mi?
4. Uygulamanin yazma otoritesi degisti mi?

Bu ayrim yapilmadan "PostgreSQL'e gecildi" veya "tamamlandi" denmez.
