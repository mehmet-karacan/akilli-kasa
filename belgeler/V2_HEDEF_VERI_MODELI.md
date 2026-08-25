# V2 Hedef Veri Modeli

**Durum:** FAZ A — BAGLAYICI
**Otorite:** [V2_MIMARI_KARARLARI.md](V2_MIMARI_KARARLARI.md) bu belgenin ustundedir.
**Kanit:** [V2_MIMARI_INCELEME_KANITLARI.md](V2_MIMARI_INCELEME_KANITLARI.md)

Bu belge V2 PostgreSQL semasinin tam sozlesmesidir. Her tablo icin amac,
yasam dongusu, anahtarlar, kisitlar, indeks, guncelleme politikasi, audit ve
PII sinifi tanimlidir.

---

## 1. Sema anayasasi

Mevcut `POSTGRESQL_SEMA_ANAYASASI.md` disiplini V2'de korunur ve genisletilir.

### 1.1 Kolon sirasi

Her tabloda kolonlar su sirayla tanimlanir:

```text
1. id                       BIGINT GENERATED ALWAYS AS IDENTITY, PK
2. dis anahtarlar           mantiksal sahiplik sirasina gore
3. is alanlari              domaine ozel
4. uuid                     UUID, UNIQUE, degismez dis kimlik
5. audit blogu              olusturulma_zamani, olusturan_kullanici_id,
                            (guncellenebilir tablolarda) guncellenme_zamani,
                            guncelleyen_kullanici_id
```

`uuid` audit blogundan hemen once gelir ve **degismez**dir. API disariya
`id` degil `uuid` verir.

### 1.2 Mekanik alan yasagi

`aktif_mi`, `silindi_mi` ve `durum` alanlari her tabloya mekanik olarak
eklenmez. Yalnizca tablonun gercek bir yasam dongusu varsa tanimlanir ve
o zaman `CHECK` ile deger kumesi kapatilir.

### 1.3 Tipler

| Kavram | Tip | Kural |
|---|---|---|
| Para | `NUMERIC(18,2)` | `float` **yasaktir** |
| Kur / oran | `NUMERIC(18,8)` | |
| Zaman damgasi | `TIMESTAMPTZ` | UTC saklanir, `Europe/Istanbul` sunulur |
| Tarih (saatsiz) | `DATE` | Saat **uydurulmaz** |
| Para birimi | `CHAR(3)` | ISO 4217 |
| Maskeli referans | `CHAR(4)` | Yalniz son dort basamak |
| Keyed hash | `CHAR(64)` | HMAC-SHA256 hex |
| Serbest kanit | `JSONB` | Sema disi ham alan kaniti |

### 1.4 Yasam dongusu siniflari

| Sinif | Anlam | UPDATE | DELETE |
|---|---|---|---|
| `IMMUTABLE` | Yazildiktan sonra hicbir alani degismez | Yasak | Yasak |
| `APPEND_ONLY` | Yeni satir eklenir, eski satir degismez | Yasak | Yasak |
| `DURUM_GECISLI` | Yalniz tanimli durum gecisleri guncellenir | Kisitli | Yasak |
| `KATALOG` | Seed/referans veri, kullanici verisi degil | Serbest | Kisitli |
| `MUTABLE` | Kullanici tarafindan duzenlenebilir kayit | Serbest | Soft |

`IMMUTABLE` ve `APPEND_ONLY` tablolarda `UPDATE`/`DELETE` engeli veritabani
seviyesinde **trigger** ile uygulanir; uygulama katmani tek savunma degildir.

### 1.5 PII siniflari

| Sinif | Anlam | Log | API | Ajan |
|---|---|---|---|---|
| `P0` | PII degil (katalog, kod, sayac) | Serbest | Serbest | Serbest |
| `P1` | Dolayli tanimlayici (maskeli son dort, kurum kodu) | Serbest | Serbest | Serbest |
| `P2` | Kisisel/finansal icerik (tutar, tarih, aciklama, kisi adi) | **Yasak** | Yetkiyle | Toplulastirilmis |
| `P3` | Hassas kimlikleyici (dosya adi, saklama yolu, ham metin, ham OCR) | **Yasak** | **Yasak** | **Yasak** |

`P3` alanlar API cevabinda hicbir kosulda yer almaz; yalnizca yetkili
"Belge ve Ice Aktarma Merkezi" ekraninda maskeli ozet olarak gosterilir.

### 1.6 Genel kisitlar

- Butun `NUMERIC` para alanlarinda isaret politikasi tablo bazinda `CHECK`
  ile kapatilir. "Serbest isaret" hicbir tabloda kabul edilmez.
- Butun `durum` alanlari `CHECK ... IN (...)` ile kapatilir; serbest metin
  durum yasaktir.
- Butun dis anahtarlar `ON DELETE RESTRICT` varsayilanindadir. `CASCADE`
  yalnizca `IMMUTABLE` olmayan tekniksel bag tablolarinda ve acik gerekceyle
  kullanilir.
- Her tabloda `olusturan_kullanici_id` -> `kullanici(id)` bagi bulunur.
  Sistem kaynakli kayitlar `sistem` kullanicisina baglanir; `NULL` audit
  yoktur.

---

## 2. Domain haritasi

```mermaid
graph TD
    D1[D1 Kimlik ve denetim]
    D2[D2 Kurum ve finansal urun]
    D3[D3 Kaynak, belge, karantina]
    D4[D4 Hesap kanitlari]
    D5[D5 Kart kanitlari]
    D6[D6 Kredi kanitlari]
    D7[D7 Canonical hareket ve mutabakat]
    D8[D8 Kisi borcu]
    D9[D9 Personel ve bordro]
    D10[D10 Butce, yukumluluk, bildirim]
    D11[D11 Snapshot ve rapor]
    D12[D12 Yatirim ve oneri]

    D1 --> D2
    D1 --> D3
    D2 --> D4
    D2 --> D5
    D2 --> D6
    D3 --> D4
    D3 --> D5
    D3 --> D6
    D3 --> D8
    D3 --> D9
    D4 --> D7
    D5 --> D7
    D6 --> D7
    D8 --> D7
    D9 --> D7
    D5 --> D10
    D6 --> D10
    D8 --> D10
    D7 --> D10
    D7 --> D11
    D10 --> D11
    D2 --> D12
    D7 --> D12
    D11 --> D12
```

**Okuma kurali.** Ok yonu bagimlilik yonudur: D7 canonical hareket, D4/D5/D6
kanitlari olmadan uretilemez. D12 yalnizca okur; hicbir domaine yazmaz.

---

## 3. D1 — Kimlik ve denetim

Bu domain mevcut `src/akilli_kasa/kimlik/models.py` ve `guvenlik/denetim.py`
tasariminin **dogrudan devamidir**; Faz A incelemesi bu katmani saglam
bulmustur (B-26 olumlu bulgusu). V2'de tablo sozlesmesi degismez.

| Tablo | Amac | Yasam dongusu | PII |
|---|---|---|---|
| `kisi` | Gercek kisi kimligi (kullanici, personel, kart hamili, borc tarafi ortak koku) | `MUTABLE` | `P2` |
| `kullanici` | Oturum acabilen aktor; butun audit baglari buraya gider | `DURUM_GECISLI` | `P2` |
| `kullanici_kimlik_saglayici` | Dis kimlik saglayici bagi (`issuer`, `subject_hash`) | `DURUM_GECISLI` | `P1` |
| `rol` | RBAC rol katalogu | `KATALOG` | `P0` |
| `yetki` | Yetki kodu katalogu | `KATALOG` | `P0` |
| `rol_yetki` | Rol-yetki bagi | `KATALOG` | `P0` |
| `kullanici_rol` | Zaman araligi tasiyan rol atamasi | `APPEND_ONLY` | `P1` |
| `denetim_olayi` | Alan allowlist'li denetim gunlugu | `IMMUTABLE` | `P1` |

**Baglayici kurallar.**

- Ayri `aktor` tablosu **kullanilmaz**; audit dogrudan `kullanici`ya gider.
- `denetim_olayi.ozet` `JSONB` alani `guvenlik/denetim.py` icindeki olay bazli
  allowlist'ten gecmeden yazilamaz. `ham_metin`, `ham_veri`, `iban`,
  `kart_numarasi`, `token`, `parola` anahtar parcalari yasaklidir.
- `kullanici_rol` append-only'dir: rol sonlandirmak icin satir silinmez,
  `gecerlilik_bitisi` tasiyan yeni satir kapanisi yazilir.
- `kisi` tekilligi ad benzerligiyle **otomatik** kurulmaz; kisi cozumlemesi
  ilk importta manuel onay kapilidir (bkz. D8 ve import sozlesmesi).

```mermaid
erDiagram
    kisi ||--o| kullanici : "olabilir"
    kullanici ||--o{ kullanici_kimlik_saglayici : "baglanir"
    kullanici ||--o{ kullanici_rol : "atanir"
    rol ||--o{ kullanici_rol : "atanir"
    rol ||--o{ rol_yetki : "tasir"
    yetki ||--o{ rol_yetki : "tasir"
    kullanici ||--o{ denetim_olayi : "uretir"
```

---

## 4. D2 — Kurum ve finansal urun

| Tablo | Amac | Yasam dongusu | PII |
|---|---|---|---|
| `kurum` | Banka/isveren/kurum katalogu | `KATALOG` | `P0` |
| `kurum_birimi` | Sube, kanal veya urun ailesi birimi | `KATALOG` | `P0` |
| `finansal_urun` | Butun urunlerin ortak kimligi (hesap, kart hesabi, kredi, yatirim hesabi) | `DURUM_GECISLI` | `P1` |
| `finansal_urun_sahibi` | Urun-kisi sahiplik bagi, zaman araligiyla | `APPEND_ONLY` | `P1` |
| `finansal_urun_referansi` | Maskeli referans kaniti (`HESAP_SONU`, `KART_SONU`, `KREDI_SONU`) | `APPEND_ONLY` | `P1` |
| `banka_hesabi` | Vadesiz/vadeli hesap sozlesmesi | `DURUM_GECISLI` | `P1` |
| `ek_hesap` | Hesaba bagli kredili mevduat (ek hesap) sozlesmesi | `DURUM_GECISLI` | `P1` |
| `kart_hesabi` | Kart borc/ekstre sozlesmesi | `DURUM_GECISLI` | `P1` |
| `kart` | Fiziksel/sanal, asil/ek kart ve hamil kimligi | `DURUM_GECISLI` | `P1` |
| `kredi_sozlesmesi` | Kredi sozlesmesi basligi | `DURUM_GECISLI` | `P1` |

