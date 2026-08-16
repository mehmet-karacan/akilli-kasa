# ADR-0014: Kalici Veri ve Obje Deposu

- Durum: Kabul Edildi
- Tarih: 2026-08-16

## Baglam

SQLite ve yerel dosya sistemi tek cihazli profilde dogru ve dusuk maliyetlidir. Buna
karsilik gecici container diski kalici finans verisi veya kaynak belge icin uygun
degildir.

## Karar

- Local profil SQLite ve yerel dosya deposunu kullanmaya devam eder.
- Cloud production yalniz yonetilen EU PostgreSQL kullanir.
- Cloud kaynak belgeleri private EU R2 bucket'inda saklanir.
- SQLAlchemy modelleri ve Alembic tek sema/migration otoritesidir.
- Para alanlari PostgreSQL'de `NUMERIC`, yerelde SQLite `Numeric` olarak korunur.
- Dosya erisimi application katmaninda bir object-storage port'u uzerinden yapilir.
- Kaynak SHA-256, canonical baglar ve finans invariant'lari migration kabul kapisidir.
- Aciklanamayan bir kurus farkta cutover durdurulur.

## Sonuclar

PostgreSQL ve R2 adapter'lari eklenmeden once local adapter ve sozlesme testleri
olusturulur. Gercek verinin cloud'a tasinmasi P9 disinda yapilmaz. Container yerel diski
yalniz gecici isleme alani olabilir.
