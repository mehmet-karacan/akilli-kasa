# PostgreSQL Hedef Veri Modeli

## 1. Hedef

Akilli Kasa mevcut SQLite tablolarini bire bir PostgreSQL'e kopyalamaz. Kaynak kanit,
canonical hareket, plan, odeme, varlik/borc ve snapshot kavramlarini ayirarak hem
SQLite hem PostgreSQL'de calisan normalize bir hedef model kurar.

Fiziksel standart `POSTGRESQL_SEMA_ANAYASASI.md`, tum tablo haritasi
`POSTGRESQL_NIHAI_TABLO_TASARIM_PLANI.md` dosyasindadir.

## 2. Domain haritasi

```text
kimlik:     kisi -> kullanici -> IdP / rol / yetki / denetim
personel:   kisi -> personel -> istihdam -> bordro / ucret / yan hak
kurum:      kurum -> kurum_birimi
urun:       finansal_urun -> banka_hesabi / ek_hesap / kart_hesabi / kredi
kart:       kart_hesabi -> kart / ekstre / taksit yansimasi / odeme / snapshot
kredi:      kredi -> versiyonlu plan -> taksit -> odeme olayi/dagitimi / snapshot
kisi borcu: kisi_borc_iliskisi -> kullandirim / odeme / degerleme
kaynak:     kaynak_dosya -> kaynak_isleme -> kaynak_kayit
hareket:    kaynak_kayit -> islem_kaynagi -> islem -> ayak / bilesen
rapor:      urun snapshot'lari -> borc_goruntusu ve kalemleri
```

## 3. Kimlik ve yetkilendirme

- `kisi`: gercek kisi; uygulama hesabi olmak zorunda degildir.
- `kullanici`: insan veya credentialless teknik hesap.
- `kullanici_kimlik_saglayici`: `(issuer, subject)` ile Access/IdP bagi.
- `rol`, `yetki`, `rol_yetki`, `kullanici_rol`: tarihli RBAC.
- `denetim_olayi`: yuruten ve varsa tetikleyen kullanicili append-only olay.

Ayri `aktor` yoktur. Teknik hesap IdP bagi veya interaktif rol alamaz. Ilk kullanici
bootstrap'i iki asamali creator backfill ile kurulur.

## 4. Kisi, personel ve bordro

```text
kisi
└── personel
    └── istihdam
        ├── ucret_sozlesmesi
        ├── bordro
        │   ├── bordro_kalemi
        │   ├── bordro_yan_hak
        │   └── bordro_odeme_eslesmesi -> islem
        └── yan_hak_tanimi
```

- Personel ile kullanici ayni kavram degildir.
- Istihdam isverenle zaman sinirli iliskidir.
- Bordro banka hareketi degildir; banka maas geliriyle mutabakat bagi kurar.
- Bordro revizyonu eski bordroyu ezmez.
- Yan haklar canonical gelir/gider toplamına eklenmez.

## 5. Kurum ve finansal urun

`kurum` banka, isveren, sigorta veya saglayicidir. `finansal_urun`, ortak kurum,
sahiplik, para birimi ve urun turu kimligidir; urun detaylarini tek tabloda toplamaz.

Her detay tablosu kendi `id`/`uuid` alanina ve `finansal_urun_id UNIQUE FK` bagina
sahiptir:

- `banka_hesabi`
- `ek_hesap`
- `kart_hesabi`
- `kredi`
- ileride onaylanan diger urun tipleri

`finansal_urun_sahibi` Mehmet, Betul, ortak sahip veya kart hamili iliskisini tarihli
tutar. `finansal_urun_referansi` maskeli IBAN/hesap/kart/kredi referanslarini korur.

## 6. Banka hesabi ve ek hesap

- `banka_hesabi`: sozlesme ve maskeli hesap kimligi.
- `hesap_ekstresi` / `hesap_ekstresi_satiri`: banka belgesi ve satirlari.
- `hesap_bakiye_goruntusu`: tarihli bakiye kaniti.
- `ek_hesap`: kredili mevduat sozlesmesi.
- `ek_hesap_durum_goruntusu`: limit, kullanilan borc ve kalan limit.

Bakiye ve limit ana urun satirinin ustune yazilmaz. Negatif bakiye ile ek hesap borcu
ayni borcu kanitliyorsa toplamda bir kez sayilir.

## 7. Kart

```text
kart_hesabi
├── kart
├── kart_ekstresi
│   └── kart_ekstresi_satiri
├── kart_taksit_plani
│   └── kart_taksiti
│       └── kart_taksit_yansimasi -> kart_ekstresi_satiri
├── kart_hesabi_odemesi -> islem
│   └── kart_ekstresi_odeme_dagitimi
└── kart_durum_goruntusu
```

- Kart hesabi borc/ekstre sozlesmesi, kart fiziksel/sanal aracdir.
- Ek kartlar ayni kart hesabina ayri kart satiri olarak baglanir.
- Kart taksiti ekstreye yansir; banka hesabi kart hesabini toplu oder.
- Kanit yoksa kart odemesi alisveris taksitlerine dagitilmaz.
- Taksitli alisverisin orijinal toplami taahhut, yansiyan taksit donem gideridir.

## 8. Kredi

```text
kredi
├── kredi_odeme_plani
│   └── kredi_taksiti
│       └── kredi_taksiti_bileseni
├── kredi_odeme_olayi -> islem
│   └── kredi_odeme_dagitimi -> kredi_taksiti
│       └── kredi_odeme_dagitimi_bileseni
└── kredi_durum_goruntusu
```

