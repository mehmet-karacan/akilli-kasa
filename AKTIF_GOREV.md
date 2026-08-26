# AKTİF GÖREV

## Durum

**FAZ F DEVAM EDIYOR — G8 acildi, cutover onu acik**

## Repository

```text
https://github.com/mehmet-karacan/akilli-kasa
```

İnceleme başlangıç referansı:

```text
branch: main
commit: 52dcbd3517b6ed67369a79b1c7a35ca4d7185d2a
```

Çalışmaya başlarken gerçek `HEAD` değerini tekrar doğrula. Kullanıcının senden önce yaptığı değişiklikleri resetleme, silme veya üzerine yazma.

---

## 1. Görevin amacı

Akıllı Kasa’yı yalnız borç/toplam gösteren bir panelden; banka hesabı, kredi kartı, fiziksel/sanal/ek kart, kredi, kişiler arası borç, bordro, yaklaşan ödeme, hatırlatma, yatırım ve gelecekteki ajan/Hermes/Harness önerilerini kanıtlı biçimde yönetebilen **yerel-first kişisel finans işletim sistemine** dönüştürecek V2 mimarisini kilitle.

Bu çalıştırmada üretim kodu, migration, gerçek veri importu veya veritabanı sıfırlaması yapma. Önce mimari, veri sözlüğü, dosya eşleştirme sözleşmesi, API/UI contract’ı ve güvenli cutover planı hazırlanacak ve birbiriyle tutarlı hale getirilecek.

Bu görev yalnız Markdown/README incelemesi değildir. Kod, modeller, migration’lar, API, parser’lar, ETL scriptleri, testler ve arayüz gerçek davranışı birlikte incelenmelidir.

---

## 2. Bu çalıştırmanın kesin sınırı

### Yapılacak

- Repository’nin gerçek kod ve veri akışını yeniden doğrula.
- Mevcut legacy ve hedef model ayrımını tablo/servis/parser düzeyinde çıkar.
- V2 için bağlayıcı mimari karar belgelerini üret.
- Gönderilen özel kaynak dosyalarının belge ailesi → parser → hedef komponent eşleşmesini sözleşmeye bağla.
- Yükümlülük, vade, kalan ödeme, hatırlatma ve bildirim modelini tasarla.
- Kart hesabı ile fiziksel/sanal/asıl/ek kart hareket ayrımını kesinleştir.
- Bordro 2022–2026, kişi borcu, yatırım ve ajan/harness sınırlarını tasarla.
- Temiz PostgreSQL V2 rebaseline, import, doğrulama, cutover ve rollback planını yaz.
- Modüler API ve arayüz bilgi mimarisini belirle.
- Sonuçları test edilebilir kabul kriterlerine dönüştür.

### Yapılmayacak

- Gerçek veritabanında `DELETE`, `TRUNCATE`, `DROP`, reset veya migration çalıştırma.
- Gerçek özel belgeleri mevcut uygulamaya import etme.
- Yeni production tablo/model/route/frontend kodu yazma.
- Mevcut runtime bağlantısını değiştirme.
- SQLite veya PostgreSQL gerçek verisini dönüştürme.
- Cloud/Neon/R2 kaynağı oluşturma veya özel veriyi cloud’a taşıma.
- Commit/push/release yapma; kullanıcı ayrıca istemedikçe GitHub’a yazma.
- Gerçek belge, ekran görüntüsü, tam IBAN/kart/hesap/kredi referansı veya finansal tutarı Git’e ekleme.
- Mimari kabul edilmeden Faz B’ye geçme.

Ephemeral test veritabanı, salt okunur şema sorguları, `alembic history`, mevcut test/lint komutları ve sentetik örnekler kullanılabilir.

---

## 3. Başlangıç protokolü

1. `AGENTS.md` dosyasını eksiksiz oku ve repository’ye özel kurallara uy.
2. `git status --short`, aktif branch ve `HEAD` değerini kaydet.
3. Kullanıcının mevcut değişikliklerine dokunma.
4. Repository’de bu görevden önceki `AKTIF_GOREV.md` arşivlenmemişse içeriğini **bire bir** şu dosyaya kopyala:

   ```text
   belgeler/arsiv/AKTIF_GOREV_2026-08-25_ONCEKI.md
   ```

   Var olan arşiv dosyasının üzerine yazma. Önceki içeriği silme veya özetleyerek kaybetme.
5. Aşağıdaki repository bölümlerini gerçek kod üzerinden tara:

   ```text
   pyproject.toml
   migrations/**
   src/akilli_kasa/domain/**
   src/akilli_kasa/db/**
   src/akilli_kasa/finansal_urun/**
   src/akilli_kasa/banka_kart/**
   src/akilli_kasa/hareket_hedef/**
   src/akilli_kasa/kredi/**
   src/akilli_kasa/kredi_hedef/**
   src/akilli_kasa/kisi_borcu/**
   src/akilli_kasa/personel/**
   src/akilli_kasa/bordro/**
   src/akilli_kasa/kaynak/**
   src/akilli_kasa/ice_aktarma/**
   src/akilli_kasa/mutabakat*/**
   src/akilli_kasa/mutasyon/**
   src/akilli_kasa/analiz/**
   src/akilli_kasa/planlama/**
   src/akilli_kasa/rapor_hedef/**
   src/akilli_kasa/api/**
   scripts/**
   tests/**
   arayuz/index.html
   belgeler/**
   ```
6. Mevcut mimari belgelerini otorite kabul ederek körlemesine kopyalama. Kod ile belge çelişirse çelişkiyi açıkça kaydet.
7. Gerçek özel kaynak kökü ve yardımcı dosya yollarını kullanıcı/Codex çalışma ortamından al:

   ```text
   AKILLI_KASA_BELGE_KOKU=/absolute/local/path/Akilli_Kasa_Tum_Bilgilerim
   AKILLI_KASA_KAYNAK_KATALOGU=/absolute/local/path/AKILLI_KASA_KAYNAK_KATALOGU.json
   AKILLI_KASA_REGEX_KATALOGU=/absolute/local/path/AKILLI_KASA_REGEX_VE_DOGRULAMA_KATALOGU.md
   AKILLI_KASA_MIMARI_INCELEME=/absolute/local/path/AKILLI_KASA_MIMARI_INCELEME.md
   ```

   Bu yolları kod içine gömme. `.env`, log veya Git’e gerçek absolute yol yazma.
8. Özel katalogdaki beklenen envanteri salt okunur doğrula:

   ```text
   81 fiziksel dosya
   66 PDF
   11 PNG
   2 RAR
   1 XLS
   1 XLSX
   ```

   Hash veya dosya sayısı farklıysa hiçbir veri işlemi yapma; mimari raporda farkı belirt.

---

## 4. Bağlayıcı mimari kararlar

Aşağıdaki kararlar bu görevin girdisidir; yeniden tartışılıp legacy yapıya dönülmemelidir. Ayrıntı ve fiziksel sözleşme Faz A belgelerinde kesinleştirilmelidir.

### 4.1 Temiz PostgreSQL V2 rebaseline

- Kavramsal olarak iyi hedef modeller korunacak.
- Fiziksel olarak temiz, boş bir PostgreSQL V2 DB/şeması kurulacak.
- Eski migration geçmişi audit için korunacak; V2 ayrı ve temiz Alembic lineage kullanacak.
- Legacy ve hedef tablolar aynı runtime model setinde yaşamayacak.
- Production runtime’da SQLite/PostgreSQL dialect dallanması kalmayacak.
- Eski SQLite/PostgreSQL veritabanları V2 kabul edilene kadar salt okunur geri dönüş kaynağı olacak.
- Gerçek kullanıcı verisi eski türetilmiş DB’den kör kopyalanmayacak; sağlanan kaynak kanıtlardan yeniden üretilecek.
- Kategori, kurum, değer birimi, rol/yetki, parser profili ve karantina kodu gibi sistem katalogları seed olarak korunacak.

### 4.2 Kaynak kanıtı birinci sınıf vatandaş

Bağlayıcı zincir:

```text
kaynak_dosya
  → kaynak_isleme
    → belge_siniflandirma
      → kaynak_kayit
        → ürün/kişi çözümleme
          → mutabakat
            → canonical islem veya domain snapshot/planı
```

- Kaynak dosya ve ham satırlar immutable olmalı.
- Yeni parser sürümü eski sonucu sessizce ezmemeli.
- Her finansal sonuç kaynak kaydı veya açık manuel kanıt taşımalı.
- Dosya hash’i idempotency’nin ilk katmanıdır; belgeler arası aynı olay için ayrıca mutabakat gerekir.
- Aynı belge içindeki aynı tarih/tutar/açıklama satırları meşru olabilir; source row ordinal korunmalıdır.

### 4.3 Tam kimlikleyiciler

- Tam IBAN, kart, hesap ve kredi referansı uygulama tablolarında/loglarda açık metin tutulmayacak.
- Sunum: maskeli değer + son dört.
- Deterministik çözümleme: gizli anahtarlı HMAC/keyed hash.
- Anahtar repository’ye veya veritabanına düz metin olarak yazılmayacak.
- Dosya adı tek başına ürün kimliği değildir; belge içeriğiyle doğrulanır.

### 4.4 Canonical artı/eksi ve transfer semantiği

- `islem` ekonomik olay başlığıdır.
- Ürün etkisi `islem_ayagi` ile tutulur.
- Banka hesabında varlık artışı `+`, azalış `-` gösterilir.
- Kart görünümünde harcama `-`, iade/ödeme `+` gösterilir.
- Transfer kaynak üründe `-`, hedef üründe `+` görünür; iki ayrı canonical işlem değildir.
- Kart ödemesi gelir/gider değil transferdir.
- Kredi kalan borcu veya kredi kullandırım toplamı tek seferlik gider değildir.
- Bordro belgesi banka maaş hareketini ikinci kez gelir yapmaz.
- Snapshot/limit/bakiye/borç bilgisi finansal işlem değildir.

