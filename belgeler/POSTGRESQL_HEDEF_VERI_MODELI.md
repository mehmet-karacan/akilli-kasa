# PostgreSQL Hedef Veri Modeli

> **PG2 kimlik karari:** Bu belgedeki `aktor`, `public_id` ve aktor tabanli audit
> alanlari uygulanmayacaktir. Kimlik, yetki ve denetim diliminin guncel otoritesi
> `POSTGRESQL_KIMLIK_YETKI_VE_DENETIM_TASARIM_PLANI.md` dosyasidir. Diger domain
> tablolarinin ust haritasi `POSTGRESQL_NIHAI_TABLO_TASARIM_PLANI.md` dosyasindadir;
> kolonlari kendi yasam dongusu incelemesinden sonra bu standarda tasinacaktir.

## 1. Modelleme hedefi

Bu belge mevcut SQLite semasini bire bir PostgreSQL'e kopyalamaz. Mevcut kanit ve
canonical islem davranisini koruyup kimlik, personel/bordro, finansal urun, snapshot ve
audit alanlarini profesyonel sinirlara ayirir. Model ilk harici kullaniciya kadar
tek kullanicili kalabilir; ancak satir sahipligi ve otomatik worker islemleri kaynaksiz
birakilmaz.

Banka, hesap, kart, ekstre, hareket, karsi taraf, kredi, taksit, bakiye ve borc
alanlarinin kolon seviyesindeki baglayici ayrintisi
`belgeler/POSTGRESQL_FINANSAL_DOMAIN_SOZLUGU.md` dosyasindadir.

## 2. Domain haritasi

```text
Kimlik ve audit
  kullanici -> aktor -> denetim_olayi

Kisi ve istihdam
  kisi -> personel -> istihdam -> bordro -> bordro_kalemi
                              \-> ucret_sozlesmesi
                              \-> yan_hak_tanimi -> bordro_yan_hak

Kurum ve finansal urun
  kurum -> kurum_birimi -> finansal_urun -> banka_hesabi -> kart
                                          -> kart_hesabi -> kart
                                          -> ek_hesap
                                          -> kredi -> kredi_taksiti
  finansal_urun -> finansal_urun_sahibi / finansal_urun_referansi

Kaynak ve canonical finans
  kaynak_dosya -> kaynak_isleme -> kaynak_kayit
  kaynak_kayit <-> islem_kaynagi <-> islem
  islem -> kategori / isyeri / finansal_urun / karsi_taraf
  kaynak_kayit -> hesap_ekstresi_satiri / kart_ekstresi_satiri

Snapshot ve plan
  borc_goruntusu -> borc_goruntusu_kalemi -> finansal_urun
  plan_kalemi -> kategori / finansal_urun

Yan hak cuzdanlari
  yan_hak_cuzdani -> yan_hak_hareketi
  yan_hak_hareketi -> islem (opsiyonel mutabakat)
```

## 3. Kimlik ve audit

### 3.1 `kullanici`

Oturum acabilen uygulama kimligi. Parola tutmaz; Cloudflare Access/IdP subject bilgisini
esler.

Kanonik kolonlar:

```text
id
kisi_id
public_id
kimlik_saglayici
kimlik_saglayici_subject
email
gorunen_ad
durum
son_giris_zamani
olusturulma_zamani
olusturan_aktor_id       -- bootstrap sirasinda nullable, sonra zorunlu
guncellenme_zamani
guncelleyen_aktor_id
satir_surumu
```

Kurallar:

- `(kimlik_saglayici, kimlik_saglayici_subject)` unique.
- Email kimlik anahtari degildir; degisebilir.
- Ilk asamada tek kullanici vardir, fakat tabloya `tenant_id` eklenmez.

### 3.2 `aktor`

Audit oznesi. Kullanici, sistem, worker veya migration olabilir.

```text
id
kullanici_id
kod
tur
ad
durum
olusturulma_zamani
guncellenme_zamani
satir_surumu
```

`kod` unique; `tur` = `KULLANICI | SISTEM | WORKER | MIGRASYON`.

### 3.3 `denetim_olayi`

Anlamli domain kararlarinin append-only kaydi.

```text
id
aktor_id
kaynak_dosya_id
hedef_turu
hedef_id
olay_turu
olay_zamani
correlation_id
onceki_ozet
sonraki_ozet
aciklama
```

Kategori degisikligi, aday onayi/reddi, bordro revizyonu ve finansal kayit iptali gibi
olaylar burada tutulur. PII veya ham belge icerigi ozetlere yazilmaz.

## 4. Kisi, personel ve istihdam

### 4.1 `kisi`