### 4.1 `finansal_urun_referansi` — anahtarli cozumleme eklentisi

Mevcut tablo (`finansal_urun/models.py:141`) korunur, **iki kolon eklenir**:

| Kolon | Tip | Kural |
|---|---|---|
| `referans_hmac` | `CHAR(64)` | Tam referansin HMAC-SHA256'si; deterministik cozumleme anahtari |
| `hmac_anahtar_surumu` | `SMALLINT` | Anahtar rotasyonunda hangi anahtarla uretildigi |

```text
UNIQUE (referans_hmac, hmac_anahtar_surumu)
CHECK  (length(referans_hmac) = 64)
INDEX  ix_finansal_urun_referansi_hmac (referans_hmac)
```

**Gerekce (B-26).** Bugun deterministik cozumleme acik namespace'li `uuid5`
ile yapilmaktadir ve kisa girdiler icin kaba kuvvetle geri cozulebilir.
`referans_hmac` gizli anahtarla uretilir; anahtar veritabaninda ve
repository'de **bulunmaz**. Tam referans hicbir kolonda saklanmaz — yalnizca
`referans_sonu` (son dort) sunum icin, `referans_hmac` eslestirme icin tutulur.

### 4.2 `kart` — degismeyen sozlesme

Mevcut model (`banka_kart/models.py:164`) V2'de **aynen korunur**. Faz A
incelemesi bu tabloyu dogru bulmustur: `kart_formu IN ('FIZIKSEL','SANAL')`,
`hamil_turu IN ('ASIL','EK')`, `kart_hamili_kisi_id`, `yeniledigi_kart_id`
zinciri ve `hesap_xor_gecerli` kisiti gereksinimleri karsilar.

Eksik olan tablo degil, **satir bagidir** (bkz. D5 / `kart_ekstresi_satiri`).

```mermaid
erDiagram
    kurum ||--o{ kurum_birimi : "icerir"
    kurum ||--o{ finansal_urun : "sunar"
    finansal_urun ||--o{ finansal_urun_sahibi : "sahiplik"
    finansal_urun ||--o{ finansal_urun_referansi : "maskeli referans"
    kisi ||--o{ finansal_urun_sahibi : "sahip"
    finansal_urun ||--o| banka_hesabi : "ozellesir"
    finansal_urun ||--o| kart_hesabi : "ozellesir"
    finansal_urun ||--o| kredi_sozlesmesi : "ozellesir"
    banka_hesabi ||--o{ ek_hesap : "tasir"
    kart_hesabi ||--o{ kart : "icerir"
    banka_hesabi ||--o{ kart : "banka karti"
    kisi ||--o{ kart : "hamil"
```

---

## 5. D3 — Kaynak, belge ve karantina

Faz A'nin en cok degisen domaini budur. Bugunku zincir (B-06, B-07, B-08,
B-10) yeni parser surumunu yapisal olarak engellemekte ve sayfa/bbox kaniti
tasimamaktadir.

| Tablo | Amac | Yasam dongusu | PII |
|---|---|---|---|
| `kaynak_dosya` | Fiziksel kaynak belgenin degismez kimligi | `IMMUTABLE` | `P3` |
| `kaynak_isleme` | Bir dosyanin bir parser surumuyle bir kez islenmesi | `DURUM_GECISLI` | `P1` |
| `belge_siniflandirma` | Isleme sonucu belirlenen belge ailesi ve guven skoru | `APPEND_ONLY` | `P1` |
| `kaynak_kayit` | Belgeden cikan tek ham satir; sayfa ve konum kanitiyla | `IMMUTABLE` | `P3` |
| `belge_karantina_nedeni` | Makine okunur karantina kodu katalogu | `KATALOG` | `P0` |
| `kaynak_karantina` | Bir isleme veya kayitin karantina kaydi | `APPEND_ONLY` | `P2` |
| `kaynak_urun_eslesmesi` | Kaynak kaydin hangi finansal urune cozuldugu | `APPEND_ONLY` | `P1` |
| `kaynak_kisi_eslesmesi` | Kaynak kaydin hangi kisiye cozuldugu | `APPEND_ONLY` | `P2` |

### 5.1 `kaynak_dosya` — kolon sozlesmesi

| Kolon | Tip | Kisit | PII |
|---|---|---|---|
| `id` | `BIGINT IDENTITY` | PK | `P0` |
| `sha256` | `CHAR(64)` | `UNIQUE`, `NOT NULL` | `P0` |
| `boyut_bayt` | `BIGINT` | `CHECK > 0` | `P0` |
| `mime_turu` | `VARCHAR(100)` | | `P0` |
| `uzanti` | `VARCHAR(10)` | `NOT NULL` | `P0` |
| `manifest_yol_hmac` | `CHAR(64)` | `UNIQUE`, NFC normalize edilmis goreli yolun HMAC'i | `P1` |
| `orijinal_ad_sifreli` | `BYTEA` | Yerel anahtarla sifreli; yalniz yetkili ekranda cozulur | `P3` |
| `saklanan_yol_sifreli` | `BYTEA` | Ayni | `P3` |
| `gorunen_ad` | `VARCHAR(120)` | Maskeli/turetilmis gosterim adi (ornek: `Kart ekstresi 2026-03`) | `P1` |
| `ilk_gorulme_zamani` | `TIMESTAMPTZ` | `NOT NULL` | `P0` |
| `uuid` | `UUID` | `UNIQUE` | `P0` |
| `olusturulma_zamani` | `TIMESTAMPTZ` | `DEFAULT now()` | `P0` |
| `olusturan_kullanici_id` | `BIGINT` | FK `kullanici(id)` | `P0` |

**Degisiklikler ve gerekceleri.**

- `durum`, `parser_adi`, `parser_surumu`, `islenme_zamani`, `hata_ozeti`
  kolonlari **kaldirildi**. Bunlar dosyanin degil **islemenin** ozelligidir
  ve bugun her yeniden islemede uzerine yaziliyordu (B-08). Tamami
  `kaynak_isleme` uzerinde yasar.
- `orijinal_ad` ve `saklanan_yol` acik metinden sifreli alana tasindi (B-09).
  Gercek dosya adlari kurum, urun ve donem bilgisi tasimaktadir.
- `manifest_yol_hmac` eklendi. Manifest karsilastirmasi ham string yerine
  **NFC normalize edilmis** yolun HMAC'i uzerinden yapilir (B-31). NFC
  normalizasyonu olmadan macOS APFS'te 81 dosyanin 69'u "yeni dosya"
  gorunmektedir.
- Tablo `IMMUTABLE`'dir. Ayni dosya yeniden yuklenirse yeni satir acilmaz;
  `sha256` tekilligi ilk idempotency katmanidir.

### 5.2 `kaynak_isleme` — kolon sozlesmesi

| Kolon | Tip | Kisit |
|---|---|---|
| `id` | `BIGINT IDENTITY` | PK |
| `kaynak_dosya_id` | `BIGINT` | FK, `INDEX` |
| `onceki_isleme_id` | `BIGINT NULL` | FK `kaynak_isleme(id)` — surum zinciri |
| `isleyici_adi` | `VARCHAR(100)` | Parser profil adi |
| `isleyici_surumu` | `VARCHAR(30)` | |
| `deneme_no` | `INTEGER` | `CHECK > 0` |
| `calistirici_turu` | `VARCHAR(30)` | `CHECK IN ('MANUEL','TOPLU','YENIDEN_ISLEME')` |
| `durum` | `VARCHAR(20)` | `CHECK IN ('BASLADI','TAMAMLANDI','BASARISIZ','KARANTINA')` |
| `baslama_zamani` / `bitis_zamani` | `TIMESTAMPTZ` | |
| `hata_kodu` | `VARCHAR(50)` | `belge_karantina_nedeni.kod` ile hizali |
| `uretilen_kayit_sayisi` | `INTEGER` | `CHECK >= 0` |
| `ozet_hash` | `CHAR(64)` | Uretilen kayit kumesinin deterministik ozeti |

```text
UNIQUE (kaynak_dosya_id, isleyici_adi, isleyici_surumu, deneme_no)
INDEX  ix_kaynak_isleme_durum (durum, baslama_zamani)
```

`ozet_hash` ikinci kosu dogrulamasinin (G6) temelidir: ayni dosya + ayni
parser surumu ayni `ozet_hash` uretmelidir. Farkli `ozet_hash`
determinizm ihlalidir ve import durdurur.

### 5.3 `kaynak_kayit` — kolon sozlesmesi

| Kolon | Tip | Kisit | PII |
|---|---|---|---|
| `id` | `BIGINT IDENTITY` | PK | `P0` |
| `kaynak_isleme_id` | `BIGINT` | FK, `NOT NULL`, `INDEX` | `P0` |
| `belge_siniflandirma_id` | `BIGINT` | FK, `NOT NULL` | `P0` |
| `sira_no` | `INTEGER` | `CHECK > 0` — source row ordinal | `P0` |
| `sayfa_no` | `INTEGER NULL` | `CHECK > 0` | `P0` |
| `konum_kaniti` | `JSONB NULL` | bbox `{x0,y0,x1,y1}` veya tablo `{satir,kolon}` | `P1` |
| `ham_metin` | `TEXT` | | `P3` |
| `ham_alanlar` | `JSONB` | Alan bazli ham kanit (`{"tutar_ham":"1.234,56", ...}`) | `P3` |
| `cikarim_guveni` | `NUMERIC(5,4) NULL` | `CHECK BETWEEN 0 AND 1` — alan cikarim guveni | `P0` |
| `ocr_guveni` | `NUMERIC(5,4) NULL` | `CHECK BETWEEN 0 AND 1` — OCR motor guveni | `P0` |
| `islem_zamani` | `TIMESTAMPTZ NULL` | Belgeden okunan zaman; **turetilmez** | `P2` |
| `islem_tarihi` | `DATE NULL` | Saat yoksa yalniz tarih | `P2` |
| `tutar` | `NUMERIC(18,2) NULL` | Ham isaretiyle | `P2` |
| `para_birimi` | `CHAR(3) NULL` | | `P0` |
| `aciklama` | `TEXT NULL` | | `P2` |
| `kayit_turu` | `VARCHAR(30)` | `CHECK` ile kapali kume | `P0` |
| `bolum_baglami` | `JSONB NULL` | Kart bolum basligi vb. tasinan baglam | `P1` |