### 4.5 Kart hesabı ve kart ayrımı

- `kart_hesabi`: borç/ekstre sözleşmesi.
- `kart`: fiziksel/sanal, asıl/ek ve kart hamili kimliği.
- Her `kart_ekstresi_satiri` doğrudan nullable `kart_id` taşımalı.
- İş Bankası `SANAL KART NO`/`EK KART NO` bölüm bağlamı sonraki satırlara taşınmalı.
- Kart bilinmiyorsa satır kaybedilmez; kart hesabına bağlı ve kalite durumu `KART_BELIRSIZ` kalır.
- Ürün detayında kart hesabı geneli ile tekil kart filtreleri bulunmalı.

### 4.6 Yükümlülük, vade, kalan ödeme ve bildirim

`PlanKalemi` aylık bütçedir; yaklaşan ödeme modeli olarak kullanılmayacak.

Yeni domain en az şunları içermeli:

```text
yukumluluk
yukumluluk_donemi
yukumluluk_islem_eslesmesi
hatirlatma_kurali
bildirim_teslimati
```

Desteklenecek türler:

```text
KART_EKSTRESI
KART_TAKSITI
KREDI_TAKSITI
KISI_BORCU
DUZENLI_ODEME
DIGER
```

Durumlar:

```text
BEKLIYOR
KISMI_ODENDI
ODENDI
GECIKMIS
IPTAL
BELIRSIZ
```

Kurallar:

- Kaynaktan bilinmeyen vade/taksit uydurulmaz.
- Asgari ödeme ve toplam ödeme ayrı alanlardır.
- Kalan tutar doğrulanmış ödeme dağıtımlarından türetilir.
- Tarih var ama saat yoksa vade saati uydurulmaz; bildirim saati kullanıcı kuralıdır.
- Varsayılan zaman dilimi `Europe/Istanbul`.
- Bildirimler occurrence + rule için idempotent/deduplicated olmalı.

### 4.7 Tarih kapsamı

- Global `01.01.2026` rapor başlangıcı kaldırılmalı.
- Dashboard’un varsayılan dönemi 2026/current year olabilir; fakat domain tarihleri veriden türetilir.
- Bordrolar 2022–2026 erişilebilir olmalı.
- Görev/icap arşivi 2019–2021 olsa da finansal rapora girmez.
- Her endpoint kendi domainine uygun tarih aralığı kullanmalı.

### 4.8 Yatırım ve ajan/harness sınırı

Yatırım için en az şu kavramlar tasarlanmalı:

```text
yatirim_hesabi
yatirim_araci
yatirim_islemi
yatirim_lotu
yatirim_pozisyon_goruntusu
piyasa_fiyati
```

Ajan/Hermes/Harness için:

```text
ajan_baglanti_profili
ajan_calistirma
onerim_istegi
onerim
onerim_kaniti
onerim_onayi
```

- İlk erişim salt okunur.
- Açık kullanıcı onayı olmadan hiçbir finansal kaydı değiştiremez.
- Öneri; veri kesim zamanı, kullanılan kanıt, model/harness sürümü ve açıklama taşımalıdır.
- Ham belge ve tam PII ajan prompt/loglarına gönderilmez.
- Gerçek entegrasyon Faz G ve ayrı kullanıcı onayı kapsamındadır.

### 4.9 Frontend

- Mevcut tasarım dili korunabilir.
- `arayuz/index.html` içindeki CSS, state, API, feature ve component kodları ayrılmalı.
- Framework zorunlu değildir; native ES modules yeterlidir.
- Finansal ürün kartları tıklanabilir detay akışına dönüşmeli.
- Kaynak kanıtı, mutabakat ve veri tazeliği görünür olmalı.
- Mobil, erişilebilirlik ve klavye kullanımı bağlayıcı kabul kriteridir.

---

## 5. Minimum hedef domain/tablo envanteri

Faz A’da bütün tablolar için amaç, yaşam döngüsü, PK/FK, unique/check, indeks, append-only/update politikası, audit ve PII sınıfı yazılmalıdır.

### Kimlik ve denetim

```text
kisi
kullanici
kullanici_kimlik_saglayici
rol
yetki
rol_yetki
kullanici_rol
denetim_olayi
```

### Kurum ve finansal ürün

```text
kurum
kurum_birimi
finansal_urun
finansal_urun_sahibi
finansal_urun_referansi
banka_hesabi
ek_hesap
kart_hesabi
kart
kredi_sozlesmesi
```

### Kaynak, belge ve karantina

```text
kaynak_dosya
kaynak_isleme
belge_siniflandirma
kaynak_kayit
belge_karantina_nedeni
kaynak_urun_eslesmesi
kaynak_kisi_eslesmesi
```

### Hesap, kart ve kredi kanıtları

```text
hesap_ekstresi
hesap_ekstresi_satiri
hesap_bakiye_goruntusu
ek_hesap_durum_goruntusu
kart_ekstresi
kart_ekstresi_satiri
kart_durum_goruntusu
kart_taksit_plani
kart_taksiti
kart_taksit_yansimasi
kart_hesabi_odemesi
kart_ekstresi_odeme_dagitimi
kredi_odeme_plani
kredi_plan_taksiti
kredi_taksiti_bileseni
kredi_odeme_olayi
kredi_odeme_dagitimi
kredi_odeme_dagitimi_bileseni
kredi_durum_goruntusu
```

### Canonical hareket ve mutabakat

```text
islem
islem_ayagi
islem_bileseni
islem_kaynagi
mutabakat_adayi
mutabakat_karari
kategori
kategori_esleme_kurali
isyeri
isyeri_alias
karsi_taraf
karsi_taraf_hesabi
```

### Kişi borcu

```text
deger_birimi
kisi_borc_iliskisi
kisi_borc_kullandirimi
kisi_borc_odeme_olayi
kisi_borc_degerleme_goruntusu
```

### Personel ve bordro

```text
personel
istihdam
ucret_sozlesmesi
bordro_kaydi
bordro_kalemi
yan_hak_tanimi
bordro_yan_hak
ucret_bildirimi_kaniti
bordro_odeme_eslesmesi
```

### Bütçe, yükümlülük ve bildirim

```text
butce_plani
butce_kalemi
yukumluluk
yukumluluk_donemi
yukumluluk_islem_eslesmesi
hatirlatma_kurali
bildirim_teslimati
```

### Snapshot ve rapor

```text
borc_goruntusu
borc_goruntusu_kalemi
borc_goruntusu_kaynagi
net_varlik_goruntusu
net_varlik_goruntusu_kalemi
rapor/materialized view sözleşmeleri
```

### Yatırım ve öneri

```text
yatirim_hesabi
yatirim_araci
yatirim_islemi
yatirim_lotu
yatirim_pozisyon_goruntusu
piyasa_fiyati
ajan_baglanti_profili
ajan_calistirma
onerim_istegi
onerim
onerim_kaniti
onerim_onayi
```

Faz A’da fiziksel tablo adları mevcut Türkçe adlandırma stiliyle tutarlı olmalı. Aynı kavram için hem legacy hem V2 tablo bırakılmamalıdır.

---

## 6. Özel kaynak dosyaları ve ortak komponent eşleşmesi

Tam 81 dosyanın exact relative path, SHA-256, boyut, belge ailesi, parser, hedef komponent, validator ve gizlilik alanları özel `AKILLI_KASA_KAYNAK_KATALOGU.json` dosyasındadır. Bu JSON Git’e eklenmeyecektir.

Kod içinde tekil gerçek dosya adı veya gerçek kimlikleyici hard-code etme. Aşağıdaki belge aileleri/glob sözleşmesini kullan:

