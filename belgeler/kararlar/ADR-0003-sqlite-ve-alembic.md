# ADR-0003: SQLite ve Alembic

- Tarih: 2026-08-14
- Durum: Kabul Edildi
- Baglam: Yerel ve tasinabilir kalicilik gerekir.
- Karar: SQLite, SQLAlchemy ve batch uyumlu Alembic migration kullanilacak; foreign key her baglantida acilacak.
- Gerekce: Kurulumsuz yerel calisma ve kontrollu sema evrimi.
- Alternatifler: PostgreSQL ve DuckDB simdilik ertelendi.
- Sonuclar: DB-ozel domain sorgulari yazilmayacak; DB dosyalari izlenmeyecek.
