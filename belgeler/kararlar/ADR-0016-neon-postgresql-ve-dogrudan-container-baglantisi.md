# ADR-0016: Neon PostgreSQL ve Dogrudan Container Baglantisi

- Durum: Kabul Edildi
- Tarih: 2026-08-17

## Baglam

ADR-0013 ve ADR-0014 cloud production icin EU PostgreSQL, private EU R2 ve FastAPI
Cloudflare Container hedefini kilitledi. Somut PostgreSQL saglayicisi ve Container ile
veritabani arasindaki baglanti deseni secilmemisti.

Cloudflare D1 SQLite semantigindedir ve standart PostgreSQL degildir. Hyperdrive bir
veritabani degil, dis PostgreSQL icin pooling/acceleration katmanidir. Mevcut uygulama
Python, senkron SQLAlchemy ve FastAPI kullandigi icin Worker tabanli bir veritabani
gateway'i eklemek mevcut moduler monolite gereksiz dagitim ve hata yuzeyi getirir.

## Karar

- Ilk cloud PostgreSQL saglayicisi Neon, bolgesi AWS Frankfurt olarak secilir.
- FastAPI Cloudflare Container PostgreSQL'e TLS uzerinden SQLAlchemy ve psycopg 3 ile
  dogrudan baglanir.
- Container EU jurisdiction/uygun Avrupa yerlesimiyle calisir.
- Uygulama, migration ve salt-okunur veritabani rolleri ayrilir.
- Hyperdrive ilk fazda kullanilmaz. Ileride Worker tabanli salt-okunur sorgu katmani
  olusursa ayri ADR ile yeniden degerlendirilir.
- Neon hesabi/projesi ve gercek veri, PG0-PG8 kabul kapilari tamamlanmadan olusturulmaz
  veya tasinmaz.
- Local SQLite profili desteklenmeye devam eder.

## Alternatifler

### Cloudflare D1

PostgreSQL olmadigi ve mevcut SQLAlchemy/psycopg yolunu degistirdigi icin reddedildi.

### PlanetScale PostgreSQL ve Hyperdrive

Cloudflare entegrasyonu gucludur; ancak mevcut Python Container mimarisinde bu avantaj
sinirlidir. Yedek saklama ve Worker baglanti deseni ek karar gerektirir. Ikinci tercih
olarak tutulur.

### Supabase PostgreSQL

Teknik olarak uygundur; fakat ilk asamada kullanilmayacak Auth, Storage ve Realtime
paketini beraber getirir. Ikinci tercih olarak tutulur.

### AWS RDS PostgreSQL

En fazla ag ve operasyon kontrolunu verir, ancak mevcut tek kullanicili hacimde maliyet
ve isletim yuku fazladir. Kurumsal kontrol gereksinimi dogarsa yeniden degerlendirilir.

## Sonuclar

- PostgreSQL provider ayrintisi config/infrastructure katmaninda kalir.
- Domain ve repository arayuzleri Neon SDK'sina baglanmaz.
- Pool kapasitesi Container replika sayisi ile birlikte hesaplanir.
- Provider pooler ve uygulama pool'u bilincli olculmeden ust uste konmaz.
- Branch/PITR ozellikleri migration provasi ve geri donus tatbikatinda kullanilir.
- Gercek verinin cutover'i kullanici onayi, sifreli yedek ve sifir finans farki ister.
