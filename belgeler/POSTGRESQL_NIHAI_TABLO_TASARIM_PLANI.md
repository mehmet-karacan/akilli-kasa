# PostgreSQL Nihai Tablo Tasarim Plani

## 1. Amac

Bu belge Akilli Kasa'nin yalniz kimlik cekirdegini degil, nihai iliskisel veri
modelinin tamamini planlar. Kullanici, personel, bordro, banka, hesap, kart, kredi,
taksit, ekstre, hareket, belge, mutabakat, kategori, yan hak ve snapshot alanlari
birbirinden ayrilir; ortak kavramlar yalniz gercekten ortak olan ana tablolarda
birlesir.

Detay kolon sozlukleri domain dilimleri halinde kesinlestirilir. Bu ana plan, hangi
kavramin hangi tabloda yasayacagini ve tablolar arasindaki sinirlari baglayici hale
getirir.

## 2. Tum sistem icin ana tablo standardi

Her tablo kendi kimligine sahiptir. Saf bag tablolari dahil ilk kolon `id` olur.

```text
id                           BIGINT PK
[foreign key ve domain alanlari]
uuid                         UUID NOT NULL UNIQUE
[tablo icin gerekli audit alanlari]
```

- `id`: veritabani ici iliski ve performans kimligi.
- `uuid`: sistemler arasi tasima, API, yedek/restore ve kayit eslestirme kimligi.
- `uuid` audit blogundan hemen once bulunur ve degistirilemez.
- Her foreign key `<hedef>_id` olarak sayisal `id` alanina baglanir.
- `aktif_mi`, `silindi_mi`, `durum`, guncelleme ve silme audit alanlari otomatik
  kolon seti degildir.
- Append-only tablolar guncellenmez; yeni gozlem, yeni revizyon veya yeni olay satiri
  eklenir.
- Para `NUMERIC(18,2)`, oranlar belgelenmis hassasiyette `NUMERIC`, tarihler `DATE`,
  zaman noktalari `TIMESTAMPTZ` olur.
- Kanitsiz veri `0`, bos metin, tahmin veya varsayilan aktiflik ile doldurulmaz.

Kimlik, yetki ve audit cekirdeginin kolon seviyesindeki sozlesmesi
`POSTGRESQL_KIMLIK_YETKI_VE_DENETIM_TASARIM_PLANI.md` dosyasindadir.

## 3. Nihai domain haritasi

```text
KIMLIK VE YETKI
kisi -> kullanici -> kullanici_kimlik_saglayici
kullanici -> kullanici_rol -> rol -> rol_yetki -> yetki
kullanici -> denetim_olayi

PERSONEL VE BORDRO
kisi -> personel -> istihdam -> bordro -> bordro_kalemi
                               |         -> bordro_yan_hak
                               -> ucret_sozlesmesi
                               -> yan_hak_tanimi
bordro -> bordro_odeme_eslesmesi -> islem

KURUM VE FINANSAL URUN
kurum -> kurum_birimi
kisi -> finansal_urun_sahibi -> finansal_urun -> urun tip tablosu

BANKA HESABI
finansal_urun -> banka_hesabi
banka_hesabi -> hesap_ekstresi -> hesap_ekstresi_satiri
banka_hesabi -> hesap_bakiye_goruntusu
banka_hesabi -> ek_hesap -> ek_hesap_durum_goruntusu

KART
finansal_urun -> kart_hesabi -> kart
kart_hesabi -> kart_ekstresi -> kart_ekstresi_satiri
kart_hesabi -> kart_durum_goruntusu
kart_hesabi -> kart_taksit_plani -> kart_taksiti
kart_taksiti -> kart_taksit_yansimasi -> kart_ekstresi_satiri
kart_hesabi -> kart_hesabi_odemesi -> islem

KREDI
finansal_urun -> kredi -> kredi_odeme_plani -> kredi_taksiti
kredi_taksiti -> kredi_taksiti_bileseni
kredi -> kredi_odeme_olayi -> kredi_odeme_dagitimi -> kredi_taksiti
kredi_odeme_dagitimi -> kredi_odeme_dagitimi_bileseni
kredi -> kredi_durum_goruntusu

KISILER ARASI BORC
kisi -> kisi_borc_iliskisi <- kisi
kisi_borc_iliskisi -> kisi_borc_kullandirimi
kisi_borc_iliskisi -> kisi_borc_odeme_olayi -> islem
kisi_borc_iliskisi -> kisi_borc_degerleme_goruntusu

BELGE VE CANONICAL HAREKET
kaynak_dosya -> kaynak_isleme -> kaynak_kayit
kaynak_kayit -> islem_kaynagi -> islem -> islem_bileseni
islem -> kategori / isyeri / karsi_taraf / finansal_urun

SNAPSHOT VE RAPORLAMA
borc_goruntusu -> borc_goruntusu_kalemi -> finansal_urun
borc_goruntusu -> borc_goruntusu_kaynagi -> kaynak_dosya
```

