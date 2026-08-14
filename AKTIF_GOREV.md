# Aktif Gorev

## Durum
TAMAMLANDI

## Hedef
Banka hesaplari, kredi kartlari ve kredi bilgilerini guvenli yerel finans modeline
almak; gerceklesen hareketlerle borc ve gelecek nakit akisini ayri izlemek.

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
Black kart bekleyen grubu kullanici onayiyla canonical akisa alindi. Sonraki kredi
belgeleri bu onay kesim noktasinin disinda tutuldu.
Is Bankasi kredi odeme plani icin ayri `kredi` ve `kredi_taksiti` modeli eklendi. Kredi
anaparasi, faiz, KKDF, BSMV, kalan anapara, odeme tarihi/tutari ve taksit durumu ayri
alanlarda tutulur. Kalan kredi bakiyesi gider toplamlarina tek seferde yazilmaz; bekleyen
taksitler nakit akis planina eklenir. Ayni dosya tekrar islenmez, yeni plan mevcut kredi
kaydini gunceller.
Halkbank hesap ozeti icin 1 Ocak 2026 tarih filtresi, imzali tutar yonu, bakiye,
aciklama, hesap referansi ve banka bazli parmak izi koruyan parser eklendi. Mobil kredi
ozeti ayri borc hesabi olarak yerel kayda alindi. Tam odeme plani olmadigi icin yalniz
bilinen sonraki taksit planlandi; kalan aylar icin veri uydurulmadi.
Halkbank Paraf kredi karti ekstresi profili eklendi. Kapali kartin ekstre hareketleri
aktarilip kullanici onayiyla canonical akisa alindi. Kapali kart pasif, kullanilmamis
ve borcsuz mevcut kart aktif olarak kaydedildi; kart limitleri finansal hareketten ayri
hesap ozelliginde tutulur. Halkbank icin hesap, kredi ve kart veri toplama tamamlandi.

## Testler ve Sonuclari
Python 3.12 ile tum testler, Ruff, migration ve import-onay-analiz akisi gecer. Yerel saglik
kontrolu basarili; anonim dis istek uygulamaya ulasmadan Cloudflare Access girisine
yonlenir.
Dashboard masaustu ve 390 px mobil genislikte yatay tasma, konsol hatasi ve veri
degistiren form bulunmadan kontrol edildi. Banka aktarimi tekrarlandiginda yeni ham
kayit uretilmedigi dogrulandi.
Toplu onay sonrasi eski kesim noktasinda pozitif bekleyen aday kalmadigi; yeni Black
kart ekstrelerinin ayri bekleyen grup olarak gorundugu dogrulandi.
Black kart grubu onaylandiktan sonra pozitif finansal aday sayisinin sifira indigi;
kredi PDF'sindeki odeme planinin eksiksiz ve tekrar aktarimsiz kaydedildigi dogrulandi.
Halkbank hesap hareketleri ile kapali kart ekstreleri kullanici onayiyla canonical
akisa alindi; farkli kaynaklardaki eslesen hareketler birlestirildi ve pozitif bekleyen
aday sayisinin sifir oldugu dogrulandi.
Halkbank kart parser'i dahil 49 test, Ruff ve migration head kontrolu basarili oldu.
Dashboard kategori listeleri ilk bes satirda kapanan ve istege bagli acilan gorunume
gecirildi. Banka hesaplari ile kredi kartlari ayri sekmelerde; aktiflik, limit ve
onayli giris/cikis ozetleriyle gosterilir. Kapali ama taksiti suren kart ayri durum
etiketi tasir. Mobil ve masaustu gorunumde yatay tasma olmadigi dogrulandi.
Kart hesap ozeti dahil 50 test, Ruff ve JavaScript soz dizimi kontrolu basarili oldu.
Gelir politikasi kullanici beyanina gore duzeltildi: yalniz maas ve prim gelir, harcama
iadeleri `IADE` olarak net giderden dusulur, diger tanimsiz hesap girisleri transferdir.
Kira alt dize eslesmesi kaldirildi; yalniz tam `kira` kelimesi gider kategorisine girer.
Mevcut canonical islemler yedek sonrasinda yeni kurallarla yeniden siniflandirildi;
gelir kategorisinde yalniz maas kaldi, bekleyen aday sayisi sifirdir.
Yedi aylik bordro ile ucret artisi ve prim/ozel odul bildirimi ayri yapilandirilmis
modellere aktarildi. Bordro kazanc-kesinti-net denklemleri dogrulandi; dosya hash'i
tekrar aktarimi engeller. Belgeler banka maas hareketini veya bordroda yer alan ozel
odulu ikinci kez gelir yapmaz. Belirsiz banka-bordro eslesmeleri zorlanmadi.
Yeni yapay zeka ve gelistiriciler icin `veriler/gelenler/README.md` ana gelen veri rehberi
olarak eklendi. Kaynak yonlendirme, onay kesim noktasi, finansal anlam, gizlilik, kod
haritasi, dogrulama ve sonraki isler tek dokumanda toplandi.

## Bilinen Riskler / Blokerler
GitHub Actions run 31749002394 kodu calistirmadan hesap odeme/harcama limiti nedeniyle
durdu. Ayni zincir Python 3.12.14 ile yerelde gecti. FastAPI test istemcisinde upstream
deprecation uyarisi vardir; islevsel bloker degildir. Otomatik GitHub Actions
tetikleyicileri simdilik devre disidir; workflow yalniz manuel calistirilabilir.

## Sonraki Gorev
Dashboard gelir detayina bordro donemleri, net/brut ve kesinti ozetini ekle. Kategori
detayinda ilgili islemleri listeleyen salt-okunur inceleme katmanini ekle;
`Diger gider` grubundaki aciklamalari kontrollu yeni kurallarla azalt. Dashboard'a kredi
borcu ve gelecek taksit ozetini ekle. Planlanan taksitleri gercek banka odemeleri geldikce
kapat. Yeni banka belgesi gelirse acik bir onay kesim noktasi kullan.

## Son Commit
Bordro ve ucret bildirimlerini yapilandir.
