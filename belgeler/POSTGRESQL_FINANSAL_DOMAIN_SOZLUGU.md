# PostgreSQL Finansal Domain Sozlugu

> **Nihai tablo karari:** Bu belgedeki kavramsal ayrimlar korunur; ancak `aktor`,
> `public_id`, kimliksiz bag tablosu ve `finansal_urun_id`yi alt tablo primary key'i
> yapma kararlari uygulanmayacaktir. Guncel ust otorite
> `POSTGRESQL_NIHAI_TABLO_TASARIM_PLANI.md`, kimlik/audit otoritesi
> `POSTGRESQL_KIMLIK_YETKI_VE_DENETIM_TASARIM_PLANI.md` dosyasidir. Bu sozluk her
> domain uygulama diliminde yeni `id`, `uuid` ve kullanici audit standardina gore
> yeniden yazilacaktir.

## 1. Kapsam

Bu belge Akilli Kasa'nin banka, banka hesabi, ek hesap, banka karti, kredi karti,
kredi, ekstre, taksit, borc, bakiye ve canonical hareket modelinin kolon seviyesindeki
hedef sozlugudur. Bordro modeli ayri belgede tanimli olsa da maas odemesi, kredi/kart
odemesi ve yan hak mutabakati bu finansal modelle bag kurar.

Mevcut parser ve modellerden denetlenen kaynaklar:

- Is Bankasi hesap ozeti PDF ve hesap hareketi XLS.
- Is Bankasi kredi karti ekstresi ve donem ici hareket PDF'leri.
- Is Bankasi kredi odeme plani.
- Halkbank hesap ozeti PDF ve hesap hareketi XLSX.
- Halkbank Paraf kredi karti ekstreleri.
- Halkbank kredi ozeti ve kredi izleme XLSX'i.
- Mobil bakiye, limit, borc ve gelecek taksit goruntuleri.
- Mevcut `Hesap`, `Islem`, `Kredi`, `KrediTaksiti`, `BorcKalemi`, `PlanKalemi` ve
  `KaynakKayit` modelleri.

Bu belge gercek hesap, kart, kisi veya tutar degeri icermez.

## 2. Modelleme sinirlari

Asagidaki kavramlar birbirinin yerine kullanilmaz:

| Kavram | Anlam |
| --- | --- |
| Kurum | Is Bankasi/Halkbank gibi tuzel veya finansal taraf |
| Finansal urun | Kullaniciya ait hesap, kart hesabi, kredi veya ek hesap ana varligi |
| Fiziksel kart | Bir hesaba/kart hesabina bagli ana, ek, sanal veya yenilenmis kart |
| Ekstre | Belirli donemin banka/kart belgesi ve ozet degerleri |
| Ekstre satiri | Kaynaktan cikarilan hareket/bilgi satiri |
| Canonical islem | Onayli, tekillestirilmis finansal olay |
| Bakiye goruntusu | Belirli andaki hesap bakiyesi; hareket degil |
| Borc goruntusu | Belirli andaki borc stoku; gider degil |
| Plan/taksit | Gelecek yukumluluk; gerceklesmeden canonical hareket degil |

## 3. Kurum ve kurum birimi

### 3.1 `kurum`

Banka, kart kurulusu, sigorta, isveren ve benzeri kurumsal taraflarin ana kaydi.

```text
id
ana_kurum_id
public_id
kod
unvan
kisa_ad
normalize_ad
kurum_turu
ulke_kodu
swift_bic
durum
resmi_web_adresi
aciklama
olusturulma_zamani
olusturan_aktor_id
guncellenme_zamani
guncelleyen_aktor_id
satir_surumu
```

Kurallar:

- `kod` uygulama icinde sabit, unique ve degismez referanstir.
- `swift_bic` yalniz dogrulanmis kaynak varsa tutulur.
- Kullanici ekranindaki marka adi `kisa_ad`, hukuki ad `unvan`dir.
- Banka adi hareket aciklamasindan tahmin edilip kurum ana kaydina yazilmaz.

### 3.2 `kurum_birimi`

Sube veya kurumsal birim. Kaynakta sube bilgisi yoksa satir uretilmez.

```text
id
kurum_id
kod
ad
birim_turu
il
ilce
durum
olusturulma_zamani
olusturan_aktor_id
guncellenme_zamani
guncelleyen_aktor_id
satir_surumu
```

