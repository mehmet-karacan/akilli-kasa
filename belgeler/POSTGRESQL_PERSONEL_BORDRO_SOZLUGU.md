# PostgreSQL Personel ve Bordro Sozlugu

## 1. Amac ve kapsam

Bu belge personel, istihdam, ucret kosulu, ucret bildirimi, bordro revizyonu, normalize
bordro kalemi, yan hak tahakkuku ve bordro-banka hareketi mutabakatini tanimlar.
Legacy `bordro.kalemler` JSON alani hedef model degildir; yalniz gecis kaynagidir.

`PERSONEL_BORDRO`, `KIMLIK` ve `KURUM` dilimlerine baglidir. Isveren serbest metin
olarak yeni semaya tasinmaz; `istihdam.isveren_kurum_id` ile
`POSTGRESQL_KURUM_SOZLUGU.md` kataloguna baglanir. Bordro banka hareketi degildir ve
yan haklar gelir/gider toplamlarina eklenmez.

## 2. Domain akisi

```text
kisi
└── personel
    └── istihdam -> kurum / kurum_birimi
        ├── ucret_sozlesmesi
        ├── ucret_bildirimi_kaniti -> ucret_bildirimi_eslesmesi
        ├── yan_hak_tanimi
        └── bordro_kaydi (revizyon zinciri)
            ├── bordro_kalemi
            ├── bordro_yan_hak
            └── bordro_odeme_eslesmesi -> islem
```

Kararlar:

- Personel, kisi ve kullanici ayri kavramlardir.
- Bir kisi zaman icinde birden cok istihdama sahip olabilir.
- Bordro donemi `DATE` ile ayin ilk gunu olarak saklanir; serbest `YYYY-AA` metni
  hedef anahtar degildir.
- Ayni donemin duzeltilmis bordrosu eski satiri ezmez; revizyon zinciri kurar.
- Bordro kalemleri para, gun, oran, adet veya metin olabilir; her sey para yapilmaz.
- Ucret artisi ve ozel odul bildirimi ayni kavram degildir. Ucret artisi sozlesme
  revizyonunu destekleyebilir; ozel odul bildirimi bordro kazanc kalemini kanitlar.
- Banka maas hareketi yalniz onayli mutabakat bagi ile bordroya baglanir. Bu bag ikinci
  gelir kaydi uretmez.

## 3. Ortak enum ve kodlar

| Alan | Degerler |
| --- | --- |
| Istihdam durumu | `PLANLI`, `AKTIF`, `ASKIDA`, `SONLANDI` |
| Ucret turu | `AYLIK`, `GUNLUK`, `SAATLIK` |
| Bildirim turu | `UCRET_ARTISI`, `PRIM_OZEL_ODUL`, `DIGER` |
| Bordro durumu | `TASLAK`, `ONAYLANDI`, `IPTAL` |
| Kalem turu | `KAZANC`, `MATRAH`, `YASAL_KESINTI`, `EK_KESINTI`, `CALISMA`, `BILGI` |
| Deger turu | `TUTAR`, `GUN`, `ORAN`, `ADET`, `METIN` |
| Bordro etkisi | `NET_ARTIRIR`, `NET_AZALTIR`, `BRUT_BILGI`, `BILGI` |
| Yan hak turu | `YEMEK`, `YOL`, `INTERNET`, `SAGLIK`, `BIRIKIM`, `DIGER` |
| Yan hak saglama bicimi | `NAKIT`, `KART_CUZDAN`, `AYNI`, `SIGORTA`, `DIGER` |
| Mutabakat durumu | `ADAY`, `ONAYLANDI`, `REDDEDILDI` |

Enumlar ilk migration'da PostgreSQL native enum yerine `VARCHAR + CHECK` kullanir;
SQLite/PostgreSQL parity ve kontrollu genisletme korunur.

## 4. Tablo kartlari

### 4.1 `personel`

**Amac:** Bir kisinin calisan profilini, kullanici hesabindan ayri tutmak.

**Kolon sirasi:**

```text
id
kisi_id
personel_kodu
durum
ilk_ise_giris_tarihi
son_isten_ayrilis_tarihi
aciklama
uuid
olusturulma_zamani
olusturan_kullanici_id
guncellenme_zamani
guncelleyen_kullanici_id
versiyon_no
```

