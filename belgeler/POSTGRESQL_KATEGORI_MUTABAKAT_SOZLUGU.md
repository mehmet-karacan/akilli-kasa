# PostgreSQL Kategori ve Mutabakat Sozlugu

## Kapsam ve otorite

Bu belge `KATEGORI_MUTABAKAT` diliminin fiziksel ve anlamsal sozlesmesidir. Kaynak
SQLite uygulamanin yazma otoritesi olmaya devam eder; yerel PostgreSQL yalniz pilot ve
golge okuma hedefidir. Kategoriler, karsi taraflar, kurallar ve karar kanitlari ayni
tabloda birlestirilmez.

## Tablo sinirlari

- `kategori_tanimi`: Tur bazli hiyerarsik kategori katalogu. Kok kategori `(tur, ad)`,
  alt kategori `(ust_kategori_id, ad)` ile tekildir. Kod ve UUID tasinabilir kimliktir.
- `islem_kategori_atamasi`: Canonical harekete yapilan kategori atamasinin append-only
  kaniti. Bir hareketin yalniz bir `GECERLI` atamasi olabilir; duzeltme yeni satir ve
  `onceki_atama_id` ile yapilir.
- `karsi_taraf`, `karsi_taraf_aliasi`, `islem_karsi_tarafi`: Kisi/kurum/isyeri katalogu,
  esleme ifadeleri ve hareket uzerindeki rol birbirinden ayridir.
- `kategorilendirme_kurali`, `kural_uygulama_kaydi`: Versiyonlu kural katalogu ile
  kurala ait uygulama kaniti ayridir. Legacy metin kurallari 43 sabit kural olarak
  tasinmistir; gecmis atamalar yeniden hesaplanmamistir.
- `kayit_mutabakat_adayi`, `mutabakat_karari`: Iki ham kaynak kaydin skorlanmasi ile
  insan karari farkli, append-only tablolardir. Kaynak cifti daima kucuk ID once olacak
  bicimde canonical siralanir.
- `kredi_odeme_esleme_adayi`: Odenmis kredi plan taksidinin canonical hareketle kanitli
  eslesmesi veya acik `KANIT_BEKLIYOR` gorevidir. Ayni taksit icin birden cok bos aday
  veritabani indeksiyle engellenir.
- `kredi_odeme_olayi`, `kredi_odeme_dagitimi`,
  `kredi_odeme_dagitimi_bileseni`: Yalniz banka + tarih + tutar kaniti bire bir
  tekillestiginde uretilen gercek odeme, taksit dagitimi ve bilesenleridir.

## Yasam dongusu ve degismezlik

- Tum yeni tablolarda UUID `NOT NULL UNIQUE` ve DB trigger'i ile degismezdir.
- Atama, karsi taraf bagi, kural uygulama, mutabakat adayi/karari ve kredi esleme
  adaylari append-only'dir; uygulama DB rolu UPDATE/DELETE yapamaz.
- Kategori, karsi taraf, alias ve kural kataloglari kontrollu yasam dongusune sahiptir;
  fiziksel silme yerine aktiflik/surum kullanilir.
- Para ve skor alanlari `NUMERIC`/`Decimal` kullanir; `float` kullanilmaz.

## Gercek veri aktarim sonucu

`scripts/kategori_mutabakat_postgres_pilot.py` su kabul kapilarini uygular:

- 74 kategori ve hiyerarsi eksiksiz tasindi.
- 1.335 canonical hareketin her biri icin tek gecerli kategori atamasi kuruldu;
  kategorisiz hareket kalmadi.
- Kaynakta isyeri, alias ve genel mutabakat adayi bulunmadigi icin bu kataloglarda
  kanitsiz satir uretilmedi.
- 8 odenmis kredi taksiti incelendi: ayni banka, odeme tarihi ve tutarla tekillestirilen
  5 kayit `ONAYLANDI` ve odeme olayina donusturuldu; kaynak hareketi bulunmayan 3 kayit
  `KANIT_BEKLIYOR` birakildi. Baska bankadaki ayni tarih/tutar hareketi kullanilmadi.
- 5 odeme icin 5 dagitim ve 20 gerceklesen bilesen satiri olusturuldu.
- Ikinci aktarim sifir yeni satir uretti; FK yetimi sifir, canonical hareket sayisi ve
  tutarlari degismedi.

## Kabul kanitlari

- Bos SQLite upgrade/downgrade/upgrade ve `foreign_key_check` basarili.
- SQLite ve PostgreSQL constraint testleri UUID degismezligini, append-only davranisi
  ve kategori tekilligini dogruladi.
- Hata enjeksiyonu sonrasi transaction tamamen geri alindi.
- PostgreSQL custom-format dump yeni `*_restore_test` veritabanina geri yuklendi ve
  kategori, atama, kredi esleme ve FK mutabakati yeniden gecti.
- Sifreli SQLite yedegi temiz dizine restore edilip manifest, hash ve
  `integrity_check` ile dogrulandi.

## Acik kararlar

Uc eski kredi odemesi icin banka hareket kaniti bulunmadigindan gercek odeme ve
dagitim uretilmez. Yeni kanit geldiginde mevcut `KANIT_BEKLIYOR` satiri degistirilmez;
yeni aday/karar zinciriyle ilerlenir. Bir sonraki dilim `RAPOR_SNAPSHOT`tir.
