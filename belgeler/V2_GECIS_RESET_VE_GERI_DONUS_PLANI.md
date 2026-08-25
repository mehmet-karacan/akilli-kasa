# V2 Gecis, Reset ve Geri Donus Plani

**Durum:** FAZ A — BAGLAYICI
**Otorite:** [V2_MIMARI_KARARLARI.md](V2_MIMARI_KARARLARI.md) > bu belge.
**Kanit:** [V2_MIMARI_INCELEME_KANITLARI.md](V2_MIMARI_INCELEME_KANITLARI.md)

Bu belge, temiz PostgreSQL V2 rebaseline'inin (K-01) guvenli bicimde nasil
uygulanacagini tanimlar.

> **Faz A'da hicbir asama calistirilmamistir.** Bu belge plandir; uretim
> veritabaninda `DELETE`, `TRUNCATE`, `DROP`, reset veya migration
> calistirilmamistir.

---

## 1. Temel guvenlik ilkesi

```text
G11 DISINDA HICBIR ASAMA ESKI VERITABANINI SILMEZ.
```

Eski SQLite ve PostgreSQL veritabanlari, V2 kullanici tarafindan kabul
edilene kadar **salt okunur geri donus kaynagidir**. Hicbir asamada
dogrudan production `DELETE` yapilmaz.

### 1.1 Destructive komut korumasi

Yikici olabilecek her script, acik bir onay token'i olmadan calismaz:

```text
AKILLI_KASA_DESTRUCTIVE_CONFIRM=V2_ESKI_VERIYI_SIL_YYYYMMDD
```

**Kurallar.**

- Token degeri koda veya belgeye **hard-code edilmez**; yukaridaki ornek
  yalnizca bicimi gosterir.
- Token'in tarih kismi **calistirildigi gunle** eslesmelidir; eski token
  yeniden kullanilamaz.
- Token yalnizca G11 icin gecerlidir. G0-G10 arasindaki hicbir script
  bu token'i kabul etmez; kabul etseler bile silecek bir seyleri yoktur.
- Token dogrulamasi basarisizsa script **cikis kodu 1** ile durur ve
  hicbir yazma yapmaz.
- Her destructive calistirma `denetim_olayi` uretir.

### 1.2 Ayri veritabani/sema

```text
Eski (salt okunur)  : akilli_kasa        (mevcut PostgreSQL DB) + SQLite dosyalari
Yeni                : akilli_kasa_v2     (ayri DB)
```

Ayri **veritabani** tercih edilir, ayri sema degil. Gerekce: ayri sema,
yanlislikla `search_path` uzerinden legacy tabloya yazma riskini birakir;
ayri veritabani bu riski baglanti seviyesinde keser.

Uygulama rolu V2 veritabaninda yalnizca kendi semasina yetkilidir; eski
veritabanina baglanti dizesi bile verilmez.

---

## 2. Kapi listesi

| Kapi | Ad | Cikti | Geri donulebilir mi |
|---|---|---|---|
| `G0` | Kaynak ve DB yedek/restore dogrulamasi | Restore kaniti | — |
| `G1` | V2 sema ve migration contract | `alembic upgrade head` + sozlesme testleri | Evet |
| `G2` | Seed kataloglari | Seed dogrulama raporu | Evet |
| `G3` | Ozel manifest dry-run | Kapsam ve karantina raporu (yazma yok) | Evet |
| `G4` | Parser/validator golden testleri | Test raporu, kapsam >= %90 | Evet |
| `G5` | Ilk gercek import | Kapsam raporu | Evet (V2 DB drop) |
| `G6` | Ikinci kosu sifir yeni kayit | Fark raporu | Evet |
| `G7` | Domain invariant ve yetim FK kontrolu | Invariant raporu | Evet |
| `G8` | API/UI shadow parity ve kullanici kabulu | Parity raporu + kullanici onayi | Evet |
| `G9` | Runtime cutover | Aktif runtime V2 | Evet (G10) |
| `G10` | Rollback tatbikati | Tatbikat kaniti | — |
| `G11` | Eski DB temizleme | **Ayri acik onay** | **Hayir** |

Her kapi bir oncekinin ciktisi olmadan acilmaz.

---

## 3. G0 — Kaynak ve veritabani yedek/restore dogrulamasi

### 3.1 Kaynak kanit yedegi