- `kisi_id NOT NULL UNIQUE -> kisi.id ON DELETE RESTRICT`.
- `personel_kodu` kaynakta yoksa nullable; sahte sicil numarasi uretilmez.
- Tarihler kisinin tum kariyer ozeti degil, uygulama kapsamindaki bilinen sinirlardir.
- `son_isten_ayrilis_tarihi >= ilk_ise_giris_tarihi`.
- `durum`: `AKTIF`, `PASIF`; istihdam durumundan turetilemedigi eski kaynaklar icin
  gecis kolayligi degil, personel profilinin operasyonel durumudur.
- Indeksler: `kisi_id` unique, dolu `personel_kodu` unique, `uuid` unique.
- Hard delete yok; PII erisimi personel/bordro yetkisi gerektirir.

### 4.2 `istihdam`

**Amac:** Personel ile isveren arasindaki tarihli is iliskisini tutmak.

**Kolon sirasi:**

```text
id
personel_id
isveren_kurum_id
kurum_birimi_id
istihdam_referansi
durum
baslangic_tarihi
bitis_tarihi
unvan
aciklama
uuid
olusturulma_zamani
olusturan_kullanici_id
guncellenme_zamani
guncelleyen_kullanici_id
versiyon_no
```

- FK'ler `RESTRICT`; `kurum_birimi_id` varsa ayni isveren kurumuna ait olmalidir.
- `bitis_tarihi >= baslangic_tarihi`; `SONLANDI` icin bitis tarihi zorunlu.
- Ayni personel/isveren icin cakisan istihdam araliklari yasaktir. Iki veritabaninda
  tetikleyici ve ortak kontrat testi kullanilir; servis dogrulamasi kullaniciya erken
  hata vermek icin ayrica uygulanabilir.
- `istihdam_referansi` kaynakta yoksa nullable; doluysa kurum icinde unique.
- Indeksler: `personel_id`, `isveren_kurum_id`, `kurum_birimi_id`,
  `(personel_id, baslangic_tarihi, bitis_tarihi)`, `uuid`.
- Sonlandirma satiri silmez; durum ve bitis tarihiyle korunur.

### 4.3 `ucret_sozlesmesi`

**Amac:** Istihdamin belirli tarih araligindaki temel ucret kosulunu ve revizyonunu
tutmak. Gercek odenen maas veya bordro toplami degildir.

**Kolon sirasi:**

```text
id
istihdam_id
kaynak_dosya_id
yerine_gectigi_ucret_sozlesmesi_id
revizyon_no
ucret_turu
durum
gecerlilik_baslangic_tarihi
gecerlilik_bitis_tarihi
brut_ucret_tutari
net_ucret_tutari
para_birimi
aciklama
uuid
olusturulma_zamani
olusturan_kullanici_id
guncellenme_zamani
guncelleyen_kullanici_id
versiyon_no
```

- `istihdam_id` zorunlu, `kaynak_dosya_id` kanit varsa zorunlu hale gelen FK'dir;
  migration ile elle olusturulan ilk sozlesme ayri audit nedeni tasir.
- En az `brut_ucret_tutari` veya `net_ucret_tutari` dolu ve pozitif olmalidir.
- Para birimi tutar varsa zorunlu, ISO 4217 uppercase.
- `UNIQUE (istihdam_id, revizyon_no)`; yerine gecilen sozlesme ayni istihdamdadir.
- Ayni istihdamda `ONAYLANDI` sozlesmelerin gecerlilik araligi cakisma yapamaz.
- Revizyon eski satiri guncellemez; yeni satir ve `yerine_gectigi...` bagi kurar.
- Indeksler: `istihdam_id`, `kaynak_dosya_id`, gecerlilik araligi, `uuid`.

### 4.4 `ucret_bildirimi_kaniti` ve `ucret_bildirimi_eslesmesi`

**Amac:** Ucret artisi veya prim/ozel odul belgesini degistirmeden saklamak ve ilgili
sozlesme ya da bordro kalemiyle ayri karar kaydi uzerinden eslestirmek.

**Kolon sirasi:**