Gercek kisinin finans ve istihdam domainlerinden bagimsiz temel kimligi.

```text
id
public_id
ad
ikinci_ad
soyad
tercih_edilen_ad
dogum_tarihi             -- yalniz gereksinim ve kaynak varsa
durum
olusturulma_zamani
olusturan_aktor_id
guncellenme_zamani
guncelleyen_aktor_id
satir_surumu
```

TCKN varsayilan kolonu degildir. Gerekirse ayri, sifreli ve erisim denetimli PII
tasarimi yapilir.

### 4.2 `personel`

Bir kisinin calisan/personel profilidir. Bordro kalemlerini tutmaz.

```text
id
kisi_id
personel_no
sgk_sicil_sonu           -- tam numara yerine gerek duyulan maskeli referans
durum
ise_giris_tarihi
isten_ayrilis_tarihi
aciklama
olusturulma_zamani
olusturan_aktor_id
guncellenme_zamani
guncelleyen_aktor_id
satir_surumu
```

Personel kaydi kisinin ozluk baglamidir. Isveren degisimi yeni personel degil, yeni
`istihdam` kaydi uretir; kurumun personel numarasi istihdama da tasinabilir.

### 4.3 `kurum`

Banka, isveren, sigorta, yan hak saglayicisi gibi kurumsal taraflarin ortak ana kaydi.

```text
id
public_id
ana_kurum_id
kod
unvan
kisa_ad
normalize_ad
kurum_turu
ulke_kodu
vergi_no_sonu            -- ihtiyac varsa maskeli
durum
olusturulma_zamani
olusturan_aktor_id
guncellenme_zamani
guncelleyen_aktor_id
satir_surumu
```

`kurum_turu` birden fazla rol gerektirirse ileride `kurum_rolu` bag tablosuna ayrilir.
Ilk asamada gereksiz genelleme yapilmaz.

### 4.4 `istihdam`

Personel ile isveren arasindaki zaman sinirli calisma iliskisi.

```text
id
personel_id
isveren_kurum_id
personel_no
istihdam_turu
durum
baslangic_tarihi
bitis_tarihi
unvan
departman
isyeri
aciklama
olusturulma_zamani
olusturan_aktor_id
guncellenme_zamani
guncelleyen_aktor_id
satir_surumu
```

Bir bordro dogrudan metinsel `isveren` yerine `istihdam_id` kullanir. Boylece isveren
adi degisse de tarihsel bordro bagi bozulmaz.

## 5. Ucret, bordro ve yan hak

### 5.1 `ucret_sozlesmesi`

Mevcut `ucret_bildirimi` kaydinin hedef modelidir. Maas artisi ve ucret kosullarini
gecerlilik araligiyla tutar; prim/ozel odul burada tutulmaz.

```text
id
istihdam_id
kaynak_dosya_id
onceki_ucret_sozlesmesi_id
ucret_turu
durum
gecerlilik_baslangic_tarihi
gecerlilik_bitis_tarihi
brut_tutar
net_tutar
artis_orani
para_birimi
aciklama
olusturulma_zamani
olusturan_aktor_id
guncellenme_zamani
guncelleyen_aktor_id
satir_surumu
```

`net_tutar` kaynakta yoksa nullable olur. Brut/net donusumu tahmin edilmez.

### 5.2 `bordro`

Aylik bordronun ust kaydi. PDF'nin butun kalemlerini JSON'a hapsetmez.

```text
id
istihdam_id
kaynak_dosya_id
onceki_bordro_id
revizyon_no
durum
donem_baslangic_tarihi
donem_bitis_tarihi
odeme_tarihi
para_birimi
brut_ucret
kazanc_toplami
yasal_kesinti_toplami
ek_kesinti_toplami
yan_hak_toplami
net_odeme
calisma_gunu
sgk_gunu
aciklama
olusturulma_zamani
olusturan_aktor_id
guncellenme_zamani
guncelleyen_aktor_id
satir_surumu
```

Kurallar:

- `(istihdam_id, donem_baslangic_tarihi, donem_bitis_tarihi, revizyon_no)` unique.
- Bir revizyon onceki bordroya baglanir; eski kayit silinmez.
- Bordro gelir hareketi degildir. Bankaya yatan maas `islem`dir.

### 5.3 `bordro_kalemi`

PDF'deki kazanc, matrah, vergi, prim, kesinti ve bilgi satirlarini kayipsiz ve sorgulanir
hale getirir.