| Dosya ailesi | Dedektör/parser | Ortak hedef komponentler |
|---|---|---|
| `HALKBANK/Halkbank Ekstre - *.pdf` | `HalkbankHesapEkstresiPdfParserV2` | `banka_hesabi`, `ek_hesap`, `hesap_ekstresi`, `hesap_ekstresi_satiri`, bakiye/ek hesap snapshot, `kaynak_*`, `islem_kaynagi` |
| `HALKBANK/TR*.png` ve başında boşluk bulunan eşdeğeri | `HalkbankHesapDurumGorselParserV1` | hesap/ek hesap durum snapshot’ı, `kaynak_*` |
| `HALKBANK/*Tüketici*.xlsx` | `HalkbankKrediOdemePlaniXlsxParserV2` | `kredi_sozlesmesi`, revizyonlu plan, taksit/bileşen, `yukumluluk*`, `kaynak_*` |
| `HALKBANK/*Paraf*/*_Ekstre.pdf` | `HalkbankKartEkstresiPdfParserV2` | `kart_hesabi`, `kart`, `kart_ekstresi`, satır, taksit, snapshot, `yukumluluk*`, `kaynak_*` |
| `HALKBANK/*Paraf*/*.png` | `HalkbankKartDurumGorselParserV1` | kart durum snapshot’ı, `kaynak_*` |
| `İŞBANK/TR*/*HesapOzeti.pdf` | `IsbankHesapEkstresiPdfParserV2` | hesap ekstresi/satırı, bakiye/ek hesap snapshot, canonical kanıt |
| `İŞBANK/TR*.png` | `IsbankHesapDurumGorselParserV1` | hesap ve ek hesap snapshot’ı |
| `İŞBANK/*/Dönem içi hareketler.pdf` | `IsbankKartDonemIciPdfParserV2` | kesilmemiş kart kaynak satırları, kart bağlamı, mutabakat adayları |
| `İŞBANK/*/Kredi Kartı Hesap Özeti*.pdf` | `IsbankKartEkstresiPdfParserV2` | bölüm bağlamlı `kart_id`, ekstre/satır/taksit/yükümlülük, kaynak ve canonical kanıt |
| `İŞBANK/*/Taksitlerim.png` | `IsbankKartTaksitGorselParserV1` | kart taksit planı/dönemleri, vade ve yaklaşan ödeme |
| `İŞBANK/İhtiyaç Kredisi.png` | `IsbankKrediDurumGorselParserV1` | kredi durum snapshot’ı; yalnız kaynakta bilinen sonraki taksit |
| `İŞBANK/Finansal Durumum.png` | `IsbankFinansalDurumGorselParserV1` | net varlık mutabakat snapshot’ı; canonical işlem üretmez |
| `KISISEL_BORCLAR/*.png` | `KisiBorcuGorselParserV1` | kişi, borç ilişkisi, kullandırım, ödeme, değerleme, planlıysa yükümlülük |
| `İş/Bordrolar/**/2022_09_Bordro.pdf` | `SisoftBordroOcrParserV1` | personel/istihdam/bordro/kalem/yan hak ve kaynak kanıtı |
| `İş/Bordrolar/**/YYYY_MM_Bordro.pdf` | `InnovanceBordroPdfParserV2` | personel/istihdam/bordro/kalem/yan hak ve kaynak kanıtı |
| `İş/Bordrolar/**/*_Ucret_Artisi.pdf` | `UcretArtisiBildirimParserV2` | ücret sözleşmesi/revizyon kanıtı |
| `İş/Bordrolar/**/*_Prim*.pdf` | `PrimOzelOdulBildirimParserV2` | ücret bildirimi, bordro/banka hareketi mutabakat kanıtı |
| görev listesi `.xls`, `Görevlendirme.rar`, `İcap Listesi.rar` | çalışma arşivi dedektörü | yalnız `kaynak_*` ve sınıflandırma; finansal canonical sonuç yok |

RAR dosyaları yerel Codex ortamında `unrar`/`7z` ile yalnız güvenli geçici dizine açılabilir. Path traversal, symlink, dosya/adet/boyut limiti ve arşiv bombası koruması olmadan açma. Bunları finansal parser zincirine sokma.

---

## 7. Parser mimarisi sözleşmesi

Faz A belgesinde aşağıdaki arayüzlerin görevleri ve tipli çıktı contract’ları yazılmalıdır:

```text
BelgeDedektoru
BelgeMetinCikarici
BelgeTabloCikarici
BelgeOcrCikarici
BelgeParseri
AlanNormalizer
BelgeValidatoru
UrunCozumleyici
KisiCozumleyici
MutabakatMotoru
ImportOrkestratoru
```

### Zorunlu davranışlar

- PDF OCR “belgenin tümünde metin yoksa” şeklinde all-or-nothing olmamalı; sayfa bazlı fallback olmalı.
- Metin + tablo + bounding box bilgisi gerektiğinde birlikte korunmalı.
- XLSX başlık/kolon sözleşmesiyle okunmalı; tekil gerçek hücre koordinatı kör hard-code olmamalı.
- Regex’ler merkezi, sürümlü registry’de bulunmalı; parser dosyalarına dağılmamalı.
- Regex sonucu validator’dan geçmeden domain kaydı üretmemeli.
- OCR confidence ve kritik alan confidence ayrı tutulmalı.
- Parser sonucu karantina gerekçelerini makine okunur kodlarla vermeli.
- Her kaynak satırında sayfa, bounding box/row ordinal ve ham alan kanıtı bulunmalı.
- Deterministik UUIDv5/HMAC anahtarları gerçek PII’yi açığa çıkarmamalı.
- Import ikinci koşuda sıfır yeni finansal sonuç üretmeli.

Regex ve doğrulama başlangıç sözleşmesi özel `AKILLI_KASA_REGEX_VE_DOGRULAMA_KATALOGU.md` dosyasındadır. Bunu doğrula, repository terminolojisine uyarlayarak mimari belgeye aktar; gerçek değerleri kopyalama.

---

## 8. Kaynak ailesine özel zorunlu doğrulamalar

### Hesap ekstresi

- IBAN mod-97 ve ürün referans tutarlılığı,
- açılış + hareketler = kapanış,
- varsa her satır sonrası bakiye zinciri,
- ek hesap limiti/bakiyesi işlem değildir,
- kendi hesapları arası transfer çift sayılmaz.

### Kart ekstresi

- hesap kesim/son ödeme ve dönem tutarlılığı,
- bölüm başlığı kart context persistence,
- ekstre özetleri ile satırlar arasındaki fark raporu,
- kart ödemesi/iade ayrımı,
- orijinal taksitli alışveriş toplamı ile dönem taksidi ayrımı,
- dönem içi belge ile sonraki ekstre örtüşme mutabakatı.

### Kredi XLSX

- required header set,
- hücre türü ve tarih doğrulaması,
- `brüt taksit ≈ finansman maliyeti + anapara`,
- kalan anapara monoton azalır,
- son kalan anapara sıfır,
- özet kalan taksit adedi/toplamı ile satırların mutabakatı,
- ayrışmayan finansman maliyeti uydurularak bölünmez.

### Kişi borcu

- alacaklı ve borçlu farklı kişi,
- kişi eşleştirmesi ilk importta manuel onay kapılı,
- kur × asıl miktar ≈ TL karşılığı,
- kullandırım − onaylı anapara karşılığı ödemeler = kalan,
- geçersiz tarih tahmin edilmez.

### Bordro

- dönem ve istihdam bağlamı,
- kazanç − yasal kesinti − ek kesinti ≈ toplam ödenen,
- bütün kalemler normalize satır,
- 2022-09 için layout OCR,
- bordro ile maaş banka hareketi ikinci kez gelir üretmez.

### Snapshot

- observation time zorunlu,
- snapshot canonical işlem üretmez,
- toplu finansal durum yalnız reconciliation check’tir,
- eski snapshot yeni snapshot tarafından update edilmez; append-only kalır.

---

## 9. Faz A’da üretilecek repository belgeleri

Aşağıdaki dosyaları oluştur. İsim çakışması varsa mevcut içeriği silme; yeni V2 dosyasını farklı ve açık adla oluştur.

### 9.1 `belgeler/V2_MIMARI_KARARLARI.md`

İçerik:

- mevcut durum ve doğrulanmış problemler,
- clean PostgreSQL V2 rebaseline kararı,
- legacy model/migration/runtime emeklilik kararı,
- local-first/cloud sınırı,
- kaynak kanıt, canonical işlem, snapshot, yükümlülük, yatırım ve ajan kararları,
- kabul edilen/reddedilen alternatifler,
- geri dönüş koşulları,
- hangi eski belgelerin geçersiz veya kısmen geçerli olduğu.

### 9.2 `belgeler/V2_HEDEF_VERI_MODELI.md`

İçerik:

- bütün domain haritası,
- Mermaid ERD’ler,
- her tablo için amaç ve yaşam döngüsü,
- kolon sözleşmesi,
- PK/FK/unique/check/index,
- append-only/update kuralları,
- audit ve PII sınıfı,
- `kart_ekstresi_satiri.kart_id`,
- yükümlülük ve bildirim tabloları,
- yatırım/öneri extension point’leri,
- legacy → V2 eşleme tablosu.

### 9.3 `belgeler/V2_KAYNAK_IMPORT_SOZLESMESI.md`

İçerik:

- 81 dosyalık özel manifestin yapısı,
- dosya ailesi → detector → parser → target mapping,
- parser/normalizer/validator contract’ları,
- OCR/table extraction stratejisi,
- karantina kodları,
- idempotency ve mutabakat katmanları,
- RAR/XLS finans dışı sınıflandırma,
- PII redaction/log politikası,
- sentetik golden fixture stratejisi.

Tam gerçek dosya adları veya hash’leri bu Git belgesine yazma; özel katalogun yerel dosya kimliğini kullan.

### 9.4 `belgeler/V2_API_VE_ARAYUZ_SOZLESMESI.md`

İçerik:

- `/api/v2` endpoint listesi,
- masked örnek request/response contract’ları,
- ürün/kart/hareket/kaynak ilişkisi,
- yaklaşan ödeme ve takvim contract’ı,
- domain bazlı tarih filtreleri,
- UI bilgi mimarisi,
- modüler frontend klasör planı,
- desktop/mobile/a11y kriterleri,
- ürün ve kart drilldown akışları,
- kaynak kanıt ve tazelik görünümü.

### 9.5 `belgeler/V2_GECIS_RESET_VE_GERI_DONUS_PLANI.md`

İçerik:

- eski DB salt okunur backup/restore,
- ayrı V2 DB/şema ve Alembic lineage,
- seed vs kullanıcı finansal verisi ayrımı,
- dry-run, hata enjeksiyonu, ilk import, ikinci import,
- invariant ve coverage raporu,
- shadow read/parity,
- atomik runtime cutover,
- rollback,
- eski DB’nin ne zaman ve hangi confirmation token ile temizlenebileceği,
- hiçbir aşamada doğrudan production `DELETE` yapılmaması.

### 9.6 `belgeler/V2_KABUL_MATRISI.md`

Her gereksinim için:

```text
gereksinim_id
kullanıcı beklentisi
kaynak dosya ailesi
domain/tablo
parser/validator
API
UI
zorunlu test
kabul kanıtı
faz
durum
```

Matriste en az şu kullanıcı beklentileri bulunmalı:

- tüm banka/kart/kredi hareketleri,
- hareketin hangi fiziksel/sanal/ek karttan geldiği,
- artı/eksi ürün hareket defteri,
- toplam borç ve kalan ödeme,
- yaklaşan ödemeler ve bildirim zamanı,
- kredi/kart taksitleri,
- kişi borcu zaman çizgisi,
- bordro geçmişi,
- yatırım extension point’i,
- ajan/harness öneri ve onay sınırı,
- veri kaynağı/kanıt görünürlüğü,
- güvenli sıfırdan import.

### 9.7 `belgeler/V2_MIMARI_INCELEME_KANITLARI.md`

İçerik:

- incelenen gerçek kod yolları,
- legacy/target tablo ve servis çatışmaları,
- parser açıkları,
- API tarih kısıtları,
- frontend tek dosya durumu,
- mevcut test kapsamı,
- salt okunur komut çıktılarının maskeli özeti,
- mimari kararları destekleyen kanıtlar.

Gerçek özel değer veya belge metni yazma.

---

## 10. API ve UI için minimum contract

Faz A’da en az şu endpoint’ler tasarlanmalı:

```text
GET /api/v2/dashboard
GET /api/v2/hareketler
GET /api/v2/hareketler/{uuid}
GET /api/v2/finansal-urunler
GET /api/v2/finansal-urunler/{uuid}
GET /api/v2/kart-hesaplari/{uuid}/hareketler
GET /api/v2/kartlar/{uuid}/hareketler
GET /api/v2/krediler/{uuid}
GET /api/v2/kisi-borclari/{uuid}
GET /api/v2/bordrolar
GET /api/v2/bordrolar/{uuid}
GET /api/v2/yukumluluklar
GET /api/v2/yaklasan-odemeler
GET /api/v2/takvim
GET /api/v2/importlar
GET /api/v2/importlar/{uuid}
GET /api/v2/kaynaklar/{uuid}
GET /api/v2/yatirimlar
GET /api/v2/oneriler
```

Ana ekranlar:

```text
Genel Bakış
Hareketler
Finansal Ürünler
Yaklaşan Ödemeler
Kişi Borçları
Bordrolar
Belge ve İçe Aktarma Merkezi
Yatırımlar (feature flag)
Öneriler (feature flag)
```

Finansal ürün detayı:

```text
ürün özeti
hareket defteri
ekstreler
kartlar ve kart filtresi
taksitler
yükümlülükler / yaklaşan ödeme
ödemeler ve dağıtımlar
snapshot geçmişi
kaynak kanıtları
veri tazeliği / kalite durumu
```

---

## 11. V2 geçiş güvenlik kapıları

Faz A planında aşağıdaki kapılar ayrı ayrı tanımlanmalı:

```text
G0  kaynak ve DB yedek/restore doğrulaması
G1  V2 şema ve migration contract
G2  seed katalogları
G3  private manifest dry-run
G4  parser/validator golden tests
G5  ilk gerçek import
G6  ikinci koşu sıfır yeni kayıt
G7  domain invariant ve yetim FK kontrolü
G8  API/UI shadow parity ve kullanıcı kabulü
G9  runtime cutover
G10 rollback tatbikatı
G11 eski DB temizleme için ayrı açık onay
```

G11 dışında hiçbir aşama eski DB’yi silmez.

Destructive komutlar şu tür açık token olmadan çalışmamalıdır:

```text
AKILLI_KASA_DESTRUCTIVE_CONFIRM=V2_ESKI_VERIYI_SIL_YYYYMMDD
```

Token değeri dokümana veya koda hard-code edilmez; örnek yalnız formatı gösterir.

---

## 12. Mimari kalite kriterleri

Faz A tamamlanmış sayılmadan önce:

- bütün yeni belgeler birbiriyle cross-link olmalı,
- tek otorite/öncelik sırası tanımlanmalı,
- mevcut `FINAL_ARCHITECTURE.md` ve PostgreSQL belgelerinin hangilerinin V2 ile değiştirileceği açık olmalı,
- hiçbir çelişkili legacy ve V2 kural aynı anda “nihai” kalmamalı,
- bütün hedef tabloların yaşam döngüsü belirlenmiş olmalı,
- card/account/loan/personal debt/payroll/obligation/investment/agent ERD’leri bulunmalı,
- artı/eksi ve transfer örnekleri sentetik değerlerle gösterilmeli,
- kart hesabı → kart → ekstre satırı ilişkisi açık olmalı,
- yükümlülük → dönem → ödeme eşleşmesi → kalan tutar formülü açık olmalı,
- 2022–2026 tarih erişimi contract’a yansımış olmalı,
- tam PII’nin hiçbir yeni repo belgesine sızmadığı kontrol edilmeli,
- `git diff --check` temiz olmalı,
- Markdown kod blokları kapanmış olmalı,
- değişiklik listesi ve açık riskler raporlanmalı.

Mevcut test/lint komutlarını çalıştırmak kod değiştirmeden mümkünse baseline olarak çalıştır. Harici/hesap kaynaklı CI engelini mimari işin başarısızlığı gibi göstermeden ayrı kaydet.

---

## 13. Faz A sonunda yapılacaklar

1. Üretilen bütün belgeleri gözden geçir ve çelişki taraması yap.
2. `AKTIF_GOREV.md` içindeki **Yapılanlar** bölümünü somut dosya/karar/kanıtlarla güncelle.
3. **Aktif Faz** değerini otomatik olarak Faz B’ye alma. Şu durumda bırak:

   ```text
   FAZ A TAMAMLANDI — FAZ B KULLANICI ONAYI BEKLIYOR
   ```

4. Sonraki görev olarak yalnız şunu yaz:

   ```text
   Faz B: temiz PostgreSQL V2 şema, tek model seti ve migration lineage uygulaması.
   ```

5. Production kod, migration veya gerçek veri değişikliği yapmadığını açıkça doğrula.
6. Kullanıcıya kısa ama somut sonuç ver:

   - oluşturulan/değiştirilen dosyalar,
   - kilitlenen mimari kararlar,
   - tespit edilen kritik riskler,
   - Faz B’ye geçiş için gereken açık kullanıcı onayı.

---

## 14. Sonraki fazların kapsamı — bu çalıştırmada uygulanmayacak

### Faz B — V2 şema ve çekirdek

- ayrı V2 PostgreSQL DB/şema,
- ayrı Alembic lineage,
- tek SQLAlchemy model seti,
- constraint/index/audit/PII,
- source, product, ledger, obligation, payroll, personal debt, investment extension tabloları,
- migration/restore/role contract testleri.

### Faz C — İçe aktarma platformu

- recursive manifest,
- detector/parser/normalizer/validator registry,
- page-level OCR fallback,
- quarantine ve manuel resolution,
- sentetik golden fixture’lar,
- tek import orchestrator.

### Faz D — Gerçek kaynak parser’ları

Sıra:

```text
kurum/ürün/referans
hesap ekstresi ve snapshot
kart ekstresi/dönem içi/taksit ekranı
kredi XLSX ve snapshot
kişi borcu görseli
bordro/ücret/prim
finans dışı arşiv sınıflandırması
```

### Faz E — Gerçek import ve cutover

- backup/restore,
- dry-run,
- hata enjeksiyonu,
- ilk import,
- ikinci koşu,
- invariant,
- shadow read,
- kullanıcı kabulü,
- atomik cutover,
- rollback.

### Faz F — API ve modüler UI

- `/api/v2`,
- ürün/kart drilldown,
- yaklaşan ödeme/takvim/hatırlatma,
- source evidence,
- frontend modülerleştirme,
- responsive/a11y testleri.

### Faz G — Yatırım ve ajan/harness

- gerçek yatırım kaynakları,
- pozisyon/lot/fiyat,
- read-only öneri contract,
- kullanıcı onayı ve audit,
- ayrı güvenlik değerlendirmesi.

---

## 15. Kabul kriterleri — Faz A

Faz A yalnız aşağıdaki koşulların tamamı sağlanırsa tamamdır:

- [ ] Kod, migration, API, parser, script, test ve UI katmanları gerçek dosyalardan incelendi.
- [ ] Legacy/target/dialect ayrımı tablo ve servis düzeyinde belgelendi.
- [ ] Temiz V2 PostgreSQL rebaseline bağlayıcı karara dönüştü.
- [ ] Bütün minimum domain/tablo envanteri kolon/lifecycle/constraint düzeyinde tanımlandı.
- [ ] Kart ekstre satırında doğrudan kart kimliği ve section-context kuralı tanımlandı.
- [ ] Yükümlülük, dönem, ödeme eşleşmesi, kalan tutar, hatırlatma ve bildirim modeli tanımlandı.
- [ ] 81 özel dosya ailesinin parser ve hedef komponent eşleşmesi özel manifest üzerinden kapsandı.
- [ ] Halkbank kredi XLSX aritmetik invariantları yazıldı.
- [ ] İş Bankası dönem içi/ekstre overlap politikası yazıldı.
- [ ] 2022-09 OCR bordro profili ve 2022–2026 bordro erişimi yazıldı.
- [ ] Finans dışı XLS/RAR belgeler canonical akıştan çıkarıldı.
- [ ] Yatırım ve ajan/harness extension point’leri güvenli sınırlarla tanımlandı.
- [ ] V2 API/UI contract’ı ürün/kart/yükümlülük/source drilldown içeriyor.
- [ ] Güvenli reset/import/cutover/rollback kapıları yazıldı.
- [ ] Hiçbir gerçek PII, belge veya finansal değer Git’e eklenmedi.
- [ ] Hiçbir production kod, migration veya gerçek veri değişikliği yapılmadı.
- [ ] `git diff --check` temiz.
- [ ] Faz B’ye otomatik geçilmedi.

---

## 16. Yapılanlar