```text
id
istihdam_id
kaynak_dosya_id
bildirim_turu
belge_tarihi
gecerlilik_tarihi
oran
net_tutari
para_birimi
aciklama
uuid
olusturulma_zamani
olusturan_kullanici_id
```

- Append-only kanit tablosudur; uygulama rolu UPDATE/DELETE edemez.
- `kaynak_dosya_id NOT NULL`; `UNIQUE (kaynak_dosya_id, bildirim_turu)`.
- En az `oran` veya `net_tutari` doludur. `oran` yuzde degeri olarak
  `0 < oran <= 100`; oran uydurulmaz. Tutar varsa pozitif ve para birimi zorunludur.
- Sonradan eslesme kanit satirini guncellemez. Append-only
  `ucret_bildirimi_eslesmesi` satiri; bildirim, karar kullanicisi/zamani/nedeni ve XOR
  olarak yalniz `ucret_sozlesmesi_id` veya `bordro_kalemi_id` tutar.
- Ucret artisi yalniz ayni istihdamin ucret sozlesmesine, prim/ozel odul yalniz ayni
  istihdamin bordro kalemine eslesir. `DIGER` iki hedef turunden birini kullanabilir.
- Bildirim ve her hedef en fazla bir eslesmede kullanilir. Eslesme yoksa kanit
  karantinaya atilmaz; `eslesme_bekliyor` raporu verir.

`ucret_bildirimi_eslesmesi` kolon sirasi:

```text
id
ucret_bildirimi_kaniti_id
ucret_sozlesmesi_id
bordro_kalemi_id
karar_kullanici_id
karar_zamani
eslesme_nedeni
uuid
olusturulma_zamani
olusturan_kullanici_id
```

### 4.5 `bordro_kaydi`

**Amac:** Bir istihdamin aylik bordro ust kaydini ve belge revizyonunu tutmak.

**Kolon sirasi:**

```text
id
istihdam_id
kaynak_dosya_id
onceki_bordro_kaydi_id
donem_tarihi
revizyon_no
durum
aylik_net_ucret_tutari
aylik_brut_ucret_tutari
kazanc_toplam_tutari
yasal_kesinti_toplam_tutari
ek_kesinti_toplam_tutari
toplam_odenen_tutari
para_birimi
aciklama
uuid
olusturulma_zamani
olusturan_kullanici_id
guncellenme_zamani
guncelleyen_kullanici_id
versiyon_no
```

- `donem_tarihi` ayin ilk gunu olmak zorundadir.
- `UNIQUE (istihdam_id, donem_tarihi, revizyon_no)` ve `kaynak_dosya_id UNIQUE`.
- `onceki_bordro_kaydi_id` ayni istihdam/doneme ait daha dusuk revizyondur ve en fazla bir
  yeni bordro tarafindan izlenir.
- Tum parasal ozetler kaynakta varsa `>= 0`; eksik alan null kalir. Para birimi en az
  bir tutar varsa zorunludur.
- Ayni istihdam/donemde yalniz bir `ONAYLANDI` etkin revizyon bulunur. Iki veritabaninda
  kosullu unique indeks ve kontrat testi uygulanir.
- Durum gecisleri: `TASLAK -> ONAYLANDI`, `TASLAK/ONAYLANDI -> IPTAL`. Iptal edilen
  satir silinmez; yeni revizyon onceki satiri ezmez.
- Indeksler: `(istihdam_id, donem_tarihi)`, `kaynak_dosya_id`,
  `onceki_bordro_kaydi_id`,
  `durum`, `uuid`.
- Bordro PII ve finansal kanittir; asgari bordro yetkisi disinda listelenmez.

### 4.6 `bordro_kalemi`

**Amac:** Legacy JSON icindeki kazanc, matrah, kesinti, calisma ve bilgi alanlarini
sorgulanabilir tipli satirlara donusturmek.

**Kolon sirasi:**

```text
id
bordro_kaydi_id
kaynak_kayit_id
kalem_kodu
kalem_turu
deger_turu
bordro_etkisi
sira_no
tutar
sayisal_deger
metin_degeri
para_birimi
ad
aciklama
uuid
olusturulma_zamani
olusturan_kullanici_id
```