```text
UNIQUE (kaynak_isleme_id, sira_no)
INDEX  ix_kaynak_kayit_zaman   (islem_zamani)
INDEX  ix_kaynak_kayit_tutar   (tutar)
INDEX  ix_kaynak_kayit_sinif   (belge_siniflandirma_id)
```

**Kritik degisiklikler.**

1. **Unique anahtar `(kaynak_isleme_id, sira_no)` oldu.** Bugunku
   `(kaynak_dosya_id, sira_no)` (B-07) yeni parser surumunun satir
   eklemesini yapisal olarak engellemektedir. Yeni surum yeni bir
   `kaynak_isleme` acar; eski satirlar yerinde ve degismeden kalir.
2. **`sayfa_no` ve `konum_kaniti` eklendi** (B-06). Her satir hangi sayfada
   ve nerede bulundugunu tasir; arayuzde kanit gosterimi bunlara dayanir.
3. **`cikarim_guveni` ve `ocr_guveni` ayri tutulur.** OCR motoru yuksek
   guvenle yanlis alan okuyabilir; kritik alan guveni bagimsiz olculur.
4. **`islem_zamani` ve `islem_tarihi` ayrildi.** Belgede saat yoksa
   `islem_zamani` `NULL` kalir ve saat **uydurulmaz** (B-15).
5. **`bolum_baglami` eklendi.** Is Bankasi `SANAL KART NO` / `EK KART NO`
   bolum basligi bu alanda tasinir (B-12) ve kart cozumlemesinin kanitidir.
6. Tablo `IMMUTABLE`'dir; `UPDATE`/`DELETE` trigger ile engellenir (B-20).

### 5.4 `belge_siniflandirma`

| Kolon | Tip | Kisit |
|---|---|---|
| `id` | `BIGINT IDENTITY` | PK |
| `kaynak_isleme_id` | `BIGINT` | FK, `UNIQUE` — isleme basina bir siniflandirma |
| `belge_ailesi` | `VARCHAR(60)` | `CHECK` ile kapali kume (bkz. import sozlesmesi) |
| `kurum_id` | `BIGINT NULL` | FK `kurum(id)` |
| `dedektor_adi` / `dedektor_surumu` | `VARCHAR(60)` / `VARCHAR(30)` | |
| `guven_skoru` | `NUMERIC(5,4)` | `CHECK BETWEEN 0 AND 1` |
| `donem_baslangici` / `donem_bitisi` | `DATE NULL` | Belgeden okunur, turetilmez |
| `ice_aktarma_politikasi` | `VARCHAR(40)` | `AUTHORITATIVE_STATEMENT_SOURCE`, `SNAPSHOT_ONLY`, `NON_FINANCIAL_ARCHIVE` vb. |

`ice_aktarma_politikasi` **finans disi arsivin canonical akistan cikarilmasini
sema duzeyinde** garanti eder: `NON_FINANCIAL_ARCHIVE` degerini tasiyan bir
siniflandirmadan tureyen `kaynak_kayit` satiri `islem_kaynagi` uretemez.
Bu kural trigger ile uygulanir.

### 5.5 `kaynak_urun_eslesmesi` ve `kaynak_kisi_eslesmesi`

| Kolon | Tip | Kural |
|---|---|---|
| `kaynak_kayit_id` | `BIGINT` | FK |
| `finansal_urun_id` / `kisi_id` | `BIGINT` | FK |
| `cozumleme_yontemi` | `VARCHAR(30)` | `CHECK IN ('REFERANS_HMAC','BOLUM_BAGLAMI','MANUEL_ONAY','KURUM_TEKIL')` |
| `guven_skoru` | `NUMERIC(5,4)` | |
| `onaylayan_kullanici_id` | `BIGINT NULL` | Manuel onayda zorunlu |
| `onay_zamani` | `TIMESTAMPTZ NULL` | |

```text
CHECK (cozumleme_yontemi <> 'MANUEL_ONAY'
       OR (onaylayan_kullanici_id IS NOT NULL AND onay_zamani IS NOT NULL))
```

**Kisi cozumlemesi ilk importta manuel onay kapilidir**; otomatik ad
benzerligiyle kisi birlestirilmez.

```mermaid
erDiagram
    kaynak_dosya ||--o{ kaynak_isleme : "islenir"
    kaynak_isleme ||--o| belge_siniflandirma : "siniflandirilir"
    kaynak_isleme ||--o{ kaynak_kayit : "uretir"
    kaynak_isleme ||--o| kaynak_isleme : "onceki surum"
    belge_siniflandirma ||--o{ kaynak_kayit : "baglam"
    kaynak_kayit ||--o{ kaynak_urun_eslesmesi : "urune cozulur"
    kaynak_kayit ||--o{ kaynak_kisi_eslesmesi : "kisiye cozulur"
    kaynak_isleme ||--o{ kaynak_karantina : "karantina"
    belge_karantina_nedeni ||--o{ kaynak_karantina : "neden"
    finansal_urun ||--o{ kaynak_urun_eslesmesi : "hedef"
    kisi ||--o{ kaynak_kisi_eslesmesi : "hedef"
```

---

## 6. D4 — Hesap kanitlari

| Tablo | Amac | Yasam dongusu | PII |
|---|---|---|---|
| `hesap_ekstresi` | Bir hesabin bir donem ekstre belgesi | `APPEND_ONLY` | `P1` |
| `hesap_ekstresi_satiri` | Ekstre satiri; canonical hareketin kaniti | `IMMUTABLE` | `P2` |
| `hesap_bakiye_goruntusu` | Belirli bir anda gozlenen bakiye | `APPEND_ONLY` | `P2` |
| `ek_hesap_durum_goruntusu` | Ek hesap limit/kullanim goruntusu | `APPEND_ONLY` | `P2` |

**Baglayici kurallar.**

- `hesap_ekstresi` `acilis_bakiyesi`, `kapanis_bakiyesi`, `donem_baslangici`,
  `donem_bitisi` tasir. `CHECK (donem_bitisi >= donem_baslangici)`.
- `hesap_ekstresi_satiri` `satir_sonrasi_bakiye` (`NUMERIC(18,2) NULL`) tasir.
  Belgede bakiye zinciri varsa **doldurulur ve dogrulanir**; yoksa `NULL`
  kalir ve **hesaplanmaz**.
- Ek hesap limiti ve bakiyesi **islem degildir**; yalnizca
  `ek_hesap_durum_goruntusu` uretir.
- Kendi hesaplari arasi transfer, D7'de tek `islem` ve iki `islem_ayagi`
  olarak yasar; iki ayri gelir/gider **uretmez**.
- `hesap_bakiye_goruntusu` append-only'dir: eski snapshot yeni snapshot
  tarafindan **guncellenmez**.

```text
UNIQUE (banka_hesabi_id, donem_baslangici, donem_bitisi, kaynak_dosya_id)  -- hesap_ekstresi
UNIQUE (hesap_ekstresi_id, kaynak_kayit_id)                               -- satir
UNIQUE (banka_hesabi_id, gozlem_zamani, kaynak_sistemi)                   -- bakiye goruntusu
```

## 7. D5 — Kart kanitlari

| Tablo | Amac | Yasam dongusu | PII |
|---|---|---|---|
| `kart_ekstresi` | Kart hesabinin bir donem ekstresi | `APPEND_ONLY` | `P1` |
| `kart_ekstresi_satiri` | Ekstre satiri; **dogrudan `kart_id` tasir** | `IMMUTABLE` | `P2` |
| `kart_durum_goruntusu` | Limit/borc/kullanilabilir anlik goruntusu | `APPEND_ONLY` | `P2` |
| `kart_taksit_plani` | Taksitli alisverisin plani | `DURUM_GECISLI` | `P2` |
| `kart_taksiti` | Plan icindeki tekil taksit | `DURUM_GECISLI` | `P2` |
| `kart_taksit_yansimasi` | Taksidin hangi ekstre doneminde yansidigi | `APPEND_ONLY` | `P2` |
| `kart_hesabi_odemesi` | Kart hesabina yapilan odeme olayi | `APPEND_ONLY` | `P2` |
| `kart_ekstresi_odeme_dagitimi` | Odemenin ekstrelere dagitimi | `APPEND_ONLY` | `P2` |

### 7.1 `kart_ekstresi_satiri` — zorunlu `kart_id`

Bu, Faz A'nin en somut sema karari ve kabul kriteridir (K-06 / B-11).

Mevcut kolonlara **eklenenler**:

| Kolon | Tip | Kisit | Gerekce |
|---|---|---|---|
| `kart_id` | `BIGINT NULL` | FK `kart(id)`, `INDEX` | Hareketin hangi fiziksel/sanal/asil/ek karttan geldigi |
| `kart_cozumleme_yontemi` | `VARCHAR(30)` | `CHECK IN ('BOLUM_BAGLAMI','SATIR_KART_SONU','TEK_KART','MANUEL_ONAY','COZULEMEDI')` | Cozumlemenin kaniti |
| `kalite_durumu` | `VARCHAR(20)` | `CHECK IN ('TAM','KART_BELIRSIZ','TUTAR_BELIRSIZ','TARIH_BELIRSIZ')` | Satir kaybedilmez, kalite gorunur olur |

```text
CHECK (kart_id IS NOT NULL OR kalite_durumu = 'KART_BELIRSIZ')
CHECK (kart_id IS NULL OR kart_cozumleme_yontemi <> 'COZULEMEDI')
INDEX ix_kart_ekstresi_satiri_kart (kart_id, islem_zamani)
```

**Kart tutarliligi kisiti.** `kart_id` degeri, satirin bagli oldugu
`kart_ekstresi.kart_hesabi_id` ile ayni kart hesabina ait olmalidir. Bu,
PostgreSQL'de bilesik dis anahtarla uygulanir:

```text
kart (id, kart_hesabi_id)                     -> UNIQUE
kart_ekstresi_satiri (kart_id, kart_hesabi_id) -> FK REFERENCES kart(id, kart_hesabi_id)
```

Boylece bir kart hesabinin ekstre satiri, baska bir kart hesabinin kartina
**baglanamaz**.

