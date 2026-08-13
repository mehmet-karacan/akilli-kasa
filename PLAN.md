# Akilli Kasa Plani

Her milestone icin ortak teslim olcutu: ilgili kapsam tamamlanir, sentetik testler ve kalite kontrolleri gecer, gercek veri Git'e girmez. Kapsam disi kararlar `FINAL_ARCHITECTURE.md` ile belirlenir.

| Milestone | Hedef ve kapsam | Kapsam disi | Kabul ve test kriterleri | Bagimlilik | Durum |
|---|---|---|---|---|---|
| M0 | Mimari baslangic, otorite belgeleri ve ADR'ler | Uygulama kodu | Belgeler tutarli; hassas veri ignore | Yok | TAMAMLANDI |
| M1 | FastAPI iskeleti, config, logging, pytest, Ruff | DB | Saglik/config testleri | M0 | TAMAMLANDI |
| M2 | Senkron SQLAlchemy, SQLite, Alembic | Domain semantigi | FK, rollback, migration smoke | M1 | TAMAMLANDI |
| M3 | Ham/canonical finans domain modeli | Import | Decimal, constraint ve servis testleri | M2 | TAMAMLANDI |
| M4 | Idempotent dosya ice aktarma | Ozel parserlar | Hash, rollback, tekrar testleri | M3 | TAMAMLANDI |
| M5 | WhatsApp ZIP parser | OCR/LLM | Sentetik format ve gizlilik testleri | M4 | TAMAMLANDI |
| M6 | Normalizasyon, alias ve kurallar | Harici rule engine | Oncelik, catisma, audit testleri | M3 | TAMAMLANDI |
| M7 | Deterministik mutabakat | ML/otomatik merge | Aday, skor, red testleri | M5,M6 | TAMAMLANDI |
| M8 | Surumlu REST API | Auth | CRUD, validation ve izolasyon testleri | M7 | TAMAMLANDI |
| M9 | Analiz API ve mevcut arayuz entegrasyonu | Yeni JS framework | Rapor/API/UI smoke testleri | M8 | TAMAMLANDI |
| M10 | Planlama modulu | Tam butce motoru | Domain ve API testleri | M9 | TAMAMLANDI |
| M11 | Guvenli yayinlama hazirligi | Public SaaS | Secret/veri/yayin kontrolleri | M10 | TAMAMLANDI |
| M12 | TXT, Markdown, PDF, DOCX ve gorsel OCR ice aktarimi | Eski DOC/OCR disi medya | Sentetik format ve OCR testleri | M4 | TAMAMLANDI |
| M13 | Finansal aday inceleme ve canonical onay akisi | Guvensiz otomatik donusum | API/domain onay testleri | M12 | TAMAMLANDI |
| M14 | Panel inceleme arayuzu ve uctan uca dogrulama | Yeni JS framework | Import-onay-analiz smoke testi | M13 | DEVAM_EDIYOR |