`(kurum_id, kod)` unique olur.

## 4. Finansal urun ana modeli

Bire bir urun uzantilarinda `finansal_urun_id` hem primary key hem foreign key olur.
Bu, `id` standardinin belgeli bir istisnasidir; ayni urun icin ikinci ve anlamsiz bir
kimlik uretilmez. Bagimsiz yasam dongusu olan fiziksel `kart`, ekstre, snapshot ve
hareket tablolarinda `id` ilk kolondur.

### 4.1 `finansal_urun`

Tum kullanici finansal urunlerinin ortak kimligi ve yasam dongusu.

```text
id
kurum_id
kurum_birimi_id
ust_finansal_urun_id
public_id
urun_kodu
urun_turu
durum
acilis_tarihi
kapanis_tarihi
para_birimi
ad
aciklama
olusturulma_zamani
olusturan_aktor_id
guncellenme_zamani
guncelleyen_aktor_id
satir_surumu
```

`urun_turu` en az:

```text
VADESIZ_HESAP
VADELI_HESAP
KART_HESABI
KREDI
EK_HESAP
YATIRIM_HESABI
DIJITAL_CUZDAN
YAN_HAK_CUZDANI
```

`durum` en az `AKTIF | PASIF | KAPANACAK | KAPALI | BLOKELI` olur. Kapali urun
silinmez; kapanis tarihi ve durumla korunur.

### 4.2 `finansal_urun_sahibi`

Bir urunun sahibi, ortak sahibi, kart hamili veya yetkilisini zaman araligiyla tutar.

```text
finansal_urun_id
kisi_id
rol
baslangic_tarihi
bitis_tarihi
birincil
olusturulma_zamani
olusturan_aktor_id
```

Bu bag, ileride Mehmet/Betul veya ana/ek kart ayrimini urun adina gommeden destekler.

### 4.3 `finansal_urun_referansi`

Ayni urunun farkli kaynaklardaki maskeli hesap, IBAN, kart veya kredi referanslarini
tekillestirir.

```text
id
finansal_urun_id
kurum_id
referans_turu
kaynak_sistem
maskeli_deger
son_dort
normalize_hash
durum
gecerlilik_baslangic_tarihi
gecerlilik_bitis_tarihi
olusturulma_zamani
olusturan_aktor_id
```

`referans_turu`: `IBAN | HESAP_NO | KART_NO | KREDI_NO | MUSTERI_NO | HARICI_KOD`.
Tam kart numarasi, CVV ve internet bankaciligi bilgisi saklanmaz. Tam IBAN ancak acik
is gereksinimi ve sifreleme karariyla eklenebilir; varsayilan maskeli referanstir.

## 5. Banka hesabi ve ek hesap

### 5.1 `banka_hesabi`

`finansal_urun` tablosunun bire bir uzantisidir.

```text
finansal_urun_id
hesap_turu
hesap_numarasi_sonu
iban_sonu
sube_kodu
hesap_acilis_amaci
olusturulma_zamani
olusturan_aktor_id
guncellenme_zamani
guncelleyen_aktor_id
satir_surumu
```

Bakiye ve kullanilabilir bakiye bu ana tabloda tutulmaz; tarihsel goruntu tablosundadir.

### 5.2 `ek_hesap`

Vadesiz hesaba bagli kredili mevduat urunu.

```text
finansal_urun_id
bagli_banka_hesabi_id
sozlesme_referansi
faiz_orani
olusturulma_zamani
olusturan_aktor_id
guncellenme_zamani
guncelleyen_aktor_id
satir_surumu
```

Limit ve kullanilan borc zamanla degistigi icin snapshot'ta tutulur. Negatif vadesiz
hesap bakiyesi ile ek hesap borcu iki kez toplama eklenmez.

### 5.3 `hesap_bakiye_goruntusu`

Hesap hareketinden veya mobil ozetten gelen belirli andaki bakiye kaniti.

```text
id
finansal_urun_id
kaynak_dosya_id
kaynak_kayit_id
durum_zamani
muhasebe_bakiyesi
kullanilabilir_bakiye
blokeli_tutar
ek_hesap_limiti
kullanilabilir_ek_hesap
para_birimi
olusturulma_zamani
olusturan_aktor_id
```

