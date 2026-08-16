# ADR-0013: Iki Profilli Cloud Hedefi

- Durum: Kabul Edildi
- Tarih: 2026-08-16

## Baglam

Akilli Kasa bugun tek kullanicili, local-first ve SQLite tabanli moduler monolit olarak
calisir. Yerel cihaz kapaliyken erisim ihtiyaci bulunmakla birlikte mevcut Python,
SQLAlchemy, Alembic, Tesseract ve Poppler yatirimi Cloudflare Workers + D1 uzerine
dogrudan tasinmaya uygun degildir.

## Karar

Domain ve application cekirdegi tek moduler monolit olarak korunur. Iki calisma profili
desteklenecektir:

1. Local profil: SQLite, yerel obje deposu ve istege bagli Tunnel.
2. Cloud profil: EU bolgesinde PostgreSQL, private R2, Cloudflare Queues, belge worker'i
   ve FastAPI icin Cloudflare Containers; statik arayuz Workers Static Assets.

Cloud profili buyuk patlama ile acilmaz. Mimari denetimdeki P0-P10 kapilari sirayla
gecilir. P0-P8 tamamlanmadan gercek veri cloud'a yuklenmez; P9 ayrica kullanici onayli
bakim penceresi ve geri donus plani gerektirir.

## Sonuclar

- Mikroservis, D1 ve Python Workers yeniden yazimi hedef degildir.
- Yerel profil cloud donusumu boyunca calismaya devam eder.
- Provider bagimliliklari infrastructure adapter'larinda kalir.
- Ilk cloud kaynaklarinin veri yerlesimi EU olarak secilir.
- Ilk harici kullaniciya kadar multi-user ve RBAC kapsam disidir.
