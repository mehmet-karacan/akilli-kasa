# P0 Baseline

- Tarih: 2026-08-16
- Kaynak commit: `5b4163b`
- Hedef Python: 3.12.14
- Test: 78 basarili
- Satir coverage: %83,27
- Test paketi duvar suresi: yaklasik 2,1 saniye
- SQLite `integrity_check`: basarili
- Alembic current/head: ayni
- Sifreli tam yedek: olusturuldu
- Temiz dizine restore ve manifest dogrulamasi: basarili

Gercek satir sayilari, kaynak dosya manifesti, SHA-256 degerleri ve finans toplam
invariant'lari Git disindaki `veriler/yedekler/baseline-20260816.json` dosyasindadir.
Bu belge hassas finansal deger tasimaz.

## Karar Kilidi

Urun iki profilli tasinabilir moduler monolit olarak ilerler. Local profil korunur;
cloud profili EU PostgreSQL + private R2 + Queue + belge worker'i + FastAPI container
hedefidir. P0-P8 tamamlanmadan gercek veri cloud'a tasinmaz.