## 4. Domainlere gore tablo envanteri

### 4.1 Kimlik ve yetki

| Tablo | Amac | Yasam dongusu |
| --- | --- | --- |
| `kisi` | Gercek kisi ana kaydi | Silinmez; gerekirse birlestirilir/anonimlestirilir |
| `kullanici` | Insan veya teknik uygulama hesabi | Durum ve kapatilma zamani |
| `kullanici_kimlik_saglayici` | Cloudflare Access/IdP eslesmesi | Baglanma ve bag kesme zamani |
| `rol` | Is rolu | Durum |
| `yetki` | Surumle yonetilen yetki katalogu | Append/update deployment ile |
| `rol_yetki` | Rol-yetki bagi | Ekle/kaldir + denetim olayi |
| `kullanici_rol` | Tarihli kullanici rol atamasi | Gecerlilik araligi |
| `denetim_olayi` | Anlamli degisiklik olayi | Append-only |

### 4.2 Personel, ucret ve bordro

| Tablo | Amac | Yasam dongusu |
| --- | --- | --- |
| `personel` | Kisinin personel profili | Ozluk durumu, fiziksel silme yok |
| `istihdam` | Personel-isveren iliskisi | Baslangic/bitis ve durum |
| `ucret_sozlesmesi` | Gecerli ucret kosullari | Gecerlilik araligi ve revizyon |
| `bordro` | Donem bordrosu ust kaydi | Durum ve revizyon zinciri |
| `bordro_kalemi` | Kazanc, matrah, kesinti, bilgi satiri | Bordro revizyonuna bagli kanit |
| `yan_hak_tanimi` | Yol, yemek, internet, sigorta vb. | Gecerlilik araligi |
| `bordro_yan_hak` | Donemsel yan hak tahakkuku | Bordro revizyonuna bagli |
| `bordro_odeme_eslesmesi` | Bordro-banka maas hareketi bagi | Mutabakat durumu ve karar zamani |

### 4.3 Kurum ve sahiplik

| Tablo | Amac | Yasam dongusu |
| --- | --- | --- |
| `kurum` | Banka, isveren, sigorta, saglayici | Durum; finansal kanit nedeniyle silinmez |
| `kurum_birimi` | Banka subesi veya isveren birimi | Durum |
| `finansal_urun` | Urunlerin ortak kurum/sahiplik kimligi | Urun durumu ve acilis/kapanis tarihleri |
| `finansal_urun_sahibi` | Mehmet/Betul/sahip/hamil iliskisi | Gecerlilik araligi |
| `finansal_urun_referansi` | Maskeli hesap, kart, kredi referansi | Gecerlilik araligi |

`finansal_urun`, urun detaylarini tek tabloda toplamayan bir ust kimliktir. Banka
hesabi, kart hesabi, kart ve kredi kendi tablolarinda bulunur. Her alt tablo kendi
`id` ve `uuid` alanina sahiptir; `finansal_urun_id` yalniz unique foreign key olur.

## 5. Banka hesabi modeli

### 5.1 `banka_hesabi`

Vadesiz, vadeli veya yatirim hesabinin sozlesme/kimlik bilgileridir.

Asgari alanlar:

```text
id
finansal_urun_id             UNIQUE FK
hesap_turu
hesap_numarasi_sonu
iban_sonu
sube_kodu
acilis_amaci
uuid
olusturulma_zamani
olusturan_kullanici_id
guncellenme_zamani
guncelleyen_kullanici_id
versiyon_no
```