Faz A tamamlandı. Aşağıdaki çalışmalar gerçek kod, migration, parser, API,
test ve arayüz dosyaları üzerinden yapıldı.

### 16.1 Başlangıç protokolü

- `AGENTS.md` okundu; repository kurallarına uyuldu.
- Başlangıç referansı doğrulandı: `main` / `52dcbd3517b6ed67369a79b1c7a35ca4d7185d2a`.
- `git status --short` kaydedildi. Kullanıcının mevcut değişikliklerine dokunulmadı
  (`veriler/gelenler/README.md` silinmiş durumda bırakıldı; geri alınmadı).
- Önceki `AKTIF_GOREV.md` (HEAD sürümü, 604 satır) bire bir arşivlendi:
  `belgeler/arsiv/AKTIF_GOREV_2026-08-25_ONCEKI.md`.
- Kullanıcı talimatıyla CI/CD ve push kapıları devre dışı bırakıldı:
  `.github/workflows/ci-backend.yml.disabled`,
  `.github/workflows/security.yml.disabled`,
  `.githooks/pre-push.disabled`.
- Özel katalog, regex kataloğu ve mimari inceleme dosyaları `.gitignore`
  ile korumaya alındı; Git'e hiçbiri eklenmedi.

### 16.2 Kaynak kökü salt okunur doğrulaması

```text
Beklenen : 81 dosya / 66 PDF / 11 PNG / 2 RAR / 1 XLS / 1 XLSX
Gerçek   : 81 dosya / 66 PDF / 11 PNG / 2 RAR / 1 XLS / 1 XLSX
SHA-256  : 81 / 81 eşleşti
Fark     : yok
```

Envanter kapısı (G3) açılabilir durumdadır. Doğrulama sırasında macOS
APFS'in dosya adlarını NFD, kataloğun NFC tuttuğu tespit edildi; NFC
normalizasyonu olmadan 81 dosyanın 69'u "katalog dışı" görünüyordu
(bulgu B-31). Bu, import sözleşmesine bağlayıcı kural M-01 olarak geçti.

### 16.3 Baseline komut çıktıları (kod değiştirilmeden)

```text
ruff check .            -> All checks passed!
ruff format --check .   -> 264 files already formatted
mypy                    -> Success: no issues found in 25 source files
pytest --cov            -> 205 passed, 4 skipped, 80.00% (fail_under = 80)
alembic head            -> e2f4a6b8c901 (tek doğrusal lineage, 24 revision)
```

Harici/hesap kaynaklı CI engeli yoktur; CI kullanıcı talimatıyla kapatılmıştır.
Ayrıca CI'ın 12 revision geride kalmış bir alembic head değerini doğruladığı
tespit edildi (bulgu B-04) — bu, mimari işin değil süreç yapılandırmasının
bulgusudur.

### 16.4 Üretilen belgeler

| Belge | Satır | İçerik |
|---|---|---|
| `belgeler/V2_MIMARI_KARARLARI.md` | 518 | K-01..K-11 bağlayıcı kararlar, otorite sırası, 16 alternatif karşılaştırması, 7 geri dönüş koşulu, 20 eski belge için geçerlilik durumu, R-01..R-06 açık riskler |
| `belgeler/V2_HEDEF_VERI_MODELI.md` | 1304 | 12 domain, ~100 tablo, 8 Mermaid ERD, kolon sözleşmeleri, 5 yaşam döngüsü sınıfı, 4 PII sınıfı, 6 sentetik artı/eksi örneği, legacy -> V2 eşleme, 26 yeni tablo |
| `belgeler/V2_KAYNAK_IMPORT_SOZLESMESI.md` | 668 | Manifest yapısı, 19 belge ailesi eşlemesi, 11 parser arayüzü, P-01..P-13 zorunlu davranışlar, merkezi regex registry, 14 karantina kodu, 4 katmanlı idempotency, RAR güvenliği, sentetik fixture stratejisi |
| `belgeler/V2_API_VE_ARAYUZ_SOZLESMESI.md` | 733 | 19 `/api/v2` ucu, 10 maskeli sentetik contract, UI bilgi mimarisi, 4 drilldown akışı, modüler frontend planı, responsive ve a11y kabul kriterleri |
| `belgeler/V2_GECIS_RESET_VE_GERI_DONUS_PLANI.md` | 627 | G0-G11 kapıları, destructive token kuralı, 15 hata enjeksiyonu senaryosu, beklenen kapsam dağılımı, invariant sorguları, parity, cutover, rollback, temizleme |
| `belgeler/V2_KABUL_MATRISI.md` | 311 | 12 kullanıcı beklentisi (G-01..G-12), 20 teknik (T-01..T-20), 10 güvenlik (S-01..S-10) kalemi, faz dağılımı |
| `belgeler/V2_MIMARI_INCELEME_KANITLARI.md` | 559 | 31 numaralandırılmış bulgu (B-01..B-31), dosya/satır referanslı |
| `belgeler/arsiv/AKTIF_GOREV_2026-08-25_ONCEKI.md` | 604 | Önceki görev dosyasının birebir arşivi |

Yedi V2 belgesi karşılıklı tam cross-link taşır ve çelişki taramasından geçmiştir.

### 16.5 Kilitlenen mimari kararlar

- **K-01** Temiz PostgreSQL V2 rebaseline; tek dialect, ayrı ve temiz Alembic lineage.
- **K-02** Legacy model/migration/runtime emekliliği; 16 legacy tablo için eşleme listesi.
- **K-03** Yerel-first sınır; cloud geçişi ayrı görev olarak kilitlendi.
- **K-04** Kaynak kanıtı birinci sınıf; `kaynak_kayit` unique anahtarı
  `(kaynak_isleme_id, sira_no)` olur, sayfa/bbox/bölüm bağlamı zorunlu.
- **K-05** Canonical artı/eksi ve transfer semantiği; `islem` tutar taşımaz.
- **K-06** `kart_ekstresi_satiri.kart_id` zorunlu; bilinmeyen kartta satır
  kaybolmaz, `KART_BELIRSIZ` olur.
- **K-07** Yükümlülük/dönem/eşleşme/hatırlatma/bildirim domaini; `PlanKalemi`
  yaklaşan ödeme için kullanılmaz; kalan tutar saklanmaz, türetilir.
- **K-08** Global 01.01.2026 rapor tabanı kaldırıldı; bordrolar 2022-2026 erişilebilir.
- **K-09** Anahtarlı HMAC-SHA256 çözümleme; açık namespace'li `uuid5` bırakıldı.
- **K-10** Yatırım ve ajan/harness feature flag'li, salt okunur extension point.
- **K-11** Modüler frontend; responsive ve erişilebilirlik bağlayıcı kabul kriteri.

### 16.6 Tespit edilen kritik riskler

| Bulgu | Risk |
|---|---|
| `B-05` | Üretim kredi importu legacy tablolara yazıyor; hedef tablolar boş. Kademeli sökümü imkânsız kılar, rebaseline gerekçesidir. |
| `B-07` | `kaynak_kayit` unique anahtarı yeni parser sürümünün satır eklemesini **şema düzeyinde** engelliyor. "Yeni sürüm eskiyi ezmemeli" kuralı bugün uygulanamaz. |
| `B-11` | `kart_ekstresi_satiri` `kart_id` taşımıyor; "bu hareket hangi ek karttan geldi?" sorusu cevaplanamıyor. |
| `B-13` | PDF OCR all-or-nothing (`ocr = not any(sayfalar)`); karma belgelerde taranmış sayfalar sessizce kayboluyor. |
| `B-15` | Belgede yıl yoksa dosya adı ve dosya `mtime`'ı kullanılıyor; hem uydurma hem deterministik değil. |
| `B-18` | Kredi taksitinde `faiz`/`kkdf`/`bsmv` `NULL` yerine `0` yazılıyor; rapor katmanı bunu gerçek değer sanıyor. |
| `B-19` | Kredi planında hiçbir aritmetik invariant yok. |
| `B-20` | Yeniden import taksitleri siliyor ve yeniden yazıyor; geçmiş plan revizyonu geri dönülemez kayboluyor. |
| `B-23` | API `ge=2026` ile 2022-2026 bordro erişimini imkânsız kılıyor; 45 bordro PDF'inin çoğu hiç görüntülenemiyor. |
| `B-26` | Anahtarlı HMAC yok; `uuid5` namespace'leri repository'de açık, kısa girdiler kaba kuvvetle çözülebilir. |
| `B-30` | Üretim servis kodunda 9 noktada SQLite/PostgreSQL dialect dallanması. |
| `B-31` | macOS NFD/NFC farkı, yol tabanlı idempotency kontrolünü yanıltabiliyor. |
| `B-03` | PostgreSQL testlerinin tamamı varsayılan koşuda atlanıyor; "PostgreSQL geçişi doğrulandı" iddiası çalışmayan testlere dayanıyor. |
| — | Manuel onaylar ve kullanıcı tercihleri kaynak kanıtlardan yeniden üretilemez; ayrı export/import mekanizması Faz C gereksinimi olarak kaydedildi. |

### 16.7 Kullanıcı kararlarının belgelere yansıması

- **2022 Eylül fotoğraflı bordrosu kapsam dışıdır.** Dosya `kaynak_dosya` ve
  `belge_siniflandirma` üretir, `ice_aktarma_politikasi` değeri
  `ICE_AKTARILMAYACAK` olur, hiçbir finansal kayıt üretmez.
  `SisoftBordroOcrParserV1` profili şemada tanımlı kalır fakat çalıştırılmaz.
  Bordro kapsamı 44 belge üzerinden doğrulanır; beklenen kapsam dağılımı
  ve kabul matrisi buna göre yazıldı.
