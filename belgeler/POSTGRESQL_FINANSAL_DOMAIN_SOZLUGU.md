# PostgreSQL Finansal Domain Sozlugu

## 1. Kapsam

Bu belge banka, hesap, kart, kredi, kisiler arasi borc, taksit, ekstre, canonical
hareket, kaynak kaniti ve snapshot tablolarinin guncel sozlugudur. Tum tablolarda
`id` ilk kolon, `uuid` audit oncesi tasinabilir kimliktir. Audit kullaniciya baglanir;
ayri `aktor` veya `public_id` yoktur.

## 2. Kavram sinirlari

| Kavram | Anlam |
| --- | --- |
| `finansal_urun` | Kurum, sahiplik ve urun turunun ortak kimligi |
| `banka_hesabi` | Vadesiz/vadeli/yatirim hesabinin detay kaydi |
| `kart_hesabi` | Kredi kartinin borc ve ekstre sozlesmesi |
| `kart` | Fiziksel/sanal banka, kredi veya on odemeli kart |
| `kredi` | Kredi sozlesmesi ve yasam dongusu |
| `kredi_odeme_plani` | Kredi taksitlerinin versiyonlu plani |
| `ekstre` | Belirli donemin kaynak belgesi ve ozeti |
| `canonical islem` | Tekillestirilmis finansal olay |
| `snapshot` | Belirli andaki bakiye, limit veya borc kaniti |
| `kisi_borc_iliskisi` | Iki kisi arasindaki borclu/alacakli iliskisi |

## 3. Ortak kimlik ve sahiplik

### `kurum`

Banka, isveren, sigorta veya saglayici ana kaydidir. Hukuki unvan, kisa ad, ulke ve
kanitli SWIFT/BIC tutar. Finansal kanit baglandiktan sonra silinmez.

### `kurum_birimi`

Kaynakta kanitli sube veya kurumsal birimdir. `(kurum_id, kod)` benzersizdir.

### `finansal_urun`

```text
id, kurum_id, kurum_birimi_id, ust_finansal_urun_id,
urun_kodu, urun_turu, durum, acilis_tarihi, kapanis_tarihi,
para_birimi, ad, aciklama, uuid, audit
```

Urun tipleri en az `BANKA_HESABI | EK_HESAP | KART_HESABI | KREDI`dir. Her urun
yalniz turune uygun bir detay satirina `finansal_urun_id UNIQUE FK` ile baglanir.

### `finansal_urun_sahibi`

```text
id, finansal_urun_id, kisi_id, rol,
gecerlilik_baslangic_tarihi, gecerlilik_bitis_tarihi,
birincil_mi, uuid, audit
```

Temporal araliklar cakismayacak bicimde korunur.

### `finansal_urun_referansi`

Maskeli IBAN, hesap, kart, kredi ve musteri referanslarini kaynak sistemi ve
gecerlilik araligiyla tutar. Tam kart/CVV saklanmaz.

### FINANSAL_URUN uygulama fazi karari

Ortak kimlik diliminde `detay_durumu` yalniz `BEKLIYOR` olabilir. Bu alan urunun
gercek yasam dongusu olan `durum`dan ayridir ve kaynak urun kanitini kaybetmeden,
fiziksel alt tip tablosunun henuz kurulmadigini aciklar.

- `BANKA_KART` migration'i banka hesabi, ek hesap ve kart hesabi ayrintilarini ekler.
- `KREDI` migration'i kredi ve versiyonlu odeme plani ayrintilarini ekler.
- Ilgili migration tamamlanmadan `detay_durumu = TAMAM` yapilamaz.
- `TAMAM` durumunda urun turune uygun tam bir alt tip satiri ve diger alt tiplerde
  sifir satir bulunmasi kontrollu servis ile reconciliation testinde zorunludur.
- Legacy `gecis` hesaplari finansal urun degildir.
- Referansta yalniz dort rakam saklanir. Tam IBAN, kart ve hesap numarasi tabloya,
  loga, manifeste veya API cevabina giremez.

## 4. Banka hesabi ve ek hesap

### `banka_hesabi`

```text
id, finansal_urun_id UNIQUE, hesap_turu,
hesap_numarasi_sonu, iban_sonu, sube_kodu, acilis_amaci,
uuid, audit
```

### `ek_hesap`

```text
id, finansal_urun_id UNIQUE, bagli_banka_hesabi_id,
sozlesme_referansi, kullandirim_faiz_orani,
baslangic_tarihi, bitis_tarihi, durum,
uuid, audit
```

### Hesap kanitlari

- `hesap_ekstresi`: donem, acilis/kapanis bakiyesi, revizyon ve durum.
- `hesap_ekstresi_satiri`: tarih, valor, yon, imzali tutar, bakiye, banka kodu.
- `hesap_bakiye_goruntusu`: tarihli muhasebe ve kullanilabilir bakiye.
- `ek_hesap_durum_goruntusu`: tarihli limit, kullanilan borc ve kalan limit.

Ekstre satiri canonical islem degildir. Snapshot gelir/gider degildir.

## 5. Kart