Ayni hareket satirindaki `bakiye` ve `ek_hesap_bakiyesi` kaynak kayitta korunur; gerekli
gordugumuzde bu tabloya projection olarak yazilir. Bakiye gelir/gider degildir.

## 6. Banka karti, kart hesabi ve fiziksel kart

### 6.1 `kart_hesabi`

Kredi kartinin borc, ekstre ve limit sozlesmesini temsil eder. Fiziksel kart degildir.

```text
finansal_urun_id
bagli_odeme_urunu_id
kart_programi
kart_segmenti
hesap_kesim_gunu
son_odeme_gunu
otomatik_odeme_talimati
olusturulma_zamani
olusturan_aktor_id
guncellenme_zamani
guncelleyen_aktor_id
satir_surumu
```

Ornek program/segment ayrimi: Maximum/Maximiles program, Premier/Black segment olabilir.
Kaynakta olmayan pazarlama adi uydurulmaz.

### 6.2 `kart`

Banka hesabi veya kart hesabina bagli fiziksel/sanal kart.

```text
id
kart_hesabi_id
bagli_banka_hesabi_id
kart_hamili_kisi_id
yeniledigi_kart_id
kart_sonu
kart_turu
kart_formu
marka
durum
baslangic_tarihi
son_kullanma_ayi
son_kullanma_yili
ad
olusturulma_zamani
olusturan_aktor_id
guncellenme_zamani
guncelleyen_aktor_id
satir_surumu
```

`kart_turu`: `KREDI | BANKA | ON_ODENMIS`; `kart_formu`: `FIZIKSEL | SANAL`.
Ek kart ayni `kart_hesabi_id`na ayri `kart` satiridir. Kart yenilenince eski satir
silinmez; `yeniledigi_kart_id` ile zincir kurulur.

### 6.3 `kart_durum_goruntusu`

Mobil ekran veya ekstredeki anlik kart durumu.

```text
id
kart_hesabi_id
kaynak_dosya_id
durum_zamani
toplam_limit
kullanilabilir_limit
nakit_avans_limiti
kullanilabilir_nakit_avans_limiti
guncel_borc
ekstre_borcu
asgari_odeme_tutari
gelecek_taksit_toplami
para_birimi
olusturulma_zamani
olusturan_aktor_id
```

Limit, kullanilabilir limit, borc ve gelecek taksit toplami hareket degildir. Farkli
tarihli goruntuler birbirinin ustune yazilmaz.

## 7. Hesap ve kart ekstreleri

### 7.1 `hesap_ekstresi`

```text
id
banka_hesabi_id
kaynak_dosya_id
ekstre_referansi
donem_baslangic_tarihi
donem_bitis_tarihi
acilis_bakiyesi
kapanis_bakiyesi
para_birimi
satir_sayisi
durum
olusturulma_zamani
olusturan_aktor_id
guncellenme_zamani
guncelleyen_aktor_id
satir_surumu
```

Kaynak belge donem araligi vermiyorsa nullable kalir; dosya adindan tahmin edilmez.

### 7.2 `hesap_ekstresi_satiri`

```text
id
hesap_ekstresi_id
kaynak_kayit_id
sira_no
islem_zamani
valor_tarihi
yon
imzali_tutar
bakiye
ek_hesap_bakiyesi
para_birimi
kanal
banka_islem_kodu
banka_islem_turu
banka_referansi
aciklama
olusturulma_zamani
olusturan_aktor_id
```

Mevcut Is Bankasi parser'indaki `kanal`, `islem_kodu`, `islem_turu`, `referans`,
`bakiye` ve `ek_hesap_bakiyesi`; Halkbank parser'indaki bakiye ve hesap sonu burada
yapilandirilir. Satir canonical islem degildir; `kaynak_kayit` uzerinden
`islem_kaynagi`na baglanir.

### 7.3 `kart_ekstresi`

```text
id
kart_hesabi_id
kaynak_dosya_id
ekstre_referansi
revizyon_no
durum
donem_baslangic_tarihi
donem_bitis_tarihi
hesap_kesim_tarihi
son_odeme_tarihi
onceki_ekstre_borcu
donem_harcamasi
donem_iadesi
donem_odemesi
donem_faizi
donem_ucret_ve_vergisi
donem_borcu
asgari_odeme_tutari
gelecek_taksit_toplami
para_birimi
satir_sayisi
olusturulma_zamani
olusturan_aktor_id
guncellenme_zamani
guncelleyen_aktor_id
satir_surumu
```