```text
G0.1  81 dosyanin SHA-256 envanteri alinir ve manifestle karsilastirilir.
      Faz A sonucu: 81/81 eslesti, fark yok.
G0.2  Kaynak koku, yerel sifreli bir yedege kopyalanir (arsiv SHA-256'si
      manifestte kayitlidir).
G0.3  Yedekten geri alma denenir ve SHA-256 envanteri yeniden dogrulanir.
G0.4  Yedek cloud'a KOPYALANMAZ (K-03).
```

### 3.2 Veritabani yedegi

```text
G0.5  Mevcut PostgreSQL DB icin pg_dump alinir (custom format).
G0.6  Mevcut SQLite dosyalari bit-bit kopyalanir.
G0.7  Yedekler AYRI ve gecici bir veritabanina RESTORE EDILIR.
G0.8  Restore edilen kopyada satir sayaci ve kritik toplam karsilastirmasi
      yapilir; restore'un calistigi KANITLANIR.
G0.9  Restore denemesi bittiginde gecici DB dusurulur.
      (Bu, eski production DB'ye dokunmaz.)
```

**Kabul kriteri.** "Yedek aldim" yeterli degildir; **restore edilebildigi
kanitlanmis** yedek gereklidir. Test edilmemis yedek, yedek sayilmaz.

### 3.3 Salt okunur kilit

```text
G0.10  Eski PostgreSQL DB uzerindeki uygulama rolu SELECT disinda
       butun haklarini kaybeder.
G0.11  Eski SQLite dosyalarinin dosya izni 0444 yapilir.
G0.12  Kilit uygulandigi denetim olayina yazilir.
```

---

## 4. G1 — V2 sema ve migration contract

### 4.1 Ayri Alembic lineage

Karar R-01 uyarinca ayri migration dizini + ikinci ini dosyasi kullanilir:

```text
migrations/          eski lineage — DOKUNULMAZ, audit icin korunur
migrations_v2/       yeni lineage — tek base, tek head
alembic.ini          eski
alembic_v2.ini       yeni
```

```text
G1.1  migrations_v2 tek base ve tek head tasir.
G1.2  Eski lineage'a hicbir revision EKLENMEZ.
G1.3  alembic_v2 upgrade head sifirdan bos bir DB uzerinde calisir.
G1.4  alembic_v2 downgrade base calisir ve DB'yi bos birakir
      (bu, bos test DB'sinde yapilir; production'da degil).
G1.5  Migration head degeri TEK bir yerde dogrulanir.
      Bugunku CI/hook ikiliginin (B-04) tekrarlanmamasi icin
      head degeri bir sabit dosyadan okunur, iki yere kopyalanmaz.
```

### 4.2 Sozlesme testleri

```text
G1.6   Butun tablolarda id/uuid/audit blogu ve kolon sirasi dogrulanir.
G1.7   Butun durum alanlarinin CHECK kisiti bulunur (serbest metin yok).
G1.8   Butun para alanlari NUMERIC(18,2); float kolon YOK.
G1.9   IMMUTABLE tablolarda UPDATE/DELETE trigger'i bulunur ve
       gercekten RAISE EXCEPTION verir (test edilir).
G1.10  APPEND_ONLY tablolarda DELETE trigger'i bulunur.
G1.11  kart_ekstresi_satiri uzerinde kart_id FK'si ve bilesik
       (kart_id, kart_hesabi_id) tutarlilik FK'si bulunur.
G1.12  kaynak_kayit unique anahtari (kaynak_isleme_id, sira_no)'dur.
G1.13  Legacy tablo adlarindan HICBIRI V2 semasinda bulunmaz
       (hesap, kredi, kredi_taksiti, bordro, plan_kalemi, ...).
G1.14  Yetim FK yoktur: butun FK hedefleri mevcuttur.
G1.15  PostgreSQL testleri ATLANMAZ; V2 test paketinde zorunludur (B-03).
```

**G1.15 onemi.** Bugun 4 PostgreSQL testinin tamami varsayilan kosuda
atlanmaktadir; "PostgreSQL gecisi dogrulandi" iddiasi calismayan testlere
dayanmaktadir. V2'de PostgreSQL testi olmadan test paketi **basarisiz** olur.

### 4.3 Rol ve yetki contract'i

