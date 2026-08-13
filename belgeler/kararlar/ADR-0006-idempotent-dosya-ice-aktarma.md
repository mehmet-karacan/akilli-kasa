# ADR-0006: Idempotent dosya ice aktarma

- Tarih: 2026-08-14
- Durum: Kabul Edildi
- Baglam: Ayni dosyanin tekrar birden fazla islenmesi veri bozar.
- Karar: SHA-256 ve tamamlanma durumu ile tekrar engellenecek; kayitlar tek transaction'da yazilacak.
- Gerekce: Tekrarlanabilir ve atomik import.
- Alternatifler: Yalniz dosya adina guvenmek reddedildi.
- Sonuclar: Yeniden isleme acik kullanici niyeti gerektirir.