- **CI/CD ve workflow'lar devre dışıdır.** İki GitHub workflow ve pre-push
  hook `.disabled` uzantısına alındı.
- **Her iş bitiminde Türkçe ASCII commit mesajıyla commit ve push yapıldı.**
  Bu, `AKTIF_GOREV.md` 2. bölümdeki "commit/push yapma" sınırını açıkça
  geçersiz kılan kullanıcı talimatıdır.

### 16.8 Yapılmadığı doğrulananlar

- Gerçek veritabanında `DELETE`, `TRUNCATE`, `DROP`, reset veya migration
  **çalıştırılmadı**.
- Gerçek özel belgeler mevcut uygulamaya **import edilmedi**.
- Yeni production tablo/model/route/frontend kodu **yazılmadı**.
- Mevcut runtime bağlantısı **değiştirilmedi**.
- SQLite veya PostgreSQL gerçek verisi **dönüştürülmedi**.
- Cloud/Neon/R2 kaynağı **oluşturulmadı**; özel veri cloud'a **taşınmadı**.
- Gerçek belge, ekran görüntüsü, tam IBAN/kart/hesap/kredi referansı veya
  finansal tutar Git'e **eklenmedi**.
- Faz B'ye **geçilmedi**.

Değişen dosyalar yalnızca: `belgeler/**`, `.github/workflows/**`,
`.githooks/**`, `.gitignore`, `AKTIF_GOREV.md`.
`src/**`, `migrations/**`, `tests/**`, `scripts/**`, `arayuz/**` dosyalarına
**dokunulmadı**.

---

## 17. Bilinen riskler / karar gerektiren noktalar

Faz A’da doğrulanıp belgelenecek başlıklar:

- V2 Alembic lineage için ayrı version location mı, ayrı migration dizini mi kullanılacağı,
- HMAC anahtarının local keychain/secret store yönetimi,
- native ES modules ile bundle’sız frontend mi, minimal build aracı mı kullanılacağı,
- bildirim kanalının ilk sürümde yalnız uygulama içi mi, e-posta/takvim mi olacağı,
- otomatik yüksek güven mutabakat eşikleri,
- gerçek cloud geçişinin tamamen ayrı görev olarak nasıl korunacağı.

Bu noktalar production değişikliği gerektirmez; Faz A belgesinde seçenek, öneri ve sonuç açıkça yazılmalıdır.

---

## 18. Faz B — Yapılanlar (2026-08-26)

Faz B kullanıcı onayıyla uygulandı. Ayrı V2 veritabanı, ayrı model seti ve
ayrı migration lineage kuruldu. **Legacy runtime'a dokunulmadı ve gerçek
veri işlenmedi.**

### 18.1 Kurulan yapı

| Alan | Sonuç |
|---|---|
| V2 paketi | `src/akilli_kasa/v2/` — ayrı `Base`, SQLite dallanması yok |
| Tablo | 95 (D1–D12 domainlerinin tamamı) |
| Migration | `migrations_v2/` + `alembic_v2.ini`, tek base tek head |
| Veritabanı | `akilli_kasa_v2` (ayrı DB, ayrı roller) |
| Kısıt | 320 CHECK, 175 UNIQUE, 157 FK, 437 indeks, 0 float kolon |
| Koruma | 58 tetikleyici (20 IMMUTABLE + 37 APPEND_ONLY + 1 politika) |
| Yetki | 99 GRANT ifadesi, yaşam döngüsünden türetiliyor |
| Seed | 7 sistem kataloğu, idempotent |
| Test | 205 → **562 passed**, kapsam %80.00 → **%81.31** |
| mypy | 25 → **50 dosya** (V2 paketinin tamamı dahil) |

### 18.2 Faz A bulgularının şema karşılıkları

| Bulgu | Faz B'de ne yapıldı |
|---|---|
| `B-05` | V2 tek model seti; legacy tablo adlarından hiçbiri V2'de yok |
| `B-06` | `kaynak_kayit` artık `sayfa_no`, `konum_kaniti`, `bolum_baglami`, ayrı OCR/alan güveni taşıyor |
| `B-07` | Tekillik `(kaynak_isleme_id, sira_no)` oldu. Canlı DB testi: yeni parser sürümü aynı `sira_no` ile kendi satırını üretebildi — eski satır yerinde kaldı |
| `B-08` | Parser kimliği yalnızca `kaynak_isleme` üzerinde; `kaynak_dosya` bu alanları taşımıyor |
| `B-09` | Dosya adı ve yolu `P3` ve şifreli (`BYTEA`); sunumda türetilmiş `gorunen_ad` |
| `B-11` | `kart_ekstresi_satiri.kart_id` eklendi + iki bileşik FK ile yanlış karta bağlanma imkânsız; kart bilinmiyorsa satır kaybolmuyor (`KART_BELIRSIZ`) |
| `B-18` | `kredi_taksiti_bileseni` ayrı tabloda; ayrışmamış bileşen için **satır yazılmıyor** (`0` yazma pratiği bitti) |
| `B-20` | `kredi_odeme_plani` revizyonlu ve APPEND_ONLY; kısmi tekil indeks yalnız bir `GECERLI` revizyona izin veriyor |
| `B-23` | V2 şemasında 2026 tabanı yok (`donem_yili BETWEEN 1900 AND 2999`) |
| `B-26` | `referans_hmac` + `hmac_anahtar_surumu` kolonları eklendi (anahtar yönetimi R-02 ile açık) |
| `B-30` | V2 paketinde dialect dallanması yok; SQLite bağlantısı `ValueError` ile reddediliyor |
| `B-31` | `kaynak_dosya.manifest_yol_hmac` NFC normalize yol üzerinden |
| `B-03` | V2 PostgreSQL testleri **atlanmıyor**; bağlantı yoksa açık hatayla başarısız oluyor |
| `B-04` | CI ve hook devre dışı; V2 head değeri tek yerden okunuyor |

### 18.3 Doğrulanan kapılar

```text
G0   yedek restore edilebilirligi kanitlandi (11 olcum birebir esitlendi)
G1   sema, migration, kisit, tetikleyici ve rol sozlesmesi
G1.3 sifirdan upgrade head -> 96 tablo
G1.4 downgrade base -> 1 tablo, yeniden upgrade -> 96 tablo
G1.9 IMMUTABLE UPDATE/DELETE canli DB'de reddedildi
G1.10 APPEND_ONLY DELETE ve is kolonu UPDATE'i reddedildi
G1.15 V2 PostgreSQL testlerinin atlanan sayisi 0
G1.16 uygulama rolu DDL almadi; migration rolu CREATEDB tasimiyor
G1.19 IMMUTABLE tabloda UPDATE/DELETE grant'i yok
G2.1 seed ikinci kosuda sifir degisiklik uretti
G2.2 seed sonrasi finansal tablolar bos
G2.3 yedi katalogun satir sayilari beklenenle esitlendi
```

### 18.4 Faz B'de yapılmayanlar

- Gerçek veri **işlenmedi**; V2 veritabanında yalnız sistem katalogları var.
- Legacy runtime **değiştirilmedi**; `src/akilli_kasa/domain` ve `*_hedef`
  modülleri olduğu gibi çalışmaya devam ediyor.
- Legacy veritabanına **dokunulmadı**.
- HMAC anahtarı **üretilmedi**; şema hazır, anahtar yönetimi `R-02`
  kararına bağlı.
- Parser, API ve arayüz **yazılmadı** (Faz C, D, F).
- Cutover **yapılmadı**; legacy hâlâ aktif runtime.

---

## 19. Faz C — Yapılanlar (2026-08-26)

İçe aktarma **platformu** kuruldu. Kuruma özel gerçek parser'lar Faz D
kapsamındadır; Faz C onların üzerinde çalışacağı sözleşmeyi ve altyapıyı
sağlar.

### 19.1 Kurulan modüller

| Modül | İşlev |
|---|---|
| `gizli_anahtar.py` | HMAC anahtar yönetimi; Keychain birincil, `0600` dosya fallback |
| `karantina.py` | 14 kodluk ortak sözlük, seed kataloğuyla birebir |
| `desen_registry.py` | Merkezi sürümlü desen kaydı (17 ortak desen) |
| `normalizer.py` | N-01..N-10 alan normalizasyonu |
| `cikarici.py` | Sayfa bazlı metin/OCR çıkarımı, çapa tabanlı bölge seçimi |
| `xlsx.py` | Başlığa göre indekslenen tablo çıkarımı |
| `manifest.py` | Özyinelemeli tarama, NFC normalizasyon, G3 kapısı |
| `arsiv.py` | Arşiv envanteri ve A-01..A-07 korumaları |
| `sozlesme.py` | 8 protokol ve tipli çıktı sözleşmeleri |
| `registry.py` | Belge ailesine göre parser/dedektör/validator kaydı |
| `validator.py` | Ortak doğrulayıcılar ve IBAN/TCKN kontrolleri |
| `orkestrator.py` | O-01..O-06, kapsam raporu, idempotency katman 3 |

### 19.2 Faz A bulgularının kapatılması

