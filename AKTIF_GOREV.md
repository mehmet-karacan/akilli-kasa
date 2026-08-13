# Aktif Gorev

## Durum
DEVAM_EDIYOR

## Hedef
M12-M14 cok formatli belge analizi ve islem onay akisini tamamlamak.

## Kapsam
TXT, Markdown, PDF, DOCX, fotograf OCR; finansal aday inceleme/onay API ve paneli.

## Kapsam Disi
Authentication, multi-tenant, public SaaS, LLM ve banka entegrasyonlari.

## Kabul Kriterleri
Cok formatli sentetik testler ve import-onay-analiz uctan uca akisi gecer.

## Yapilanlar
M0-M12 tamamlandi; yerel Tesseract OCR ve belge parserlari eklendi.

## Testler ve Sonuclari
32 sentetik test ve Ruff kontrolleri gecer.

## Bilinen Riskler / Blokerler
GitHub Actions run 31749002394 kodu calistirmadan hesap odeme/harcama limiti nedeniyle
durdu. Ayni zincir Python 3.12.14 ile yerelde gecti. FastAPI test istemcisinde upstream
deprecation uyarisi vardir; islevsel bloker degildir. Otomatik GitHub Actions
tetikleyicileri simdilik devre disidir; workflow yalniz manuel calistirilabilir.

## Sonraki Gorev
Finansal aday onayi ve panel inceleme akisini tamamla.

## Son Commit
d4e0f60 Guvenli yayinlama hazirligi tamamlandi