```text
G1.16  Uygulama rolu DDL yetkisi TASIMAZ (CREATE/DROP/ALTER yok).
G1.17  Migration rolu ayridir ve uygulama runtime'inda kullanilmaz.
G1.18  Uygulama rolu eski veritabanina baglanamaz.
G1.19  IMMUTABLE tablolarda uygulama rolunun UPDATE/DELETE grant'i YOKTUR
       (trigger ikinci savunma katmanidir, tek katman degil).
```

---

## 5. G2 — Seed kataloglari

Sistem kataloglari kullanici finansal verisinden **kesin olarak ayrilir**.

| Katalog | Kaynak | Kullanici verisi mi |
|---|---|---|
| `rol`, `yetki`, `rol_yetki` | Seed | Hayir |
| `kurum`, `kurum_birimi` | Seed + eski katalogdan tasima | Hayir |
| `kategori`, `kategori_esleme_kurali` | Seed + eski katalogdan tasima | Hayir |
| `deger_birimi` | Seed | Hayir |
| `yan_hak_tanimi` | Seed | Hayir |
| `belge_karantina_nedeni` | Seed (14 kod) | Hayir |
| `yatirim_araci` | Seed (bos baslangic) | Hayir |
| `isyeri`, `isyeri_alias` | Seed + eski katalogdan tasima | Hayir (kimlik katalogu) |

```text
G2.1  Seed idempotenttir: ikinci calistirma sifir degisiklik uretir.
G2.2  Seed HICBIR finansal kayit uretmez
      (islem, islem_ayagi, yukumluluk_donemi, bordro_kaydi = 0).
G2.3  Seed sonrasi butun katalog tablolarinda beklenen satir sayisi
      dogrulanir.
G2.4  HMAC anahtari G2'de olusturulur ve yerel secret store'a yazilir
      (R-02). Anahtar repository'ye veya DB'ye YAZILMAZ.
G2.5  Anahtar surumu 1 olarak baslar; rotasyon plani belgelenir.
```

**Anahtar kaybi senaryosu.** HMAC anahtari kaybedilirse deterministik
cozumleme yeniden uretilemez; V2 DB drop edilip G2'den itibaren yeniden
kurulur. Bu, kaynak kanitlar korundugu icin **veri kaybi degildir** —
yeniden uretim maliyetidir. Anahtar yedegi de sifreli ve yerel olmalidir.

---

## 6. G3 — Ozel manifest dry-run

**Hicbir sey yazilmaz.**

```text
G3.1   Manifest okunur; 81 dosya beklenir.
G3.2   Yol karsilastirmasi NFC normalize edilir (M-01 / B-31).
G3.3   Her dosyanin SHA-256'si dogrulanir.
G3.4   Fark varsa DURULUR; hicbir veri islemi yapilmaz.
G3.5   Her dosya icin dedektor calistirilir; belge ailesi tahmini
       manifestle karsilastirilir.
G3.6   Her dosya parse edilir, validator'lar calistirilir,
       sonuclar BELLEKTE tutulur ve rapora yazilir.
G3.7   Karantina adaylari ve gerekce kodlari raporlanir.
G3.8   Kapsam raporu uretilir (bkz. import sozlesmesi bolum 12).
G3.9   Veritabaninda hicbir INSERT/UPDATE/DELETE calismaz;
       bu, transaction'i ROLLBACK ile kapatarak DEGIL,
       yazma cagrisi hic yapilmayarak saglanir.
G3.10  Dry-run raporu MASKELIDIR: gercek dosya adi, tutar veya
       referans icermez.
```

**Kabul kriteri.** Dry-run raporunda:

```text
belge ailesi tahmin dogrulugu  = %100 (81/81)
beklenmeyen karantina          = 0  (ICE_AKTARILMAYACAK ve
                                     NON_FINANCIAL_ARCHIVE haric)
aritmetik invariant ihlali     = 0
```

Beklenen atlamalar: 2 RAR + 1 XLS (`NON_FINANCIAL_ARCHIVE`) ve
1 bordro (`ICE_AKTARILMAYACAK`) = **4 dosya**.

---

## 7. G4 — Parser/validator golden testleri

```text
G4.1  Butun fixture'lar SENTETIKTIR; gercek belge repository'ye eklenmez.
G4.2  Her belge ailesi icin T-01..T-08 test seti gecer.
G4.3  T-08 (NFC/NFD yol varyasyonu) regresyon testi zorunludur.
G4.4  Parser, normalizer, validator ve mutabakat modullerinde
      satir kapsami >= %90.
G4.5  Hata enjeksiyonu testleri gecer (bkz. 7.1).
G4.6  Hicbir test gercek kaynak kokune erismez; testler ortam
      degiskeni olmadan calisir.
```

