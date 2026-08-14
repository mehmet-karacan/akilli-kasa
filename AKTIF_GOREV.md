# Aktif Gorev

## Durum
TAMAMLANDI

## Hedef
Is Bankasi hesap ve kredi karti ozetlerini guvenli ham havuza almak; kaynaklar arasi
tekrarlari birlestirerek kullanici onayli canonical finans akisina donusturmek.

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
Is Bankasi kredi karti PDF ekstre profili eklendi. Harcama, iade, kart odemesi ve taksit
bilgileri ayrilir; onceki donem borcu, limit ve ekstre toplamlari hareket sayilmaz.
Gercek kart ekstreleri ve ekran goruntuleri Git disindaki yerel kasada saklanir. Kart
kullanima kapali, kalan sigorta taksitleri tamamlanana kadar aktif yukumluluk olarak
izlenir. Kalan taksitler `Sigorta > Diger sigorta` plan kalemlerine kaydedildi.
Ikinci Is Bankasi Black karti ayri hesap olarak yerel kasaya eklendi. Aylik ekstreleri
ham hareket havuzuna alindi; gelecek donem taksit toplamlari gerceklesen giderlerden
ayri plan kalemleri olarak tutuldu.
Kullanici onayi kesim noktasina kadar toplu uygulandi. Kart hareketleri once islenir,
kart odemeleri transfer olur, banka hareketleri isaretli yonunu korur. Ayni ekstredeki
gercek tekrarlar korunur; yalniz farkli kaynaklardaki guclu eslesmeler bir canonical
islemde birlesir. Sifir tutarli puan/bilgi satirlari finansal aday sayilmaz.

## Testler ve Sonuclari
Python 3.12 ile tum testler, Ruff, migration ve import-onay-analiz akisi gecer. Yerel saglik
kontrolu basarili; anonim dis istek uygulamaya ulasmadan Cloudflare Access girisine
yonlenir.
Dashboard masaustu ve 390 px mobil genislikte yatay tasma, konsol hatasi ve veri
degistiren form bulunmadan kontrol edildi. Banka aktarimi tekrarlandiginda yeni ham
kayit uretilmedigi dogrulandi.
Toplu onay sonrasi eski kesim noktasinda pozitif bekleyen aday kalmadigi; yeni Black
kart ekstrelerinin ayri bekleyen grup olarak gorundugu dogrulandi.

## Bilinen Riskler / Blokerler
GitHub Actions run 31749002394 kodu calistirmadan hesap odeme/harcama limiti nedeniyle
durdu. Ayni zincir Python 3.12.14 ile yerelde gecti. FastAPI test istemcisinde upstream
deprecation uyarisi vardir; islevsel bloker degildir. Otomatik GitHub Actions
tetikleyicileri simdilik devre disidir; workflow yalniz manuel calistirilabilir.

## Sonraki Gorev
Yeni Black kart ham hareketlerini kullanici karariyla onayla. Eslesmeyen isyeri
aciklamalari icin kategori kurallarini genislet; planlanan taksitleri gerceklesen ekstre
satirlari geldikce kapat.

## Son Commit
Kaynak yonlu atomik toplu onay ve ikinci kart aktarimi.
