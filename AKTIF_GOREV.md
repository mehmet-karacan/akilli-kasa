# Aktif Gorev

## Durum
DEVAM_EDIYOR

## Hedef
Dosya ice aktarma ve WhatsApp ZIP parserini kurmak.

## Kapsam
Idempotent import, parser registry, guvenli CLI ve sentetik WhatsApp testleri.

## Kapsam Disi
Normalizasyon ve mutabakat.

## Kabul Kriterleri
Hash, rollback, format, cok satir ve guvenli ozet testleri gecer.

## Yapilanlar
Mimari paket, FastAPI iskeleti, SQLite/Alembic, temel finans semasi, WhatsApp parser,
metin/alias normalizasyonu ve mutabakat skor cekirdegi hazirlandi.

## Testler ve Sonuclari
22 sentetik birim/entegrasyon testi, Ruff ve migration kontrolleri gecer. Gercek WhatsApp
ZIP smoke testi yalniz guvenli sayisal ozetle basarili oldu.

## Bilinen Riskler / Blokerler
Yerel Python 3.11.15; hedef uretim surumu 3.12+ olarak CI'da dogrulanmali. FastAPI test
istemcisinin upstream bir deprecation uyarisi var. Dis bloker yok.

## Sonraki Gorev
Idempotent import transaction/arsiv akisini tamamla; kural audit servisi, mutabakat aday
kaliciligi/onay-red akisi ve temel REST API endpointlerini ekle.

## Son Commit
3fc66db Mutabakat aday uretimi ve skor motoru eklendi
