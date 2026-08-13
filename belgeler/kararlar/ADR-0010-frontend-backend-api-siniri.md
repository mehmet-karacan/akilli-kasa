# ADR-0010: Frontend-backend API siniri

- Tarih: 2026-08-14
- Durum: Kabul Edildi
- Baglam: Mevcut HTML korunurken is mantigi tek yerde olmali.
- Karar: UI surumlu REST API tuketecek; domain hesaplari backend'de kalacak.
- Gerekce: Teknoloji bagimsiz arayuz evrimi.
- Alternatifler: Frontend icinde finans mantigi reddedildi.
- Sonuclar: ORM nesneleri dogrudan cevap olmaz; Pydantic semalari kullanilir.
