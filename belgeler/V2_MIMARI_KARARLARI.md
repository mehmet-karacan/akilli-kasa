# V2 Mimari Kararlari

**Durum:** FAZ A — BAGLAYICI
**Tarih:** 2026-08-25
**Referans commit:** `main` / `52dcbd3517b6ed67369a79b1c7a35ca4d7185d2a`

Bu belge Akilli Kasa V2 mimarisinin **tek otoritesidir**. Buradaki kararlar
Faz B ve sonrasinda yeniden tartisilmaz; yalnizca 12. bolumdeki geri donus
kosullari altinda degistirilir.

Her karar `belgeler/V2_MIMARI_INCELEME_KANITLARI.md` icindeki numarali
bulgulara (`B-xx`) dayanir.

---

## 1. Otorite sirasi

V2 kabul edildikten sonra gecerli oncelik sirasi:

```text
1. belgeler/V2_MIMARI_KARARLARI.md          (bu belge — en yuksek otorite)
2. belgeler/V2_HEDEF_VERI_MODELI.md
3. belgeler/V2_KAYNAK_IMPORT_SOZLESMESI.md
4. belgeler/V2_API_VE_ARAYUZ_SOZLESMESI.md
5. belgeler/V2_GECIS_RESET_VE_GERI_DONUS_PLANI.md
6. belgeler/V2_KABUL_MATRISI.md             (durum takibi)
7. belgeler/V2_MIMARI_INCELEME_KANITLARI.md (kanit; karar uretmez)
```

Iki belge celisirse ustteki kazanir. Bir belge ile **kod** celisirse, celiski
kanit belgesine kaydedilir ve kod duzeltilir; belge kodun yanlisini
mesrulastirmaz.

---

## 2. Mevcut durum ve dogrulanmis problemler

Faz A incelemesi, mevcut yapinin gorunen olgunlugunun buyuk olcude
belge duzeyinde kaldigini gostermistir.

| # | Problem | Kanit |
|---|---|---|
| P1 | Legacy ve hedef tablolar ayni runtime model setinde yasiyor (16 legacy + 74 hedef, 12 kavramda cift tablo) | B-05, bolum 3 |
| P2 | Uretim ice aktarma yolu legacy tablolara yaziyor; hedef tablolar bos duruyor | B-05 |
| P3 | Kaynak kanit zinciri sayfa/bbox tasimiyor ve yeni parser surumunu yapisal olarak engelliyor | B-06, B-07, B-08 |
| P4 | `belge_siniflandirma`, `kaynak_urun_eslesmesi`, `kaynak_kisi_eslesmesi` tablolari hic yok | B-10 |
| P5 | Kart ekstresi satiri karta baglanamiyor; ek/sanal kart sorusu cevaplanamiyor | B-11, B-12 |
| P6 | PDF OCR all-or-nothing; karma belgelerde veri sessizce kayboluyor | B-13 |
| P7 | Regex 26 module dagilmis, merkezi surumlu registry ve zorunlu validator yok | B-16 |
| P8 | Kredi plani aritmetik invariant tasimiyor, bilesenler `0` olarak uyduruluyor | B-18, B-19 |
| P9 | Yeniden import destructive: taksitler silinip yeniden yaziliyor | B-20 |
| P10 | Global 01.01.2026 tabani dort katmanda tekrarlanmis; 2022-2026 bordro erisimi API duzeyinde imkansiz | B-22..B-25 |
| P11 | Anahtarli HMAC yok; deterministik kimlik acik namespace'li `uuid5` ile uretiliyor | B-26 |
| P12 | Uretim servis kodunda SQLite/PostgreSQL dialect dallanmasi (7+2 nokta) | B-30 |
| P13 | Yukumluluk, bildirim, yatirim ve ajan domainleri hic yok | bolum 3 |
| P14 | Frontend tek dosya (112 KB, 4 068 karakterlik satirlar) | B-27, B-28 |
| P15 | mypy uygulamanin %20'sinden azini goruyor; PostgreSQL testleri varsayilan kosuda atlaniyor | B-01, B-03 |

---

## 3. Karar K-01 — Temiz PostgreSQL V2 rebaseline

