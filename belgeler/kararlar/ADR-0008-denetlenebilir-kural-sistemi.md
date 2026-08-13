# ADR-0008: Denetlenebilir kural sistemi

- Tarih: 2026-08-14
- Durum: Kabul Edildi
- Baglam: Siniflandirma davranisi hard-code edilmemelidir.
- Karar: JSON kosul/eylem, oncelik, stop-processing ve audit kayitli sade motor kurulacak.
- Gerekce: Determinizm ve kullanici tarafindan izlenebilirlik.
- Alternatifler: Harici rule-engine ve eval tabanli ifadeler reddedildi.
- Sonuclar: Desteklenen kosul ve eylemler acik listeyle genisler.
