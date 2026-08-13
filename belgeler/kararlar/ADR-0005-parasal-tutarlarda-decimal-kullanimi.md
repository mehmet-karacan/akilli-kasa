# ADR-0005: Parasal tutarlarda Decimal kullanimi

- Tarih: 2026-08-14
- Durum: Kabul Edildi
- Baglam: Finansal hesaplarda ikili kayan nokta hatasi kabul edilemez.
- Karar: Python'da Decimal, DB'de Numeric ve ISO 4217 kodu kullanilacak.
- Gerekce: Kesin ve tasinabilir parasal aritmetik.
- Alternatifler: Float reddedildi; yalniz kurus integer modeli secilmedi.
- Sonuclar: API sinirlarinda tutarlar acikca dogrulanir.
