# ADR-0004: Ham kayit ve canonical islem ayrimi

- Tarih: 2026-08-14
- Durum: Kabul Edildi
- Baglam: Ayni gercek islem birden cok kaynakta gorunebilir.
- Karar: KaynakDosya, KaynakKayit ve Islem ayri tutulacak; bag coklu kaynak destegini koruyacak.
- Gerekce: Kanit kaybi olmadan deduplikasyon ve denetim.
- Alternatifler: Ham kaydi dogrudan isleme cevirmek reddedildi.
- Sonuclar: Ham veri immutable kabul edilir; canonical veri yeniden uretilebilir.
