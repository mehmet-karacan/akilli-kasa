# PostgreSQL PG1 Uyumluluk Kaydi

## Durum

PG1 baglanti ve bos sema uyumluluk altyapisi tamamlandi. Gercek finans verisi veya
cloud kaynagi olusturulmadi. Local SQLite varsayilani ve mevcut API davranisi korundu.

## Uygulananlar

- `psycopg 3` senkron PostgreSQL surucusu eklendi.
- `local` profil yalniz SQLite, `cloud` profil yalniz PostgreSQL kabul eder.
- PostgreSQL engine icin sinirli pool, `pool_pre_ping`, baglanti timeout'u ve statement
  timeout'u eklendi.
- Baglanti `application_name=akilli-kasa` ile tanimlanir.
- Alembic `render_as_batch` yalniz SQLite icin acilir; PostgreSQL normal DDL kullanir.
- PostgreSQL entegrasyon testleri ortam URL'si verilmediginde guvenli bicimde atlanir.
- Migration testi yalniz adi `_test` ile biten PostgreSQL veritabaninda calisir.
- Test semasi benzersiz adla olusturulur ve test sonunda `DROP SCHEMA ... CASCADE` ile
  yalniz o gecici hedef kaldirilir.

## Ortam degiskenleri

Local profil:

```text
AKILLI_KASA_CALISMA_PROFILI=local
AKILLI_KASA_DB_URL=sqlite:///veriler/akilli_kasa.db
```

Cloud profil ornegi:

```text
AKILLI_KASA_CALISMA_PROFILI=cloud
AKILLI_KASA_DB_URL=postgresql+psycopg://USER:PASSWORD@HOST/DB?sslmode=require
```

Gercek URL `.env`, log, Git veya test fixture'ina yazilmaz; Cloudflare secret store'da
tutulur.

## Dogrulama

Gecici local Docker PostgreSQL 17 veritabaninda:

- SQLAlchemy `Base.metadata` bos ve benzersiz test semasina kuruldu.
- Tum beklenen tablolar PostgreSQL inspector ile bulundu.
- `islem.tutar` tipi `NUMERIC(18,2)` olarak dogrulandi.
- `islem.islem_zamani` timezone-aware timestamp olarak dogrulandi.
- Alembic `upgrade head -> downgrade base -> upgrade head` zinciri gecti.
- SQLite ve PostgreSQL dahil 90 test gecti.
- Ruff, format, mypy ve Alembic head/current kontrolleri gecti.

## Kalan PG1 kabul maddeleri

- Neon staging projesi henuz yoktur; saglayici TLS ve rol testi PG5'te yapilir.
- Mevcut modeller PostgreSQL'de kurulabilmektedir; hedef v2 kolon semasi PG2'de
  migration olarak eklenir.
- P1 GitHub workflow/branch protection harici engelleri ayrica aciktir; cloud deploy ve
  gercek veri gecisine izin vermez.

## Geri donus

`AKILLI_KASA_CALISMA_PROFILI=local` ve SQLite URL'si varsayilan kalir. PostgreSQL test
ortami gecicidir ve test sonunda kaldirilir. Bu asamada veri donusumu olmadigi icin
finansal rollback gerekmez.
