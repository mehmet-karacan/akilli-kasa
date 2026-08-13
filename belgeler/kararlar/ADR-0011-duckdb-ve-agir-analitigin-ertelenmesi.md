# ADR-0011: DuckDB ve agir analitigin ertelenmesi

- Tarih: 2026-08-14
- Durum: Ertelendi
- Baglam: V0 veri hacmi ikinci analitik motoru gerekcelendirmez.
- Karar: Raporlar canonical islemlerden SQLite ile dinamik hesaplanacak.
- Gerekce: Olculmus darboğaz olmadan operasyonel karmasiklik eklememek.
- Alternatifler: DuckDB ve onceden hesaplanan toplam tablolar simdilik secilmedi.
- Sonuclar: Performans olculumu gereksinim dogurursa karar yeniden degerlendirilir.
