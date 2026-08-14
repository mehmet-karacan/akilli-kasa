# Aktif Gorev

## Durum
TAMAMLANDI

## Hedef
Is Bankasi hesap ozetini 1 Ocak 2026 itibariyla guvenli ham kayit havuzuna almak ve
Dashboard kategori ikonlarini tutarli bir gorsel dile kavusturmak.

## Kapsam
Finans ozeti, aylik nakit akisi, gelir/gider kategori dagilimi, son islemler ve
onay bekleyen kaynak kaydi bildirimi.

## Kapsam Disi
Authentication, multi-tenant, public SaaS, LLM ve banka API entegrasyonlari.

## Kabul Kriterleri
Dashboard veri degistiren kontrol icermez; kategori ve aylik grafikler etiketli,
responsive ve bos veri durumunda anlasilir olur. Tum testler ve Ruff gecer.

## Yapilanlar
M0-M14 tamamlandi; cok formatli import, yerel OCR, finansal aday onayi ve panel eklendi.
Panel `hesap.mkaracan.com` adresinde Cloudflare Tunnel ve hesap e-postasi ile sinirli
Cloudflare Access politikasi arkasinda yayinlandi. Uygulama ve tunel macOS oturumunda
LaunchAgent olarak otomatik baslar.
Ana ekran salt-okunur Dashboard olarak yenilendi. Aylik gelir/gider grafigi, ayri gelir
ve gider kategori listeleri, gider halka grafigi, son islemler ve onay bekleyen kayit
uyarisi eklendi.
Onayli kategori agaci ve deterministik metin kurallari eklendi. Kategorisiz islemler
otomatik olarak uygun alt kategoriye, eslesmeyenler `Diger gider` veya `Diger gelir`
kategorisine atanir. Bakiye bildirimleri rapor disi, kart odemeleri transfer sayilir.
Is Bankasi PDF hesap ozeti icin banka parser'i eklendi. 1 Ocak 2026 oncesi kayitlar
atlanir; dosya hash'i ve islem parmak izi tekrar aktarimi engeller. Gercek ekstre Git
disindaki yerel ham havuza alindi ve mutabakat olmadan finans toplamlarina eklenmez.
Kategori ve son islem ikonlari ortak cizgi tabanli SVG ailesine gecirildi. Turkce buyuk
`I` ile baslayan ilac aciklamalari da saglik kategorisine alindi.

## Testler ve Sonuclari
Python 3.12 ile tum testler, Ruff, migration ve import-onay-analiz akisi gecer. Yerel saglik
kontrolu basarili; anonim dis istek uygulamaya ulasmadan Cloudflare Access girisine
yonlenir.
Dashboard masaustu ve 390 px mobil genislikte yatay tasma, konsol hatasi ve veri
degistiren form bulunmadan kontrol edildi. Banka aktarimi tekrarlandiginda yeni ham
kayit uretilmedigi dogrulandi.

## Bilinen Riskler / Blokerler
GitHub Actions run 31749002394 kodu calistirmadan hesap odeme/harcama limiti nedeniyle
durdu. Ayni zincir Python 3.12.14 ile yerelde gecti. FastAPI test istemcisinde upstream
deprecation uyarisi vardir; islevsel bloker degildir. Otomatik GitHub Actions
tetikleyicileri simdilik devre disidir; workflow yalniz manuel calistirilabilir.

## Sonraki Gorev
Ham banka hareketlerini mevcut WhatsApp ve belge kayitlariyla tarih, tutar ve aciklama
benzerligine gore mutabakat adaylarina donustur. Onaylanan eslesmeleri tek canonical
islemde birlestir; eslesmeyen banka hareketlerini yon bilgisine gore onaya sun.

## Son Commit
Is Bankasi ekstre aktarimi ve profesyonel kategori ikonlari.
