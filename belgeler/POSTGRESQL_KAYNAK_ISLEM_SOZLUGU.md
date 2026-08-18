# PostgreSQL Kaynak, Ekstre ve Hareket Sozlugu

## 1. Kapsam ve sahiplik

Bu sozluk `KAYNAK_ISLEM` diliminin fiziksel ve anlamsal sozlesmesidir. Kaynak belge,
parser kosusu, degistirilemez ham satir, canonical hareket, cok ayakli finans etkisi,
banka/kart ekstresi, kart taksiti yansimasi, kart hesabi odemesi, kredi odeme olayi ve
bordro-banka odeme eslesmesi ayni kimlik zincirinde fakat ayri tablolarda tutulur.

Temel ilkeler:

- Kaynak dosya, isleme kosusu ve ham satir birbirinden ayridir.
- `islem` ekonomik olayin basligidir; hesap etkileri `islem_ayagi`, maliyet kirilimi
  `islem_bileseni` olur.
- Kart harcamasi, kart taksidinin ekstreye yansimasi ve banka hesabindan kart borcu
  odemesi ayri olaylardir.
- Kredi odemesi kanitli canonical hareket olmadan, taksite dagitim ise kanitli tahsis
  olmadan uretilmez.
- Ekstre ve snapshot tutarlari gelir/gider toplamina ikinci kez eklenmez.
- Kaynakta olmayan toplam, tarih, kur, taksit veya bakiye sifirla doldurulmaz.

## 2. Ortak fiziksel standart

Tum hedef tablolarda sayisal `id` ilk kolondur. Tasinabilir `uuid`, audit blogundan
hemen once gelir; yeni kayitlarda UUIDv4, legacy backfill'de sabit namespace UUIDv5
kullanilir ve DB tetikleyicisiyle degistirilemez. Para `NUMERIC(18,2)`, para birimi
buyuk harf ISO kodu ve zamanlar `TIMESTAMPTZ`dir. Kaynak/ekstre/odeme kanit tablolari
append-only'dir; duzeltme yeni revizyon, yerine-gecme veya ters canonical hareketle
yapilir. Uygulama rolu fiziksel silme yapmaz.

## 3. Tablo kartlari

### `kaynak_dosya`

- Amac: Yerel kasadaki belgenin SHA-256 kimligi ve isleme ust durumunu tutmak.
- Natural key: `sha256`; idempotency ayni hash'in ikinci dosya uretmemesidir.
- Yasam dongusu: Belge silinmez; yeni parser kosusu `kaynak_isleme` ekler.
- PII: Yuksek; tam yol veya belge icerigi log/API cevabina cikmaz.

### `kaynak_isleme`

- Kolon omurgasi: `id`, dosya/onceki-kosu FK'leri, isleyici ve surum, deneme,
  calistirici, durum, baslama/bitis, hata kodu/ozeti, `uuid`, audit.
- Natural key: dosya + isleyici + surum + deneme numarasi.
- Durumlar: `BASLADI`, `TAMAMLANDI`, `BASARISIZ`, `KARANTINA`.
- Tekrar kosusu eski sonucu degistirmez; yeni kosu onceki kosuya baglanir.

### `kaynak_kayit`

- Amac: Parserin degistirilemez ham satirini, JSON kanitini ve varsa tarih/tutari
  saklamak.
- Natural key: dosya + sira; her satir zorunlu `kaynak_isleme_id` tasir.
- Append-only ve UUID-degismezdir. Duzeltme yeni parser kosusu ve yeni belge
  revizyonuyla yapilir.

### `belge_karantina_nedeni`

- Amac: Eksik tarih, tutar, hesap veya parser belirsizligini kodlu gerekceyle tutmak.
- Natural key: dosya + neden kodu. `ACIK`, `COZULDU`, `GECERSIZ` durumlari vardir.
- Cozum, cozen kullanici ve zamanla auditlidir; ham belge degistirilmez.

### `islem` ve `islem_kaynagi`

- `islem` canonical ekonomik olay basligidir: tur, durum, duzelttigi islem, etkin
  zaman, tutar, para birimi, aciklama, rapor disi bayragi, UUID ve optimistic version.
- `islem_kaynagi` canonical olay ile bir veya cok ham satiri baglar; eslesen tutar,
  guven, bag turu, algoritma surumu ve insan karari ayridir.
- Natural key: islem + kaynak kaydi. Bir ham satir farkli kanit baglamlarinda ancak
  acik karar semantigiyle kullanilir.
- Legacy hesap/kategori FK'leri gecis boyunca uyumluluk icindir; hedef hesap etkisinin
  otoritesi `islem_ayagi`dir.

### `islem_ayagi`

- Kolonlar: islem, finansal urun veya kisi borcu bagi, sira, ayak turu, yon, tutar,
  para birimi, aciklama, UUID ve audit.
- Finansal urun ile kisi borcu ayni ayakta birlikte kullanilamaz.
- Ayak turleri `VARLIK`, `BORC`, `HARICI`, `GIDER_ETKISI`, `GELIR_ETKISI`; yon
  `ARTIS` veya `AZALIS`tir.
- Her legacy canonical hareket geciste tam iki ayaga acilir. Sira islem icinde tekildir.

### `islem_bileseni`

