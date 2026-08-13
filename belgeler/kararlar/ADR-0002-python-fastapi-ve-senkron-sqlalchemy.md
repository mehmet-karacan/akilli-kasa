# ADR-0002: Python, FastAPI ve senkron SQLAlchemy

- Tarih: 2026-08-14
- Durum: Kabul Edildi
- Baglam: Dosya isleme ve REST API icin sade bir teknoloji seti gerekir.
- Karar: Python 3.12+, FastAPI, Pydantic v2 ve senkron SQLAlchemy 2 kullanilacak.
- Gerekce: Olgun ekosistem ve tek surecte acik session yonetimi.
- Alternatifler: Async SQLAlchemy reddedildi; baska backend dilleri secilmedi.
- Sonuclar: IO akislari senkron, servis sinirlari test edilebilir olur.
