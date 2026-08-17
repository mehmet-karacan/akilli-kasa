# PostgreSQL PG2 Temel Sema Kaydi

## Kapsam

PG2'nin ilk migration dilimi mevcut uretim tablolarini degistirmeden hedef v2 semasinin
kimlik, audit, personel ve finansal urun omurgasini yan yana kurar. Bu dilimde gercek
finans verisi yeni tablolara aktarilmaz ve panelin mevcut API sozlesmesi degismez.

## Eklenen tablolar

- `kullanici`, `aktor`, `denetim_olayi`
- `kaynak_isleme`
- `kisi`, `personel`, `istihdam`
- `kurum`, `kurum_birimi`
- `finansal_urun`, `finansal_urun_sahibi`, `finansal_urun_referansi`

Kolonlar `POSTGRESQL_SEMA_ANAYASASI.md` kanonik sirasi ile yazildi. Yeni varlik
kimlikleri PostgreSQL'de `BIGINT IDENTITY`, SQLite'ta `INTEGER PRIMARY KEY` olarak
calisir. Para birimi, durum, tarih araligi, satir surumu ve tur alanlari CHECK
constraint'leriyle korunur. Audit actor foreign key'leri ve sorgu gerektiren foreign
key indeksleri eklenmistir.

## Guvenlik ve tekillik

- Kullanici parolasi tutulmaz; IdP saglayici ve subject ikilisi tekildir.
- Tam kart, IBAN veya hesap numarasi icin kolon yoktur.
- Finansal urun referansi maskeli deger, son dort ve SHA-256 normalize hash tutar.
- Ayni kurum/tur/hash referansi aktifken kismi unique indeksle bir kez bulunabilir.
- `aktor -> kullanici -> kisi -> aktor` bootstrap dongusu adlandirilmis ve sonradan
  eklenen foreign key ile hem SQLite batch migration'inda hem PostgreSQL'de korunur.

## Dogrulama

- SQLite migration upgrade/downgrade/upgrade testi basarili.
- Hedef tablo ve fiziksel kolon sirasi testleri basarili.
- Aktif maskeli referans tekilligi ve gecersiz urun turu reddi test edildi.
- Gecici PostgreSQL 17 uzerinde tum test paketi `93 passed` sonucu verdi.
- Yerel SQLite icin migration oncesi sifreli yedek alindi, migration uygulandi ve
  `PRAGMA integrity_check` sonucu `ok` bulundu.
- Cloudflare Tunnel calismaya devam eder; mevcut panel halen yerel SQLite profilini
  kullanir.

## Sonraki dilim

Banka hesabi, ek hesap, kart hesabi, fiziksel/sanal kart, kredi sozlesmesi, ekstre ve
tarihli durum goruntuleri eklenecek. Ardindan bordro normalize tablolari ve tekrar
calistirilabilir backfill uygulanir. Finansal mutabakat testleri sifir fark vermeden
uygulama PostgreSQL profiliyle tünel arkasinda denenmez ve cloud cutover yapilmaz.