**Karar.** Kavramsal olarak dogru hedef modeller korunur; fizikselde temiz ve
bos bir PostgreSQL V2 veritabani/semasi kurulur.

**Gerekce.** P1 ve P2 birlikte degerlendirildiginde kademeli sokum mumkun
degildir: legacy set olu kod degil, uretim ice aktarma yolunun tasiyicisidir
(B-05). Ayni kavram icin iki tablo tutan bir semada her sorgu "hangi tablo
dogru?" sorusunu tasir; bu belirsizlik rapor katmanina ve API'ye sizar.

**Baglayici alt kurallar.**

- Legacy ve hedef tablolar **ayni runtime model setinde yasamayacaktir**.
- Eski migration gecmisi audit icin **silinmeden** korunur; V2 ayri ve temiz
  bir Alembic lineage kullanir.
- Production runtime'da SQLite/PostgreSQL dialect dallanmasi kalmayacaktir
  (P12). Tek hedef PostgreSQL'dir.
- Eski SQLite/PostgreSQL veritabanlari, V2 kabul edilene kadar **salt okunur
  geri donus kaynagi** olarak durur.
- Gercek kullanici verisi eski turetilmis veritabanindan kor kopyalanmaz;
  saglanan 81 kaynak kanittan yeniden uretilir.
- Kategori, kurum, deger birimi, rol/yetki, parser profili ve karantina kodu
  gibi sistem kataloglari **seed** olarak korunur ve kullanici finansal
  verisinden ayri yonetilir.

**Reddedilen alternatifler.**

| Alternatif | Ret gerekcesi |
|---|---|
| Legacy tablolari yerinde donusturmek (in-place migration) | Legacy veri zaten turetilmis ve kanitsizdir; donusturmek yanlis veriyi kalicilastirir |
| Legacy ve hedef seti bir sure birlikte yasatmak | P1'in ta kendisi; her okuma noktasinda ikili otorite uretir |
| SQLite'i ikinci desteklenen hedef olarak surdurmek | P12; her rapor fonksiyonunu iki kez yazmayi ve test etmeyi zorunlu kilar |
| Yeni bir repository acmak | Audit izi, migration gecmisi ve belge surekliligi kaybolur |

---

## 4. Karar K-02 — Legacy model, migration ve runtime emekliligi

**Karar.** Asagidaki legacy tablolar V2'de **bulunmayacaktir**; her biri icin
hedef karsiligi V2_HEDEF_VERI_MODELI belgesindeki esleme tablosunda tanimlidir.

```text
hesap            -> banka_hesabi / kart_hesabi / kredi_sozlesmesi (ayrisir)
kredi            -> kredi_sozlesmesi
kredi_taksiti    -> kredi_plan_taksiti + kredi_taksiti_bileseni
kategori         -> kategori_tanimi
kural            -> kategori_esleme_kurali
kural_uygulama   -> kural_uygulama_kaydi
mutabakat_adayi  -> mutabakat_adayi (V2 sozlesmesiyle yeniden tanimlanir)
isyeri           -> isyeri (V2 sozlesmesi) + karsi_taraf ayrimi
isyeri_alias     -> isyeri_alias
bordro           -> bordro_kaydi + bordro_kalemi
ucret_bildirimi  -> ucret_bildirimi_kaniti
yan_hak_cuzdani  -> yan_hak_tanimi + bordro_yan_hak
yan_hak_hareketi -> bordro_yan_hak
borc_kalemi      -> kisi_borc_iliskisi + kullandirim/odeme/degerleme
plan_kalemi      -> butce_plani + butce_kalemi
islem            -> islem (V2 sozlesmesi; ayaklariyla birlikte tek modulde)
islem_kaynagi    -> islem_kaynagi (V2 sozlesmesi)
kaynak_dosya     -> kaynak_dosya (V2 sozlesmesi; yol/ad gizlilik sinifi eklenir)
kaynak_isleme    -> kaynak_isleme (parser kimliginin tek otoritesi)
kaynak_kayit     -> kaynak_kayit (sayfa/bbox/isleme zorunlu)
```

**Emeklilik kurali.** `src/akilli_kasa/domain/models.py` V2'de kaldirilir.
Canonical hareket modeli tek modulde toplanir; `islem` ile `islem_ayagi`nin
farkli modullerde yasadigi bugunku bolunme (B-05 bolumu) sona erer.