Bakiye, kullanilabilir bakiye ve bloke tutar burada tutulmaz; tarihli
`hesap_bakiye_goruntusu` satirlarinda tutulur.

### 5.2 `ek_hesap`

Kredili mevduat urunu banka hesabindan ayri tablodur.

```text
id
finansal_urun_id             UNIQUE FK
bagli_banka_hesabi_id        FK
sozlesme_referansi
kullandirim_faiz_orani
baslangic_tarihi
bitis_tarihi
durum
uuid
[audit]
```

Limit, kullanilan tutar, kalan limit ve borc degisken oldugu icin
`ek_hesap_durum_goruntusu` tablosuna yazilir.

### 5.3 Hesap belge ve snapshot tablolari

- `hesap_ekstresi`: donem, acilis/kapanis bakiyesi ve belge durumu.
- `hesap_ekstresi_satiri`: kaynak satir, tarih, valor, tutar, bakiye, banka kodu.
- `hesap_bakiye_goruntusu`: belirli andaki muhasebe/kullanilabilir bakiye.
- `ek_hesap_durum_goruntusu`: limit, kullanilan borc, kalan limit, faiz ve gozlem ani.

Ekstre satiri canonical hareket degildir. Bir kaynak satiri mutabakat sonucunda
`islem` kaydina baglanir.

## 6. Kredi karti modeli

### 6.1 `kart_hesabi`

Kredi karti borc sozlesmesini, hesap kesim duzenini ve kart programini temsil eder.
Fiziksel kart degildir.

```text
id
finansal_urun_id             UNIQUE FK
bagli_odeme_banka_hesabi_id  NULL FK
kart_programi
kart_segmenti
hesap_kesim_gunu
son_odeme_gunu
otomatik_odeme_talimati_turu
uuid
[audit]
```

### 6.2 `kart`

Fiziksel, sanal, ana veya ek karti temsil eder.

```text
id
kart_hesabi_id               NULL FK
bagli_banka_hesabi_id        NULL FK
kart_hamili_kisi_id          FK
yeniledigi_kart_id           NULL FK
kart_sonu
kart_turu                    KREDI | BANKA | ON_ODENMIS
kart_formu                   FIZIKSEL | SANAL
hamil_turu                   ANA | EK
marka
durum
verilis_tarihi
son_kullanma_ayi
son_kullanma_yili
kapama_tarihi
kapama_nedeni
ad
uuid
[audit]
```

Kart kapatildiginda hareket ve ekstre gecmisi korunur. `aktif_mi` yerine kartin
anlamli durum ve kapanis alanlari kullanilir.

### 6.3 Kart ekstre ve durum tablolari

- `kart_ekstresi`: hesap kesim/son odeme tarihi, donem borcu, faiz, ucret, vergi,
  asgari odeme ve revizyon.
- `kart_ekstresi_satiri`: harcama, iade, odeme, faiz, vergi, ucret, nakit avans veya
  bilgi satiri.
- `kart_durum_goruntusu`: limit, kullanilabilir limit, guncel borc, ekstre borcu,
  asgari odeme ve gelecek taksit toplami.

Kart limiti veya guncel borc `kart` ya da `kart_hesabi` satirinin uzerine yazilmaz.

### 6.4 Kart taksitleri

`kart_taksit_plani` orijinal taksitli alisverisi; `kart_taksiti` her donem taksitini;
`kart_taksit_yansimasi` ise taksidin hangi ekstre satirina yansidigini tutar. Kart
borcunun banka hesabindan odenmesi bu zincirin parcasi degildir.

```text
kart_taksit_plani
  id, kart_hesabi_id, kart_id, kaynak_kayit_id, isyeri_id,
  islem_tarihi, orijinal_tutar, toplam_taksit, durum, uuid, audit

kart_taksiti
  id, kart_taksit_plani_id, sira_no, beklenen_donem, vade_tarihi,
  beklenen_tutar, durum, uuid, audit

kart_taksit_yansimasi
  id, kart_taksiti_id, kart_ekstresi_satiri_id, yansiyan_tutar,
  mutabakat_durumu, uuid, audit

kart_hesabi_odemesi
  id, kart_hesabi_id, islem_id, odeme_tarihi, odeme_tutari,
  para_birimi, mutabakat_durumu, uuid, audit

kart_ekstresi_odeme_dagitimi
  id, kart_hesabi_odemesi_id, kart_ekstresi_id, dagitilan_tutar,
  uuid, audit
```