Ozet alanlar yalniz belgede acikca varsa doldurulur. Harcama satirlarini toplayip
belgede yazan ozetmis gibi saklamak yerine hesaplanan deger analiz projection'inda
tutulur.

### 7.4 `kart_ekstresi_satiri`

```text
id
kart_ekstresi_id
kaynak_kayit_id
kart_id
sira_no
islem_tarihi
provizyon_tarihi
hareket_turu
yon
imzali_tutar
orijinal_tutar
orijinal_para_birimi
kur
para_birimi
taksit_sirasi
taksit_sayisi
isyeri_adi
isyeri_sehir
isyeri_ulke_kodu
banka_referansi
aciklama
olusturulma_zamani
olusturan_aktor_id
```

`hareket_turu` degerleri:

```text
HARCAMA | IADE | IPTAL | ODEME | FAIZ | UCRET | VERGI | NAKIT_AVANS | PUAN_BILGI
```

`PUAN_BILGI` sifir tutarli olabilir ve canonical finans hareketi olmaz.

Kart odemesi `ODEME` satiridir ve canonical modelde banka hesabindan kart hesabina
`TRANSFER` olur. Iade `IADE`, harcama `GIDER` olur. Onceki donem borcu hareket degildir.

## 8. Kart taksitleri

### 8.1 `kart_taksit_plani`

Bir orijinal kart harcamasinin taksit sozlesmesi.

```text
id
kart_hesabi_id
kart_id
ilk_kaynak_kayit_id
isyeri_id
parmak_izi
durum
islem_tarihi
ilk_ekstre_tarihi
orijinal_tutar
para_birimi
toplam_taksit
aciklama
olusturulma_zamani
olusturan_aktor_id
guncellenme_zamani
guncelleyen_aktor_id
satir_surumu
```

### 8.2 `kart_taksiti`

```text
id
kart_taksit_plani_id
gerceklesen_islem_id
plan_kalemi_id
sira_no
beklenen_donem
gerceklesme_tarihi
beklenen_tutar
gerceklesen_tutar
para_birimi
durum
olusturulma_zamani
olusturan_aktor_id
guncellenme_zamani
guncelleyen_aktor_id
satir_surumu
```

Kaynak yalniz `3/6` gibi gerceklesen taksit bilgisini veriyorsa toplam plan tahmin
edilmez. Bilinen gelecek taksitler planlanir; gerceklesen taksit canonical giderle
eslesince ayni tutar iki kez raporlanmaz.

## 9. Kredi ve kredi taksiti

### 9.1 `kredi`

`finansal_urun`un bire bir uzantisidir ve sozlesmenin degismeyen kosullarini tutar.

```text
finansal_urun_id
bagli_odeme_urunu_id
kredi_turu
sozlesme_referansi
durum
kullandirim_tarihi
bitis_tarihi
kredi_tutari
faiz_orani
toplam_taksit
para_birimi
olusturulma_zamani
olusturan_aktor_id
guncellenme_zamani
guncelleyen_aktor_id
satir_surumu
```

Kalan borc, odenen taksit, kapama tutari ve sonraki taksit zamanla degisen durumdur;
sozlesme satirinin ustune yazilmaz.

### 9.2 `kredi_durum_goruntusu`

```text
id
kredi_id
kaynak_dosya_id
durum_zamani
sonraki_taksit_tarihi
bloke_cozulme_tarihi
kalan_anapara
kalan_toplam_borc
taksit_tutari
blokeli_tutar
kapama_tutari
odenen_taksit
kalan_taksit
para_birimi
olusturulma_zamani
olusturan_aktor_id
```

Mobil kredi ozeti ve kredi izleme tablosu farkli tarihli goruntuler olarak korunur.
Kredi odeme plani ayrica taksit satirlarini gunceller; snapshot tarihcesini silmez.

### 9.3 `kredi_taksiti`