```text
id
bordro_id
kaynak_kayit_id          -- satir duzeyinde kanit varsa
kalem_kodu
kalem_adi
grup
tur
sira_no
miktar
birim
oran
matrah
brut_tutar
net_tutar
isveren_tutari
calisan_tutari
para_birimi
raporlama_disi
ham_etiket
aciklama
olusturulma_zamani
olusturan_aktor_id
```

`grup`: `CALISMA | KAZANC | MATRAH | YASAL_KESINTI | EK_KESINTI | YAN_HAK | BILGI`.
Kaynakta tek bir tutar varsa yalniz anlamli tutar kolonuna yazilir; digerleri nullable
kalir.

### 5.4 `yan_hak_tanimi`

Bir istihdamdaki yol, internet, yemek, saglik vakfi, ozel sigorta gibi faydanin ana
tanimidir.

```text
id
istihdam_id
saglayici_kurum_id
kod
ad
tur
durum
gecerlilik_baslangic_tarihi
gecerlilik_bitis_tarihi
para_birimi
nakdi
vergiye_tabi
aciklama
olusturulma_zamani
olusturan_aktor_id
guncellenme_zamani
guncelleyen_aktor_id
satir_surumu
```

### 5.5 `bordro_yan_hak`

Bir bordro donemindeki yan hak tahakkuku.

```text
id
bordro_id
yan_hak_tanimi_id
bordro_kalemi_id
tahakkuk_tutari
calisan_kesinti_tutari
isveren_katki_tutari
para_birimi
aciklama
olusturulma_zamani
olusturan_aktor_id
```

### 5.6 `bordro_odeme_eslesmesi`

Bordro ile canonical banka hareketini birlestirmeden mutabakatlar.

```text
bordro_id
islem_id
bag_turu
eslesen_tutar
guven_skoru
durum
karar_zamani
karar_aktor_id
olusturulma_zamani
olusturan_aktor_id
```

Bir banka maas hareketi tek gelir olarak kalir. Bordro, bu gelirin hesaplama ve kanit
detayidir.

## 6. Finansal kurum ve urunler

Finansal ana model `kurum -> finansal_urun -> tur uzantisi` seklindedir. Sahiplik ve
maskeli dis referanslar urun ana kaydindan ayri tutulur. Banka hesabi, ek hesap, kart
hesabi, fiziksel/sanal kart ve kredi birbirinden farkli varliklardir. Ekstre satiri
canonical islem; limit, bakiye ve borc ise hareket degil tarihli snapshot'tir.

Bu alandaki butun tablolar, kolon siralari, kaynak parser eslemeleri, constraint'ler ve
raporlama invariantlari `belgeler/POSTGRESQL_FINANSAL_DOMAIN_SOZLUGU.md` dosyasinda
baglayici olarak tanimlanir. Bu ayrim sayesinde ana/ek/sanal kartlar, Mehmet/Betul gibi
urun sahipleri, kart odemesi, iade, taksit, faiz, vergi, ek hesap ve bankalar arasi
transferler urun adina veya serbest JSON'a gomulmez.

## 7. Kaynak ve isleme zinciri

### 7.1 `kaynak_dosya`

Yerel yol ve R2 obje anahtarini tek `saklanan_yol` alanina karistirmaz.

```text
id
yukleyen_aktor_id
sha256
orijinal_ad
depolama_saglayicisi
obje_anahtari
kaynak_turu
mime_turu
durum
boyut_bayt
ilk_alinma_zamani
son_islenme_zamani
karantina_nedeni
hata_kodu
olusturulma_zamani
olusturan_aktor_id
```

`obje_anahtari` bucket adi veya signed URL degildir. Local adapter'da goreli yol, R2
adapter'inda private object key olur.

### 7.2 `kaynak_isleme`

Her parser/OCR denemesini dosyadan ayri tutar.

```text
id
kaynak_dosya_id
aktor_id
parser_adi
parser_surumu
is_turu
durum
baslama_zamani
bitis_zamani
deneme_no
uretilen_kayit_sayisi
eksik_zorunlu_alan_sayisi
hata_kodu
hata_ozeti
correlation_id
olusturulma_zamani
```

Boylece ayni dosyanin yeni parser surumuyle yeniden islenmesi kaynak satirini ezmez.

### 7.3 `kaynak_kayit`

Mevcut ham metin ve ham veri korunur. `kaynak_isleme_id` eklenir; para/tarih gibi
cikarilan aday alanlar kaynaktaki belirsizligi korur.

### 7.4 `islem` ve `islem_kaynagi`

Canonical model korunur. `hesap` foreign key'leri hedefte `finansal_urun` olur. Islem
audit blogu ve durum kazanir. Transfer iki yeni islem degil, kaynak/hedef urun bagli tek
canonical islem olmaya devam eder.

