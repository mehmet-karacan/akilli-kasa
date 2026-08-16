# ADR-0015: Asenkron Belge Isleme

- Durum: Kabul Edildi
- Tarih: 2026-08-16

## Baglam

OCR ve parser islemleri native arac, CPU, bellek ve uzun sure gerektirebilir. HTTP
istegi icinde calismalari timeout, tekrar ve kaynak tuketimi riskini buyutur.

## Karar

- Upload istegi belgeyi kabul eder ve idempotent bir is kaydi olusturur.
- OCR/parser ayri worker komutunda calisir.
- Local profil local queue adapter'i, cloud profil Cloudflare Queues + DLQ kullanir.
- Queue mesaji ham belge veya finans metni degil yalniz opaque kimlik ve metadata tasir.
- En az bir kez teslim nedeniyle is anahtari unique, claim atomik ve basarili tekrar
  no-op olur.
- Desteklenmeyen format gibi kalici hatalar retry edilmez; gecici altyapi hatalari
  sinirli retry edilir.

## Sonuclar

Bu karar P5'te uygulanir. P0-P4 kabul kriterleri tamamlanmadan mevcut senkron davranis
kaldirilmaz. Cloud production'da inline OCR kalici fallback olmayacaktir.