```text
id
kredi_id
gerceklesen_islem_id
plan_kalemi_id
sira_no
taksit_tarihi
odeme_tarihi
taksit_tutari
anapara
faiz
kkdf
bsmv
finansman_maliyeti
kalan_anapara
odeme_tutari
para_birimi
durum
olusturulma_zamani
olusturan_aktor_id
guncellenme_zamani
guncelleyen_aktor_id
satir_surumu
```

Kaynak finansman maliyetini faiz/vergi/fon diye ayirmiyorsa tutar
`finansman_maliyeti`nde kalir; bilesenler sifirla uydurulmaz, nullable olur.

Kredi anaparasi ve kalan borc gider degildir. Gercek banka odemesi canonical cikistir;
taksit satirina baglanir. Nakit akis raporu toplam odemeyi, maliyet analizi faiz/vergi
bilesenlerini kullanir.

## 10. Karsi taraf ve dis hesap

### 10.1 `karsi_taraf`

Kullanicinin kendi urunu olmayan kisi/kurum alici veya gonderici.

```text
id
kurum_id
kisi_id
public_id
tur
ad
normalize_ad
durum
aciklama
olusturulma_zamani
olusturan_aktor_id
guncellenme_zamani
guncelleyen_aktor_id
satir_surumu
```

### 10.2 `karsi_taraf_hesabi`

```text
id
karsi_taraf_id
kurum_id
referans_turu
maskeli_referans
son_dort
durum
olusturulma_zamani
olusturan_aktor_id
guncellenme_zamani
guncelleyen_aktor_id
satir_surumu
```

Halkbank'tan Yapi Kredi'deki bir karsi tarafa giden hareket hedefte sahte dahili
`gecis` hesabi yaratmaz. Kaynak kullanicinin Halkbank urunu; hedef `karsi_taraf_hesabi`
olur. Karsi banka belge aciklamasinda kanitliysa kurum bagi kurulur.

## 11. Canonical islem

### 11.1 `islem`

```text
id
kaynak_finansal_urun_id
hedef_finansal_urun_id
karsi_taraf_id
karsi_taraf_hesabi_id
isyeri_id
kategori_id
duzelttigi_islem_id
public_id
parmak_izi
tur
alt_tur
durum
islem_zamani
valor_tarihi
tutar
para_birimi
orijinal_tutar
orijinal_para_birimi
kur
raporlama_disi
aciklama
olusturulma_zamani
olusturan_aktor_id
guncellenme_zamani
guncelleyen_aktor_id
satir_surumu
```

Temel turler mevcut davranisi korur: `GELIR | GIDER | IADE | TRANSFER`.

Yon kurallari:

- Gider: kullanici kaynak urunu zorunlu.
- Gelir/iade: kullanici hedef urunu zorunlu.
- Dahili transfer: kaynak ve hedef kullanici urunu dolu, farkli.
- Dis cikis transferi: kaynak urun + karsi taraf/hesap.
- Dis giris transferi: hedef urun + karsi taraf/hesap.
- Kart odemesi: banka hesabi kaynak, kart hesabi hedef.
- `raporlama_disi` kanitli domain kararidir; sadece arayuz filtresi degildir.

### 11.2 `islem_bileseni`

Bir nakit hareketinin anapara, faiz, vergi, komisyon gibi acikca kanitli dagilimini
tutar. Her isleme zorunlu degildir.

```text
id
islem_id
kredi_taksiti_id
kart_ekstresi_satiri_id
bilesen_turu
tutar
para_birimi
aciklama
olusturulma_zamani
olusturan_aktor_id
```

`bilesen_turu`: `ANAPARA | FAIZ | KKDF | BSMV | KOMISYON | VERGI | SIGORTA | DIGER`.
Bilesenlerin toplami canonical tutari asamaz; tam dagilim iddiasi varsa esit olmalidir.

### 11.3 `islem_kaynagi`

Mevcut composite anahtar ve birden fazla kaynak kaniti korunur. Yeni alanlar:

```text
islem_id
kaynak_kayit_id
bag_turu
guven_skoru
birincil
algoritma_surumu
karar_aktor_id
olusturulma_zamani
olusturan_aktor_id
```

## 12. Isyeri ve isyeri lokasyonu

### 12.1 `isyeri`

Mevcut normalize isyeri ana kaydi korunur. Kurumla baglanabilir; kart ekstresindeki ham
isyeri metni burada ezilmez.