**Bolum baglami kurali.** Is Bankasi kart ekstresinde `SANAL KART NO` /
`EK KART NO` bolum basliklari, bir durum makinesiyle sonraki satirlara
tasinir. Bolum basligi degisene kadar aktif kart baglami gecerlidir.
Ham baglam `kaynak_kayit.bolum_baglami` alaninda kanit olarak saklanir;
`kart_cozumleme_yontemi = 'BOLUM_BAGLAMI'` bu kanida isaret eder.

**Kart bilinmiyorsa.** Satir **atilmaz**. `kart_id` `NULL`, `kalite_durumu`
`KART_BELIRSIZ` olur, satir kart hesabina bagli kalir ve arayuzde manuel
cozumlemeye acilir.

### 7.2 Kart taksit semantigi

- `kart_taksit_plani` orijinal alisveris tutarini (`orijinal_tutar`) ve
  `toplam_taksit` degerini tasir.
- `kart_taksiti` donem taksidini tasir.
- **Orijinal taksitli alisveris toplami ile donem taksidi ayri tutarlardir**
  ve toplanmazlar. Rapor katmani yalniz `kart_taksiti.tutar` degerini
  donem giderine yazar.
- `kart_taksit_yansimasi`, bir taksidin hangi `kart_ekstresi` doneminde
  gorundugunu kanitlar; ayni taksidin iki donemde sayilmasini engeller.

### 7.3 Kart odemesi

- `kart_hesabi_odemesi` gelir/gider degil **transferdir** (K-05).
- `kart_ekstresi_odeme_dagitimi` bir odemeyi bir veya birden cok ekstreye
  dagitir. `CHECK (dagitilan_tutar > 0)` ve dagitim toplami odeme tutarini
  asamaz:

```text
CHECK (SUM(dagitilan_tutar) <= kart_hesabi_odemesi.tutar)   -- deferred trigger
```

- **Asgari odeme bir islem degildir**; `kart_ekstresi.asgari_odeme_tutari`
  alaninda bilgi olarak durur ve `yukumluluk_donemi` icin girdi olusturur.

```mermaid
erDiagram
    kart_hesabi ||--o{ kart : "icerir"
    kart_hesabi ||--o{ kart_ekstresi : "keser"
    kart_ekstresi ||--o{ kart_ekstresi_satiri : "icerir"
    kart ||--o{ kart_ekstresi_satiri : "kaynak kart"
    kaynak_kayit ||--|| kart_ekstresi_satiri : "kanit"
    kart_ekstresi_satiri ||--o| kart_taksit_plani : "baslatir"
    kart_taksit_plani ||--o{ kart_taksiti : "icerir"
    kart_taksiti ||--o{ kart_taksit_yansimasi : "yansir"
    kart_ekstresi ||--o{ kart_taksit_yansimasi : "donem"
    kart_hesabi ||--o{ kart_hesabi_odemesi : "odenir"
    kart_hesabi_odemesi ||--o{ kart_ekstresi_odeme_dagitimi : "dagitilir"
    kart_ekstresi ||--o{ kart_ekstresi_odeme_dagitimi : "kapatilir"
    kart_hesabi ||--o{ kart_durum_goruntusu : "goruntu"
```

## 8. D6 — Kredi kanitlari

| Tablo | Amac | Yasam dongusu | PII |
|---|---|---|---|
| `kredi_odeme_plani` | Kredinin bir plan revizyonu | `APPEND_ONLY` | `P1` |
| `kredi_plan_taksiti` | Plandaki tekil taksit | `IMMUTABLE` | `P2` |
| `kredi_taksiti_bileseni` | Taksidin anapara/faiz/KKDF/BSMV ayrisimi | `IMMUTABLE` | `P2` |
| `kredi_odeme_olayi` | Gercek odeme olayi | `APPEND_ONLY` | `P2` |
| `kredi_odeme_dagitimi` | Odemenin taksitlere dagitimi | `APPEND_ONLY` | `P2` |
| `kredi_odeme_dagitimi_bileseni` | Dagitimin bilesen kirilimi | `APPEND_ONLY` | `P2` |
| `kredi_durum_goruntusu` | Kalan borc/sonraki taksit anlik goruntusu | `APPEND_ONLY` | `P2` |

### 8.1 Plan revizyonu append-only

Bugun yeniden import taksitleri **silip yeniden yazmaktadir** (B-20).
V2'de bu yasaktir.

- Her yeni plan belgesi yeni bir `kredi_odeme_plani` satiri acar
  (`revizyon_no`, `gecerlilik_baslangici`, `kaynak_dosya_id`).
- Yalnizca bir revizyon `durum = 'GECERLI'` olabilir:

```text
UNIQUE INDEX uq_kredi_gecerli_plan ON kredi_odeme_plani (kredi_sozlesmesi_id)
  WHERE durum = 'GECERLI'
```

- Eski revizyonun taksitleri **silinmez**; `durum` alani `'ARSIV'` olur ve
  gecmis plan geri getirilebilir kalir.

### 8.2 Bilesen ayrisimi — `NULL` vs `0`

`kredi_taksiti_bileseni` sozlesmesi:

| Kolon | Tip | Kural |
|---|---|---|
| `bilesen_turu` | `VARCHAR(20)` | `CHECK IN ('ANAPARA','FAIZ','KKDF','BSMV','FINANSMAN_MALIYETI','DIGER')` |
| `tutar` | `NUMERIC(18,2)` | `CHECK >= 0` |

**Baglayici kural (B-18).** Kaynak belgede ayrismamis bir bilesen icin satir
**yazilmaz**. Bugunku gibi `faiz = 0`, `kkdf = 0`, `bsmv = 0` yazmak yasaktir:
`0` "bilinmiyor" degil "sifir tutar" anlamina gelir ve rapor katmanini
yaniltir. Kaynak yalnizca toplam finansman maliyeti veriyorsa yalnizca
`FINANSMAN_MALIYETI` bileseni yazilir; **ayrismayan maliyet uydurularak
bolunmez**.

### 8.3 Aritmetik invariantlar

`kredi_odeme_plani` icin plan yazilirken **zorunlu** olarak dogrulanir
(B-19; bugun bu kontrollerin hicbiri yoktur):

```text
I-K1  brut taksit  ~=  SUM(kredi_taksiti_bileseni.tutar)      (tolerans 0.01 TL)
I-K2  kalan_anapara monoton azalir                            (her i icin a[i] > a[i+1])
I-K3  son taksitin kalan_anapara degeri = 0
I-K4  COUNT(kredi_plan_taksiti) = ozet.toplam_taksit
I-K5  SUM(bekleyen taksit tutari) ~= ozet.kalan_toplam_borc   (tolerans 0.01 TL)
I-K6  taksit tarihleri kesin artan                            (t[i] < t[i+1])
```

Ihlal halinde plan **yazilmaz**; isleme `KARANTINA` durumuna gecer ve
`belge_karantina_nedeni` kodu kaydedilir.

### 8.4 Kredi kalan borcu gider degildir

`kredi_durum_goruntusu` yalnizca snapshot uretir. Kredi kullandirim toplami
ve kalan borc **tek seferlik gider degildir** (K-05). Gider yalnizca gercek
`kredi_odeme_olayi` uzerinden dogar.

```mermaid
erDiagram
    kredi_sozlesmesi ||--o{ kredi_odeme_plani : "revizyon"
    kredi_odeme_plani ||--o{ kredi_plan_taksiti : "icerir"
    kredi_plan_taksiti ||--o{ kredi_taksiti_bileseni : "ayrisir"
    kredi_sozlesmesi ||--o{ kredi_odeme_olayi : "odenir"
    kredi_odeme_olayi ||--o{ kredi_odeme_dagitimi : "dagitilir"
    kredi_plan_taksiti ||--o{ kredi_odeme_dagitimi : "kapatilir"
    kredi_odeme_dagitimi ||--o{ kredi_odeme_dagitimi_bileseni : "kirilim"
    kredi_sozlesmesi ||--o{ kredi_durum_goruntusu : "goruntu"
    kaynak_dosya ||--o{ kredi_odeme_plani : "kanit"
```

## 9. D7 — Canonical hareket ve mutabakat

| Tablo | Amac | Yasam dongusu | PII |
|---|---|---|---|
| `islem` | Ekonomik olay basligi; yon ve tutar tasimaz | `DURUM_GECISLI` | `P2` |
| `islem_ayagi` | Olayin bir urun uzerindeki etkisi (isaretli) | `IMMUTABLE` | `P2` |
| `islem_bileseni` | Ayagin komisyon/vergi/kur kirilimi | `IMMUTABLE` | `P2` |
| `islem_kaynagi` | Islemin kaynak kanit bagi | `APPEND_ONLY` | `P1` |
| `mutabakat_adayi` | Iki kanit arasindaki eslesme adayi | `DURUM_GECISLI` | `P1` |
| `mutabakat_karari` | Aday hakkinda verilen karar | `IMMUTABLE` | `P1` |
| `kategori` | Kategori agaci | `KATALOG` | `P0` |
| `kategori_esleme_kurali` | Otomatik kategori kurali | `KATALOG` | `P0` |
| `isyeri` | Isyeri/merchant kimligi | `MUTABLE` | `P1` |
| `isyeri_alias` | Isyeri ad varyantlari | `APPEND_ONLY` | `P1` |
| `karsi_taraf` | Transfer/odeme karsi tarafi | `MUTABLE` | `P2` |
| `karsi_taraf_hesabi` | Karsi tarafin maskeli hesap referansi | `APPEND_ONLY` | `P1` |

### 9.1 `islem` — basliktir, tutar tasimaz

| Kolon | Tip | Kural |
|---|---|---|
| `olay_zamani` | `TIMESTAMPTZ NULL` | Saat yoksa `NULL` |
| `olay_tarihi` | `DATE` | `NOT NULL` |
| `olay_turu` | `VARCHAR(30)` | `CHECK IN ('HARCAMA','GELIR','TRANSFER','IADE','UCRET','FAIZ','VERGI','DUZELTME')` |
| `kategori_id` | `BIGINT NULL` | FK |
| `isyeri_id` | `BIGINT NULL` | FK |
| `karsi_taraf_id` | `BIGINT NULL` | FK |
| `durum` | `VARCHAR(20)` | `CHECK IN ('TASLAK','ONAYLI','ITIRAZLI','IPTAL')` |