- Append-only bordro kanitidir; duzeltme yeni bordro revizyonunda yeni kalemlerdir.
- `UNIQUE (bordro_kaydi_id, kalem_kodu)` ve `UNIQUE (bordro_kaydi_id, sira_no)`.
- `kalem_kodu` stabil ASCII katalog kodu, `ad` kullaniciya gosterilen addir.
- Deger XOR kurali:
  - `TUTAR`: yalniz `tutar` dolu, `tutar >= 0`, para birimi zorunlu.
  - `GUN`, `ORAN`, `ADET`: yalniz `sayisal_deger` dolu ve negatif degil.
  - `METIN`: yalniz bos olmayan `metin_degeri` dolu.
- `ORAN` yuzde olarak tutulur; katsayi degildir.
- `NET_ARTIRIR` yalniz `KAZANC`, `NET_AZALTIR` yalniz kesinti turlerinde kullanilir.
  Matrah/calisma/isveren primi gibi kalemler `BRUT_BILGI` veya `BILGI`dir.
- `kaynak_kayit_id` hedef kaynak zinciri hazir olana kadar nullable olabilir; bordro
  ve kaynak dosya bagi yine zorunludur.
- Indeksler: `bordro_kaydi_id`, `kaynak_kayit_id`, `(kalem_kodu, kalem_turu)`, `uuid`.

### 4.7 `yan_hak_tanimi`

**Amac:** Istihdama sunulan yan hak turunu ve zaman araligini tanimlamak; donemsel
tahakkuk veya cuzdan hareketi tutmamak.

**Kolon sirasi:**

```text
id
istihdam_id
saglayici_kurum_id
yan_hak_kodu
yan_hak_turu
saglama_bicimi
durum
gecerlilik_baslangic_tarihi
gecerlilik_bitis_tarihi
ad
aciklama
uuid
olusturulma_zamani
olusturan_kullanici_id
guncellenme_zamani
guncelleyen_kullanici_id
versiyon_no
```

- `UNIQUE (istihdam_id, yan_hak_kodu, gecerlilik_baslangic_tarihi)`.
- Ayni kodun aktif gecerlilik araliklari cakisma yapamaz.
- Saglayici kurum kaynakta yoksa nullable; isim tahmin edilmez.
- `durum`: `PLANLI`, `AKTIF`, `SONLANDI`; bitis/baslangic tarih sirasi zorunlu.
- Indeksler: `istihdam_id`, `saglayici_kurum_id`, gecerlilik araligi, `uuid`.

### 4.8 `bordro_yan_hak`

**Amac:** Belirli bordro revizyonunda gerceklesen yan hak tahakkukunu tutmak.

**Kolon sirasi:**

```text
id
bordro_kaydi_id
yan_hak_tanimi_id
bordro_kalemi_id
tahakkuk_tutari
para_birimi
aciklama
uuid
olusturulma_zamani
olusturan_kullanici_id
```

- Append-only; `UNIQUE (bordro_kaydi_id, yan_hak_tanimi_id)`.
- `bordro_kalemi_id` doluysa ayni bordroya ait ve `UNIQUE` olmalidir. Böylece ayni
  PDF kalemi iki kez yan hak tahakkuku sayilmaz.
- `tahakkuk_tutari > 0`; para birimi zorunlu.
- Yan hak tahakkuku canonical gelir veya gider degildir. Kisisel banka/kart harcamasi
  ile eslestirilse bile yalniz rapor disi mutabakat bagidir.
- Indeksler: uc FK ve `uuid`.

### 4.9 `bordro_odeme_eslesmesi`

**Amac:** Bordrodaki net odeme ile canonical banka maas hareketi arasindaki aday veya
onayli bagi tutmak.

**Kolon sirasi:**

```text
id
bordro_kaydi_id
islem_id
karar_kullanici_id
mutabakat_durumu
eslesen_tutar
para_birimi
guven_puani
karar_zamani
aciklama
uuid
olusturulma_zamani
olusturan_kullanici_id
guncellenme_zamani
guncelleyen_kullanici_id
versiyon_no
```