### `kart_hesabi`

```text
id, finansal_urun_id UNIQUE, bagli_odeme_banka_hesabi_id,
kart_programi, kart_segmenti, hesap_kesim_gunu, son_odeme_gunu,
otomatik_odeme_talimati_turu, uuid, audit
```

### `kart`

```text
id, kart_hesabi_id NULL, bagli_banka_hesabi_id NULL,
kart_hamili_kisi_id, yeniledigi_kart_id NULL,
kart_sonu, kart_turu, kart_formu, hamil_turu, marka, durum,
verilis_tarihi, son_kullanma_ayi, son_kullanma_yili,
kapama_tarihi, kapama_nedeni, ad, uuid, audit
```

Kredi kartinda `kart_hesabi_id`, banka kartinda `bagli_banka_hesabi_id` zorunludur;
XOR kurali uygulanir.

### `kart_ekstresi` ve `kart_ekstresi_satiri`

Ekstre; donem, kesim/son odeme, onceki borc, harcama, iade, odeme, faiz, ucret,
vergi, donem borcu, asgari odeme ve revizyonu tutar. Satir turleri en az:

```text
HARCAMA | IADE | IPTAL | ODEME | FAIZ | UCRET | VERGI | NAKIT_AVANS | PUAN_BILGI
```

### Kart taksiti ve odemesi

```text
kart_taksit_plani -> kart_taksiti -> kart_taksit_yansimasi -> kart_ekstresi_satiri
kart_hesabi_odemesi -> islem
kart_hesabi_odemesi -> kart_ekstresi_odeme_dagitimi -> kart_ekstresi
```

Kart taksiti ekstreye yansir; kart hesabinin banka transferiyle odenmesi ayri olaydir.
Kanit yoksa odeme alisveris taksitlerine dagitilmaz. Orijinal taksitli alisveris
taahhut/plan, yansiyan taksit donem gideridir; ikisi ayni anda gider olmaz.

### `kart_durum_goruntusu`

Toplam/kullanilabilir limit, nakit avans limiti, guncel borc, ekstre borcu, asgari
odeme ve gelecek taksit toplamını gozlem zamaniyla append-only tutar.

## 6. Kredi

### `kredi`

```text
id, finansal_urun_id UNIQUE, bagli_odeme_banka_hesabi_id,
kredi_turu, sozlesme_referansi, durum,
kullandirim_tarihi, planlanan_bitis_tarihi,
gercek_kapanis_tarihi, kapanis_turu, kapanis_nedeni,
kredi_tutari, sozlesme_faiz_orani, toplam_taksit_sayisi,
para_birimi, uuid, audit
```

### `kredi_odeme_plani`

```text
id, kredi_id, yerine_gectigi_plan_id, kaynak_dosya_id,
revizyon_no, gecerlilik_baslangic_tarihi, gecerlilik_bitis_tarihi,
plan_nedeni, durum, uuid, audit
```

`UNIQUE (kredi_id, revizyon_no)`. Yapilandirma eski plani ve taksitleri ezmez.

### `kredi_taksiti` ve plan bileseni

```text
kredi_taksiti:
id, kredi_odeme_plani_id, kaynak_kayit_id, sira_no, vade_tarihi,
planlanan_taksit_tutari, plan_sonrasi_kalan_anapara,
para_birimi, istisna_durumu, uuid, audit

kredi_taksiti_bileseni:
id, kredi_taksiti_id, kaynak_kayit_id,
bilesen_turu, planlanan_tutar, para_birimi, uuid, olusturma_audit
```

`UNIQUE (kredi_odeme_plani_id, sira_no)`. Operasyonel odeme durumu saklanmaz;
rapor tarihi, vade ve onayli odeme dagitimlarindan turetilir.

### Kredi odeme olayi ve dagitimi

```text
kredi_odeme_olayi:
id, kredi_id, islem_id, kaynak_kayit_id,
odeme_turu, odeme_tarihi, toplam_tutar, para_birimi,
mutabakat_durumu, uuid, audit

kredi_odeme_dagitimi:
id, kredi_odeme_olayi_id, kredi_taksiti_id, kaynak_kayit_id,
eslesen_tutar, bag_turu, mutabakat_durumu, uuid, audit

kredi_odeme_dagitimi_bileseni:
id, kredi_odeme_dagitimi_id, kaynak_kayit_id,
bilesen_turu, gerceklesen_tutar, para_birimi, uuid, olusturma_audit
```

Odeme turleri normal, kismi, ek odeme, gecikmis, erken kapama, nihai kapama ve ters
kayittir. Plan/gercek bilesen turleri anapara, faiz, KKDF, BSMV, sigorta, komisyon,
gecikme faizi, diger veya ayrismayan finansman maliyetidir.

### `kredi_durum_goruntusu`

Kalan anapara, kalan toplam borc, kapama tutari, odenen/kalan taksit, bloke ve sonraki
taksit bilgisini kaynak ve gozlem zamaniyla append-only tutar.

## 7. Kisiler arasi borc ve alacak

### `deger_birimi`