Kart ekstresine yansiyan taksit ile kart borcunun banka hesabindan odenmesi ayni olay
degildir. Ilki kart harcamasinin donemlesmesi, ikincisi hesaplar arasi transferdir.
Banka acik bir tahsis vermiyorsa kart odemesi alisveris taksitlerine dagitilmaz.
Raporlama politikasi, taksitli alisverisin orijinal toplamını taahhut olarak; ekstreye
yansiyan taksiti ise donem gideri olarak gosterir. Ikisi ayni anda gider yazilamaz.

## 7. Kredi modeli

### 7.1 `kredi`

Kredi, kredi kartindan ve banka hesabindan ayri bir varliktir. Sozlesmenin degismeyen
ve tarihsel ana kosullarini tutar.

```text
id
finansal_urun_id             UNIQUE FK
bagli_odeme_banka_hesabi_id  NULL FK
kredi_turu
sozlesme_referansi
durum
kullandirim_tarihi
planlanan_bitis_tarihi
gercek_kapanis_tarihi
kapanis_turu
kapanis_nedeni
kredi_tutari
sozlesme_faiz_orani
toplam_taksit_sayisi
para_birimi
uuid
olusturulma_zamani
olusturan_kullanici_id
guncellenme_zamani
guncelleyen_kullanici_id
versiyon_no
```

`durum` en az:

```text
PLANLANDI | AKTIF | ODEMESI_BITTI | ERKEN_KAPANDI | TEMERRUT | IPTAL
```

Kalan anapara, kalan toplam borc, kapama tutari, odenen taksit sayisi ve sonraki
taksit bilgisi `kredi` uzerine yazilmaz; tarihli `kredi_durum_goruntusu`nda tutulur.

### 7.2 `kredi_odeme_plani`

Kredinin kaynak belgelerle kanitlanan, versiyonlu odeme planidir. Yapilandirma,
erteleme veya banka tarafindan duzeltilmis yeni plan eski taksitleri guncellemez.

```text
id
kredi_id                     FK
yerine_gectigi_plan_id       NULL FK
kaynak_dosya_id              FK
revizyon_no
gecerlilik_baslangic_tarihi
gecerlilik_bitis_tarihi      NULL
plan_nedeni
durum
uuid
[audit]
```

`UNIQUE (kredi_id, revizyon_no)` olur. Ayni tarih araliginda bir kredi icin birden
fazla gecerli plan bulunamaz.

### 7.3 `kredi_taksiti`

Odeme planindaki her taksit ayri satirdir.

```text
id
kredi_odeme_plani_id         FK
kaynak_kayit_id              NULL FK
sira_no
vade_tarihi
planlanan_taksit_tutari
plan_sonrasi_kalan_anapara
para_birimi
istisna_durumu
uuid
olusturulma_zamani
olusturan_kullanici_id
guncellenme_zamani
guncelleyen_kullanici_id
versiyon_no
```

`istisna_durumu` yalniz kalici plan istisnalarini tutar:

```text
NORMAL | IPTAL | AFFEDILDI | YENI_PLANLA_DEGISTIRILDI
```

Planlanan anapara, faiz ve vergi dagilimi `kredi_taksiti_bileseni` satirlarinda tutulur.
`UNIQUE (kredi_odeme_plani_id, sira_no)` olur. Tek basina `odendi_mi`, `odeme_tarihi`
veya zamanla degisen operasyonel durum tutulmaz.

### 7.4 `kredi_taksiti_bileseni`

```text
id
kredi_taksiti_id             FK
kaynak_kayit_id              NULL FK
bilesen_turu
planlanan_tutar
para_birimi
uuid
olusturulma_zamani
olusturan_kullanici_id
```

`bilesen_turu`: `ANAPARA | FAIZ | KKDF | BSMV | SIGORTA | KOMISYON |
GECIKME_FAIZI | DIGER_MALIYET | AYRISMAYAN_FINANSMAN_MALIYETI`.