`islem` uzerinde **tutar kolonu yoktur**. Tutar yalnizca `islem_ayagi`
uzerinde yasar. Bu, transferin iki kez sayilmasini sema duzeyinde engeller.

### 9.2 `islem_ayagi` — isaret politikasi

| Kolon | Tip | Kural |
|---|---|---|
| `islem_id` | `BIGINT` | FK, `INDEX` |
| `finansal_urun_id` | `BIGINT` | FK, `INDEX` |
| `kart_id` | `BIGINT NULL` | FK — kart ayaklari icin tekil kart |
| `yon` | `CHAR(1)` | `CHECK IN ('+','-')` |
| `tutar` | `NUMERIC(18,2)` | `CHECK > 0` — **her zaman pozitif** |
| `para_birimi` | `CHAR(3)` | |
| `try_karsiligi` | `NUMERIC(18,2) NULL` | Yabanci para ayaklari icin |
| `kur` | `NUMERIC(18,8) NULL` | |

```text
CHECK (para_birimi = 'TRY' OR (try_karsiligi IS NOT NULL AND kur IS NOT NULL))
UNIQUE (islem_id, finansal_urun_id, yon)
```

Tutar **her zaman pozitiftir**; ekonomik yonu `yon` kolonu tasir. Ham
belgedeki isaret `kaynak_kayit.tutar` icinde kanit olarak korunur.

### 9.3 Cift kayit invariantlari

```text
I-C1  Her islem en az bir islem_ayagi tasir.
I-C2  olay_turu = 'TRANSFER' ise en az bir '+' ve en az bir '-' ayak vardir.
I-C3  Tek para birimli transferde SUM('+') = SUM('-').
I-C4  Cok para birimli transferde SUM('+'.try_karsiligi) ~= SUM('-'.try_karsiligi)
      (tolerans: kur yuvarlama, 0.01 TL).
I-C5  Bir islem_ayagi'nin finansal_urun_id degeri, kart_id doluysa o kartin
      kart_hesabi ile ayni finansal urune isaret etmelidir.
I-C6  Snapshot tablolarindan hicbir islem veya islem_ayagi turetilemez.
```

### 9.4 Sentetik arti/eksi ve transfer ornekleri

Butun degerler **sentetiktir**; gercek veri degildir.

**Ornek 1 — Kart harcamasi (tek ayak).**

```text
islem      : olay_turu=HARCAMA, olay_tarihi=2026-03-04, isyeri=ORNEK MARKET
islem_ayagi: urun=Kart hesabi ****1234, kart=FIZIKSEL/ASIL ****1234,
             yon='-', tutar=250.00 TRY
Kart gorunumu : -250,00 TL
Toplam gider  : 250,00 TL
```

**Ornek 2 — Ek karttan harcama (kart ayrimi).**

```text
kart_ekstresi_satiri: kart_id=EK KART ****5678,
                      kart_cozumleme_yontemi='BOLUM_BAGLAMI',
                      kalite_durumu='TAM'
islem_ayagi         : urun=Kart hesabi ****1234, kart=EK ****5678,
                      yon='-', tutar=120.00 TRY
Kart hesabi geneli : -370,00 TL   (Ornek 1 + Ornek 2)
Tekil kart filtresi: ****5678 icin -120,00 TL
```

**Ornek 3 — Kart borcu odemesi (transfer, gider degil).**

```text
islem      : olay_turu=TRANSFER, olay_tarihi=2026-03-20
islem_ayagi: urun=Banka hesabi ****9012, yon='-', tutar=370.00 TRY
islem_ayagi: urun=Kart hesabi  ****1234, yon='+', tutar=370.00 TRY

Banka hesabi gorunumu : -370,00 TL
Kart gorunumu         : +370,00 TL
Donem gideri          :    0,00 TL   <- transfer gider degildir
I-C3 kontrolu         : SUM('+')=370.00 = SUM('-')=370.00  OK
```

**Ornek 4 — Maas (bordro ikinci kez gelir uretmez).**

```text
islem      : olay_turu=GELIR, olay_tarihi=2026-03-15
islem_ayagi: urun=Banka hesabi ****9012, yon='+', tutar=45000.00 TRY
islem_kaynagi -> hesap_ekstresi_satiri (banka kaniti)

bordro_kaydi (2026-03) : net_odenen = 45000.00
bordro_odeme_eslesmesi : bordro_kaydi <-> islem   (ayni olay)

Donem geliri : 45.000,00 TL   <- 90.000,00 degil
```

**Ornek 5 — Kredi taksidi odemesi.**

```text
islem      : olay_turu=TRANSFER, olay_tarihi=2026-03-10
islem_ayagi: urun=Banka hesabi   ****9012, yon='-', tutar=3200.00 TRY
islem_ayagi: urun=Kredi sozlesmesi ****3456, yon='+', tutar=3200.00 TRY

kredi_odeme_dagitimi: kredi_plan_taksiti #14 <- 3200.00
  bilesen ANAPARA              : 2400.00
  bilesen FINANSMAN_MALIYETI   :  800.00
  (FAIZ/KKDF/BSMV satiri YOK — kaynak ayristirmiyor)

Donem gideri : 0,00 TL  (transfer)
Kalan borc   : kredi_durum_goruntusu'nden okunur, gider olarak sayilmaz
```

**Ornek 6 — Kart belirsiz satir (kayip yok).**

```text
kart_ekstresi_satiri: kart_id=NULL,
                      kart_cozumleme_yontemi='COZULEMEDI',
                      kalite_durumu='KART_BELIRSIZ'
CHECK (kart_id IS NOT NULL OR kalite_durumu='KART_BELIRSIZ')  -> gecerli

Kart hesabi geneli : satir dahil
Tekil kart filtresi: satir haric, "3 satir kart belirsiz" rozetiyle gosterilir
```

### 9.5 Mutabakat

- `mutabakat_adayi` iki kanidi (ornegin donem ici hareket satiri ile sonraki
  ekstre satiri) skorla eslestirir. `durum IN ('ACIK','ONAYLANDI','REDDEDILDI')`.
- `mutabakat_karari` `IMMUTABLE`'dir; karar degistirilmez, yeni karar yazilir.
- **Ilk importta otomatik onay kapalidir** (R-05). Esik, G5 ciktisindaki
  gercek eslesme dagilimi olculdukten sonra secilir.
- Ayni belge icindeki ayni tarih/tutar/aciklama satirlari mesrudur ve
  `sira_no` ile ayrisir; tekillestirme icin kullanilmaz (K-04).

```mermaid
erDiagram
    islem ||--o{ islem_ayagi : "etkiler"
    islem_ayagi ||--o{ islem_bileseni : "kirilim"
    islem ||--o{ islem_kaynagi : "kanit"
    kaynak_kayit ||--o{ islem_kaynagi : "kanit"
    finansal_urun ||--o{ islem_ayagi : "urun"
    kart ||--o{ islem_ayagi : "kart"
    kategori ||--o{ islem : "siniflar"
    isyeri ||--o{ islem : "isyeri"
    isyeri ||--o{ isyeri_alias : "alias"
    karsi_taraf ||--o{ islem : "karsi taraf"
    karsi_taraf ||--o{ karsi_taraf_hesabi : "hesap"
    mutabakat_adayi ||--o| mutabakat_karari : "karar"
    kaynak_kayit ||--o{ mutabakat_adayi : "aday"
```

---

## 10. D8 — Kisi borcu

| Tablo | Amac | Yasam dongusu | PII |
|---|---|---|---|
| `deger_birimi` | TL disi deger birimi katalogu (altin, doviz, gram vb.) | `KATALOG` | `P0` |
| `kisi_borc_iliskisi` | Alacakli-borclu ikilisi arasindaki borc basligi | `DURUM_GECISLI` | `P2` |
| `kisi_borc_kullandirimi` | Borcun verildigi olay | `IMMUTABLE` | `P2` |
| `kisi_borc_odeme_olayi` | Geri odeme olayi | `IMMUTABLE` | `P2` |
| `kisi_borc_degerleme_goruntusu` | Belirli anda TL karsiligi goruntusu | `APPEND_ONLY` | `P2` |

**Baglayici kurallar ve invariantlar.**

```text
CHECK (alacakli_kisi_id <> borclu_kisi_id)          -- taraflar farkli olmali

I-B1  kur * asil_miktar ~= try_karsiligi            (tolerans 0.01 TL)
I-B2  kalan = SUM(kullandirim.asil_miktar)
             - SUM(onayli odeme.anapara_karsiligi)
I-B3  gecersiz veya eksik tarih tahmin edilmez; olay yazilmaz, karantinaya gider
I-B4  kisi eslestirmesi ilk importta manuel onay kapilidir
```

- `kisi_borc_odeme_olayi` `anapara_karsiligi` ve `deger_farki` alanlarini
  ayri tutar; deger farki kalan borcu **azaltmaz**.
- `kisi_borc_degerleme_goruntusu` append-only'dir; eski degerleme
  guncellenmez.
- Planli geri odeme varsa `yukumluluk` uretilir (bkz. D10).

```mermaid
erDiagram
    kisi ||--o{ kisi_borc_iliskisi : "alacakli"
    kisi ||--o{ kisi_borc_iliskisi : "borclu"
    deger_birimi ||--o{ kisi_borc_iliskisi : "birim"
    kisi_borc_iliskisi ||--o{ kisi_borc_kullandirimi : "kullandirim"
    kisi_borc_iliskisi ||--o{ kisi_borc_odeme_olayi : "odeme"
    kisi_borc_iliskisi ||--o{ kisi_borc_degerleme_goruntusu : "degerleme"
    kaynak_kayit ||--o{ kisi_borc_kullandirimi : "kanit"
    kaynak_kayit ||--o{ kisi_borc_odeme_olayi : "kanit"
```

## 11. D9 — Personel ve bordro

| Tablo | Amac | Yasam dongusu | PII |
|---|---|---|---|
| `personel` | Kisinin calisan kimligi | `MUTABLE` | `P2` |
| `istihdam` | Isveren-personel calisma donemi | `DURUM_GECISLI` | `P2` |
| `ucret_sozlesmesi` | Ucret ve revizyonlari | `APPEND_ONLY` | `P2` |
| `bordro_kaydi` | Bir donem bordro belgesi | `APPEND_ONLY` | `P2` |
| `bordro_kalemi` | Bordro icindeki normalize satir | `IMMUTABLE` | `P2` |
| `yan_hak_tanimi` | Yan hak katalogu | `KATALOG` | `P0` |
| `bordro_yan_hak` | Donemdeki yan hak kullanimi | `IMMUTABLE` | `P2` |
| `ucret_bildirimi_kaniti` | Ucret artisi / prim / ozel odul belgesi | `APPEND_ONLY` | `P2` |
| `bordro_odeme_eslesmesi` | Bordro ile banka maas hareketinin bagi | `APPEND_ONLY` | `P2` |