### 7.1 Hata enjeksiyonu senaryolari

Her senaryo, beklenen karantina koduyla sonuclanmalidir:

| Senaryo | Beklenen sonuc |
|---|---|
| Bozuk PDF (kesik dosya) | `KAYNAK_DOSYA_BOZUK` |
| Metin katmani olmayan sayfa (karma belge) | Sayfa bazli OCR devreye girer, veri kaybi **yok** |
| Bakiye zinciri bozuk ekstre | `BAKIYE_ZINCIRI_TUTARSIZ` |
| Ozet ile satir toplami uyusmayan kart ekstresi | `EKSTRE_OZETI_TUTARSIZ` |
| Kalan anapara artan kredi plani | `TAKSIT_ARITMETIGI_TUTARSIZ`, plan **yazilmaz** |
| Son kalan anapara sifir olmayan plan | `TAKSIT_ARITMETIGI_TUTARSIZ` |
| Baslik seti eksik XLSX | `BELGE_AILESI_BELIRSIZ` |
| Tarihi okunamayan gorsel | `TARIH_GECERSIZ`, tarih **uydurulmaz** |
| Para birimi olmayan satir | `PARA_BIRIMI_BELIRSIZ` |
| Satirda iki tutar adayi | `BIRDEN_FAZLA_TUTAR_BELIRSIZ` |
| Bolum basligi olmayan kart ekstresi | Satir korunur, `KART_BELIRSIZ` |
| Ayni kisi adinin iki varyanti | `KISI_ESLESMESI_ONAY_GEREKLI` |
| Zip bombasi benzeri RAR | `DESTEKLENMEYEN_ARSIV`, arsiv **acilmaz** |
| Path traversal iceren RAR uyesi | Uye **reddedilir**, dosya sistemine yazilmaz |
| Bordro toplami tutmayan belge | `TAKSIT_ARITMETIGI_TUTARSIZ` esdegeri bordro kodu |

**Kural.** Hicbir hata senaryosu sessiz veri kaybiyla sonuclanmamalidir.
Her biri ya karantina kodu ya da kalite durumu uretir.

---

## 8. G5 — Ilk gercek import

```text
G5.1   V2 DB bos ve seed'li durumdadir (G2 ciktisi).
G5.2   Import orkestratoru deterministik sirayla calisir (O-03).
G5.3   Her dosya tek transaction'dir (O-01).
G5.4   Karantina da bir sonuctur; import durmaz (O-02).
G5.5   Kapsam raporu uretilir ve saklanir.
G5.6   Rapor MASKELIDIR.
```

### 8.1 Kabul kriterleri

```text
islenen + atlanan + karantina        = 81
atlanan (politika geregi)            = 4
karantina                            = 0 (beklenmeyen)
belge ailesi kapsami                 her aile icin beklenen = islenen + atlanan
invariant ihlali                     = 0
kanitsiz finansal kayit              = 0
yetim FK                             = 0
```

### 8.2 Beklenen kapsam dagilimi

| Aile | Beklenen | Islenen | Atlanan |
|---|---|---|---|
| `BORDRO_PDF` | 45 | 44 | 1 (`ICE_AKTARILMAYACAK`) |
| `KART_EKSTRESI_PDF` | 10 | 10 | 0 |
| `BANKA_HESAP_EKSTRESI_PDF` | 3 | 3 | 0 |
| `BANKA_HESAP_DURUM_GORUNTUSU` | 3 | 3 | 0 |
| `KART_TAKSIT_GORUNTUSU` | 3 | 3 | 0 |
| `UCRET_ARTISI_BILDIRIMI_PDF` | 3 | 3 | 0 |
| `PRIM_OZEL_ODUL_BILDIRIMI_PDF` | 3 | 3 | 0 |
| `KART_DONEM_ICI_HAREKETLER_PDF` | 2 | 2 | 0 |
| `KISI_BORCU_GORSEL_KANITI` | 2 | 2 | 0 |
| `CALISMA_ICAP_ARSIVI_RAR` | 2 | 0 | 2 (`NON_FINANCIAL_ARCHIVE`) |
| `KART_DURUM_GORUNTUSU` | 1 | 1 | 0 |
| `KREDI_DURUM_GORUNTUSU` | 1 | 1 | 0 |
| `KREDI_ODEME_PLANI_XLSX` | 1 | 1 | 0 |
| `TOPLU_FINANSAL_DURUM_GORUNTUSU` | 1 | 1 | 0 |
| `CALISMA_GOREV_LISTESI_XLS` | 1 | 0 | 1 (`NON_FINANCIAL_ARCHIVE`) |
| **Toplam** | **81** | **77** | **4** |