### 12.2 `isyeri_lokasyonu`

```text
id
isyeri_id
sehir
ulke_kodu
mcc
durum
olusturulma_zamani
olusturan_aktor_id
guncellenme_zamani
guncelleyen_aktor_id
satir_surumu
```

MCC kaynakta yoksa isyeri adindan tahmin edilmez.

## 13. Borc ve urun durum goruntuleri

### 13.1 `borc_goruntusu`

Bir veya birden fazla kaynaktan ayni gozlem aninda olusan borc raporunun ust kaydi.

```text
id
kaynak_dosya_id
durum_zamani
para_birimi
toplam_borc
durum
aciklama
olusturulma_zamani
olusturan_aktor_id
```

### 13.2 `borc_goruntusu_kalemi`

```text
id
borc_goruntusu_id
finansal_urun_id
kalem_turu
tutar
para_birimi
aciklama
olusturulma_zamani
olusturan_aktor_id
```

`kalem_turu`: `KART_BORCU | KREDI_BORCU | EK_HESAP_BORCU | DIGER_KAYNAKLI_BORC`.

### 13.3 `borc_goruntusu_kaynagi`

Birlesik borc goruntusunu birden fazla banka/kart belgesine baglar.

```text
borc_goruntusu_id
kaynak_dosya_id
bag_turu
birincil
olusturulma_zamani
olusturan_aktor_id
```

Kurallar:

- Ayni urunun ayni anlik borcu farkli kaynaklarda varsa tek stok kalemi olur; iki kaynak
  kanit bagi kurulabilir.
- Kart harcama hacmi, gelecek taksit, kredi plani ve yillik gider borca yeniden eklenmez.
- En guncel toplam, her aktif urunun secilen kesim anindaki en son kanitli goruntusudur.

## 14. Kaynak alan -> hedef alan envanteri

| Mevcut/cikarilan alan | Hedef |
| --- | --- |
| `banka` | `kurum.kod` ile cozumleme; ham deger kaynakta korunur |
| `hesap_sonu` | `finansal_urun_referansi.son_dort` |
| `kart_sonu` | `kart.kart_sonu` ve urun referansi |
| `kaynak_hesap_referansi` | urun cozumleme anahtari; kalici dogal anahtar degil |
| `kanal` | `hesap_ekstresi_satiri.kanal` |
| `islem_kodu` | `hesap_ekstresi_satiri.banka_islem_kodu` |
| `islem_turu` | ekstre satiri banka turu; canonical turden ayri |
| `referans` | `hesap_ekstresi_satiri.banka_referansi` |
| `imzali_tutar` | ekstre satirinda isaretli; canonical'da pozitif magnitude |
| `bakiye` | `hesap_bakiye_goruntusu` / ekstre satiri |
| `ek_hesap_bakiyesi` | hesap goruntusu; borcla tekrar sayilmaz |
| `hareket_turu` | `kart_ekstresi_satiri.hareket_turu` |
| `taksit_sirasi` | kart ekstre satiri / kart taksiti |
| `taksit_sayisi` | kart taksit plani; kaynak kadar bilgi |
| `parmak_izi` | kaynak tekillestirme + canonical kanit bagi |
| `limit_tutari` | kart/hesap durum goruntusu; hareket degil |
| `kredi_tutari` | kredi sozlesme bilgisi; gider degil |
| `kalan_toplam_borc` | kredi durum/borc goruntusu |
| `faiz_orani` | kredi/ek hesap sozlesme orani |
| `anapara`, `faiz`, `kkdf`, `bsmv` | kredi taksiti ve kanitli islem bileseni |
| `finansman_maliyeti` | ayrismayan kaynak bileseni; uydurma dagitim yok |
| `odeme_tarihi`, `odeme_tutari` | kredi taksiti gerceklesmesi + canonical bag |

## 15. Raporlama invariantlari