**Baglayici kurallar.**

```text
UNIQUE (istihdam_id, donem_yili, donem_ayi)         -- bordro_kaydi

I-P1  SUM(kazanc) - SUM(yasal_kesinti) - SUM(ek_kesinti) ~= net_odenen
      (tolerans 0.01 TL)
I-P2  Butun bordro satirlari bordro_kalemi olarak normalize edilir;
      serbest metin blok saklanmaz
I-P3  bordro_kaydi banka maas hareketini ikinci kez gelir yapmaz;
      bordro_odeme_eslesmesi ile ayni islem'e baglanir
I-P4  Donem ve istihdam baglami zorunludur; istihdam disi donem yazilamaz
```

`bordro_kalemi.kalem_turu` kapali kumesi:

```text
KAZANC  YASAL_KESINTI  EK_KESINTI  ISVEREN_MALIYETI  BILGI
```

`BILGI` turu (SGK gun sayisi, kumulatif matrah vb.) I-P1 toplamlarina
**girmez**.

**Tarih kapsami (K-08).** Bordrolar **2022-2026** erisilebilir olmalidir.
`bordro_kaydi` uzerinde hicbir alt tarih siniri yoktur; `/api/v2/bordrolar`
alt siniri veriden turetir. Bugunku `ge=2026` API kisiti (B-23) kaldirilir.

**Bordro belge profilleri.** V2, iki bordro parser profili tanir
(`InnovanceBordroPdfParserV2` metin katmanli, `SisoftBordroOcrParserV1`
layout OCR). **Kullanici karariyla 2022-09 fotografli bordro bu calistirmada
ice aktarma kapsami disindadir**: dosya `kaynak_dosya` ve
`belge_siniflandirma` uretir, `ice_aktarma_politikasi` degeri
`ICE_AKTARILMAYACAK` olur ve `bordro_kaydi` uretmez. Profil semada tanimli
kalir; kullanici isterse tek kapi acilarak ice aktarilir.

```mermaid
erDiagram
    kisi ||--o| personel : "calisan"
    kurum ||--o{ istihdam : "isveren"
    personel ||--o{ istihdam : "calisir"
    istihdam ||--o{ ucret_sozlesmesi : "ucret"
    istihdam ||--o{ bordro_kaydi : "donem"
    bordro_kaydi ||--o{ bordro_kalemi : "kalem"
    yan_hak_tanimi ||--o{ bordro_yan_hak : "tanim"
    bordro_kaydi ||--o{ bordro_yan_hak : "yan hak"
    istihdam ||--o{ ucret_bildirimi_kaniti : "bildirim"
    bordro_kaydi ||--o{ bordro_odeme_eslesmesi : "odeme"
    islem ||--o{ bordro_odeme_eslesmesi : "banka hareketi"
    kaynak_dosya ||--o{ bordro_kaydi : "kanit"
```

## 12. D10 — Butce, yukumluluk ve bildirim

`PlanKalemi` aylik butcedir ve **yaklasan odeme modeli olarak kullanilmaz**
(K-07). V2'de iki kavram kesin olarak ayrilir.

| Tablo | Amac | Yasam dongusu | PII |
|---|---|---|---|
| `butce_plani` | Bir donem icin butce basligi | `MUTABLE` | `P2` |
| `butce_kalemi` | Kategori bazli planlanan tutar | `MUTABLE` | `P2` |
| `yukumluluk` | Tekrarlayan veya tekil odeme yukumlulugu basligi | `DURUM_GECISLI` | `P2` |
| `yukumluluk_donemi` | Yukumlulugun tekil vadesi (occurrence) | `DURUM_GECISLI` | `P2` |
| `yukumluluk_islem_eslesmesi` | Vadenin hangi odemeyle kapandigi | `APPEND_ONLY` | `P2` |
| `hatirlatma_kurali` | Kullanicinin bildirim tercihi | `MUTABLE` | `P1` |
| `bildirim_teslimati` | Uretilen tekil bildirim | `APPEND_ONLY` | `P1` |

### 12.1 `yukumluluk`

| Kolon | Tip | Kural |
|---|---|---|
| `yukumluluk_turu` | `VARCHAR(20)` | `CHECK IN ('KART_EKSTRESI','KART_TAKSITI','KREDI_TAKSITI','KISI_BORCU','DUZENLI_ODEME','DIGER')` |
| `finansal_urun_id` | `BIGINT NULL` | FK |
| `kisi_borc_iliskisi_id` | `BIGINT NULL` | FK |
| `kaynak_kayit_id` | `BIGINT NULL` | FK — kanit |
| `tekrar_deseni` | `VARCHAR(20)` | `CHECK IN ('TEKIL','AYLIK','YILLIK','DEGISKEN')` |
| `durum` | `VARCHAR(20)` | `CHECK IN ('AKTIF','TAMAMLANDI','IPTAL')` |

```text
CHECK (finansal_urun_id IS NOT NULL OR kisi_borc_iliskisi_id IS NOT NULL)
```

### 12.2 `yukumluluk_donemi` — kalan tutar formulu

| Kolon | Tip | Kural |
|---|---|---|
| `yukumluluk_id` | `BIGINT` | FK, `INDEX` |
| `vade_tarihi` | `DATE` | `NOT NULL` |
| `vade_zamani` | `TIMESTAMPTZ NULL` | Kaynakta saat yoksa `NULL` — **uydurulmaz** |
| `toplam_odeme_tutari` | `NUMERIC(18,2) NULL` | `CHECK >= 0` |
| `asgari_odeme_tutari` | `NUMERIC(18,2) NULL` | `CHECK >= 0` — **ayri alan** |
| `para_birimi` | `CHAR(3)` | |
| `durum` | `VARCHAR(20)` | `CHECK IN ('BEKLIYOR','KISMI_ODENDI','ODENDI','GECIKMIS','IPTAL','BELIRSIZ')` |
| `kaynak_kayit_id` | `BIGINT NULL` | FK — vadenin kaniti |

```text
UNIQUE (yukumluluk_id, vade_tarihi)
CHECK  (asgari_odeme_tutari IS NULL OR toplam_odeme_tutari IS NULL
        OR asgari_odeme_tutari <= toplam_odeme_tutari)
CHECK  (toplam_odeme_tutari IS NOT NULL OR durum = 'BELIRSIZ')
INDEX  ix_yukumluluk_donemi_vade (vade_tarihi, durum)
```

**Kalan tutar formulu (turetilir, saklanmaz).**

```text
odenen(d)  = SUM(yukumluluk_islem_eslesmesi.eslesen_tutar)
             WHERE yukumluluk_donemi_id = d
               AND eslesme_durumu = 'ONAYLANDI'

kalan(d)   = COALESCE(d.toplam_odeme_tutari, 0) - odenen(d)

durum(d)   = 'BELIRSIZ'      eger d.toplam_odeme_tutari IS NULL
           = 'IPTAL'         eger elle iptal edilmis
           = 'ODENDI'        eger kalan(d) <= 0.005
           = 'KISMI_ODENDI'  eger 0 < odenen(d) ve kalan(d) > 0.005
           = 'GECIKMIS'      eger odenen(d) = 0 ve d.vade_tarihi < bugun
           = 'BEKLIYOR'      diger
```

**Baglayici kural.** `kalan` hicbir tabloda kolon olarak saklanmaz;
her zaman onaylanmis dagitimlardan turetilir. Boylece "gorunen kalan" ile
"kanitli kalan" ayrismaz.

### 12.3 `yukumluluk_islem_eslesmesi`

| Kolon | Tip | Kural |
|---|---|---|
| `yukumluluk_donemi_id` | `BIGINT` | FK |
| `islem_id` | `BIGINT` | FK |
| `eslesen_tutar` | `NUMERIC(18,2)` | `CHECK > 0` |
| `eslesme_yontemi` | `VARCHAR(30)` | `CHECK IN ('OTOMATIK_YUKSEK_GUVEN','MANUEL_ONAY','KAYNAK_BELGESI')` |
| `eslesme_durumu` | `VARCHAR(20)` | `CHECK IN ('ACIK','ONAYLANDI','REDDEDILDI')` |

```text
UNIQUE (yukumluluk_donemi_id, islem_id)
```

Yalnizca `ONAYLANDI` satirlar kalan tutar hesabina girer.

### 12.4 `hatirlatma_kurali` ve `bildirim_teslimati`

| `hatirlatma_kurali` kolonu | Kural |
|---|---|
| `kapsam_turu` | `CHECK IN ('TUM','YUKUMLULUK_TURU','TEKIL_YUKUMLULUK')` |
| `gun_offseti` | `INTEGER` — vadeden kac gun once (negatif = sonra) |
| `bildirim_saati` | `TIME` — **kullanici kuralidir**, belgeden gelmez |
| `zaman_dilimi` | `VARCHAR(40)` `DEFAULT 'Europe/Istanbul'` |
| `kanal` | `CHECK IN ('UYGULAMA_ICI','EPOSTA','TAKVIM')` — ilk surumde yalniz `UYGULAMA_ICI` (R-04) |

| `bildirim_teslimati` kolonu | Kural |
|---|---|
| `yukumluluk_donemi_id` | FK |
| `hatirlatma_kurali_id` | FK |
| `planlanan_zaman` | `TIMESTAMPTZ` |
| `teslim_zamani` | `TIMESTAMPTZ NULL` |
| `durum` | `CHECK IN ('PLANLANDI','TESLIM_EDILDI','BASARISIZ','IPTAL')` |

```text
UNIQUE (yukumluluk_donemi_id, hatirlatma_kurali_id, planlanan_zaman)
```

Bu unique kisit, bildirimlerin **occurrence + rule icin idempotent** olmasini
sema duzeyinde garanti eder (K-07).