Bu dagilim **kabul kanitidir**: G5 sonrasi gercek sayilar bu tabloyla
karsilastirilir.

---

## 9. G6 — Ikinci kosu sifir yeni kayit

Import **degistirilmeden** ikinci kez calistirilir.

```text
yeni kaynak_dosya       = 0
yeni kaynak_isleme      = 0
yeni kaynak_kayit       = 0
yeni belge_siniflandirma= 0
yeni islem              = 0
yeni islem_ayagi        = 0
yeni yukumluluk         = 0
yeni yukumluluk_donemi  = 0
yeni bordro_kaydi       = 0
yeni kredi_odeme_plani  = 0
ozet_hash farki         = 0
```

Herhangi biri sifirdan farkliysa:

```text
1. Cutover DURUR.
2. Fark analiz edilir (hangi tablo, hangi dosya, hangi katman).
3. Idempotency hatasi duzeltilir.
4. V2 DB drop edilip G2'den itibaren yeniden kurulur.
5. G5 ve G6 tekrarlanir.
```

**Kural.** G6 basarisizken "yakin yeterli" kabul edilmez. Sifir, sifirdir.

---

## 10. G7 — Domain invariant ve yetim FK kontrolu

Salt okunur SQL sorgulari calistirilir.

### 10.1 Yapisal kontroller

```text
G7.1  Yetim FK sayisi = 0 (butun FK hedefleri mevcut)
G7.2  IMMUTABLE tablolarda UPDATE denemesi EXCEPTION verir
G7.3  APPEND_ONLY tablolarda DELETE denemesi EXCEPTION verir
G7.4  Butun durum degerleri CHECK kumesinde
G7.5  Butun para alanlari NUMERIC; NULL olmamasi gereken alanlar dolu
```

### 10.2 Domain invariantlari

Veri modeli belgesindeki invariantlar tek tek sorgulanir:

```text
I-C1   islem_ayagi olmayan islem sayisi = 0
I-C2   TRANSFER olup tek yonlu ayagi olan islem = 0
I-C3   Tek para birimli transferde SUM('+') <> SUM('-') olan islem = 0
I-C4   Cok para birimli transferde TL karsiligi farki > 0.01 olan = 0
I-C5   kart_id doldugu halde kart hesabi uyusmayan ayak = 0
I-C6   Snapshot'tan turemis islem = 0

I-K1   brut taksit <> bilesen toplami olan plan taksiti = 0
I-K2   kalan anapara artan plan = 0
I-K3   son kalan anapara <> 0 olan plan = 0
I-K4   taksit adedi ozetle uyusmayan plan = 0
I-K5   kalan borc ozetle uyusmayan plan = 0
I-K6   tarihleri artan olmayan plan = 0

I-B1   kur x miktar <> TL karsiligi olan borc olayi = 0
I-B2   kalan borcu negatif olan iliski = 0
I-B3   tarihi olmayan borc olayi = 0

I-P1   kazanc-kesinti <> net olan bordro = 0
I-P3   Ayni istihdam+donem icin birden fazla bordro = 0

I-S1   gozlem zamani olmayan snapshot = 0
I-S6   varlik-borc <> net olan net varlik goruntusu = 0

I-A1   zorunlu alani eksik oneri = 0
I-A2   kaniti olmayan oneri = 0
```

### 10.3 Kanit kapsami

```text
G7.6  Kaynak kaydi veya acik manuel kanidi OLMAYAN islem sayisi = 0
G7.7  kaynak_kayit'i olmayan hesap/kart ekstresi satiri = 0
G7.8  Kanitsiz yukumluluk_donemi = 0
```

**Kural.** G7.6 ihlali, mimarinin temel ilkesinin (K-04) ihlalidir ve
cutover'i tek basina durdurur.

---

## 11. G8 — Shadow read / parity ve kullanici kabulu

Eski runtime aktif kalirken V2 **paralel** okunur.