- Odeme plani revizyonludur; yapilandirma eski plani ezmez.
- Taksit planlanan borc, odeme olayi gercek banka hareketidir.
- `ODENDI`, `KISMI_ODENDI`, `GECIKMIS` rapor tarihi, vade ve onayli dagitimlardan
  turetilir.
- Erken kapama ayri odeme turudur ve kredi kapanisini belirler.
- Kalan borc snapshot'tir; tek seferde gider sayilmaz.

## 9. Kisiler arasi borc ve alacak

```text
deger_birimi
kisi_borc_iliskisi
├── kisi_borc_kullandirimi
├── kisi_borc_odeme_olayi -> islem
└── kisi_borc_degerleme_goruntusu
```

Taraflar `alacakli_kisi_id` ve `borclu_kisi_id` ile aciktir. Borc TRY, doviz veya
onayli altin biriminde dogar. Asil bakiye bu birimde kalir; islem anindaki kur/fiyat
ve TL karsiligi kullandirim/odeme kanitidir. Bugunku TL karsiligi append-only
degerleme snapshot'idir, gelir/gider degildir.

## 10. Kaynak ve belge isleme

- `kaynak_dosya`: hash, obje anahtari, tur, boyut ve kabul/karantina durumu.
- `kaynak_isleme`: her parser/OCR denemesi, surumu ve sonucu.
- `kaynak_kayit`: degistirilmeyen ham satir ve cikarilan aday alanlar.
- Ekstre, plan ve snapshot kanitlari coktan-coga kaynak baglariyla desteklenebilir.

Tekrar yukleme ayni hash ile yeni finansal sonuc uretmez. Yeni parser calismasi ham
kaydi sessizce ezmez.

## 11. Canonical hareket

```text
islem
├── islem_ayagi
├── islem_bileseni
└── islem_kaynagi -> kaynak_kayit
```

- `islem`: olay basligi, tarih, tur ve aciklama.
- `islem_ayagi`: urun/kisi borcu uzerindeki varlik veya borc artisi/azalisi.
- `islem_bileseni`: anapara, faiz, vergi, komisyon gibi ekonomik etki.
- `islem_kaynagi`: eslesen kaynak satir, tutar, guven ve karar bilgisi.

Transfer tek olaydir. Kart odemesi transfer; kredi odemesinde nakit cikisi, borc
azalisi ve finansman gideri ayri ayak/bilesenlerle raporlanir.

## 12. Kategori, isyeri ve karsi taraf

- `kategori`: gelir/gider agaci.
- `kategori_esleme_kurali`: deterministik siniflandirma.
- `isyeri`, `isyeri_alias`, `isyeri_lokasyonu`: normalize isyeri ve kanitli konum.
- `karsi_taraf`, `karsi_taraf_hesabi`: kullanicinin kendi urunu olmayan alici/gonderici.

Yalniz configuration tablolari gerekceli `aktif_mi` kullanabilir.

## 13. Snapshot ve toplam borc

Hesap, ek hesap, kart, kredi, kisi borcu ve toplam borc goruntuleri append-only'dir.
Rapor kesim zamani `T` icin her urunun `durum_zamani <= T` olan en guncel onayli,
kaynakli snapshot'i secilir. Veri yasi ekranda gosterilir.

- Kart borcu kart hesabi seviyesinde bir kez sayilir.
- Guncel borc ile ekstre borcu birlikte toplanmaz.
- Kredi politikasi kalan toplam borc/anapara/kapama tutarindan birini secerek sunar.
- Kisi borcu asil birimde, TL degerleme mevcutsa ayrica gosterilir.
- Farkli para birimleri kanitli kur olmadan tek toplama cevrilmez.

## 14. Mevcut modelden gecis

| Mevcut | Hedef |
| --- | --- |
| `hesap` banka | `finansal_urun` + `banka_hesabi` |
| `hesap` kart | `finansal_urun` + `kart_hesabi` + `kart` |
| `hesap` gecis | dahili urun veya `karsi_taraf_hesabi` |
| `kredi` | `finansal_urun` + kredi/plan/taksit/snapshot |
| `kredi_taksiti` | versiyonlu plan taksiti + odeme dagitimlari |
| `bordro` | `bordro` + normalize `bordro_kalemi` |
| `borc_kalemi` | `borc_goruntusu` + urun kalemleri |
| `islem` | `islem` + ayak + bilesen + kaynak bagi |

Gecis idempotent UUIDv5 eslemesi, satir/UUID set hash'i, kaynak zinciri ve sifir
finans farki ile dogrulanir.

## 15. Uygulama sirasi

1. Otorite belgeleri, constraint/index ve yasam dongusu sozlukleri.
2. Kimlik, teknik kullanici bootstrap, temporal RBAC ve denetim.
3. Ortak kurum ve kurum birimi katalogu.
4. Kisi, personel, istihdam ve bordro.
5. Finansal urun, sahiplik ve maskeli referanslar.
6. Banka hesabi, ek hesap, kart ve ekstreler.
7. Kredi planlari, odeme olaylari ve snapshot'lar.
8. Kisiler arasi borc, degerleme ve odemeler.
9. Kaynak zinciri, islem ayaklari ve bilesenleri.
10. Raporlama, ETL, restore ve kontrollu cutover.
