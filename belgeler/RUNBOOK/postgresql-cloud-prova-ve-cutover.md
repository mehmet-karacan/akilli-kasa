# PostgreSQL Cloud Prova ve Cutover Runbook

## 1. Yetki siniri

Bu runbook hazirdir; fakat Neon/Cloudflare/R2 kaynagi olusturma, ucretli plan secme,
gercek veri yukleme ve yazma otoritesini degistirme ayri kullanici onayi gerektirir.
Yerel testlerin tamamlanmasi bu harici mutasyonlara otomatik yetki vermez.

## 2. Cloud prova sirasi

1. Kullanici maliyet ust sinirini ve Frankfurt/EU yerlesimini onaylar.
2. Bos staging PostgreSQL ve uc ayri login rolu olusturulur.
3. Private EU R2 bucket, versioning/lifecycle ve yalniz gerekli binding kurulur.
4. Migration URL yalniz migration oturumuna, app URL Container secret store'a,
   readonly URL yalniz prova/rapor oturumuna kaydedilir.
5. Access uygulamasinda e-posta allowlist'i ve 2FA zorunlulugu korunur; issuer,
   audience ve JWKS adresi secret/config olarak eklenir.
6. Bos staging semasi migration roluyla `alembic upgrade head` yapilarak kurulur.
   Bu oturumda `AKILLI_KASA_CALISMA_PROFILI=cloud_migration` kullanilir; bu profil API
   sunucusu baslatamaz.
7. Her migration sonrasinda rol grant kurulumu yeniden calistirilir; boylece yeni tablo
   ve sequence'ler acikca app/readonly kapsaminda olur, append-only tablolarin
   UPDATE/DELETE yetkisi yeniden iptal edilir.
8. `scripts/cloud_postgres_probe.py` TLS, head ve rol ayrimini denetler.
9. Kimlik/personel ETL'sinden sonra `scripts/cloud_owner_identity.py` kasa sahibini
   gercek Access subject'ine sistem yoneticisi rolu ve append-only audit ile baglar;
   ikinci kosu sifir yeni satir vermelidir.
10. Git disi kesim kopyasindan ETL dry-run, hata enjeksiyonu, ilk apply ve ikinci
   sifir-yazim kosusu domain sirasiyla calistirilir.
11. SQLite/PostgreSQL golge okuma; satir, UUID set hash, yetim FK, finans invariant ve
   karantina sayisi mutabik olmadan ilerlenmez.
12. PostgreSQL restore/PITR ve R2 obje-manifest restore tatbikati ayri staging hedefinde
    yapilir; gerceklesen sure RTO 60 dakikanin altinda olmalidir.

Cloud secret anahtarlari:

```text
AKILLI_KASA_CLOUD_MIGRATION_DB_URL
AKILLI_KASA_CLOUD_APP_DB_URL
AKILLI_KASA_CLOUD_READONLY_DB_URL
AKILLI_KASA_ACCESS_ISSUER
AKILLI_KASA_ACCESS_AUDIENCE
AKILLI_KASA_ACCESS_JWKS_URL
AKILLI_KASA_ACCESS_SUBJECT
AKILLI_KASA_OWNER_PERSON_UUID
AKILLI_KASA_OWNER_USERNAME
AKILLI_KASA_OWNER_DISPLAY_NAME
AKILLI_KASA_OWNER_EMAIL
```

URL'lerde `sslmode=require` veya `verify-full` zorunludur. Komutlar URL'yi veya finansal
degerleri konsola yazmaz.

## 3. Prova kabul kapisi

- Migration head uygulamayla ayni.
- App DDL yapamaz; readonly yazamaz; app audit/snapshot degistiremez.
- Access olmadan API 401, yanlis yetkide 403; e-posta tek basina giris saglamaz.
- Gercek finans toplamlari, aylik/kategori/bordro/borc raporlari ve UUID hash'leri sifir
  farklidir.
- ETL ikinci kosuda sifir yeni kayittir; yetim FK sifirdir.
- Restore manifest/hash kontrolu ve olculmus RTO basarilidir.
- Alarm denemeleri: DB erisim hatasi, migration drift, kuyruk/karantina ve R2 erisim
  hatasi gorunur uyaridir.

## 4. Cutover oncesi manifest

Git disi manifest en az su alanlari tasir: zaman, uygulama commit'i, Alembic revision,
kaynak SQLite hash'i, kaynak belge manifest hash'i, tablo satir sayisi hash'i, UUID set
hash'i, finans invariant hash'i, acik karantina/bekleyen sayisi, son sifreli yedek ve
restore prova kimligi. Gercek tutarlar log veya Git'e yazilmaz.

## 5. Cutover

1. Bakim penceresi ve son yedek kullanici tarafindan onaylanir.
2. Yerel belge yukleme ve tum yazmalar durdurulur.
3. Sifreli SQLite+belge yedegi alinip temiz hedefe geri yuklenir.
4. Final ETL ve sifir farkli mutabakat tamamlanir.
5. Cloud uygulama once salt-okunur acilir; Access/2FA ile kullanici kabul eder.
6. Kabul sonrasi yazma otoritesi PostgreSQL app rolune cevrilir.
7. Ilk 24 saat yakindan; sonraki 7 gun gunluk mutabakat izlenir. SQLite kesim kopyasi
   degistirilmeden saklanir.

## 6. Geri donus / forward-fix

Cloud'da kullanici yazisi yoksa config SQLite'a geri cevrilebilir. Cloud yazisi
basladiktan sonra sessiz rollback yoktur. Kesim manifestinden sonraki delta UUID ve audit
zinciriyle export edilir; onceden prova edilmis ters aktarim uygulanir veya kullanici
onayli forward-fix yapilir. Hangi yolun secildigi append-only operasyon olayidir.