```mermaid
erDiagram
    butce_plani ||--o{ butce_kalemi : "icerir"
    kategori ||--o{ butce_kalemi : "kategori"
    finansal_urun ||--o{ yukumluluk : "urun"
    kisi_borc_iliskisi ||--o{ yukumluluk : "kisi borcu"
    yukumluluk ||--o{ yukumluluk_donemi : "vade"
    yukumluluk_donemi ||--o{ yukumluluk_islem_eslesmesi : "odeme"
    islem ||--o{ yukumluluk_islem_eslesmesi : "odeme"
    yukumluluk_donemi ||--o{ bildirim_teslimati : "bildirim"
    hatirlatma_kurali ||--o{ bildirim_teslimati : "kural"
    kaynak_kayit ||--o{ yukumluluk_donemi : "kanit"
```

## 13. D11 — Snapshot ve rapor

| Tablo | Amac | Yasam dongusu | PII |
|---|---|---|---|
| `borc_goruntusu` | Belirli anda toplam borc goruntusu | `APPEND_ONLY` | `P2` |
| `borc_goruntusu_kalemi` | Goruntunun urun bazli kirilimi | `IMMUTABLE` | `P2` |
| `borc_goruntusu_kaynagi` | Goruntunun dayandigi kanitlar | `IMMUTABLE` | `P1` |
| `net_varlik_goruntusu` | Varlik/borc/net anlik goruntusu | `APPEND_ONLY` | `P2` |
| `net_varlik_goruntusu_kalemi` | Net varlik kirilimi | `IMMUTABLE` | `P2` |

**Baglayici snapshot kurallari.**

```text
I-S1  gozlem_zamani (observation time) zorunludur
I-S2  Snapshot canonical islem uretmez
I-S3  Toplu finansal durum goruntusu yalnizca reconciliation check'tir
I-S4  Eski snapshot yeni snapshot tarafindan UPDATE edilmez; append-only kalir
I-S5  Snapshot ile turetilmis toplam arasindaki fark bir hata degil,
      olculen ve raporlanan bir "mutabakat farki"dir
```

`net_varlik_goruntusu` icin kimlik kontrolu:

```text
I-S6  toplam_varlik - toplam_borc ~= net_varlik   (tolerans 0.01 TL)
```

### 13.1 Rapor gorunumu sozlesmeleri

Materialized view'lar **turetilmis**tir; hicbiri otorite degildir ve
her zaman yeniden uretilebilir olmalidir.

| Gorunum | Icerik | Tazeleme |
|---|---|---|
| `mv_urun_bakiye` | Urun bazli guncel bakiye (`islem_ayagi` toplami) | Import sonrasi |
| `mv_aylik_ozet` | Ay/kategori bazli gelir-gider (transferler **haric**) | Import sonrasi |
| `mv_yaklasan_odeme` | Acik `yukumluluk_donemi` + turetilmis kalan | Gunluk + import sonrasi |
| `mv_kart_kalite` | Kart hesabi basina `KART_BELIRSIZ` satir sayaci | Import sonrasi |
| `mv_veri_tazeligi` | Urun basina en son kanit tarihi ve kaynak dosya sayisi | Import sonrasi |

`mv_aylik_ozet` **`olay_turu = 'TRANSFER'` olan islemleri disarida birakir**;
bu, transferin gelir/gider olarak iki kez sayilmamasinin rapor katmanindaki
karsiligidir (K-05).

```mermaid
erDiagram
    borc_goruntusu ||--o{ borc_goruntusu_kalemi : "kirilim"
    borc_goruntusu ||--o{ borc_goruntusu_kaynagi : "kanit"
    finansal_urun ||--o{ borc_goruntusu_kalemi : "urun"
    net_varlik_goruntusu ||--o{ net_varlik_goruntusu_kalemi : "kirilim"
    kaynak_dosya ||--o{ borc_goruntusu_kaynagi : "kanit"
```

## 14. D12 — Yatirim ve oneri (extension point)

Her iki alt domain de **feature flag** arkasindadir ve Faz A'da veri uretmez.

| Tablo | Amac | Yasam dongusu | PII |
|---|---|---|---|
| `yatirim_hesabi` | Araci kurum/platform hesabi | `DURUM_GECISLI` | `P1` |
| `yatirim_araci` | Enstruman katalogu (hisse, fon, doviz, kiymetli maden) | `KATALOG` | `P0` |
| `yatirim_islemi` | Alis/satis/temettu olayi | `IMMUTABLE` | `P2` |
| `yatirim_lotu` | Maliyet takibi icin lot | `DURUM_GECISLI` | `P2` |
| `yatirim_pozisyon_goruntusu` | Anlik pozisyon goruntusu | `APPEND_ONLY` | `P2` |
| `piyasa_fiyati` | Arac/tarih bazli fiyat | `APPEND_ONLY` | `P0` |
| `ajan_baglanti_profili` | Ajan/harness baglanti tanimi | `MUTABLE` | `P1` |
| `ajan_calistirma` | Tekil ajan kosusu | `APPEND_ONLY` | `P1` |
| `onerim_istegi` | Kullanicinin oneri talebi | `APPEND_ONLY` | `P1` |
| `onerim` | Uretilen oneri | `APPEND_ONLY` | `P2` |
| `onerim_kaniti` | Onerinin dayandigi kanit satirlari | `IMMUTABLE` | `P1` |
| `onerim_onayi` | Kullanici onayi/reddi | `IMMUTABLE` | `P1` |

**Baglayici guvenlik kurallari (K-10).**

```text
I-A1  onerim satiri; veri_kesim_zamani, model_surumu, harness_surumu ve
      aciklama alanlarini NOT NULL tasir
I-A2  Her onerim en az bir onerim_kaniti satiri tasir; kanitsiz oneri yazilamaz
I-A3  Ajan hicbir finansal tabloya yazamaz; yazma yalnizca onerim_onayi
      'ONAYLANDI' olduktan sonra kullanici oturumunda gerceklesir
I-A4  ajan_calistirma.gonderilen_baglam alani ham belge, ham OCR metni veya
      P3 sinifi hicbir alan icermez  (CHECK + uygulama katmani)
I-A5  onerim_onayi IMMUTABLE'dir; onay geri alinmaz, yeni karar yazilir
```

`ajan_baglanti_profili.erisim_modu` `CHECK IN ('SALT_OKUNUR','ONAYLI_YAZMA')`
degerlerini alir ve **varsayilan `SALT_OKUNUR`**'dur.

```mermaid
erDiagram
    finansal_urun ||--o| yatirim_hesabi : "ozellesir"
    yatirim_hesabi ||--o{ yatirim_islemi : "islem"
    yatirim_araci ||--o{ yatirim_islemi : "arac"
    yatirim_islemi ||--o{ yatirim_lotu : "lot"
    yatirim_araci ||--o{ piyasa_fiyati : "fiyat"
    yatirim_hesabi ||--o{ yatirim_pozisyon_goruntusu : "goruntu"
    ajan_baglanti_profili ||--o{ ajan_calistirma : "kosu"
    onerim_istegi ||--o{ ajan_calistirma : "istek"
    ajan_calistirma ||--o{ onerim : "uretir"
    onerim ||--o{ onerim_kaniti : "kanit"
    onerim ||--o| onerim_onayi : "onay"
    kullanici ||--o{ onerim_onayi : "onaylar"
```

---

## 15. Legacy -> V2 esleme tablosu

Kaynak: `src/akilli_kasa/domain/models.py` (16 legacy tablo).
Karar dayanagi: [V2_MIMARI_KARARLARI.md](V2_MIMARI_KARARLARI.md) K-02.

| Legacy tablo | V2 karsiligi | Donusum notu | Veri tasinir mi |
|---|---|---|---|
| `hesap` | `finansal_urun` + `banka_hesabi` / `kart_hesabi` / `kredi_sozlesmesi` | Tek genel "hesap" kavrami urun turune gore ayrisir; `Hesap.tur` alani tablo secimini belirler | Hayir — kaynaktan yeniden uretilir |
| `islem` | `islem` (V2 sozlesmesi) | Tutar kolonu kaldirilir, tutar `islem_ayagi`na tasinir | Hayir |
| `islem_kaynagi` | `islem_kaynagi` (V2 sozlesmesi) | `kaynak_kayit` bagi zorunlu olur | Hayir |
| `kaynak_dosya` | `kaynak_dosya` | `durum`/`parser_*` kolonlari `kaynak_isleme`ye tasinir; ad ve yol sifrelenir | Hayir |
| `kaynak_isleme` | `kaynak_isleme` | `uretilen_kayit_sayisi`, `ozet_hash` eklenir | Hayir |
| `kaynak_kayit` | `kaynak_kayit` | Unique anahtar `(kaynak_isleme_id, sira_no)` olur; `sayfa_no`, `konum_kaniti`, `bolum_baglami`, `ocr_guveni` eklenir | Hayir |
| `kategori` | `kategori` (V2, eski `kategori_tanimi` sozlesmesi) | Iki tablo tek tabloda birlesir; V2 adi `kategori` olur | Seed olarak |
| `kural` | `kategori_esleme_kurali` | Ad netlestirilir | Seed olarak |
| `kural_uygulama` | `kural_uygulama_kaydi` | Append-only olur | Hayir |
| `mutabakat_adayi` | `mutabakat_adayi` (V2, eski `kayit_mutabakat_adayi` sozlesmesi) | Iki tablo tek tabloda birlesir | Hayir |
| `isyeri` | `isyeri` | `karsi_taraf`tan ayri kalir: isyeri = merchant, karsi taraf = transfer tarafi | Seed/katalog olarak |
| `isyeri_alias` | `isyeri_alias` | Append-only olur | Seed/katalog olarak |
| `plan_kalemi` | `butce_plani` + `butce_kalemi` | Aylik butce iki seviyeye ayrilir; **yaklasan odeme icin kullanilmaz** (K-07) | Hayir |
| `kredi` | `kredi_sozlesmesi` | Ozet alanlari (`kalan_toplam_borc`, `sonraki_taksit_tarihi`) tablo kolonu olmaktan cikar, `kredi_durum_goruntusu` ve turetilmis gorunume tasinir | Hayir |
| `kredi_taksiti` | `kredi_plan_taksiti` + `kredi_taksiti_bileseni` | Bilesenler ayri tabloya cikar; `0` yazma pratigi biter (B-18) | Hayir |
| `borc_kalemi` | `kisi_borc_iliskisi` + `kisi_borc_kullandirimi` + `kisi_borc_odeme_olayi` + `kisi_borc_degerleme_goruntusu` | Tek satirlik borc kaydi olay tabanli modele ayrisir | Hayir |
| `bordro` | `bordro_kaydi` + `bordro_kalemi` | Serbest alanlar normalize satirlara ayrisir (I-P2) | Hayir |
| `ucret_bildirimi` | `ucret_bildirimi_kaniti` | Kanit niteligi ada yansir | Hayir |
| `yan_hak_cuzdani` | `yan_hak_tanimi` | Katalog olur | Seed olarak |
| `yan_hak_hareketi` | `bordro_yan_hak` | Bordro donemine baglanir | Hayir |