### 7.5 `kredi_odeme_olayi`

Gercek canonical banka hareketini kredi baglaminda anlamlandirir.

```text
id
kredi_id                     FK
islem_id                     FK
kaynak_kayit_id              NULL FK
odeme_turu
odeme_tarihi
toplam_tutar
para_birimi
mutabakat_durumu
uuid
[audit]
```

`odeme_turu`: `NORMAL | KISMI | EK_ODEME | GECIKMIS | ERKEN_KAPAMA |
NIHAI_KAPAMA | TERS_KAYIT`.

### 7.6 `kredi_odeme_dagitimi`

Bir kredi odeme olayinin bir veya birden fazla takside dagitimidir.

```text
id
kredi_taksiti_id             FK
kredi_odeme_olayi_id         FK
kaynak_kayit_id              NULL FK
eslesen_tutar
bag_turu
mutabakat_durumu
uuid
olusturulma_zamani
olusturan_kullanici_id
```

Bir taksidin gorunen durumu, secilen rapor tarihi itibariyla onayli dagitimlarin
toplami ve vade tarihinden turetilir. `ODENDI`, `KISMI_ODENDI`, `VADESI_GELDI` ve
`GECIKMIS` kaynak gercek olarak saklanmaz.

### 7.7 `kredi_odeme_dagitimi_bileseni`

Gercek odemenin anapara, faiz, vergi veya ayrismayan maliyet dagilimidir. Ayni tutar
hem ayrismis bilesenlere hem `AYRISMAYAN_FINANSMAN_MALIYETI` satirina yazilamaz.

### 7.8 `kredi_durum_goruntusu`

Belirli andaki kredi durum kanitidir:

```text
id
kredi_id
kaynak_dosya_id
kaynak_kayit_id             NULL
durum_zamani
sonraki_taksit_tarihi
kalan_anapara
kalan_toplam_borc
kapama_tutari
odenen_taksit_sayisi
kalan_taksit_sayisi
blokeli_tutar
bloke_cozulme_tarihi
para_birimi
uuid
olusturulma_zamani
olusturan_kullanici_id
```

Append-only'dir; yeni mobil ekran veya belge eski gozlemi guncellemez.

## 8. Kisiler arasi borc ve alacak

### 8.1 Temel ilke

Kisi borcu, kullanicinin bir kisiden aldigi veya bir kisiye verdigi degerin tarihsel
ve finansal iliskisidir. `borc` ve `alacak` iki farkli tablo degildir; taraflar acikca
`alacakli_kisi_id` ve `borclu_kisi_id` ile belirlenir.

Asil bakiye borcun dogdugu birimde tutulur:

- Turk lirasi veya yabanci para: `TRY`, `USD`, `EUR` gibi ISO 4217.
- Altin: `XAU_GRAM`, `XAU_CEYREK`, `XAU_YARIM`, `XAU_TAM` gibi belgeli birim.
- Diger ayni borclar ilk fazda desteklenmez; serbest metinle finans toplamına girmez.

Bir USD veya altin borcunun TL karsiligi borcun kendisi degil, belirli andaki
degerlemesidir. Kur/fiyat degisimi canonical gelir veya gider uretmez.

### 8.2 `deger_birimi`

```text
id
kod                          UNIQUE
tur                          PARA | ALTIN
ad
olcu_birimi
ondalik_hassasiyeti
aktif_mi
uuid
[audit]
```

### 8.3 `kisi_borc_iliskisi`

```text
id
alacakli_kisi_id             FK -> kisi.id
borclu_kisi_id               FK -> kisi.id
deger_birimi_id              FK
sozlesme_turu                SOZLU | YAZILI | DIJITAL_KAYIT
durum                        ACIK | KAPANDI | IPTAL | UYUSMAZLIK
baslangic_tarihi
planlanan_vade_tarihi        NULL
gercek_kapanis_tarihi        NULL
faiz_turu                    FAIZSIZ | SABIT | DEGISKEN | NULL
faiz_orani                   NULL
aciklama
uuid
[audit]
```

Alacakli ve borclu ayni kisi olamaz. Bir iliski tek deger biriminde tutulur; ayni
anlasmada USD ve altin varsa ayri borc iliskileri acilir.

