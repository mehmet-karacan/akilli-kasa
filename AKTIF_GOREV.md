# Aktif Gorev

## Durum
TAMAMLANDI

## Hedef
M12-M14 cok formatli belge analizini tamamlamak ve paneli guvenli olarak yayinlamak.

## Kapsam
TXT, Markdown, PDF, DOCX, fotograf OCR; finansal aday inceleme/onay API ve paneli.

## Kapsam Disi
Authentication, multi-tenant, public SaaS, LLM ve banka entegrasyonlari.

## Kabul Kriterleri
Cok formatli sentetik testler ve import-onay-analiz uctan uca akisi gecer.

## Yapilanlar
M0-M14 tamamlandi; cok formatli import, yerel OCR, finansal aday onayi ve panel eklendi.
Panel `hesap.mkaracan.com` adresinde Cloudflare Tunnel ve hesap e-postasi ile sinirli
Cloudflare Access politikasi arkasinda yayinlandi. Uygulama ve tunel macOS oturumunda
LaunchAgent olarak otomatik baslar.

## Testler ve Sonuclari
Python 3.12 ile 36 test, Ruff, migration ve import-onay-analiz akisi gecer. Yerel saglik
kontrolu basarili; anonim dis istek uygulamaya ulasmadan Cloudflare Access girisine
yonlenir.

## Bilinen Riskler / Blokerler
GitHub Actions run 31749002394 kodu calistirmadan hesap odeme/harcama limiti nedeniyle
durdu. Ayni zincir Python 3.12.14 ile yerelde gecti. FastAPI test istemcisinde upstream
deprecation uyarisi vardir; islevsel bloker degildir. Otomatik GitHub Actions
tetikleyicileri simdilik devre disidir; workflow yalniz manuel calistirilabilir.

## Sonraki Gorev
Yeni urun gereksinimlerini ayri aktif gorev olarak planla.

## Son Commit
Cloudflare guvenli yayin kaydi.