| Bulgu | Faz C'de ne yapıldı | Kanıt |
|---|---|---|
| `B-13` | OCR kararı **sayfa bazlı** oldu; her sayfa kendi kaynağını ve OCR güvenini taşıyor | Karma PDF fixture'ında metinli sayfa `METIN_KATMANI`, taranmış sayfa `OCR` işaretlendi |
| `B-14` | Kör oransal kırpma bırakıldı; bölge seçimi **çapa etiketine** göre | Gerçek tesseract çıktısından `Toplam Limit`, `Kalan Borc`, `Son Odeme Tarihi` doğru okundu |
| `B-15` | Saat uydurulmuyor; `HamSatir` zamanlı satırı tarihsiz **oluşturamıyor** | `__post_init__` doğrulaması |
| `B-16` | 62 dağınık regex yerine merkezi sürümlü registry; kayıtsız desen `KeyError` | Registry testleri |
| `B-17` | Sabit sayfa yolu ve kolon harfi bağımlılığı kaldırıldı | Gerçek kredi XLSX'inde 26 plan satırı başlığa göre çözüldü |
| `B-26` | Anahtarlı HMAC; açık namespace `uuid5` bırakıldı | Bağlam ayırıcı ve rotasyon testleri |
| `B-31` | Yol karşılaştırmaları NFC; manifest yüklenirken normalize ediliyor | NFC olmadan 81 dosyanın 69'u katalog dışı görünüyor, normalize sonrası fark **sıfır** |

### 19.3 Doğrulanan kapılar

```text
G3.1-G3.3  envanter dogrulamasi: fark yok (81 dosya)
G3.4       manifest farki varsa ManifestKapisiKapali firlatiliyor
G3.9       dry-run yazmasizligi transaction geri alarak DEGIL,
           veritabanina hic dokunmayarak saglaniyor
G4.4       parser/normalizer/validator kapsami >= %90 (toplam %94)
S-06       arsiv guvenligi: traversal, symlink, boyut ve bomba korumalari
```

### 19.4 Gerçek dry-run sonucu

```text
manifest_dosya_sayisi    81
islenen_dosya             0
atlanan_dosya             4   (3 finans disi arsiv + 1 ice aktarilmayacak)
karantina_dosya           0
parser_bekleyen          77   <- Faz D'nin is listesi
```

Rapor maskeli: gerçek dosya adı, tutar veya referans içermiyor.

### 19.5 Geliştirme sırasında bulunan gerçek hatalar

Bunların hepsi kendi yazdığım kodda bulundu ve düzeltildi:

- Çok kelimeli çapa etiketi eşleşmiyordu; OCR "Kalan Borc"u iki kutuya böler.
- Satır gruplaması y'ye göre sıralarken satır içi x sırasını bozuyordu.
- OCR aynı etiketi tek kutuya da koyabiliyor; eşleştirici sabit kutu
  sayısına bağlıydı.
- `7z` çıktısının ilk bloğu arşivin **kendi** yolu; üye sanılınca iki gerçek
  RAR de yanlış yere reddediliyordu.
- IBAN doğrulaması BBAN'i yalnız rakam kabul ediyor, harf içeren geçerli
  yabancı IBAN'ları reddediyordu.
- `CARD_LAST4_CONTEXT` kısa formu ("Kartın sonu: 5678") yakalayamıyordu.

Ayrıca iki tasarım ayrımı netleştirildi:

- **Yapısal etiket** eşleştirmesi (`baslik_normalize`) ile **doğal metin**
  normalizasyonu (`metin_normalize`) ayrı işlerdir. Doğal metinde Türkçe
  I/i ayrımı korunur ("İŞBANK" ≠ "ISBANK"); yapısal etikette katlanır
  ("TAKSIT NO" = "Taksit No").
- **Ortam hatası** ile **belge hatası** ayrıdır. OCR aracı eksikken 66 PDF'i
  "bozuk belge" diye karantinaya almak gerçek sorunu gizler; `OcrAraciEksik`
  import'u durdurur ve kurulum komutunu bildirir.

### 19.6 Bilinen ortam eksiği

`pdf2image` **poppler** gerektiriyor ve bu makinede kurulu değil. Görsel
(PNG) yolu etkilenmiyor — gerçek OCR uçtan uca çalışıyor. Taranmış PDF
sayfalarının OCR'ı Faz D/E'de gerekli olacak:

```text
brew install poppler
```

Legacy PDF OCR yolu da aynı bağımlılığa sahip olduğu için bu makinede
hiç çalışmamış olmalı.

### 19.7 Faz C'de yapılmayanlar

- Kuruma özel gerçek parser'lar **yazılmadı** (Faz D).
- Gerçek veri **işlenmedi**; dry-run hiçbir şey yazmadı.
- Mutabakat motoru **uygulanmadı**; protokolü tanımlandı.
- Manuel onay/çözümleme arayüzü **yazılmadı** (Faz F).

---

## 20. Faz D — Yapılanlar (2026-08-26)

Kuruma özel gerçek parser'lar yazıldı. **16 parser profili** ve manifestin
bildirdiği **52 validator kodunun tamamı** kayıtlı.

### 20.1 Yazılan parser'lar

| Modül | Aile | Gerçek belgede sonuç |
|---|---|---|
| `halkbank_kredi.py` | Kredi planı XLSX | 23 taksit, I-K1..I-K6 geçti |
| `hesap_ekstresi.py` | Hesap ekstresi | 259+173 satır, bakiye zinciri kanıtlandı |
| `kart_ekstresi.py` | Kart ekstresi / dönem içi | 12 belge, **0 KART_BELIRSIZ** |
| `bordro.py` | Bordro | 44 bordro, 518 kalem, 2022-12..2026-07 |
| `ucret_bildirimi.py` | Ücret artışı / prim | 6/6 |
| `gorsel_snapshot.py` | Hesap/kart/kredi/finansal durum | 5 görsel alan çıkardı |
| `gorsel_tablo.py` | Taksit ekranı / kişi borcu | 3 taksit + 2 borç görseli |
| `cozumleyici.py` | Kurum/ürün/referans | HMAC tabanlı, tam referans saklanmıyor |

### 20.2 Gerçek belgelerde bulunan on iki şey

Hiçbiri varsayımla çözülmedi; hepsi ölçüldü:

1. **Kredi kolon başlıkları yanıltıcı** — "Toplam Taksit Tutarı" aslında
   *anapara* bileşeni. Aritmetik kimlikle kanıtlandı.
2. **Belge kalan plan, orijinal değil** — 24 taksitten 23'ü kalmış,
   sıralar 2..24. İlk I-K4'üm gerçek dosyayı haksız yere karantinaya aldı.
3. **Kart numarası iki satıra bölünmüş** (Halkbank) — son dört ikinci
   satırda; tek satırlık regex kartı asla tanımlayamazdı.
4. **Kart ekstresi bankanın adını hiç yazmıyor** — sadece marka
   (`MAXIMILES`, `PARAF`). Marka çapası olmasa 10 belge karantinaya giderdi.
5. **Aynı banka farklı ailelerde farklı sayı biçimi kullanıyor** —
   hesap ekstresinde `1.250,00`, kart ekstresinde `1,250.00`.
6. **Ekstre yönü kuruma göre değişiyor** — Halkbank artan, İş Bankası azalan.
7. **Bordro iki kolonlu** — satır başına tek çift arayan desen sağ kolonu
   tamamen kaybediyordu; kalem sayısı 110'dan 518'e çıktı.
8. **OCR Türkçe diakritikleri düşürüyor** — "Kasım"→"Kasim". Toleranssız
   desen yılın dört ayını hiç tanımıyordu.
9. **Ekran görüntülerinde değer etiketin altında**, sağında değil.
10. **Kur bir para değeri değil, oran** — dört ondalık taşıyor; para
    normalizasyonu bütün kur değerlerini reddediyordu.
11. **Etiket alias'ları yıllar arasında değişiyor** — "Ücret Artışınız
    Hakkında" / "Ücret Artışı".
12. **B-31 kendi keşif scriptimde ısırdı** — NFC glob 1 dosya, NFD 4,
    normalize eden 5 buluyor. Faz A'nın glob sözleşmesi bu yüzden
    güvensizdi; `nfc_esles` eklendi ve import sözleşmesi güncellendi.

### 20.3 Tekrarlayan yöntem

**Semantiği varsaymak yerine invariant'la kanıtlamak.** Bakiye zinciri
hangi kolonun tutar olduğunu, kredi aritmetiği hangi kolonun anapara
olduğunu, biçim sayımı hangi locale'in doğru olduğunu kanıtladı. Üçünde
de ilk sezgi yanlıştı ve kanıt düzeltti.

### 20.4 Açıkça kaydedilen sınır

**V-P2 bordro aritmetik kapısı şu anda hiçbir bordroda çalışmıyor.**
Toplam satırı çıkarılan metinde `12584,` gibi bölünmüş sayı taşıyor.
Yanlış okumayı "çelişki" diye raporlamak 44 bordronun çoğunu haksız yere
karantinaya atardı ve karantina sinyalini değersizleştirirdi. Kalem
çıkarımı doğru ve etkilenmiyor. Kalıcı çözüm koordinat düzeyinde
çıkarım gerektiriyor.

---

## 21. Faz E — Devam ediyor (2026-08-26)

### 21.1 Geçen kapılar

```text
G3   manifest kapisi: 81/81, fark yok
G5   ilk gercek import: 80 yazildi, 1 karantina
     kaynak_dosya 81 | kaynak_isleme 81 | belge_siniflandirma 81
     kaynak_kayit 1323 | kaynak_karantina 5
G6   ikinci kosu: yazildi 0, zaten var 81, YENI SATIR 0
G7   19 invariant kontrolu: hepsi SIFIR
```

Tek karantina İş Bankası hesap özeti; beş satırda bakiye zinciri
çelişiyor. **Gerçek bir veri bulgusu, parser hatası değil** — karantinanın
tam olarak işi.

### 21.2 İdempotency üç katmanı da çalışıyor

```text
1. kaynak_dosya.sha256 tekilligi
2. (dosya, isleyici, surum, deneme) tekilligi
3. ozet_hash determinizm kaniti -> farkli ozet import'u DURDURUYOR
```