### 8.4 `kisi_borc_kullandirimi`

Borcun ilk verilmesi veya sonradan artirilmasidir.

```text
id
kisi_borc_iliskisi_id        FK
islem_id                     NULL FK
kaynak_dosya_id              NULL FK
kullandirim_turu             ILK | EK
kullandirim_tarihi
miktar
deger_birimi_id              FK
tl_birim_kuru_fiyati         NULL
tl_karsiligi                 NULL
kur_fiyat_zamani             NULL
kur_fiyat_kaynagi            NULL
aciklama
uuid
[audit]
```

`miktar`, borcun asil birimindeki miktardir. `tl_birim_kuru_fiyati` ve
`tl_karsiligi`, yalniz o andaki kanitli kur/fiyat varsa birlikte yazilir. Kullanici
beyani kaynak olabilir fakat `KULLANICI_BEYANI` olarak acikca isaretlenir.

### 8.5 `kisi_borc_odeme_olayi`

```text
id
kisi_borc_iliskisi_id        FK
islem_id                     NULL FK
kaynak_dosya_id              NULL FK
odeme_tarihi
odenen_miktar
odeme_deger_birimi_id        FK
anapara_karsiligi_miktar
anapara_deger_birimi_id      FK
tl_birim_kuru_fiyati         NULL
tl_karsiligi                 NULL
kur_fiyat_zamani             NULL
kur_fiyat_kaynagi            NULL
odeme_turu                   NORMAL | KISMI | NIHAI | TERS_KAYIT
mutabakat_durumu
aciklama
uuid
[audit]
```

Odeme borcun biriminden farkli olabilir. Ornegin USD borcu TRY ile kapatilirsa hem
odenen TRY hem kapatilan USD miktari ve kullanilan kur kanitli olarak saklanir.

### 8.6 `kisi_borc_degerleme_goruntusu`

```text
id
kisi_borc_iliskisi_id        FK
kaynak_dosya_id              NULL FK
degerleme_zamani
kalan_miktar
deger_birimi_id              FK
tl_birim_kuru_fiyati
tl_karsiligi
kur_fiyat_kaynagi
uuid
olusturulma_zamani
olusturan_kullanici_id
```

Append-only'dir. Toplam kisi borcu/alacagi belirli rapor kesim zamani icin her acik
iliskinin kendi birim bakiyesi ve en guncel kaynakli degerlemesiyle sunulur. Kur veya
altin fiyati yoksa TL toplamına zorla eklenmez.

## 9. Canonical hareket modeli

### 9.1 `islem`

Tekillestirilmis finansal olaydir. Ekstre satiri veya taksit plani degildir.

Ana baglar:

- kaynak finansal urun,
- hedef finansal urun,
- karsi taraf ve karsi taraf hesabi,
- isyeri,
- kategori,
- duzelttigi islem,
- tarih, tutar, doviz ve raporlama durumu.

Temel turler `GELIR | GIDER | IADE | TRANSFER` olarak korunur. Kart odemesi banka
hesabindan kart hesabina transferdir. Kredi anaparasi borc stokudur; gercek kredi
taksit odemesi hesaptan cikis ve maliyet bilesenleriyle izlenir.

### 9.2 `islem_ayagi`

Bir finansal olayin varlik, borc ve gider etkilerini cok ayakli olarak tutar.

```text
id
islem_id                     FK
finansal_urun_id             NULL FK
kisi_borc_iliskisi_id        NULL FK
ayak_turu
yon                          ARTIS | AZALIS
tutar
para_birimi
uuid
olusturulma_zamani
olusturan_kullanici_id
```

### 9.3 `islem_bileseni`

Kanitli anapara, faiz, KKDF, BSMV, komisyon, vergi, sigorta veya diger maliyet
dagilimini tutar. Bilesen bilinmiyorsa sifir yazilmaz.

### 9.4 `islem_kaynagi`

Bir canonical islemi bir veya birden fazla kaynak satira baglar. Her bagin kendi `id`
ve `uuid` kimligi, bag turu, eslesen tutari, guven skoru, karar kullanicisi ve
algoritma surumu olur. Temel unique `(islem_id, kaynak_kayit_id)`dir; bir kaynak
satirinin onayli dagitimlari kaynak tutarini asamaz.