- `UNIQUE (bordro_kaydi_id, islem_id)`.
- `eslesen_tutar > 0`, para birimi zorunlu; `0 <= guven_puani <= 1`.
- `ONAYLANDI` veya `REDDEDILDI` icin karar kullanicisi ve zamani zorunludur.
- Ayni canonical maas hareketinin birden cok etkin bordroya onayli baglanmasi yasaktir.
- Eslesen tutar bordro netiyle farkli olabilir; fark otomatik sifirlanmaz, mutabakat
  raporunda aciklanir.
- Bu tablo yeni `islem` uretmez ve rapor gelirini iki kez saymaz.
- Indeksler: `bordro_kaydi_id`, `islem_id`, `(mutabakat_durumu, karar_zamani)`, `uuid`.

## 5. Legacy JSON kalem eslemesi

Asagidaki kodlar mevcut parser'in gercek alan envanterini kapsar. JSON anahtari
bulunmayan donemde sifir satir uretilmez.

| Legacy grup / anahtar | Kalem kodu | Tur | Deger | Etki |
| --- | --- | --- | --- | --- |
| `kazanclar/Aylik Net Ucret` | `AYLIK_NET_UCRET` | KAZANC | TUTAR | BILGI |
| `kazanclar/Aylik Brut Ucret` | `AYLIK_BRUT_UCRET` | KAZANC | TUTAR | BRUT_BILGI |
| `kazanclar/Ozel Odul` | `OZEL_ODUL_NET` | KAZANC | TUTAR | NET_ARTIRIR |
| `calisma/SGK Gunleri` | `SGK_GUN` | CALISMA | GUN | BILGI |
| `calisma/Genel Tatil Gunu` | `GENEL_TATIL_GUN` | CALISMA | GUN | BILGI |
| `calisma/Normal Gun` | `NORMAL_GUN` | CALISMA | GUN | BILGI |
| `calisma/Hafta Sonu` | `HAFTA_SONU_GUN` | CALISMA | GUN | BILGI |
| `yan_haklar/Yol Destegi` | `YAN_HAK_YOL_NET` | KAZANC | TUTAR | BILGI |
| `yan_haklar/Internet Destegi` | `YAN_HAK_INTERNET_NET` | KAZANC | TUTAR | BILGI |
| `yan_haklar/Yemek Karti` | `YAN_HAK_YEMEK_KARTI` | KAZANC | TUTAR | BILGI |
| `yan_haklar/Saglik Vakfi` | `YAN_HAK_SAGLIK` | KAZANC | TUTAR | BILGI |
| `matrah_ve_kesintiler/SGK Matrahi` | `SGK_MATRAHI` | MATRAH | TUTAR | BRUT_BILGI |
| `matrah_ve_kesintiler/Gelir Vergisi Matrahi` | `GELIR_VERGISI_MATRAHI` | MATRAH | TUTAR | BRUT_BILGI |
| `matrah_ve_kesintiler/Damga Vergisi Matrahi` | `DAMGA_VERGISI_MATRAHI` | MATRAH | TUTAR | BRUT_BILGI |
| `matrah_ve_kesintiler/SGK Isci Primi` | `SGK_ISCI_PRIMI` | YASAL_KESINTI | TUTAR | NET_AZALTIR |
| `matrah_ve_kesintiler/SGK Isci Issizlik Primi` | `SGK_ISCI_ISSIZLIK_PRIMI` | YASAL_KESINTI | TUTAR | NET_AZALTIR |
| `matrah_ve_kesintiler/Gelir Vergisi` | `GELIR_VERGISI` | YASAL_KESINTI | TUTAR | NET_AZALTIR |
| `matrah_ve_kesintiler/Damga Vergisi` | `DAMGA_VERGISI` | YASAL_KESINTI | TUTAR | NET_AZALTIR |
| `matrah_ve_kesintiler/SGK Isveren Primi` | `SGK_ISVEREN_PRIMI` | BILGI | TUTAR | BRUT_BILGI |
| `matrah_ve_kesintiler/SGK Isveren Issizlik Primi` | `SGK_ISVEREN_ISSIZLIK_PRIMI` | BILGI | TUTAR | BRUT_BILGI |
| `matrah_ve_kesintiler/Odenecek SGK Isveren Primi` | `ODENECEK_SGK_ISVEREN_PRIMI` | BILGI | TUTAR | BRUT_BILGI |
| `matrah_ve_kesintiler/Hazine Tesvigi` | `HAZINE_TESVIGI_5510` | BILGI | TUTAR | BRUT_BILGI |
| `matrah_ve_kesintiler/Asgari Ucret Gelir Vergisi Indirimi` | `ASGARI_UCRET_GV_INDIRIMI` | BILGI | TUTAR | BRUT_BILGI |
| `matrah_ve_kesintiler/Asgari Ucret Damga Vergisi Indirimi` | `ASGARI_UCRET_DV_INDIRIMI` | BILGI | TUTAR | BRUT_BILGI |
| `matrah_ve_kesintiler/Ozel Saglik Sigortasi` | `OZEL_SAGLIK_SIGORTASI` | BILGI | TUTAR | BRUT_BILGI |
| `ek_kesintiler/Internet Destegi Kesintisi` | `INTERNET_DESTEGI_KESINTISI` | EK_KESINTI | TUTAR | NET_AZALTIR |
| `ek_kesintiler/Yemek Karti Ayni` | `YEMEK_KARTI_AYNI_KESINTI` | EK_KESINTI | TUTAR | NET_AZALTIR |
| `ek_kesintiler/Saglik Vakfi Ayni` | `SAGLIK_VAKFI_AYNI_KESINTI` | EK_KESINTI | TUTAR | NET_AZALTIR |
| `ek_kesintiler/Birikim` | `BIRIKIM_KESINTISI` | EK_KESINTI | TUTAR | NET_AZALTIR |

