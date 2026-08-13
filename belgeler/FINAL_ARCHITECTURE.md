# Nihai Mimari

Akilli Kasa, tek surecte calisan local-first bir moduler monolittir. Python 3.12+, FastAPI, Pydantic v2/Settings, senkron SQLAlchemy 2, Alembic ve SQLite kullanir. API `/api/v1` ile surumlenir; domain mantigi API ve arayuzden ayridir.

Veri zinciri `KaynakDosya -> KaynakKayit -> Islem`dir. Ham veri degistirilmez; bir Islem birden cok kaynaktan destek alabilir. Para `Decimal`/`Numeric`, para birimi ISO 4217 kodudur. GELIR, GIDER ve kaynak-hedef hesapli TRANSFER desteklenir. Isyeri alias'lari ayri satirlardir; kategori agactir.

SQLite baglantilarinda foreign key zorlanir; migration'lar batch uyumludur. Veri yolu ayardandir. Analiz canonical islemlerden dinamik hesaplanir.

Kurallar JSON kosul/eylem, oncelik, aktiflik, stop-processing ve audit ile deterministik calisir; `eval()` kullanilmaz. Mutabakat once tarih/tutar/kaynakla aday daraltir, sonra aciklanabilir agirlikli RapidFuzz skoru verir. Varsayilan politika otomatik merge yerine kullanici onayidir.

Arayuz REST API tuketir. Kimlik dogrulama, roller ve multi-tenant simdilik yoktur. Config ve secret ayridir.

## Ertelenen veya reddedilenler

- DuckDB ve agir analitik ertelendi.
- Tam double-entry muhasebe ertelendi.
- Harici rule-engine ertelendi.
- Async SQLAlchemy reddedildi.
- LLM parser ertelendi. Kullanici talebiyle yerel Tesseract OCR; gorseller ve metinsiz
  PDF'ler icin denetlenebilir metin cikarimi amaciyla kabul edildi.
- Authentication ve multi-tenant ertelendi.
- Mikroservis, event sourcing, CQRS, mesaj kuyrugu, dagitik cache ve Kubernetes kapsam disidir.