## 10. Belge ve kaynak modeli

| Tablo | Sorumluluk |
| --- | --- |
| `kaynak_dosya` | Dosya hash'i, obje anahtari, turu, boyutu ve kabul durumu |
| `kaynak_isleme` | Her parser/OCR calistirma denemesi |
| `kaynak_kayit` | Degistirilmeyen ham satir/metin ve cikarilan aday alanlar |
| `belge_karantina_nedeni` | Eksik tarih, bozuk dosya veya profil uyusmazligi |
| `islem_kaynagi` | Kaynak kayit ile canonical olay arasindaki kanit bagi |

`kaynak_dosya` silinmez. Yeniden yukleme ayni hash ile yeni finansal sonuc uretmez.
Yeni parser surumu yeni `kaynak_isleme` satiri olusturur; ham kaydi sessizce ezmez.

## 11. Kategori, isyeri ve karsi taraf

- `kategori`: hiyerarsik gelir/gider siniflandirmasi.
- `kategori_esleme_kurali`: aciklanabilir ve oncelikli siniflandirma kurali.
- `isyeri`: normalize isyeri ana kaydi.
- `isyeri_alias`: kaynak metindeki farkli isyeri yazimlari.
- `isyeri_lokasyonu`: kaynakta kanitli sehir, ulke ve MCC.
- `karsi_taraf`: kisi veya kurum gonderen/alici.
- `karsi_taraf_hesabi`: maskeli banka hesap referansi.

Kategori veya alias yonetiminde `aktif_mi` kullanilabilir; cunku bunlar kullanici
tarafindan acilip kapatilan configuration kayitlaridir. Finansal hareket silinmez;
yanlis siniflandirma yeni karar ve denetim olayi ile duzeltilir.

## 12. Snapshot ve toplam borc

Snapshot tablolarinin tamami append-only'dir:

- `hesap_bakiye_goruntusu`
- `ek_hesap_durum_goruntusu`
- `kart_durum_goruntusu`
- `kredi_durum_goruntusu`
- `borc_goruntusu`
- `borc_goruntusu_kalemi`
- `borc_goruntusu_kaynagi`

Toplam borc; kart, kredi ve ek hesaplarin ayni gozlem baglamindaki en guncel kaynakli
kalemlerinden birer kez hesaplanir. Kredi odeme plani, yillik gider, kart harcama
hacmi veya gelecek taksitler tekrar borca eklenmez.

## 13. Yasam dongusu matrisi

| Tablo turu | `aktif_mi` | `silindi_mi` | Esas mekanizma |
| --- | --- | --- | --- |
| Kullanici | Hayir | Hayir | Durum + kapatilma zamani |
| Kisi | Hayir | Hayir | Birlestirme/anonimlestirme |
| Rol | Hayir | Hayir | Durum |
| Yetki | Hayir | Hayir | Uygulama surumu |
| Tarihli bag | Hayir | Hayir | Baslangic/bitis |
| Kredi | Hayir | Hayir | Durum + kullandirim/kapanis tarihleri |
| Kredi taksiti | Hayir | Hayir | Durum + odeme baglari |
| Kisi borcu | Hayir | Hayir | Taraflar + durum + kullandirim/odeme olaylari |
| Kart | Hayir | Hayir | Durum + kapama tarihi |
| Finansal urun | Hayir | Hayir | Durum + acilis/kapanis |
| Ekstre/kaynak/snapshot | Hayir | Hayir | Append-only/revizyon |
| Canonical islem | Hayir | Hayir | Durum + duzeltme olayi |
| Kategori/kural/alias | Gerekirse | Yalniz kanitli ihtiyacta | Configuration yasam dongusu |

## 14. Uygulama dilimleri

### D0 - Karar kilidi

- Bu ana plan, kimlik plani, sema anayasasi ve domain sozluklerini uyumlu hale getir.
- `aktor`, `public_id`, kimliksiz bag tablosu ve mekanik audit kalintilarini kaldir.

### D1 - Kimlik ve yetki

- Kisi, kullanici, kimlik saglayici, rol, yetki, rol baglari ve denetim olayi.
- Sistem kullanicisi ve ilk insan kullanicisi icin idempotent bootstrap.