Legacy ust seviye `ozel_odul_net` ve `yemek_yardimi_net`, grup icindeki ayni kalemlerin
uyumluluk kopyasidir. Hedefte ikinci kalem uretilmez; yalniz ETL reconciliation
kontrolunde grup degeriyle eslesmesi dogrulanir. Eski parser bu ust uyumluluk alanini
eslesme bulamadiginda mekanik `0` ile doldurmustur. Grup icinde kaynakli kalem varken
ustteki sifir finansal kanit sayilmaz ve grup degerini gecersiz kilmaz; sifirdan farkli
iki deger celisirse kayit karantinaya gider.

## 6. Ozet mutabakat denklemleri

Kaynak PDF semantigi kesinlesmeden genel muhasebe formulu varsayilmaz. Her bordroda
asagidaki kanit kontrolleri yapilir:

1. Legacy ust ozet tutarlari hedef `bordro_kaydi` ozetleriyle Decimal olarak bire bir
   ayni.
2. Her JSON anahtari hedefte en fazla bir `bordro_kalemi` uretir.
3. Tutarli hedef kalemlerin UUID/kod/degeri tekrar ETL'de degismez.
4. Legacy ust seviye uyumluluk alani sifirdan farkli ve grup kalemiyle farkliysa dilim
   karantinaya gider; eski parserin mekanik sifiri yok sayilir ve iki tutar toplanmaz.
5. `bordro_yan_hak` toplami maas gelirine eklenmez.
6. `bordro_odeme_eslesmesi` onayli olsa bile canonical maas islemi yeniden uretilmez.
7. Bordro neti ile banka maas hareketi farkliysa fark gorunur kalir; kaynak olmadan
   prim, kesinti veya iade diye siniflandirilmaz.

## 7. Legacy tablo eslemesi

| Legacy | Hedef | Karar |
| --- | --- | --- |
| `bordro.donem` | `bordro_kaydi.donem_tarihi` | `YYYY-AA` -> ayin ilk gunu; gecersizse karantina |
| `bordro.isveren` | `istihdam.isveren_kurum_id` | Onayli kurum UUID eslemesi zorunlu |
| Bordro ust tutarlari | `bordro_kaydi.*_tutari` | Decimal bire bir |
| `bordro.kalemler` | `bordro_kalemi`, `bordro_yan_hak` | Bu belgedeki deterministik kod sozlugu |
| `bordro.kaynak_sha256` | `kaynak_dosya` | Hash ile mevcut kanit baglanir; hash tekrar tutulmaz |
| `ucret_bildirimi` | `ucret_bildirimi_kaniti` | Kaynak dosya + istihdam bagi; eslesme ayri karar satiridir |
| `yan_hak_cuzdani` | sonraki yan hak cuzdan/urun dilimi | Bordro tanimi degildir; bakiyesi bordroya yazilmaz |
| `yan_hak_hareketi` | sonraki kaynak/islem mutabakat dilimi | Bordro tahakkuku degildir; ayri kanit olarak korunur |