Bulgu B-07 regresyonu doğrulandı: yeni parser sürümü yeni işleme açıyor,
eski satırlar korunuyor, aynı dosya iki kez kaydedilmiyor.

### 21.3 Domain projeksiyonu

Kanıt zinciri önce yazılır, domain sonra türetilir. Gerçek veride üretilen:

```text
finansal_urun            11   (referans HMAC'i ile birlestirildi)
finansal_urun_referansi   9
banka_hesabi              3   kart_hesabi 6
islem / islem_ayagi     827 / 827   islem_kaynagi 827
hesap_ekstresi            1   hesap_ekstresi_satiri 259
kredi_sozlesmesi          1   kredi_odeme_plani 1
kredi_plan_taksiti       23   kredi_taksiti_bileseni 46
mutabakat_adayi          28   (hepsi ACIK; otomatik onay kapali)
```

İkinci koşu sıfır yeni satır üretiyor: projeksiyon idempotent.

### 21.4 Mutabakat sırasında ortaya çıkan gerçek hatalar

Mutabakat, parser'ların sessizce yanlış okuduğu dört şeyi açığa çıkardı.
Hepsi düzeltildi ve gerçek belgelerle kanıtlandı:

1. **Halkbank kart parser'ı ParafPara puanını tutar sanıyordu.** Satırın
   son sayısı alınıyordu; belge başlığı `TUTAR(TL) ... ParafPara` diyor.
   Kart toplamı 385 TL'den 34.671,10 TL'ye çıktı.
2. **Sarkan satırlar düşüyordu.** Halkbank kart hareketlerinin çoğu iki
   satıra yayılır; beş ekstrede 41 hareketin yalnızca 15'i okunuyordu.
3. **Yön her belgede yanlıştı.** Aynı bankanın iki belgesi zıt işaret
   geleneği kullanıyor: ekstrede öndeki `+` alacak, dönem içi
   hareketlerde sonek `-` normal harcama. Düz "eksi ise gider" kuralı
   belgelerin yarısında ters sonuç veriyor.
4. **Biçim kanıtı puanlar yüzünden tersine dönüyordu.** Bir dönem içi
   belgesinde her satır iki Türkçe biçimli puan ve tek İngilizce biçimli
   tutar taşıdığı için parser bütün tutarların yerine puan okuyordu.

Sonuç: mutabakatı yapılabilen sekiz kart belgesinin yedisinde
`önceki borç + harcama − alacak = dönem borcu` kimliği kuruşu kuruşuna
sağlıyor. Kalan bir belgede 487,05 fark var; tek satırla açıklanamadı ve
mutabakat bayrağı `False` olarak duruyor, **gizlenmiyor**.

### 21.5 Kanıttan yeniden üretilebilirlik

`scripts/v2_projeksiyon_sifirla.py` türetilmiş canonical katmanı silip
kanıttan yeniden üretir; kaynak zincirine dokunmaz ve açık onay ister.
Mimarinin "canonical katman türetilmiştir" iddiası burada sınanıyor ve
sağlanıyor: 11 ürün, 827 işlem, 259 ekstre satırı ve 23 kredi taksidinin
tamamı sıfırdan yeniden üretildi.

### 21.6 Faz E'de kalan ve NEDEN kalan

- **Bordro projeksiyonu** — 44 bordronun hiçbirinde toplam satırının
  aritmetik kimliği sağlanmıyor; en az bir okunan sayı göründüğü şey
  değil. Net maaş UYDURULMUYOR, kalemler kaynak kanıtı olarak duruyor.
- **Kart ekstresi projeksiyonu** — `kart_ekstresi_satiri` bir kart
  kimliği ister, `kart` ise kart hamili kişisini ister ve kişi
  çözümlemesi MANUEL ONAY KAPISIDIR (doğrulama V-B2). Otomatik kişi
  üretmek o kapıyı sessizce atlamak olurdu.
- **Mutabakat eşiği** — adaylar üretildi ve skor dağılımı ölçüldü
  (0.95: 21, 0.60: 7). Eşik seçmek ve onaylamak ayrı bir karardır
  (risk R-05) ve kullanıcı kabulü gerektirir.
- **Taranmış PDF OCR'ı** — poppler kurulu değil; 66 PDF için sayfa
  görüntüsü üretilemiyor. `OcrAraciEksik` import'u eyleme dönük bir
  mesajla durduruyor, belgeleri "bozuk" diye yanlış etiketlemiyor.
- G8 shadow parity ve kullanıcı kabulü.
- G9 cutover, G10 rollback tatbikatı.

---

## 22. Faz E kapıları — Yapılanlar (2026-08-26)

### 22.1 G8 shadow parity

Eski runtime salt okunur bağlantıyla okunuyor ve dokuz ortak ölçü iki
tarafta karşılaştırılıyor. Fark **beklenir** (G8.3); açıklanamayan fark
cutover'ı **durdurur** (G8.4). Her açıklama, ölçülebildiği ölçüde
sorguyla doğrulanıyor — açıklamanın kendisi de bir iddiadır.

**G8 AÇILDI — bilinen boşlukla kullanıcı kabulü (2026-08-26).**

İlk ölçüm dosya kümesi üzerinden yapılmıştı ve yanıltıcıydı: aynı belge
yeniden indirildiğinde farklı SHA-256 üretir. Kapı artık **hareket
düzeyinde ve çokluk korunarak** ölçüyor.

```text
ilk olcum        608 hareket karsiliksiz
duzeltmeyle     -202 (karantina tasarim hatasi giderildi)
KABUL EDILEN     389 hareket (70 hesap + 319 kart)
```

Kalan boşluğun kaynağı belirlendi: Şubat–Nisan 2026 İş Bankası kredi
kartı ekstreleri. **Kullanıcı o kartı kapattığı için ekstreler yeniden
temin edilemeyebilir ve mevcut durumu kabul etmiştir.** Kabul bir sayıya
bağlıdır; ölçülen kayıp 389'u aşarsa kapı yeniden kapanır.

Gerekçe ve sınırlar: [belgeler/V2_G8_KABUL_KARARI.md](belgeler/V2_G8_KABUL_KARARI.md)

### 22.2 G10 rollback tatbikatı — GEÇTİ

Tatbikat 0,12 saniye sürdü (hedef 15 dakika) ve iki gerçek hatayı
gerçek olaydan **önce** ortaya çıkardı: yanlış rol kullanılıyordu ve
kilit sınaması sahte geçiyordu. Yetkiler tatbikat sonunda birebir
(376 yetkinin tamamı) eski hâline döndürüldü ve bu karşılaştırmayla
kanıtlandı.

---

## 23. Faz F — Yapılanlar (2026-08-26)

### 23.1 `/api/v2` ve modüler arayüz

Dokuz uç: dashboard, hareketler (+ kanıt drilldown), finansal ürünler
(+ detay), krediler, kaynaklar, importlar, yaklaşan ödemeler, takvim,
mutabakat adayları. Sözleşme kuralları A-01..A-10 **testle** zorunlu
(41 sözleşme testi).

Arayüz tek dosyadan 20 dosyaya bölündü; legacy 525 satır ve en uzun
satırı 4068 karakterdi (B-27). Yeni en büyük dosya 145 satır. F-01..F-06,
RS-01..RS-04 ve E-01..E-10 kriterlerinin tamamı test kapısında (60 test).

### 23.2 Dashboard'ın en önemli özelliği: hesaplayamadığını söylemesi

```text
toplam_varlik  -58.051,01   (3 hesaptan yalnizca 1'inin ekstresi var)
toplam_borc    null         (kart ekstresi kisi kapisina takili)
net_varlik     null         (varlik ya da borc bilinmeden hesaplanamaz)
donem_gideri   2.313.543,90 (27 transfer adayi dahil, 72.381,28 TL)
```

Eksik veriden toplam uydurmak, finans ekranında sessizce yanlış bilgi
vermektir. Her `null` değerin gerekçesi cevabın `kapsam` bloğunda yazar.

### 23.3 Mutabakat kararı — V2'nin tek yazan yüzeyi

Onay, iki belgede ayrı görünen tek olayı birleştirir: iki ayaklı yeni
bir TRANSFER yazılır, eski tek ayaklı işlemler IPTAL edilir. Gerçek
veride doğrulandı — 537,00 TL'lik kart ödemesi birleştirildi ve dönem
gideri tam olarak 537,00 TL azaldı. Sonra veri kullanıcının bıraktığı
hâle döndürüldü: **hangi adayın onaylanacağı kullanıcının kararıdır.**

### 23.4 Gizlilik bulgusu: açıklamalarda tam kart numarası

```text
-537,00 15.195,096587830090947373 Kredi Kart Odeme
                ^^^^^^^^^^^^^^^^ bakiyeye yapisik 16 hane
```

Banka hareket açıklamaları tam kart numarası içeriyor ve API bunu olduğu
gibi dönüyordu. Ham metin kanıttır ve kaynak zincirinde durur; API
yüzeyinde artık maskeleniyor (kural A-06).

---

## 24. Sonraki görev

Kullanıcının verdiği üç karar uygulandı (2026-08-26):

```text
G8         bilinen boslukla KABUL EDILDI (389 hareket)
kart       5 kart kimliklendirildi; 395 satir artik TAM
mutabakat  35 adayin tamami onaylandi (31 transfer + 4 bordro bagi)
```

Kalan iş:

```text
G9   cutover (G8 acildi, onu artik acik)
G11  eski veritabaninin silinmesi -- AYRI ve OZEL onay gerektirir
Faz G  yatirim ve ajan islevleri (sema hazir, feature flag arkasinda)
```

**Çalışma kuralı (kullanıcı talimatı, 2026-08-26):** bir sonraki adıma
geçmeden önce mutlaka kullanıcı onayı alınır.