```text
G8.1  Eski DB salt okunur; V2 DB yazilabilir fakat runtime'a bagli degil.
G8.2  Ortak sorgular her iki tarafta calistirilir ve karsilastirilir.
G8.3  Fark BEKLENIR; cunku V2 kaynaktan yeniden uretilmistir ve
      legacy veri turetilmis/kanitsizdir.
G8.4  Her fark ACIKLANMALIDIR. Aciklanamayan fark cutover'i durdurur.
```

### 11.1 Parity raporu

| Olcu | Eski | V2 | Fark | Aciklama zorunlu mu |
|---|---|---|---|---|
| Urun sayisi | n | m | d | Evet |
| Toplam borc | x | y | d | Evet |
| Net varlik | x | y | d | Evet |
| Donem gideri (transfer haric) | x | y | d | Evet |
| Donem geliri | x | y | d | Evet |
| Bordro donem sayisi | n | m | d | Evet |
| Kart hareket sayisi | n | m | d | Evet |

**Beklenen fark turleri (mesru).**

```text
- Legacy'de transfer cift sayilmisti; V2'de bir kez sayilir  -> gider AZALIR
- Legacy'de bordro ikinci gelir uretmisti                     -> gelir AZALIR
- Legacy'de kredi kalan borcu gider sayilmisti                -> gider AZALIR
- V2'de 2022-2026 bordro erisilebilir                         -> bordro ARTAR
- V2'de kart ayrimi var                                       -> yeni kirilim
- V2'de 2022-09 bordro ice aktarilmadi                        -> 1 donem eksik
```

Bu farklarin her biri **beklenen ve aciklanmis**tir; parity raporunda
gerekcesiyle listelenir.

### 11.2 Kullanici kabulu

```text
G8.5  Kullanici V2 arayuzunde kendi verisini inceler.
G8.6  Her onemli rakam icin kanit drilldown'i denenir.
G8.7  Kart bazli hareket filtresi dogrulanir.
G8.8  Yaklasan odemeler ve takvim dogrulanir.
G8.9  2022 bordrosunun erisilebilir oldugu dogrulanir.
G8.10 Kullanici ACIKCA "V2 kabul edildi" beyani verir.
```

**Kullanici kabulu olmadan G9 acilmaz.**

---

## 12. G9 — Atomik runtime cutover

```text
G9.1  Uygulama durdurulur.
G9.2  Baglanti dizesi V2 DB'ye cevrilir (tek yapilandirma degisikligi).
G9.3  Uygulama baslatilir; saglik kontrolu ve duman testleri calisir.
G9.4  Eski DB SALT OKUNUR kalir; SILINMEZ.
G9.5  Cutover denetim olayi yazilir (zaman, kim, hangi DB).
G9.6  Cutover oncesi son yedek alinir ve restore edilebilirligi kanitlanir.
```

**Atomiklik.** Cutover tek bir yapilandirma degisikligidir. Kismi cutover
(bazi endpoint eski, bazisi yeni) **yasaktir**; bu durum iki otorite
uretir ve mimarinin cozmeye calistigi problemin ta kendisidir.

### 12.1 Duman testleri

```text
- /api/v2/dashboard 200 doner
- /api/v2/bordrolar?yil=2022 200 doner (2026 kisiti gercekten kalkti mi)
- /api/v2/kartlar/{uuid}/hareketler 200 doner
- /api/v2/yaklasan-odemeler 200 doner
- Bir hareketten kanida drilldown calisir
- Yazma denemesi IMMUTABLE tabloda EXCEPTION verir
```

---

## 13. G10 — Rollback

Rollback **tatbikat edilmis** olmalidir; ilk denemesi gercek olayda olmaz.

### 13.1 Rollback tetikleyicileri

```text
- Aciklanamayan finans farki cutover sonrasi ortaya cikarsa
- Kritik endpoint calismazsa
- Veri butunlugu ihlali tespit edilirse
- Kullanici geri donmek isterse
```

### 13.2 Rollback adimlari

```text
G10.1  Uygulama durdurulur.
G10.2  Baglanti dizesi eski DB'ye cevrilir.
G10.3  Eski DB'nin salt okunur kilidi kaldirilir (yazma yetkileri geri verilir).
G10.4  Uygulama baslatilir; duman testleri calisir.
G10.5  V2 DB SILINMEZ; inceleme icin durur.
G10.6  Rollback denetim olayi yazilir.
G10.7  Rollback nedeni AKTIF_GOREV.md dosyasina yazilir.
```