## 8. PII, audit ve saklama

- Bordro, ucret, istihdam ve yan hak kayitlari `HASSAS_PERSONEL` sinifidir.
- Liste API'si gerekli minimum ozeti, detay API'si yetkili kullaniciya tum normalize
  kalemleri verir. Ham PDF obje erisimi ayri belge yetkisi gerektirir.
- Gercek tutar, isim, kurum ve belge metni Git, migration, fixture veya loga girmez.
- ETL logu yalniz sayi, UUID set hash'i, kaynak manifest kimligi ve hata kodu tasir.
- Bordro/revizyon/kalem/bildirim append-only korunur; personel, istihdam, ucret
  sozlesmesi ve yan hak tanimi kontrollu audit/versiyon ile degisir.
- Saklama ve anonimlestirme PII matrisinde kesinlesmeden fiziksel silme uygulanmaz.

## 9. Migration ve ETL sirasi

Legacy veritabaninda `bordro` ve `ucret_bildirimi` adlari halen calisan uygulamaya
aittir. Hedef normalize tablolar ayni adla dogrudan olusturulmaz veya erken yeniden
adlandirilmaz. Hedef ust kayit kalici olarak `bordro_kaydi`, bildirim kaniti
`ucret_bildirimi_kaniti` adini kullanir. Bu adlar golge okuma ve kontrollu cutover
boyunca legacy tablolarla yan yana calisir; fiziksel tablo yeniden adlandirmasi gerekmez.

1. `KURUM` dilimi gercek isveren eslemesiyle `GECTI` olur.
2. `personel`, `istihdam`, `ucret_sozlesmesi`, `yan_hak_tanimi`, `bordro_kaydi`,
   `bordro_kalemi`, `bordro_yan_hak`, `ucret_bildirimi_kaniti` ve
   `ucret_bildirimi_eslesmesi` kurulur. `bordro_odeme_eslesmesi`, hedef canonical
   `islem` tablosunun kimligi kilitlenince `KAYNAK_ISLEM` diliminde kurulur; legacy
   `islem.id` degerine gecici FK verilmez.
3. Bos PostgreSQL, temiz SQLite ve mevcut SQLite kopyasinda
   upgrade-downgrade-upgrade denenir.
4. Sentetik fixture tum enum, XOR, revizyon, temporal ve append-only kurallarini
   iki DB'de test eder.
5. Gercek mutasyon oncesi sifreli yedek ve kaynak manifesti alinir.
6. ETL dry-run; kurum/personel/istihdam eslesmesi, donem/revizyon, kalem ve yan hak
   sayilarini gercek deger yazmadan raporlar.
7. Hata enjeksiyonu tam transaction rollback'i kanitlar.
8. Ilk aktarim, ikinci sifir-yeni-satir aktarimi ve UUID/FK/domain mutabakati yapilir.
9. Bordro liste/detay service ve API cevabi SQLite/PostgreSQL golge okumada normalize
   olarak ayni olur.
10. Uygulama yazma otoritesi ayrica onaylanana kadar SQLite kalir.

## 10. Dilim kabul kapisi

- [x] `KURUM` dilimi ve isveren UUID eslemesi gecti.
- [x] Tum tablo kartlari migration ve ORM ile bire bir uyumlu.
- [x] Temporal cakisma, revizyon, append-only ve deger XOR testleri iki DB'de gecti.
- [x] Legacy JSON anahtarlarinin tamami deterministik eslesti; bilinmeyen anahtar
  sessizce atlanmadi ve karantinaya alindi.
- [x] Ust seviye uyumluluk kopyalari ikinci finansal kalem uretmedi.
- [x] Bordro ve yan haklar canonical gelir/gideri degistirmedi.
- [x] Kaynak/hedef satir sayisi, UUID set hash'i ve yetim FK sonucu gecti.
- [x] Bordro liste/detay API golge okuma sonucu ayni.
- [x] PostgreSQL restore tatbikati ve geri donus noktasi dogrulandi.
- [x] Kabul kaniti ana takip planina yazildi.