**Ayni kavram icin hem legacy hem V2 tablo birakilmasi yasaktir.**

---

## 5. Karar K-03 — Yerel-first / cloud siniri

**Karar.** V2 tamamen yerel calisir. Cloud gecisi bu mimarinin kapsaminda
degildir ve ayri bir gorev olarak korunur.

- Veritabani: yerel PostgreSQL.
- Belge deposu: yerel dosya sistemi.
- OCR: yerel (`tesseract`).
- HMAC anahtari: yerel secret store (bkz. K-09).
- Neon, R2, D1, Hyperdrive veya baska bir cloud kaynagi **olusturulmaz**.
- Gercek belge, tam kimlikleyici veya finansal tutar hicbir kosulda cloud'a,
  ucuncu taraf servise veya ajan prompt'una gonderilmez.

Cloud gecisi ancak V2 kabul edildikten, tam veri kapsami dogrulandiktan ve
ayri bir guvenlik degerlendirmesi yapildiktan sonra ayri gorev olarak acilir.
Mevcut `belgeler/POSTGRESQL_*` cloud hazirlik belgelerinin cloud bolumleri
V2 ile birlikte **askiya alinir** (bkz. bolum 13).

---

## 6. Karar K-04 — Kaynak kaniti birinci sinif vatandas

**Karar.** Baglayici zincir su sekildedir ve atlanamaz:

```text
kaynak_dosya
  -> kaynak_isleme
    -> belge_siniflandirma
      -> kaynak_kayit
        -> urun/kisi cozumleme
          -> mutabakat
            -> canonical islem veya domain snapshot/plani
```

**Baglayici alt kurallar.**