## 8. Snapshot, borc ve bakiye

Mevcut `borc_kalemi` banka/tur metniyle tek basina tutuldugu icin urun sahipligi zayiftir.
Hedefte goruntu, urun kalemi ve coklu kaynak bagi kullanilir.

### 8.1 `borc_goruntusu`

```text
id
durum_zamani
para_birimi
toplam_borc
durum
aciklama
olusturulma_zamani
olusturan_aktor_id
```

### 8.2 `borc_goruntusu_kalemi`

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

### 8.3 `borc_goruntusu_kaynagi`

```text
borc_goruntusu_id
kaynak_dosya_id
bag_turu
birincil
olusturulma_zamani
olusturan_aktor_id
```

Toplam borc, ayni tarihin aktif/en guncel urun kalemlerinden bir kez hesaplanir. Yillik
gider, kredi plani veya kart harcama hacmi snapshot'a eklenmez.

Hesap bakiyesi, kart durumu ve kredi durumu da tarihli snapshot'tir; mevcut urun
satirinin ustune yazilmaz. Ayrintili kolonlar finansal domain sozlugundedir.

## 9. Kategori, isyeri, kural ve mutabakat

- `kategori` mevcut agac yapisini korur; audit blogu ve unique kapsam eklenir.
- `isyeri` ve `isyeri_alias` korunur; alias degisikligi auditlenir.
- `kural.kosullar` ve `kural.eylemler` JSONB kalabilir; schema version ve audit eklenir.
- `kural_uygulama` zamanla genel `denetim_olayi`na baglanir, ancak aciklanabilir onceki
  ve sonraki ozet davranisi korunur.
- `mutabakat_adayi` karar aktoru, karar zamani ve aday algoritma surumu kazanir.

## 10. Mevcut tablodan hedefe esleme

| Mevcut | Hedef | Islem |
| --- | --- | --- |
| `hesap` banka | `finansal_urun` + `banka_hesabi` | kontrollu ayirma |
| `hesap` kart | `finansal_urun` + `kart_hesabi` + `kart` | hesap/kart ayrimi |
| `hesap` gecis | dahili urun veya `karsi_taraf_hesabi` | sahte hesaplari kaldir |
| `kredi` | `finansal_urun` + `kredi` + durum goruntusu | sozlesme/durum ayrimi |
| `bordro` | `bordro` + `bordro_kalemi` | JSON kalemleri normalize et |
| `ucret_bildirimi` | `ucret_sozlesmesi` veya bordro ozel odul kaniti | belge turune gore ayir |
| `yan_hak_cuzdani` | `finansal_urun` uzantisi veya mevcut adapter tablo | ikinci faz karari |
| `borc_kalemi` | `borc_goruntusu` + kalem | urune bagla |
| `kaynak_dosya` | genisletilmis `kaynak_dosya` | local/R2 adresini ayir |
| `kaynak_kayit` | genisletilmis `kaynak_kayit` | isleme denemesine bagla |
| `islem` | genisletilmis `islem` | urun FK + durum + audit |
| `islem_kaynagi` | ayni | composite PK istisnasi |
| `kategori`, `isyeri` | ayni | audit/constraint ekle |
| `kredi_taksiti` | ayni | DATE ve audit standardi |

## 11. Uygulama modulu sahipligi

```text
akilli_kasa/kimlik/       kullanici, aktor, erisim baglami
akilli_kasa/personel/     kisi, personel, istihdam
akilli_kasa/bordro/       bordro, kalem, ucret, yan hak tahakkuku
akilli_kasa/finans/       kurum ve finansal urunler
akilli_kasa/domain/       canonical islem, kategori, isyeri
akilli_kasa/kaynak/       dosya, obje portu, isleme denemesi
akilli_kasa/mutabakat/    aday ve kararlar
akilli_kasa/denetim/      audit olaylari
akilli_kasa/db/           SQLAlchemy/Alembic ve provider adapter'i
```

Bu paketler ayri servis veya ayri deployment degildir; moduler monolit sinirlaridir.

## 12. Uygulama sirasi

1. Aktor/audit ve kaynak isleme modeli.
2. Kurum ve finansal urun ana modeli.
3. Kisi/personel/istihdam ana modeli.
4. Bordro ust kaydi ve normalize kalemler.
5. Bordro-banka hareketi mutabakati.
6. Borc snapshot modeli.
7. PostgreSQL baseline ve ETL eslemeleri.

Her adim mevcut API cevabini bir uyumluluk katmaniyla korur. Arayuz, veri modeli
tamamlanmadan yeni tablolara dogrudan baglanmaz.