TRY/USD/EUR gibi para veya gram/ceyrek/yarim/tam altin birimini tanimlar.

### `kisi_borc_iliskisi`

```text
id, alacakli_kisi_id, borclu_kisi_id, deger_birimi_id,
sozlesme_turu, durum, baslangic_tarihi, planlanan_vade_tarihi,
gercek_kapanis_tarihi, faiz_turu, faiz_orani, aciklama,
uuid, audit
```

Taraflar ayni olamaz. Her iliski tek asil deger birimindedir.

### Kullandirim, odeme ve degerleme

```text
kisi_borc_kullandirimi:
id, kisi_borc_iliskisi_id, islem_id, kaynak_dosya_id,
kullandirim_turu, kullandirim_tarihi, miktar, deger_birimi_id,
tl_birim_kuru_fiyati, tl_karsiligi, kur_fiyat_zamani,
kur_fiyat_kaynagi, aciklama, uuid, audit

kisi_borc_odeme_olayi:
id, kisi_borc_iliskisi_id, islem_id, kaynak_dosya_id,
odeme_tarihi, odenen_miktar, odeme_deger_birimi_id,
anapara_karsiligi_miktar, anapara_deger_birimi_id,
tl_birim_kuru_fiyati, tl_karsiligi, kur_fiyat_zamani,
kur_fiyat_kaynagi, odeme_turu, mutabakat_durumu,
aciklama, uuid, audit

kisi_borc_degerleme_goruntusu:
id, kisi_borc_iliskisi_id, kaynak_dosya_id,
degerleme_zamani, kalan_miktar, deger_birimi_id,
tl_birim_kuru_fiyati, tl_karsiligi, kur_fiyat_kaynagi,
uuid, olusturma_audit
```

Asil bakiye kendi birimindedir. TL karsiligi tarihli degerlemedir ve canonical
gelir/gider uretmez. Farkli birimle odemede hem odenen miktar hem kapatilan asil
borc miktari ve kullanilan kur/fiyat saklanir.

## 8. Karsi taraf, isyeri ve kategori

- `karsi_taraf` ve `karsi_taraf_hesabi`: dis alici/gonderici ve maskeli hesap.
- `isyeri`, `isyeri_alias`, `isyeri_lokasyonu`: normalize isyeri ve kanitli konum.
- `kategori`, `kategori_esleme_kurali`: hiyerarsi ve deterministik kural.

Karsi taraf genel gecis hesabi degildir. Kategori/alias gibi configuration kayitlari
gerekceli `aktif_mi` kullanabilir.

## 9. Canonical islem

### `islem`

Olay basligi; tur, zaman, durum, aciklama ve duzeltme bagini tutar.

### `islem_ayagi`

```text
id, islem_id, finansal_urun_id NULL, kisi_borc_iliskisi_id NULL,
ayak_turu, yon, tutar, para_birimi, uuid, olusturma_audit
```

Varlik/borc artisi-azalisi ve gider etkisini cok ayakli temsil eder.

### `islem_bileseni`

Anapara, faiz, vergi, komisyon, sigorta gibi kanitli ekonomik dagilimdir.

### `islem_kaynagi`

```text
id, islem_id, kaynak_kayit_id, bag_turu, eslesen_tutar,
guven_skoru, birincil_mi, algoritma_surumu,
karar_kullanici_id, uuid, olusturma_audit
```

`UNIQUE (islem_id, kaynak_kayit_id)`. Kaynak satir dagitimlari kaynak tutarini asamaz.

## 10. Snapshot ve toplam borc

Rapor kesim zamani `T` icin her urunun `durum_zamani <= T` en guncel onayli ve
kaynakli snapshot'i secilir. Veri yasi sunulur.

- Kart borcu kart hesabi seviyesinde bir kez.
- Guncel borc veya ekstre borcu; ikisi birlikte degil.
- Kredi icin politika ile secilen kalan toplam borc/anapara/kapama olcumu.
- Ek hesap ile negatif bakiye ayni borcu kanitliyorsa bir kez.
- Kisi borcu asil birimde; kanitli TL degerleme ayrica.
- Kur kaniti olmadan farkli birimler tek toplam olmaz.

`borc_goruntusu.toplam_borc` tercihen kalemlerden turetilir. Saklanirsa kalem toplami
ile transaction sonunda mutabakat zorunludur.

## 11. Zorunlu invariantlar

```text
hesap acilis bakiyesi + imzali hareketler = kapanis bakiyesi
```

```text
onceki kart borcu + harcama + faiz/ucret/vergi - iade - odeme = donem borcu
```

```text
planlanan kredi taksiti = kanitli plan bilesenleri toplami
```

```text
kredi odeme dagitimi = gerceklesen dagitim bilesenleri toplami
```

```text
canonical odemenin taksit dagitimlari <= canonical islem tutari
```

```text
orijinal kart taksitli toplam ve donem taksitleri ayni anda GIDER olamaz
```

```text
kisi borcu kalan miktar = kullandirimlar - onayli anapara kapamalari
```

Tum esitlikler birime uygun belgeli yuvarlama toleransiyla dogrulanir.