- Amac: Anapara, faiz, vergi, komisyon, sigorta gibi maliyet kirilimini tutmak.
- Islem ayagi degildir ve para transferinin karsi tarafini temsil etmez.
- Natural key: islem + bilesen turu; toplami servis/mutabakat kuralinda dogrulanir.

### `hesap_ekstresi` ve `hesap_ekstresi_satiri`

- Ekstre ust kaydi banka hesabi, kaynak dosya, donem, bakiye, para birimi, revizyon ve
  durum tasir. Natural key kaynak dosya + revizyondur.
- Satir; zorunlu kaynak kaydi, sira, etkin/valor tarihi, borc-alacak yonu, tutar,
  bakiye, banka kodu ve aciklamayi tutar.
- Ekstre/satir append-only'dir. Yeni belge oncekine `yerine_gectigi_ekstre_id` ile
  baglanir; eski satir guncellenmez.

### `kart_ekstresi` ve `kart_ekstresi_satiri`

- Ust kayit kart hesabi, kaynak, donem, kesim/son odeme, kanitli toplamlar, revizyon ve
  durum tasir. Eksik ozet degerleri nullable kalir.
- Satir turu harcama, iade, iptal, odeme, faiz, ucret, vergi, nakit avans veya puan
  bilgisidir; taksit sirasi yalniz belgede varsa tutulur.
- Satir canonical gider degildir; `islem_kaynagi` ayni olaya kanit bagini kurar.

### `kart_taksit_plani`, `kart_taksiti`, `kart_taksit_yansimasi`

- Plan kart hesabi ve ilk kanitli kaynak satirina baglidir. Orijinal toplam kaynakta
  yoksa nullable kalir.
- Yalniz gozlenen taksitler olusturulur; gelecek taksit veya toplam tutar uydurulmaz.
- Yansima, taksit ile ekstre satirini kanitli tutar ve mutabakat durumuyla baglar.
- Kart borcu odemesi bu tablolara tahsis edilmez.

### `kart_hesabi_odemesi` ve `kart_ekstresi_odeme_dagitimi`

- Odeme, kart hesabina giren canonical transfer ile kaynak satirini baglar.
- Ekstre dagitimi ancak bankanin donem tahsisi kanitliysa yazilir; tek tek kart
  taksitine odeme atamasi yapilmaz.
- Odeme canonical gider degil, varliktan kart borcuna transferdir.

### `kredi_odeme_olayi`, `kredi_odeme_dagitimi`, `kredi_odeme_dagitimi_bileseni`

- Odeme olayi kredi sozlesmesi, canonical hareket, kaynak satiri, tarih, toplam ve
  odeme turunu tutar.
- Dagitim bir odemeyi versiyonlu plan taksitine kanitli eslesen tutarla baglar.
- Dagitim bileseni gerceklesen anapara/faiz/vergi kirilimini tutar.
- Ayni tarih/tutarda birden cok canonical aday varsa otomatik secim yapilmaz; karar
  `KATEGORI_MUTABAKAT` dilimine kalir.

### `bordro_odeme_eslesmesi`

- Normalize bordro kaydini banka maas hareketine baglar; bordro ikinci gelir uretmez.
- Otomatik onay yalniz ayni donemde tek ve bire bir net odeme adayi varsa yapilir.
- Eslesen tutar, neden ve kaynak kaydi audit zincirinde tutulur.

## 4. Indeks, duzeltme ve silme matrisi

- Tum sorgulanan FK'ler indekslidir; ekstre satirlari etkin zamana, kart ekstreleri
  doneme, ayaklar urun/kisi borcu bagina gore indekslenir.
- UUID'ler unique ve degismezdir. Kaynak/satir/kanit tablolarinda UPDATE/DELETE DB
  tetikleyicisiyle reddedilir.
- Canonical duzeltme `duzelttigi_islem_id` ile yeni islem uretir. Ekstre duzeltme yeni
  revizyondur. Karantina kapanir fakat ham kanit korunur.
- Retention ve anonimlestirme `POSTGRESQL_SEMA_ANAYASASI.md` PII matrisiyle birlikte
  uygulanir; finansal kanit zinciri fiziksel silinmez.

## 5. Gecis ve mutabakat denklemleri

- Kaynak dosya/isleme/kayit UUID seti hedefte kaynak setini kapsar; daha once normalize
  edilen ek kanit dosyalari hedefte kalabilir.
- Canonical `islem` ve `islem_kaynagi` UUID setleri bire bir aynidir.
- Her aktarilan canonical hareket icin `count(islem_ayagi) = 2` olur.
- Yetim dosya-isleme-kayit, islem-kaynak ve islem-ayagi FK sayisi sifirdir.
- Aynı ETL ikinci kez calistiginda yeni satir sayisi sifirdir.
- Kuru prova rollback olur; hata enjeksiyonu hedefte kismi satir birakmaz.
- SQLite ve PostgreSQL canonical katalogu UUID, tur, UTC zaman, Decimal tutar ve para
  birimiyle bire bir karsilastirilir.
- PostgreSQL custom dump ayri veritabanina restore edilip ayni verify yeniden kosulur.

SQLite ana uygulama yazma otoritesi, cloud cutover kabulune kadar degismez.