- `kaynak_dosya` ve `kaynak_kayit` **immutable**'dir. `UPDATE` ve `DELETE`
  uygulanmaz (P9 / B-20'nin dogrudan cevabi).
- `kaynak_kayit` unique anahtari **`(kaynak_isleme_id, sira_no)`** olur.
  Bugunku `(kaynak_dosya_id, sira_no)` anahtari yeni parser surumunu yapisal
  olarak engellemektedir (B-07). Yeni surum yeni bir `kaynak_isleme` acar ve
  kendi satir kumesini uretir; eski satirlar yerinde kalir.
- Parser kimligi yalnizca `kaynak_isleme` uzerinde tutulur. `kaynak_dosya`
  uzerindeki `parser_adi`/`parser_surumu` alanlari kaldirilir (B-08).
- Her `kaynak_kayit` satiri **sayfa numarasi**, **bounding box veya satir
  ordinali** ve **alan bazli ham kanit** tasir (B-06).
- Her finansal sonuc ya bir `kaynak_kayit` referansi ya da acik bir manuel
  kanit kaydi tasir. Kanitsiz finansal kayit uretilemez.
- Dosya SHA-256'si idempotency'nin **ilk** katmanidir, tek katmani degildir.
  Belgeler arasi ayni olay icin ayrica mutabakat gerekir (ornegin donem ici
  hareket belgesi ile sonraki kart ekstresinin ortusmesi).
- Ayni belge icindeki ayni tarih/tutar/aciklama satirlari **mesrudur**;
  `sira_no` (source row ordinal) korunur ve tekillestirme icin kullanilmaz.

---

## 7. Karar K-05 — Canonical arti/eksi ve transfer semantigi

**Karar.**

- `islem` **ekonomik olay basligidir**; kendi basina yon veya tutar tasimaz.
- Urun etkisi `islem_ayagi` ile tutulur. Bir olayin birden cok ayagi olabilir.
- Banka hesabinda varlik artisi `+`, azalis `-` gosterilir.
- Kart gorunumunde harcama `-`, iade/odeme `+` gosterilir.
- Transfer, kaynak urunde `-` ve hedef urunde `+` gorunur; **iki ayri canonical
  islem degildir**. Finansal toplamda bir kez sayilir.
- Kart odemesi gelir/gider degil **transferdir**.
- Kredi kalan borcu veya kredi kullandirim toplami **tek seferlik gider
  degildir**.
- Bordro belgesi, banka maas hareketini **ikinci kez gelir yapmaz**;
  `bordro_odeme_eslesmesi` ile ayni olaya baglanir.
- Snapshot/limit/bakiye/borc bilgisi **finansal islem degildir**;
  yalnizca `*_goruntusu` tablolarina yazilir.

Sentetik ornekler V2_HEDEF_VERI_MODELI belgesinin ilgili bolumundedir.

---

## 8. Karar K-06 — Kart hesabi ve kart ayrimi

**Karar.**

- `kart_hesabi`: borc/ekstre sozlesmesi. Limit, kesim gunu, son odeme gunu,
  donem borcu burada yasar.
- `kart`: fiziksel/sanal (`kart_formu`), asil/ek (`hamil_turu`) ve kart hamili
  kimligi (`kart_hamili_kisi_id`).
- **`kart_ekstresi_satiri` dogrudan nullable `kart_id` tasir.** Bu, Faz A'nin
  en somut sema karari ve kabul kriteridir (B-11).
- Is Bankasi `SANAL KART NO` / `EK KART NO` bolum basliklari bir **section
  context** durum makinesiyle sonraki satirlara tasinir (B-12). Bolum baglami
  `kaynak_kayit` ham kanitinda da saklanir.
- Kart bilinmiyorsa satir **kaybedilmez**: `kart_id` `NULL` kalir, satir kart
  hesabina baglanir ve kalite durumu `KART_BELIRSIZ` olur.
- `KART_BELIRSIZ` bir hata degil, gorunur bir kalite durumudur; arayuzde
  filtrelenebilir ve manuel cozumlemeye acilir.
- Urun detayinda hem kart hesabi geneli hem tekil kart filtreleri bulunur.

---

## 9. Karar K-07 — Yukumluluk, vade, kalan odeme ve bildirim

**Karar.** `PlanKalemi` aylik butcedir ve **yaklasan odeme modeli olarak
kullanilmaz**. V2'de butce (`butce_plani`, `butce_kalemi`) ile yukumluluk
kesin olarak ayrilir.

Yeni domain:

```text
yukumluluk
yukumluluk_donemi
yukumluluk_islem_eslesmesi
hatirlatma_kurali
bildirim_teslimati
```

Turler:

```text
KART_EKSTRESI  KART_TAKSITI  KREDI_TAKSITI
KISI_BORCU     DUZENLI_ODEME  DIGER
```

Durumlar:

```text
BEKLIYOR  KISMI_ODENDI  ODENDI  GECIKMIS  IPTAL  BELIRSIZ
```

**Baglayici kurallar.**

- Kaynaktan bilinmeyen vade veya taksit **uydurulmaz**; durum `BELIRSIZ` olur.
- Asgari odeme ve toplam odeme **ayri alanlardir**; asgari odeme bir islem
  degildir.
- Kalan tutar dogrulanmis odeme dagitimlarindan **turetilir**, elle girilmez.
- Tarih var ama saat yoksa vade saati uydurulmaz. Bildirim saati bir
  **kullanici kuralidir** (`hatirlatma_kurali`), belge verisi degildir.
- Varsayilan zaman dilimi `Europe/Istanbul`. Butun `timestamptz` degerleri
  UTC saklanir, sunumda yerel zamana cevrilir.
- Bildirimler `(yukumluluk_donemi, hatirlatma_kurali)` cifti icin
  **idempotent/deduplicated** olmalidir.

---

## 10. Karar K-08 — Tarih kapsami

**Karar.** Global `01.01.2026` rapor baslangici **kaldirilir**.

- `analiz/service.py` icindeki `RAPOR_BASLANGICI` sabiti ve
  `ValueError("Raporlama 01.01.2026 tarihinde baslar")` kapisi kaldirilir.
- `api/routes.py` icindeki 8 endpoint'teki `Query(2026, ge=2026)` kisiti
  kaldirilir. Alt sinir, ilgili domainin veriden turetilmis en erken
  tarihidir.
- Dashboard'un **varsayilan** donemi current year olabilir; bu bir sunum
  tercihidir, bir veri kisiti degildir.
- Bordrolar **2022-2026** erisilebilir olmalidir.
- Gorev/icap arsivi 2019-2021 olsa bile finansal rapora **girmez**;
  yalnizca `kaynak_*` ve `belge_siniflandirma` uretir.
- Her endpoint kendi domainine uygun tarih araligini kullanir; tek bir global
  taban yoktur.

---

## 11. Karar K-09 — Tam kimlikleyiciler ve gizlilik

**Karar.**

- Tam IBAN, kart, hesap ve kredi referansi uygulama tablolarinda ve loglarda
  **acik metin tutulmaz**.
- Sunum degeri: **maskeli deger + son dort**.
- Deterministik cozumleme: **gizli anahtarli HMAC-SHA256**. Bugunku acik
  namespace'li `uuid5` yaklasimindan vazgecilir (B-26); kisa girdiler icin
  kaba kuvvetle cozulebilirdir.
- HMAC anahtari repository'ye veya veritabanina **duz metin yazilmaz**;
  yerel secret store'da tutulur (bkz. bolum 14, R-02).
- Dosya adi tek basina urun kimligi **degildir**; belge icerigiyle dogrulanir.
- `kaynak_dosya.orijinal_ad` ve `saklanan_yol` alanlari gizlilik sinifi
  tasir; log ve API cevabinda maskelenir (B-09).
- Gercek absolute yol `.env`, log veya Git'e yazilmaz.
- Ham belge ve tam PII ajan prompt/loglarina gonderilmez.

---

## 12. Karar K-10 — Yatirim ve ajan/harness siniri

**Karar.** Her iki domain de V2 semasinda **extension point** olarak tanimlanir,
Faz A'da veri uretmez.

Yatirim:

```text
yatirim_hesabi  yatirim_araci  yatirim_islemi
yatirim_lotu    yatirim_pozisyon_goruntusu  piyasa_fiyati
```

Ajan/Hermes/Harness:

```text
ajan_baglanti_profili  ajan_calistirma  onerim_istegi
onerim                 onerim_kaniti    onerim_onayi
```

**Baglayici guvenlik sinirlari.**

- Ilk erisim **salt okunurdur**.
- Ajan, acik kullanici onayi olmadan **hicbir finansal kaydi degistiremez**.
  Onay `onerim_onayi` kaydiyla kanitlanir.
- Her `onerim`; veri kesim zamani, kullanilan kanit (`onerim_kaniti`),
  model/harness surumu ve aciklama tasir.
- Ham belge ve tam PII ajan prompt/loglarina **gonderilmez**; ajana yalnizca
  maskeli ve toplulastirilmis gorunum verilir.
- Her iki domain de **feature flag** arkasindadir ve varsayilan kapalidir.
- Gercek entegrasyon Faz G kapsamindadir ve **ayri kullanici onayi** gerektirir.

---

## 13. Karar K-11 — Frontend

**Karar.**

- Mevcut tasarim dili korunabilir; kirilma noktasi gorsel degil yapisaldir.
- `arayuz/index.html` icindeki CSS, state, API, feature ve component kodlari
  ayri dosyalara ayrilir (B-27).
- Framework zorunlu **degildir**; native ES modules yeterlidir (bkz. R-03).
- Finansal urun kartlari tiklanabilir detay akisina donusur (B-28).
- Kaynak kaniti, mutabakat durumu ve veri tazeligi **gorunur** olur.
- Mobil, erisilebilirlik ve klavye kullanimi **baglayici kabul kriteridir**,
  iyilestirme degil.

---

## 14. Kabul edilen ve reddedilen alternatifler ozeti

| Konu | Kabul edilen | Reddedilen | Gerekce |
|---|---|---|---|
| Veritabani gecisi | Temiz V2 rebaseline | In-place migration, cift set | K-01 |
| Alembic | Ayri temiz lineage, eski gecmis korunur | Eski zincire ekleme, gecmisi silme | K-01 |
| Dialect | Yalniz PostgreSQL | SQLite'i ikinci hedef tutmak | P12 |
| Kaynak kayit tekilligi | `(kaynak_isleme_id, sira_no)` | `(kaynak_dosya_id, sira_no)` | B-07 |
| Kaynak veri yasam dongusu | Append-only | Delete + reinsert | B-20 |
| Kart-satir bagi | `kart_ekstresi_satiri.kart_id` (nullable) | Yalniz kart hesabi bagi | B-11 |
| Bilinmeyen kart | `NULL` + `KART_BELIRSIZ` | Satiri atmak / tahmin etmek | K-06 |
| Bilinmeyen bilesen tutari | `NULL` | `0` yazmak | B-18 |
| OCR | Sayfa bazli fallback | Belge bazli all-or-nothing | B-13 |
| Regex | Merkezi surumlu registry | Parser dosyalarina dagilmis desenler | B-16 |
| Deterministik kimlik | Anahtarli HMAC-SHA256 | Acik namespace'li `uuid5` | B-26 |
| Tarih tabani | Domain bazli, veriden turetilmis | Global 2026 sabiti | B-22..B-25 |
| Yaklasan odeme | `yukumluluk` + `yukumluluk_donemi` | `plan_kalemi`i yeniden kullanmak | K-07 |
| Manifest yol karsilastirmasi | NFC normalize zorunlu | Ham string karsilastirmasi | B-31 |
| Frontend | Native ES modules, moduler dosyalar | Tek dosya; zorunlu framework | B-27 |
| Yatirim/ajan | Feature flag'li extension point | Faz A'da gercek entegrasyon | K-10 |

---

## 15. Geri donus kosullari

Bu kararlar asagidaki durumlarda **ve yalnizca acik kullanici onayiyla**
yeniden acilir:

| Kosul | Etkilenen karar | Aksiyon |
|---|---|---|
| G5 ilk gercek import sonrasi kanit kapsami %100'un altinda kalirsa | K-01, K-04 | Eksik aile icin ayri parser gorevi acilir; rebaseline geri alinmaz |
| G6 ikinci kosuda sifirdan farkli yeni finansal kayit uretilirse | K-04 | Cutover durur; idempotency hatasi duzeltilene kadar V2 kabul edilmez |
| G7 domain invariant veya yetim FK ihlali bulunursa | K-01, K-05 | Sema duzeltilir, migration yeniden uretilir |
| G8 shadow parity'de aciklanamayan finans farki cikarsa | K-01 | Cutover yapilmaz; eski runtime aktif kalir |
| PostgreSQL yerel kurulumu surdurulebilir olmaktan cikarsa | K-01 dialect kurali | Ayri gorev acilir; SQLite dallanmasi kendiliginden geri gelmez |
| Yerel secret store kullanilamaz hale gelirse | K-09 | Import durdurulur; anahtarsiz cozumlemeye **donulmez** |
| Kullanici bildirim kanalini genisletmek isterse | K-07 | `bildirim_teslimati` kanal alani genisletilir; sema degismez |

**Geri donulmeyecek kararlar:** K-04 (legacy emekliligi), K-06
(`kart_ekstresi_satiri.kart_id`), K-09 (acik metin kimlikleyici yasagi) ve
K-10 (ajan salt okunur siniri). Bunlar guvenlik ve veri butunlugu
kararlaridir; kolaylik gerekcesiyle geri alinmazlar.

---

## 16. Eski belgelerin durumu

| Belge | Durum | Aciklama |
|---|---|---|
| `FINAL_ARCHITECTURE.md` | **KISMEN GECERLI** | Turkce adlandirma, para icin `Decimal`, `eval()` yasagi ve katman ayrimi ilkeleri gecerlidir. Legacy tablo listesi ve "nihai otorite" iddiasi V2 ile **gecersizdir**; otorite bu belgedir |
| `POSTGRESQL_HEDEF_VERI_MODELI.md` | **DEGISTIRILDI** | Yerine `V2_HEDEF_VERI_MODELI.md` |
| `POSTGRESQL_NIHAI_TABLO_TASARIM_PLANI.md` | **DEGISTIRILDI** | Yerine `V2_HEDEF_VERI_MODELI.md` |
| `POSTGRESQL_GECIS_VE_DOGRULAMA_PLANI.md` | **DEGISTIRILDI** | Yerine `V2_GECIS_RESET_VE_GERI_DONUS_PLANI.md` |
| `POSTGRESQL_GECIS_ANA_TAKIP_PLANI.md` | **DEGISTIRILDI** | Ayni |
| `POSTGRESQL_SEMA_ANAYASASI.md` | **KISMEN GECERLI** | Kolon sirasi, `id`/`uuid`/audit blogu ve mekanik `aktif_mi` eklememe disiplini V2'de **korunur**; tablo listesi gecersizdir |
| `POSTGRESQL_KAYNAK_ISLEM_SOZLUGU.md` | **DEGISTIRILDI** | Yerine `V2_KAYNAK_IMPORT_SOZLESMESI.md` |
| `POSTGRESQL_KATEGORI_MUTABAKAT_SOZLUGU.md` | **KISMEN GECERLI** | Kategori agaci ve mutabakat skorlama yaklasimi korunur |
| `POSTGRESQL_KIMLIK_YETKI_VE_DENETIM_TASARIM_PLANI.md` | **GECERLI** | RBAC, `denetim_olayi` allowlist'i ve `kullanici` merkezli audit bagi V2'de aynen korunur (B-26 olumlu bulgusu) |
| `POSTGRESQL_KURUM_SOZLUGU.md` | **GECERLI** | `kurum` / `kurum_birimi` sozlesmesi korunur |
| `POSTGRESQL_PERSONEL_BORDRO_SOZLUGU.md` | **KISMEN GECERLI** | Tablo sozlesmesi korunur; 2026 tarih tabani kaldirilir (K-08) |
| `POSTGRESQL_RAPOR_SNAPSHOT_SOZLUGU.md` | **KISMEN GECERLI** | Snapshot append-only ilkesi korunur; `net_varlik_goruntusu` eklenir |
| `POSTGRESQL_GUVENLIK_VE_VERI_YONETISIMI.md` | **KISMEN GECERLI** | Maskeleme ve log redaction korunur; anahtarli HMAC bolumu eklenir (K-09) |
| `POSTGRESQL_PG1_UYUMLULUK.md`, `POSTGRESQL_PG2_TEMEL_SEMA.md` | **ARSIV** | V2 rebaseline ile fiziksel karsiligi kalmadi; audit icin korunur |
| `POSTGRESQL_FINANSAL_DOMAIN_SOZLUGU.md` | **KISMEN GECERLI** | Terminoloji korunur; yukumluluk/yatirim terimleri eklenir |
| `PANEL_*`, `DASHBOARD_TASARIMI.md` | **KISMEN GECERLI** | Tasarim dili korunur; bilgi mimarisi `V2_API_VE_ARAYUZ_SOZLESMESI.md` ile degistirilir |
| `BANKA_HAREKETLERI_HAZIRLIK.md` | **DEGISTIRILDI** | Yerine `V2_KAYNAK_IMPORT_SOZLESMESI.md` |
| `P0_BASELINE.md`, `GUVENLI_YAYIN.md`, `RUNBOOK/**` | **GECERLI** | Operasyonel; V2 ile celismiyor |
| `arastirma/**`, `kararlar/**` | **ARSIV** | Arastirma raporu emir degildir (AGENTS.md md. 3) |

**Hicbir eski belge silinmez.** Durum etiketi bu tabloda tutulur.
Faz B'de ilgili belgelerin bas kismina durum notu eklenir.

---

## 17. Acik riskler ve karar gerektiren noktalar

Asagidaki basliklar Faz A'da secenekleriyle birlikte kaydedilmis, **onerilen
secenek** belirtilmistir. Hicbiri uretim degisikligi gerektirmez.

### R-01 — V2 Alembic lineage yerlesimi

| Secenek | Arti | Eksi |
|---|---|---|
| Ayri `version_locations` (`migrations/versions_v2/`) | Tek `alembic.ini`, tek komut seti | Iki lineage ayni dizin agacinda; karistirma riski |
| Tamamen ayri migration dizini + ikinci `alembic_v2.ini` | Lineage'lar fiziksel olarak ayrik; eski gecmis dokunulmadan durur | Iki komut seti, iki `env.py` bakimi |

**Oneri:** Ayri migration dizini + ikinci ini. K-01 "eski migration gecmisi
audit icin korunacak" karariyla en dusuk karistirma riskini bu secenek verir.
**Karar:** Faz B basinda kesinlesir.

### R-02 — HMAC anahtar yonetimi

| Secenek | Arti | Eksi |
|---|---|---|
| macOS Keychain | Isletim sistemi korumasi, kullanici oturumuna bagli | Platforma bagli; CI/headless kosuda ek is |
| Yerel dosya (`~/.config/akilli-kasa/`, `0600`) + env yolu | Basit, tasinabilir | Disk sifrelemesine bagimli |
| `.env.postgres.local` benzeri yerel env | Mevcut desenle tutarli | Yanlislikla commit riski en yuksek |

**Oneri:** macOS Keychain birincil, `0600` dosya fallback. Env degiskeni
yalnizca **yol** tasir, anahtarin kendisini tasimaz.
**Karar:** Faz B G2 kapisinda kesinlesir.

### R-03 — Frontend build araci

| Secenek | Arti | Eksi |
|---|---|---|
| Native ES modules, build yok | Sifir toolchain, yerel-first ile tutarli | Kaynak sayisi artinca HTTP istegi artar |
| Minimal build (esbuild/vite) | Bundle, minify, dev server | Node bagimliligi, yeni dependency (AGENTS.md md. 8) |

**Oneri:** Native ES modules ile baslanir. Olcum bir sorun gosterirse
minimal build ayri gorev olarak acilir.
**Karar:** Faz F basinda kesinlesir.

### R-04 — Bildirim kanali

| Secenek | Arti | Eksi |
|---|---|---|
| Yalnizca uygulama ici | Disari veri cikmaz; yerel-first ile tam uyumlu | Uygulama acik degilse hatirlatma gorulmez |
| E-posta | Uygulamadan bagimsiz erisim | Finansal ozet disari cikar; SMTP sirri gerekir |
| Takvim (`.ics`) | Yerel takvimle butunlesme | Iptal/guncelleme senkronizasyonu karmasik |

**Oneri:** Ilk surumde **yalnizca uygulama ici**. `bildirim_teslimati.kanal`
alani diger kanallara acik tasarlanir, fakat uygulanmaz.
**Karar:** Faz F'de kesinlesir.

### R-05 — Otomatik mutabakat esikleri

| Secenek | Arti | Eksi |
|---|---|---|
| Otomatik onay yok, hepsi manuel | En guvenli | 81 belge icin operasyonel yuk |
| Yuksek esik (tarih birebir + tutar birebir + urun kesin) otomatik | Gurultuyu ciddi azaltir | Yanlis eslesme riski dusuk ama sifir degil |
| Skor tabanli esik (`>= 0.95`) otomatik | Esnek | Skorun kalibrasyonu veri gerektirir |

**Oneri:** Ilk importta **otomatik onay kapali**. G5 sonrasi gercek eslesme
dagilimi olculur, esik G8 oncesi veriye dayali secilir. Bugun esik uydurmak,
tam da mimarinin yasakladigi "kanitsiz karar"dir.
**Karar:** G5 ciktisiyla kesinlesir.

### R-06 — Cloud gecisinin korunmasi

**Oneri:** Cloud, V2 kabul edilene kadar bu repository'de **hicbir kod yolu
acmaz**. Mevcut `operasyon/cloud.py` ve cloud pilot scriptleri V2'de
tasinmaz; audit icin git gecmisinde kalir. Cloud gecisi ayri bir
`AKTIF_GOREV` ile ve ayri guvenlik degerlendirmesiyle acilir.
**Karar:** Kilitli (K-03).

---

## Ilgili belgeler

- [V2_HEDEF_VERI_MODELI.md](V2_HEDEF_VERI_MODELI.md)
- [V2_KAYNAK_IMPORT_SOZLESMESI.md](V2_KAYNAK_IMPORT_SOZLESMESI.md)
- [V2_API_VE_ARAYUZ_SOZLESMESI.md](V2_API_VE_ARAYUZ_SOZLESMESI.md)
- [V2_GECIS_RESET_VE_GERI_DONUS_PLANI.md](V2_GECIS_RESET_VE_GERI_DONUS_PLANI.md)
- [V2_KABUL_MATRISI.md](V2_KABUL_MATRISI.md)
- [V2_MIMARI_INCELEME_KANITLARI.md](V2_MIMARI_INCELEME_KANITLARI.md)