Hedef modullerdeki mevcut V2 tablolarindan **cift kalanlar** birlestirilir:

| Bugun ikili | V2'de tek |
|---|---|
| `kategori` (domain) + `kategori_tanimi` (mutabakat_hedef) | `kategori` |
| `mutabakat_adayi` (domain) + `kayit_mutabakat_adayi` (mutabakat_hedef) | `mutabakat_adayi` |
| `kural` (domain) + `kategorilendirme_kurali` (mutabakat_hedef) | `kategori_esleme_kurali` |
| `isyeri`/`isyeri_alias` (domain) + `karsi_taraf`/`karsi_taraf_aliasi` (mutabakat_hedef) | `isyeri`/`isyeri_alias` **ve** `karsi_taraf`/`karsi_taraf_hesabi` (farkli kavramlar, ikisi de kalir) |

**Veri tasima politikasi (K-01).** Tablodaki "Veri tasinir mi" sutununda
`Hayir` yazan her satir icin veri **eski veritabanindan kopyalanmaz**;
81 kaynak kanittan yeniden uretilir. Yalnizca sistem kataloglari
(kategori, kurum, deger birimi, rol/yetki, yan hak tanimi, parser profili,
karantina kodu) seed olarak tasinir.

---

## 16. Yeni tablo envanteri

Bugun kod tabaninda **hic bulunmayan** ve V2'de eklenen tablolar:

```text
D3   belge_siniflandirma
D3   kaynak_karantina
D3   kaynak_urun_eslesmesi
D3   kaynak_kisi_eslesmesi
D7   karsi_taraf_hesabi
D10  butce_plani
D10  butce_kalemi
D10  yukumluluk
D10  yukumluluk_donemi
D10  yukumluluk_islem_eslesmesi
D10  hatirlatma_kurali
D10  bildirim_teslimati
D11  net_varlik_goruntusu
D11  net_varlik_goruntusu_kalemi
D12  yatirim_hesabi
D12  yatirim_araci
D12  yatirim_islemi
D12  yatirim_lotu
D12  yatirim_pozisyon_goruntusu
D12  piyasa_fiyati
D12  ajan_baglanti_profili
D12  ajan_calistirma
D12  onerim_istegi
D12  onerim
D12  onerim_kaniti
D12  onerim_onayi
```

Toplam 26 yeni tablo. Mevcut hedef modullerden korunan 74 tablonun 12'si
kolon sozlesmesi degisikligi alir (bkz. bolum 5, 7.1, 8.2 ve 15).

---

## 17. Yasam dongusu ve politika ozeti

| Politika | Tablolar | Uygulama |
|---|---|---|
| `IMMUTABLE` | `kaynak_dosya`, `kaynak_kayit`, `denetim_olayi`, `islem_ayagi`, `islem_bileseni`, `mutabakat_karari`, `hesap_ekstresi_satiri`, `kart_ekstresi_satiri`, `kredi_plan_taksiti`, `kredi_taksiti_bileseni`, `bordro_kalemi`, `bordro_yan_hak`, `kisi_borc_kullandirimi`, `kisi_borc_odeme_olayi`, `*_goruntusu_kalemi`, `yatirim_islemi`, `onerim_kaniti`, `onerim_onayi` | `BEFORE UPDATE OR DELETE` trigger `RAISE EXCEPTION` |
| `APPEND_ONLY` | Butun `*_goruntusu` tablolari, `*_eslesmesi`, `*_dagitimi`, `kullanici_rol`, `finansal_urun_referansi`, `finansal_urun_sahibi`, `islem_kaynagi`, `kaynak_karantina`, `bildirim_teslimati`, `ucret_sozlesmesi`, `bordro_kaydi`, `hesap_ekstresi`, `kart_ekstresi`, `kredi_odeme_plani` | `BEFORE DELETE` trigger; `UPDATE` yalniz `durum` gecisine izinli |
| `DURUM_GECISLI` | `kullanici`, `finansal_urun`, `banka_hesabi`, `ek_hesap`, `kart_hesabi`, `kart`, `kredi_sozlesmesi`, `kaynak_isleme`, `islem`, `mutabakat_adayi`, `kart_taksit_plani`, `kart_taksiti`, `yukumluluk`, `yukumluluk_donemi`, `kisi_borc_iliskisi`, `istihdam`, `yatirim_hesabi`, `yatirim_lotu` | Gecis matrisi trigger'i |
| `KATALOG` | `rol`, `yetki`, `rol_yetki`, `kurum`, `kurum_birimi`, `kategori`, `kategori_esleme_kurali`, `deger_birimi`, `yan_hak_tanimi`, `belge_karantina_nedeni`, `yatirim_araci` | Seed; silme yalniz referanssizken |
| `MUTABLE` | `kisi`, `isyeri`, `karsi_taraf`, `butce_plani`, `butce_kalemi`, `hatirlatma_kurali`, `personel`, `ajan_baglanti_profili` | Standart; `guncellenme_zamani` zorunlu |

---

## 18. PII sinifi ozeti

| Sinif | Ornek alanlar | Kural |
|---|---|---|
| `P3` | `kaynak_dosya.orijinal_ad_sifreli`, `saklanan_yol_sifreli`, `kaynak_kayit.ham_metin`, `kaynak_kayit.ham_alanlar` | Sifreli saklanir; log ve API cevabinda **hicbir kosulda** yer almaz; ajana gonderilmez |
| `P2` | Butun tutar/tarih/aciklama alanlari, `kisi.ad`, `personel.*`, bordro kalemleri, borc olaylari | Loglanmaz; API'de yetkiyle; ajana yalniz toplulastirilmis |
| `P1` | `*_sonu` (son dort), `referans_hmac`, `manifest_yol_hmac`, `gorunen_ad`, `denetim_olayi.ozet`, `bolum_baglami` | Loglanabilir; API'de serbest |
| `P0` | Katalog kodlari, sayaclar, `sha256`, guven skorlari, zaman damgalari | Serbest |

**Tam kimlikleyici yasagi (K-09).** Asagidaki degerler hicbir tabloda,
hicbir kolonda, hicbir `JSONB` alani icinde ve hicbir log satirinda acik
metin olarak bulunamaz:

```text
tam IBAN
tam kart numarasi
tam hesap numarasi
tam kredi referans numarasi
TCKN
```

Bu kural `kaynak_kayit.ham_metin` icin de gecerlidir: parser, ham metni
yazmadan once tam kimlikleyici desenlerini maskeler. Maskeleme oncesi ham
deger yalnizca bellekte yasar ve HMAC uretimi icin kullanilir.

---

## 19. Indeks stratejisi

| Amac | Indeks |
|---|---|
| Hareket defteri (urun + zaman) | `ix_islem_ayagi_urun_zaman (finansal_urun_id, islem.olay_tarihi)` — `islem` ile join uzerinden materialized |
| Kart filtresi | `ix_kart_ekstresi_satiri_kart (kart_id, islem_zamani)` |
| Yaklasan odeme | `ix_yukumluluk_donemi_vade (vade_tarihi, durum)` |
| Kanit gezinme | `ix_kaynak_kayit_isleme (kaynak_isleme_id, sira_no)` (unique) |
| Urun cozumleme | `ix_finansal_urun_referansi_hmac (referans_hmac)` |
| Manifest karsilastirma | `uq_kaynak_dosya_manifest (manifest_yol_hmac)` |
| Idempotency | `uq_kaynak_dosya_sha256 (sha256)` |
| Mutabakat taramasi | `ix_mutabakat_adayi_durum (durum, skor DESC)` |
| Bordro donemi | `uq_bordro_kaydi_donem (istihdam_id, donem_yili, donem_ayi)` |
| Tazelik | `ix_kaynak_isleme_bitis (bitis_zamani DESC)` |

Kismi indeksler (`WHERE`) yalnizca PostgreSQL sozdizimiyle yazilir; SQLite
uyumlulugu icin cift tanim **yapilmaz** (K-01).

---

## 20. Kabul kriterleri karsiligi

| Faz A kabul kriteri | Bu belgedeki karsiligi |
|---|---|
| Butun minimum domain/tablo envanteri kolon/lifecycle/constraint duzeyinde tanimlandi | Bolum 3-14, 16, 17 |
| Kart ekstre satirinda dogrudan kart kimligi ve section-context kurali | Bolum 7.1 |
| Yukumluluk, donem, odeme eslesmesi, kalan tutar, hatirlatma ve bildirim modeli | Bolum 12 |
| Halkbank kredi XLSX aritmetik invariantlari | Bolum 8.3 (I-K1..I-K6) |
| Arti/eksi ve transfer ornekleri sentetik degerlerle | Bolum 9.4 |
| Yatirim ve ajan/harness extension point'leri guvenli sinirlarla | Bolum 14 (I-A1..I-A5) |
| 2022-2026 tarih erisimi | Bolum 11 (K-08 karsiligi) |
| Legacy -> V2 esleme tablosu | Bolum 15 |
| Butun hedef tablolarin yasam dongusu | Bolum 17 |
| PII sinifi | Bolum 1.5, 18 |

---

## Ilgili belgeler

- [V2_MIMARI_KARARLARI.md](V2_MIMARI_KARARLARI.md)
- [V2_KAYNAK_IMPORT_SOZLESMESI.md](V2_KAYNAK_IMPORT_SOZLESMESI.md)
- [V2_API_VE_ARAYUZ_SOZLESMESI.md](V2_API_VE_ARAYUZ_SOZLESMESI.md)
- [V2_GECIS_RESET_VE_GERI_DONUS_PLANI.md](V2_GECIS_RESET_VE_GERI_DONUS_PLANI.md)
- [V2_KABUL_MATRISI.md](V2_KABUL_MATRISI.md)
- [V2_MIMARI_INCELEME_KANITLARI.md](V2_MIMARI_INCELEME_KANITLARI.md)