**Rollback suresi hedefi:** 15 dakika. Bu hedef G10 tatbikatinda olculur.

### 13.3 Tatbikat

```text
G10.8  Cutover'dan ONCE, test ortaminda tam rollback tatbikati yapilir.
G10.9  Tatbikat suresi olculur ve kaydedilir.
G10.10 Tatbikat basarisizsa G9 acilmaz.
```

---

## 14. G11 — Eski veritabaninin temizlenmesi

**Bu kapi ayri, acik ve ozel bir kullanici onayi gerektirir.**
Faz A onayi, Faz B onayi veya cutover kabulu G11'i acmaz.

### 14.1 On kosullar

```text
G11.1  V2 en az 30 gun kesintisiz uretimde calismis olmali.
G11.2  Bu surede rollback GEREKMEMIS olmali.
G11.3  Eski DB'nin restore edilebilir yedegi AYRI bir ortamda saklanmali
       ve restore edilebilirligi son 7 gun icinde kanitlanmis olmali.
G11.4  Kullanici, silinecek DB'yi ADIYLA belirterek acik onay vermeli.
G11.5  AKILLI_KASA_DESTRUCTIVE_CONFIRM token'i o gunun tarihiyle verilmeli.
G11.6  Silme oncesi son bir yedek daha alinmali.
```

### 14.2 Silme kapsami

```text
Silinebilir : eski PostgreSQL veritabani, eski SQLite dosyalari
Silinemez   : yedekler, migrations/ eski lineage, git gecmisi,
              denetim olaylari, kaynak kanit dosyalari (81 dosya)
```

**Kaynak kanitlar hicbir kosulda silinmez.** Onlar olmadan V2 yeniden
uretilemez; V2'nin tum degeri onlardan tureme kabiliyetindedir.

### 14.3 Silme sonrasi

```text
G11.7  Silme denetim olayi yazilir (ne, ne zaman, kim, hangi token).
G11.8  AKTIF_GOREV.md guncellenir.
G11.9  Yedeklerin saklama suresi belgelenir (oneri: en az 1 yil).
```

---

## 15. Seed ve kullanici verisi ayrimi ozeti

| Kategori | Kaynak | Reset'te ne olur |
|---|---|---|
| Sistem katalogu | Seed script | Yeniden uretilir (G2) |
| Kullanici finansal verisi | 81 kaynak kanit | Yeniden uretilir (G5) |
| Kullanici tercihi (hatirlatma kurali, butce) | Kullanici girisi | **Ayri yedeklenir ve geri yuklenir** |
| Manuel onaylar (kisi eslesmesi, kart atamasi, mutabakat karari) | Kullanici girisi | **Ayri yedeklenir ve geri yuklenir** |
| Denetim olaylari | Sistem | Korunur, silinmez |

**Kritik not.** Manuel onaylar ve kullanici tercihleri **kaynak kanitlardan
yeniden uretilemez**. Bunlar icin ayri bir export/import mekanizmasi Faz C'de
tasarlanmalidir; aksi halde her reset kullanicinin manuel emegini yok eder.

Bu, Faz A'da tespit edilmis ve Faz C'ye tasinmis bir gereksinimdir.

---

## 16. Hicbir asamada yapilmayacaklar

```text
- Uretim veritabaninda dogrudan DELETE / TRUNCATE / DROP  (G11 haric)
- Eski veriyi V2'ye kor kopyalama
- Test edilmemis yedege guvenme
- Kismi cutover
- Kullanici kabulu olmadan G9
- Ayri onay olmadan G11
- Kaynak kanit dosyalarini silme
- Gercek veriyi veya yedegi cloud'a tasima
- Karantinayi "gecici olarak" kapatarak import etme
```

---

## Ilgili belgeler

- [V2_MIMARI_KARARLARI.md](V2_MIMARI_KARARLARI.md)
- [V2_HEDEF_VERI_MODELI.md](V2_HEDEF_VERI_MODELI.md)
- [V2_KAYNAK_IMPORT_SOZLESMESI.md](V2_KAYNAK_IMPORT_SOZLESMESI.md)
- [V2_API_VE_ARAYUZ_SOZLESMESI.md](V2_API_VE_ARAYUZ_SOZLESMESI.md)
- [V2_KABUL_MATRISI.md](V2_KABUL_MATRISI.md)
- [V2_MIMARI_INCELEME_KANITLARI.md](V2_MIMARI_INCELEME_KANITLARI.md)