### D2 - Personel ve bordro

- Personel, istihdam, ucret sozlesmesi, bordro, kalem, yan hak ve odeme eslesmesi.

### D3 - Kurum ve finansal urun

- Kurum, sube, ortak urun kimligi, sahiplik ve maskeli referanslar.

### D4 - Banka hesabi ve kart

- Banka hesabi, ek hesap, kart hesabi, kart, ekstre, satir, taksit ve snapshot.

### D5 - Kredi

- Kredi, versiyonlu odeme plani, taksit bilesenleri, odeme olayi/dagitimi ve snapshot.
- Kismi/erken/gecikmis odeme invariant testleri.

### D5B - Kisiler arasi borc

- Deger birimi, alacakli/borclu iliskisi, kullandirim, odeme ve degerleme snapshot'i.
- Doviz/altin asil bakiye, tarihli TL karsiligi ve kur/fiyat kaynak testleri.

### D6 - Kaynak ve canonical hareket

- Kaynak dosya/isleme/kayit, canonical islem, kaynak bagi ve bilesenler.

### D7 - Kategori, karsi taraf ve mutabakat

- Kategori, isyeri, alias, karsi taraf, kurallar, adaylar ve kararlar.

### D8 - Snapshot, raporlama ve gecis

- Borc goruntuleri, raporlama view'lari, idempotent ETL ve sifir finans farki.

Her dilim bos PostgreSQL, mevcut SQLite kopyasi ve temiz SQLite uzerinde test edilir.
Bir dilimin tablo sozlugu, constraint'leri, indeksleri, kaynak eslemesi ve rollback
plani tamamlanmadan sonraki dilime gecilmez.

## 15. Kredi, kart ve kisi borcu icin zorunlu invariantlar

- Bir `finansal_urun` yalniz kendi `urun_turu` ile uyumlu tek detay tablosuna baglanir.
- Kredi karti ile kredi ayni tabloya yazilamaz.
- Ayni kredi icinde `sira_no` benzersiz ve pozitiftir.
- Taksit vade tarihleri plan sirasiyla geriye gidemez.
- Onayli taksit odemelerinin toplami negatif olamaz.
- `ODENDI` taksit icin onayli eslesen tutar gerekli kapama tutarini karsilar.
- `KISMI_ODENDI` taksit icin odeme vardir fakat kalan tutar pozitiftir.
- `GECIKMIS` ancak vade gecmis ve yeterli odeme yoksa kullanilir.
- Odeme tarihi canonical islem tarihinden kanitla gelir; elle tahmin edilmez.
- Kredi durum snapshot'i ile taksit odeme toplami celisirse veri otomatik ezilmez;
  mutabakat uyarisi olusturulur.
- Kart ekstresi odemesi gider degil transferdir.
- Kart taksitinin ekstreye yansimasi ile kart borcunun odenmesi iki ayri baglamdir.
- Kredi kalan borcu ve kart guncel borcu canonical gider toplamina yazilmaz.
- Kisi borcunda alacakli ile borclu ayni olamaz.
- Kisi borcu bakiyesi kendi asil deger biriminde hesaplanir; TL degerleme bakiyenin
  yerine gecmez.
- Kur/fiyat ve TL karsiligi birlikte, kaynak ve fiyat zamaniyla saklanir.
- Kisi borcu odemeleri kullandirim toplamindan fazla kapama yapamaz; ters kayitlar
  ayri olaydir.

## 16. Kabul sonucu

Bu model tamamlandiginda kullanici bir krediye girdiginde:

1. Kredi sozlesmesini ve baslangic/bitis bilgilerini,
2. tum taksit planini,
3. her taksidin planlanan anapara/faiz/vergi dagilimini,
4. odendi, kismi odendi, gecikti veya kapandi durumunu,
5. gercek odeme tarihini ve odemenin hangi banka hareketinden geldigini,
6. belirli tarihlerdeki kalan borc snapshot'larini,
7. kaynak belge ve denetim zincirini

ayri ama birbiriyle bagli kayitlar olarak gorebilir. Kredi kartinda da kart hesabi,
fiziksel kart, ekstre, ekstre satiri, taksit plani, taksit ve kart odemesi ayni
netlikte birbirinden ayrilir.