| Konu | Zorunlu kural |
| --- | --- |
| Gelir | Yalniz gelir politikasina uyan canonical `GELIR` |
| Gider | Canonical `GIDER`; iade ayrica dusulur |
| Iade | Gelir degil, net gider azaltir |
| Dahili transfer | Gelir/gideri degistirmez, iki arayuz ayagi tek canonical islem |
| Dis transfer | Kullanici urunu ve kanitli karsi tarafla modellenir |
| Kart odemesi | Banka -> kart transferi; gider degil |
| Kart harcamasi | Kart hesabindan gider; ekstre borcu ayrica gider olmaz |
| Kart limiti | Hareket veya varlik degil |
| Kredi kullandirimi | Borc yaratir; tek seferlik gider degil |
| Kredi odemesi | Nakit cikis; anapara/maliyet bileseni ayrilabilir |
| Gelecek taksit | Plan; gerceklesmeden islem degil |
| Borc | En guncel kaynakli stok; akislarla toplanmaz |
| Bakiye | Anlik stok; gelir/gider toplami degil |
| Faiz/komisyon | Kaynakta ayriysa ayri bilesen; metinden tahmin edilmez |
| Kaynak tekrari | Yeni islem yerine mevcut isleme yeni kanit bagi |

## 16. Mevcut modelden gecis

| Mevcut | Hedef |
| --- | --- |
| `Hesap(tur=banka)` | `finansal_urun` + `banka_hesabi` |
| `Hesap(tur=kredi_karti)` | `finansal_urun(KART_HESABI)` + `kart_hesabi` + `kart` |
| `Hesap(tur=kredi)` + `Kredi` | `finansal_urun(KREDI)` + `kredi` |
| `Hesap(tur=gecis)` | dahiliyse gercek urun; dissa `karsi_taraf_hesabi` |
| `Hesap.limit_tutari` | tarihli kart/hesap durum goruntusu |
| `BorcKalemi` | `borc_goruntusu` + urune bagli kalem |
| `KaynakKayit.ham_veri` banka alanlari | ekstre/snapshot projection tablolari |
| `Islem.kaynak_hesap_id` | `kaynak_finansal_urun_id` |
| `Islem.hedef_hesap_id` | `hedef_finansal_urun_id` |
| dis transfer gecis hesabi | `karsi_taraf` + `karsi_taraf_hesabi` |
| analizde metinden faiz tahmini | ekstre turu/kategori + kanitli `islem_bileseni` |

Gecis sirasinda eski ID'ler mapping manifestinde korunur. Bir urun birden fazla hedef
satira ayrilsa da kaynak `hesap.id` ile yeni `finansal_urun.id` eslemesi bire birdir.

## 17. Indeks ve unique gereksinimleri

- `kurum(kod)` unique.
- `finansal_urun(public_id)` unique.
- Aktif urun referansinda `(kurum_id, referans_turu, normalize_hash)` partial unique.
- `kart(kart_hesabi_id, kart_sonu, baslangic_tarihi)` unique.
- `kart` satirinda `kart_hesabi_id` ve `bagli_banka_hesabi_id` alanlarindan tam biri
  dolu olur.
- `hesap_ekstresi(kaynak_dosya_id)` unique.
- `kart_ekstresi(kaynak_dosya_id, revizyon_no)` unique.
- Ekstre satirinda `(ekstre_id, sira_no)` unique.
- Kart/kredi taksitinde `(plan_id, sira_no)` unique.
- `islem(islem_zamani, tur)` rapor indeksi.
- `islem(kaynak_finansal_urun_id, islem_zamani)` hesap defteri indeksi.
- `islem(hedef_finansal_urun_id, islem_zamani)` hesap defteri indeksi.
- Snapshot'ta `(finansal_urun_id, durum_zamani desc)` indeksi.
- `kredi_durum_goruntusu(kredi_id, durum_zamani desc)` indeksi.
- `islem_kaynagi(kaynak_kayit_id)` unique davranisi korunur.

## 18. Uygulama sirasi

1. `kurum`, `kurum_birimi`, `finansal_urun`, sahiplik ve referanslar.
2. Banka hesabi, kart hesabi, fiziksel kart, ek hesap ve kredi uzantilari.
3. Hesap/kart ekstre ust ve satir projection'lari.
4. Karsi taraf ve dis hesap modeli.
5. Canonical islem foreign key ve constraint gecisi.
6. Bakiye/kart/borc goruntuleri.
7. Kart ve kredi taksit eslesmeleri.
8. Eski API icin uyumluluk projection'i, golge okuma ve finansal fark testi.

Hicbir adim arayuzde gordugumuz toplamlar degismeden ve SQLite geri donusu korunmadan
production'a alinmaz.
