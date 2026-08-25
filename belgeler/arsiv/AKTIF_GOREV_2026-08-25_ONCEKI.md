# Aktif Gorev

## Durum
DEVAM EDIYOR

## Hedef
Onaylanan mimari denetim planini sirali kabul kapilariyla uygulamak. P0 baseline,
veri guvenligi ve karar kilidi tamamlanarak P1 zorunlu CI/yoneisim asamasina gecildi.
Cloud veritabani hazirliginda PostgreSQL saglayici, sema standardi, hedef veri modeli
ve sifir finans farkli gecis kapilari PG0 seviyesinde tanimlandi.

PG2 kimlik dilimi icin Etkinlik Yonetim tablo disiplini referans alinarak yeni karar
kilidi olusturuldu. Ayri `aktor` tablosu kullanilmayacak; audit baglari dogrudan
`kullanici` kaydina gidecek. Her tabloda ilk kolon sayisal `id`, tasinabilir dis kimlik
olarak audit blogundan hemen once degismez `uuid` olacak. `aktif_mi`, `silindi_mi` ve
`durum` alanlari her tabloya mekanik eklenmeyecek; tabloya ozel yasam dongusu ile
secilerek kullanilacak. Uygulama sirasi ve ilk tablo sozlesmeleri
`belgeler/POSTGRESQL_KIMLIK_YETKI_VE_DENETIM_TASARIM_PLANI.md` dosyasindadir.
Tum personel, bordro, banka, hesap, kart, kredi, taksit, ekstre, hareket, belge,
mutabakat ve snapshot tablolari icin ust domain haritasi
`belgeler/POSTGRESQL_NIHAI_TABLO_TASARIM_PLANI.md` dosyasinda kilitlenmistir. Kredi,
kredi karti ve banka hesabi ayri tablolardir; kredi/kart taksiti ile gercek odeme
ayri tablolarda kanitli baglarla izlenir.

## Kapsam
Local profil korunurken cloud profile gecis icin olcum, yedek/restore, ADR, CI,
reproducible runtime, mimari portlar, veri butunlugu, asenkron belge isleme,
moduler frontend, guvenlik, staging ve kontrollu cutover kapilari.

## Kapsam Disi
Ilk harici kullaniciya kadar multi-tenant, public SaaS, LLM ve banka API entegrasyonlari.

## Kabul Kriterleri
Her asama kendi kabul kriterleri, geri donus plani, testleri ve veri guvenligi
dogrulamasiyla tamamlanir. P0-P8 bitmeden gercek veri cloud'a tasinmaz; aciklanamayan
finans farkinda cutover yapilmaz.

## Yapilanlar
PostgreSQL cloud hedefi mevcut FastAPI ve senkron SQLAlchemy mimarisi uzerinden ayrintili
incelendi. Cloudflare D1'in PostgreSQL olmadigi, Hyperdrive'in dis veritabani icin
baglanti katmani oldugu ve ilk fazda Python Container'a ek gateway getirmemesi gerektigi
kararlastirildi. Neon AWS Frankfurt, Cloudflare Container'dan TLS ve psycopg 3 ile
dogrudan baglanilacak ilk saglayici olarak ADR-0016'da kaydedildi; gercek cloud kaynagi
ve veri henuz olusturulmadi.
`POSTGRESQL_SEMA_ANAYASASI.md` ile tablo/kolon sirasi, BIGINT identity, foreign key,
NUMERIC, TIMESTAMPTZ/DATE, JSONB, kullanici tabanli audit, PII, constraint, indeks ve
migration kurallari sabitlendi. `POSTGRESQL_HEDEF_VERI_MODELI.md` kisi, kullanici,
personel, istihdam, isveren/kurum, bordro, bordro kalemi, ucret sozlesmesi, yan hak,
finansal urun, kaynak isleme ve borc snapshot sinirlarini tanimladi. Bordro banka maas
gelirinden ayri kanit olarak kalir ve canonical hareketle mutabakat bagi kurar.
`POSTGRESQL_GECIS_VE_DOGRULAMA_PLANI.md` PG0-PG9 kapilarini, cift SQLite/PostgreSQL test
profilini, tekrar calistirilabilir ETL'yi, bordro/finansal urun backfill'ini, finansal
invariant matrisini, restore tatbikatini, cutover ve rollback yolunu belirledi.
Mevcut banka hesap/kart/kredi parser'lari ve analiz katmani kolon seviyesinde yeniden
denetlendi. `POSTGRESQL_FINANSAL_DOMAIN_SOZLUGU.md` kurum, sube, urun sahipligi, maskeli
referans, banka hesabi, ek hesap, kart hesabi, fiziksel/sanal kart, hesap/kart ekstresi,
ekstre satiri, kart/kredi taksiti, karsi taraf, canonical islem bileseni, bakiye, kart
durumu ve borc snapshot tablolarini tanimladi. Kart hesabi ile kart, ekstre satiri ile
canonical hareket, bakiye/borc ile gelir-gider birbirinden ayrildi. Mevcut gecis
hesaplarinin hedefte kanitli karsi taraf ve karsi banka hesabina donusumu belirlendi.
Finansal domain belge genisletmesi sonrasi 82 test, Ruff, format, mypy, Alembic
head/current, Markdown kod citi ve diff kontrolleri basarili oldu.
PG1 baglanti uyumlulugu uygulandi. Psycopg 3, local/cloud veritabani profil dogrulamasi,
PostgreSQL icin sinirli pool, baglanti ve sorgu timeout'u; SQLite'a ozel Alembic batch
secimi eklendi. Gecici PostgreSQL 17 Docker veritabaninda SQLAlchemy bos sema kurulumu,
NUMERIC/timezone tipleri ve Alembic upgrade-downgrade-upgrade zinciri dogrulandi.
SQLite ve gercek PostgreSQL testleri birlikte 90 testle gecti; gecici test container'i
kaldirildi. Ayrintilar `POSTGRESQL_PG1_UYUMLULUK.md` dosyasindadir. Gercek finans verisi
ve cloud veritabani olusturulmadi.
D1 kimlik cekirdegi son karara gore duzeltildi. Ayri `aktor` ve `public_id` yoktur;
`kisi`, `kullanici`, IdP bagi, temporal rol/yetki ve append-only denetim olaylari
dogrudan `kullanici` kimligine baglidir. Uc credentialless teknik kullanici iki asamali
bootstrap ile olusturulur. Yeni kayit UUIDv4, legacy backfill UUIDv5 kullanir; UUID
degisikligi ve denetim olayi UPDATE/DELETE islemleri DB tetikleyicisiyle engellenir.
D2 kisi borcu dilimi eklendi. Borc iliskisi, kullandirim, odeme ve tarihli TL degerleme
ayridir. TRY, USD, EUR ile gram/ceyrek/yarim/tam altin birimleri katalogda bulunur.
Ana borc miktari kendi biriminde korunur; kur veya altin fiyati yalniz kaynak ve zaman
damgali degerlemedir. Gercek kisi borcu verisi henuz eklenmemistir. SQLite ve gecici
PostgreSQL 17 migration zincirleri gecer; cloud'a veri tasinmamistir.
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

Yerel PostgreSQL uygulama runtime prova kapisi tamamlandi. `scripts/postgres_local.py serve
--app-port` gercek FastAPI uygulamasini `postgres_pilot` profilinde yalniz
`AKILLI_KASA_APP_DB_URL` uygulama rolu baglantisiyla baslatir; migration/admin URL
runtime surecine hic verilmez. Izole contract-test PostgreSQL veritabaninda
`akilli_kasa_app` current_user dogrulandi. Gercek uvicorn sureci uzerinden uygulamanin
20 okuma ve 11 yazma route'u sentetik verilerle basariyla calisti; saglik kontrolu de
ayrica 200 dondu. Yazma kapsami katalog, hesap, plan, canonical islem, belge kabul ve
dizin tarama, tekil/toplu aday onayi ile mutabakat onay/red akisini icerir. Canli yerel
`127.0.0.1:8000` sunucusunda saglik ve dashboard 200 dondu; `pg_stat_activity` uygulama
baglantisinin `akilli_kasa_app` rolunu kullandigini dogruladi. `aylik_ozet` ve
`plan_durumu` servisleri SQLite'a ozel `strftime` yerine
motor-bagimsiz `extract(year/month, ...)` kullanacak sekilde guncellendi. SQLite geri
donus kaynagi olarak korunur. Normalize hedef okuma/yazma, belge kanit zinciri, aday
onayi, mutabakat karari ve plan aktarim kapilari kapatildiktan sonra kalici yerel
runtime PostgreSQL'e alinmistir. Ayrinti
`belgeler/POSTGRESQL_GECIS_ANA_TAKIP_PLANI.md` ilerleme gunlugundedir.

Yerel PostgreSQL app rolu genel tablo DML yetkisinden cikarildi. Yalniz API route'larinin
gercekte yazdigi 16 tabloya INSERT, kaynak dosya/isleme yasam dongusu icin iki tabloya
UPDATE ve bunlarin kimlik dizilerine erisim verilir; DELETE yetkisi yoktur. Kisi,
kullanici, rol ve yetki kataloglarina yazma metadata kontratiyla reddedilir. Contract
fixture kurulumu izole test yonetici baglantisina tasindi; gercek uvicorn test cocugu
yalniz app URL'sini alir. Daraltilmis yetkiler canli yerel veritabanina uygulandi ve
tum API duman testi yeniden gecti.

PostgreSQL salt-okunur runtime dilimi genisletildi. Finansal urun katalogu, bordrolar,
guncel borc, hesap ozeti ve banka/kart/kredi detaylari normalize hedef tablolardan
okunur. Urun aciklamalari hedef ETL'ye dahil edildi. Yan hak cuzdan ve hareketleri
idempotent pilot aktarimiyla canonical islem UUID'lerine baglandi. Yillik ve aylik
hesap/banka gorunumleri ile tum dashboard payload'i SQLite/PostgreSQL golge okumada
esittir. Kalici yerel runtime PostgreSQL'dir; SQLite geri donus kaynagidir.

Bu dilimin kalite kapisi 19 Agustos 2026 tarihinde 158 basarili, 4 kosullu atlanan
test ve `%80,22` kapsam ile gecti. Ruff bicim/lint, mypy, PostgreSQL migration
upgrade/downgrade, migration/app/readonly rol kontrati ve gercek pilot golge okuma
provalari basarilidir.

PostgreSQL mutasyonlarinin ilk dilimi basladi. Pilot runtime icin bordro sahibinin kisi
kaydina bagli, IdP'siz ve yalniz yerelde kullanilan `local-owner` insan aktoru
idempotent ve denetimli bicimde olusturuldu. Kategori ve isyeri kataloglarinin GET/POST
akislari artik PostgreSQL'de `kategori_tanimi` ve `karsi_taraf` hedeflerine, UUID ve
olusturan kullanici bilgisiyle yazar. Gercek app rolu duman testi gecmistir. Plan-kategori
FK'si `e2f4a6b8c901` migration'i ile ayri `kategori_tanimi_id` alanina tasindi; legacy
`kategori_id` ile normalize kimlik birbirine karistirilmadi. PostgreSQL plan GET/POST
akisi normalize kategori, `local-owner`, UUID ve versiyon bilgisiyle calisir. Ayni
donem/kategori/ad tekrari hem servis hem veritabani seviyesinde engellenir. SQLite ile
PostgreSQL sifreli/custom yedeklerden sonra ayni head'e alinmis, on domain pilot verify
kosusu sifir finans farki ve sifir yetim foreign key ile gecmistir. Hesap ve canonical
islem mutasyon dilimi de uygulama katmaninda tamamlandi:
PostgreSQL `/hesaplar` akisi banka kurumu, ortak finansal urun, banka hesabi alt turu
ve insan sahipligini tek transaction'da yazar; `/islemler` akisi canonical baslik ile
iki ayagi varlik, borc, gelir/gider etkisi veya harici taraf semantigiyle yazar. Legacy
sayisal hesap kimligi normalize urun kimligiymis gibi kullanilmaz. Temiz PostgreSQL
contract veritabaninda gercek `akilli_kasa_app` rolu ile hesap -> hareket POST/GET
duman testi gecmistir. Belge kabul/onay mutasyonlari normalize kaynak isleme, ham
kayit, canonical islem, iki ayak, kategori ve karsi taraf baglariyla hedefe alinmistir.

## Testler ve Sonuclari
FINANSAL_URUN dilimi `2ad38a7b42e4` migration'i ile tamamlandi. Ortak urun kimligi,
temporal sahiplik ve maskeli referans semasi SQLite ile PostgreSQL 17'de gecti. Gercek
10 urun Git disi eslemeyle atomik ve idempotent aktarildi; uc eski placeholder ile
gecis hesaplari disarida,
yetim FK ve tam referans sizintisi sifir, canonical hareket farki sifir ve API golge
okumasi esittir. Custom dump ayri PostgreSQL veritabanina geri yuklenip ayni verify
tekrar calistirildi. Alt tip ayrintilari uydurulmadi ve `BANKA_KART`/`KREDI` dilimleri
icin acik `BEKLIYOR` durumunda birakildi. Cloud'a veri cikmadi; SQLite tek uygulama
yazma otoritesidir.

BANKA_KART cekirdek dilimi `c1a0b95abf10` migration'i ile tamamlandi. Uc gercek banka
hesabi, bes kart hesabi ve fiziksel kart, bes tarihli kart limit goruntusu ile bir ek
hesap ve kaynakli borc goruntusu PostgreSQL pilotuna atomik/idempotent aktarildi. Uc
eski placeholder hesap kapsamin disinda kaldi. Yetim FK ve canonical hareket farki
sifir, salt-okunur golge katalog bire bir, ikinci kosu sifir yeni satirdir. Custom dump
ayri PostgreSQL veritabanina yuklenip verify tekrar gecti. Ekstre ve kart taksiti
yansimasi hedef kaynak dosya/kayit UUID'lerine bagimli oldugundan `KAYNAK_ISLEM`
diliminde birlikte kurulacak; gecici legacy ID bagi uretilmedi.

KREDI cekirdek dilimi `c1a3b9963d25` migration'i ile tamamlandi. Iki gercek kredi,
iki kaynak kanitli ve versiyonlu plan, 35 taksit, kanitli toplama etkisine sahip 94
taksit bileseni ve dort append-only durum goruntusu PostgreSQL pilotuna atomik ve
idempotent aktarildi. Yetim FK ve canonical hareket farki sifir, golge katalog bire
bir, tekrar kosusu sifir yeni satirdir. Custom dump ayri PostgreSQL veritabanina
yuklenip verify tekrar gecti. Kredi odeme olaylari ve taksit dagitimlari hedef kaynak
kaydi ile canonical hareket kimligine bagimli oldugundan `KAYNAK_ISLEM` diliminde
kurulacak.

KAYNAK_ISLEM dilimi `5c7eb54a7b7c` migration'i ile tamamlandi. Kaynak dosya, parser
kosusu ve ham satir kimlikleri; canonical islem, kaynak bagi ve iki ayakli hareket;
banka/kart ekstresi, kanitli kart taksiti yansimasi, kart hesabi odemesi ve bordro
odeme eslesmesi hedef PostgreSQL'e atomik ve idempotent aktarildi. Gercek aktarimda
1.695 ham kayit, 1.335 islem, 1.635 kaynak bagi ve 2.670 ayak mutabik; yetim FK sifir,
ikinci kosu sifir yeni satirdir. Custom dump/restore verify gecti. Kanitsiz gelecek
taksit veya kredi odeme dagitimi uretilmedi. Siradaki aktif dilim
`KATEGORI_MUTABAKAT`tir.

KATEGORI_MUTABAKAT dilimi `74aa0d36cdaa` migration'i ile tamamlandi. Yetmis dort
kategori ile 1.335 canonical hareketin tek gecerli atamasi PostgreSQL pilotuna
atomik/idempotent tasindi; 43 mevcut metin kurali versiyonlu katalog oldu. Sekiz
odenmis kredi taksidinden banka+tarih+tutar kanitiyla tekillestirilen besi odeme
olayi/dagitimi olarak kuruldu; uc taksit kanitsiz tahsis edilmeden `KANIT_BEKLIYOR`
kuyrugunda korundu. Iki DB kontrati, hata enjeksiyonu, sifir-yazimli ikinci kosu ve
PostgreSQL dump/restore dogrulamasi basarili oldu. Siradaki aktif dilim
`RAPOR_SNAPSHOT`tir.

RAPOR_SNAPSHOT dilimi `b560477d4835` migration'i ile tamamlandi. Canonical hareket,
aylik nakit, kategori ve guncel borc icin bes salt-okunur view; append-only
`hesap_bakiye_goruntusu` ve borc snapshot tablolari kuruldu. Dord aktif borc kalemi
tek kesitte bir kez sayildi, uc kaynak dosyaya baglandi. Finans, ay, kategori ve borc
raporlari SQLite/PostgreSQL golge okumada bire bir; ikinci aktarim sifir yeni satir,
yetim FK sifirdir. Kaynakta yapilandirilmis hesap bakiyesi olmadigi icin kanitsiz
bakiye satiri uretilmedi. Yerel domain dilimleri tamamlandi; aktif is yerel
guvenlik/operasyon kabul kapilari ve `CLOUD_PROVA` on kosullaridir.

Yerel guvenlik ve operasyon kapilari `d8a4f6c2b913` head'i ile tamamlandi. Cloudflare Access
JWT imzasi, issuer, audience ve zaman claim'leriyle dogrulanir; e-posta yetki anahtari
degildir. Tum API endpoint'leri varsayilan deny yetki matrisine baglidir. IdP rebind
tarihcesi, etkin subject tekilligi, temporal rol/yetki cakisma ve fiziksel silme
korumalari iki DB'de testlidir. Audit ozet allowlist'i, log redaction'i, PII/saklama
matrisi, RPO/RTO/PITR ve cutover/forward-fix runbook'u tamamlandi. Yerel PostgreSQL
pilotunda migration/app/readonly rol ayrimi dogrulandi; dokuz domain pilotu yeni head'de
yeniden gecti. Kaynak SQLite sifreli yedeklenip temiz hedefe restore edildikten sonra
head'e alindi. Gercek Neon/R2/Container kaynagi, yinelenen maliyet ve gercek veri
yukleme henuz yapilmadi; bunlar acik harici onay kapisidir.
Final PostgreSQL custom dump ayri restore veritabanina yuklendi; dokuz domain verify
komutu restore kopyasinda da gecti. Cloud sahip kimligi baglama araci sentetik veride
ilk kosuda kullanici/Access bagi/rol/audit, ikinci kosuda sifir yeni satir uretti.
Nihai yerel kalite kapisinda 143 test toplandi; 141 gecti, iki cloud-opsiyonel test
atlandi, coverage %81,51; Ruff, format, strict mypy ve dependency audit temizdir.

P0 temiz Python 3.12.14 ortaminda baslatildi. Baslangic commitinde 78 test gecti,
satir coverage %83,27 ve test duvar suresi yaklasik 2,1 saniye olarak olculdu.
SQLite integrity ve Alembic head/current dogrulamalari basarili oldu. Gercek satir
sayilari, kaynak manifesti, SHA-256 ozetleri ve finans invariantlari yalniz Git disindaki
yerel baseline dosyasina yazildi. AES-256 ile sifreli tam yedek alindi; parola macOS
Keychain'de repository disinda tutuldu. Yedek temiz dizine acildi, manifestteki tum
dosya hash'leri ve restore SQLite butunlugu dogrulandi. Cloud hedefi, kalici veri ve
asenkron belge isleme kararlari ADR-0013/0014/0015 ile kilitlendi.
P1'de Python ve Ruff hedefi 3.12.14 olarak esitlendi, `uv.lock` eklendi ve yerel `.venv`
Python 3.12 ile yeniden kuruldu. Backend CI push/PR tetigi; Ruff, strict baslangic mypy,
80 alt sinirli coverage, 80 test ve sifirdan migration kontroluyle tanimlandi. Haftalik
CodeQL ve dependency audit, Dependabot, CODEOWNERS, guvenlik politikasi ve PR kontrol
listesi eklendi. Audit'in buldugu test araci acigi guvenli surume yukseltildi; son yerel
dependency taramasinda bilinen acik kalmadi. Mypy P1 kapisi config, DB ve operasyon
scriptlerinde strict baslar; P3 router/schema ayriminda kapsami genisletilir.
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
Panel butunlugu ve hareket defteri degisikligi dahil 55 test, Ruff ve JavaScript soz
dizimi kontrolu basarili oldu. Masaustunde iki ana panel satirinin esit yuksekligi,
hesap listesindeki ic gecis hesaplarinin gizlendigi ve transferin iki yonlu gosterildigi
canli Dashboard uzerinde dogrulandi.
2026 taban filtresi ve banka dosyasi gruplamasi dahil 56 test basarili oldu. Canli veride
iki banka grubunun hesap, kart ve kredi sahipligi dogrulandi; masaustu ve 390 px mobil
gorunumde yatay tasma yoktur.
Halkbank XLSX hesap/kredi parser'lari ve hesap yonlendirmesi dahil 59 test basarili oldu.
Paket tekrar aktariminda yeni dosya, hareket veya kredi plani olusmadigi; bekleyen pozitif
kayit kalmadigi ve iki Halkbank vadesiz hesabinin ayri tutuldugu dogrulandi.
MetropolCard isveren yan hak cüzdani olarak eklendi. PDF'deki Mart 2026 sonrasi yukleme
ve satislar canonical gelir/giderden ayri tutulur. Guclu eslesen mevcut kisisel giderler
rapor disina alinip yan hak hareketine baglandi; belirsiz kayitlara dokunulmadi. Mart
oncesi ve belgede bulunmayan Mart yuklemesi tahmin edilmedi. Dashboard'da bakiye,
yukleme, kullanim ve eslesen kayit sayisi ayri `Yan haklar` kartinda gosterilir.
Yan hak modeli dahil 60 test, Ruff, migration ve JavaScript kontrolu basarili oldu.
Rapor yili secimi banka/kart bolumunden ust cubuga tasindi ve tum Dashboard icin ortak
filtre yapildi. Toplamlar, aylik seri, kategoriler, son hareketler, hesap/kart ozetleri,
banka dosyalari, bekleyen adaylar ve yan hak hareketleri ayni yil araligini kullanir.
Global yil filtresi dahil 61 test, Ruff, migration ve JavaScript kontrolu basarili oldu.
Is Bankasi tam kaynak paketi yeniden denetlendi. Eski `.xls` vadesiz hesap dis aktarimi
ve donem ici kart hareketi PDF profilleri eklendi; uc kart ayri referanslarla korunup
mevcut canonical kayitlara kaynak kaniti olarak baglandi. Gercekten eksik hareketler
olusturuldu, ikinci aktarim yeni dosya veya hareket uretmedi. Pozitif bekleyen kaynak ve
kaynaksiz canonical islem sayisi sifirdir. Paket ile veritabani yedegi Git disindadir.
Kategoriler ve son hareketler ilk bes satirda kapanir; `Tumunu gor` acildiginda panel
boyu uzamaz, liste kendi icinde dikey kayar. Gecici `Banka dosyalari` bolumu ana ekrandan
kaldirildi; banka ve belge detayi daha anlamli ayri deneyimde yeniden tasarlanacaktir.
Yeni Is Bankasi parser profilleri dahil 63 test, Ruff, migration ve JavaScript kontrolu
basarili oldu.
Yillik nakit farkinin borc gibi algilanmasina neden olan `Net pozisyon` etiketi
duzeltildi. Kaynak dosyaya zorunlu bagli `BorcKalemi` modeli eklendi; guncel Is Bankasi
kart/kredi ile Halkbank ek hesap/kredi bilesenleri dort kalem halinde, tekrar sayilmadan
toplanir. Dashboard KPI'si artik kaynakli guncel toplam borcu gosterir; yillik gider,
kart harcama hacmi ve gelecek taksitler borca eklenmez. Veritabani degisikligi oncesi
yerel yedek alindi ve kaynak ekran goruntuleri Git disinda saklandi.
Kaynakli borc ozeti dahil 64 test, Ruff, migration ve JavaScript kontrolu basarili oldu.
Toplam Borc ana vurgu kartina, secili yil Gelir - Gider Farki dortlu ozet alanina
tasindi. Ozet kartlari salt-okunur detay kabuguna baglandi. Gider payi halka dilimleri,
lejantlari ve kategori satirlari klavye erisimli modal ayrintisi acar; modal kategori
toplami, oran, islem sayisi ve en guncel hareketleri filtreli analiz API'sinden getirir.
`Tumunu Gor` kontrolleri uzun Dashboard listesi yerine ilgili Hareketler veya
Kategoriler gorunumune gider. Basliklar ortak Turkce baslik duzenine yaklastirildi.
Yeni ekranlasma, modal ve siniflandirma plani
`belgeler/PANEL_3_PARCA_UYGULAMA_PLANI.md` dosyasina kaydedildi. Diger Gider altindaki
kayitlarin ilk mutasyonsuz denetiminde transfer/odeme ve finansman adaylari ayrildi;
kalan kayitlar isyeri ve banka/kart aciklama oruntusu denetimine alindi. Henuz kanitsiz
kategori degisikligi yapilmadi.
Filtreli hareket API'si dahil 65 test, Ruff ve JavaScript kontrolu basarili oldu.
Canli panelde kategori modali ile Toplam Gelir detay gecisi; masaustunde konsol hatasi
olmadan, 390 px mobilde yatay tasma olmadan dogrulandi.
Ana sekmeler ilk ekrana eklendi; Genel Bakis varsayilan acilir. Hareketler,
Kategoriler, Borclar, Hesaplar ve Kartlar ile Bordrolar ekranlari ortak filtre, ozet ve
detay sirasina gecirildi. Hareketlerde yil, tur, hesap/kart ve metin aramasi; diger
ekranlarda yil ve alana uygun arama filtresi calisir. Hesap ve kart kartlari kendi
detay baglamina tiklanabilir hale geldi.
Diger Gider altindaki tum rapor kayitlari yedek sonrasinda yeniden siniflandirildi.
Kart ekstrelerindeki isyeri kaliplari yeme-icme, market, ulasim, dijital abonelik,
alisveris, sigorta ve diger acik kategorilere dagitildi. Kart odemesi, dahili transfer,
nakit cekim, kredi anapara odemesi ve yatirim hareketleri giderden ayrildi; puan/bilgi
kayitlari rapor disina alindi. Diger Gider grubunda kayit kalmadi.
Ortak sekme ve bordro ozetleri dahil 69 test, Ruff ve JavaScript kontrolu basarili oldu.
Canli masaustu panelde tum sekmeler, hareket filtreleri, hesap ve bordro listeleri;
390 px mobilde yatay tasma ve konsol hatasi olmadan dogrulandi.
Ayri Kategoriler sekmesi kaldirildi. Dashboard kategori listesi ve kategori modali
artik ortak Hareketler ekranini secili hareket turu ve kategori filtresiyle acar.
Hareketler filtresine kategori secimi eklendi. Toplam Borc kartindaki banka/kaynak
aciklamasi ile alt denge cizgisi arasindaki bosluk artirildi.
Degisiklikler 68 test, Ruff, JavaScript soz dizimi ve diff kontrolunden gecti. Canli
panelde kategori seciminin Hareketler sekmesini dogru tur/kategoriyle actigi, ayri
Kategoriler sekmesi kalmadigi, borc aciklamasi ile cizgi arasinda 20 px bosluk oldugu
ve masaustunde yatay tasma bulunmadigi dogrulandi.
Dis transferlerde canonical kaynak hesap bagi korunurken genel gecis hesabi etiketi
aciklamadaki dogrulanabilir banka adiyla zenginlestirildi. Yapı Kredi bilgisi tasiyan
Halkbank cikisi artik `Halkbank vadesiz hesap •••• 0964 -> Yapı Kredi` olarak gorunur;
`Kaynak hesap belirtilmemis` genel etiketi kaldirildi. 69 test, Ruff, format ve canli
API dogrulamasi basarili oldu.
OSB paneli tasarim referansi olarak incelendi. Ust basliktaki Rapor Yili kontrolu
kaldirildi; sekmelerin altina tum ekranlarda gorunen yil/ay Donem filtresi eklendi.
Varsayilan `2026 / Tum Yil`dir, ay secimi dashboard, hareketler, kategoriler,
hesap/kart ozetleri, banka ozetleri, yan haklar ve bordrolari ayni anda filtreler.
Ozet kartlarindaki dekoratif oklar kaldirildi. Detay ekran basliklari 22 px kompakt
bilesene tasindi ve gereksiz geri oku kaldirildi. Hareket satirlarina ortak kategori
rozeti, daha dengeli ikon kutusu, hover yuzeyi ve tabular tutar hiyerarsisi eklendi.
Iade denetiminde 150.720,44 TL'nin 95.427,81 TL'lik dort `HESAPTAN AKTARIM` kaydinin
yanlislikla iade sayildigi bulundu. Yerel yedek alindiktan sonra bu kayitlar Is Bankasi
vadesiz hesap -> 8518 kart odemesi transferine cevrildi. Belgece acik iade/alacak
hareketleri korunarak iade toplami 55.292,63 TL'ye indi. Gelecek aktarimlarda ayni
aciklama kalibi otomatik olarak transfer olur. 70 test, Ruff, format, JavaScript ve
canli yil/ay filtre dogrulamasi basarili oldu.
Mobil panelde donem ozet hapi kaldirildi ve yapiskan filtre/sekme cakismasi giderildi.
Ozet kartlara ortak cizgi ikonlari eklendi. Borclar ile hesap/kart ekrani `Finansal
Urunler` altinda birlestirildi; banka -> urun hiyerarsisinde hesap, kart ve kredi
hareketleri ile guncel borc birlikte gosterilir. Kart urun adlari kaynak ekranlara gore
Maximum Premier, Maximiles Black, Paraf Troy Discover ve Parafly Platinum olarak
duzeltildi. Bordro parser'i kazanc, yan hak, matrah/yasal kesinti ve ek kesinti gruplarini
saklayacak sekilde genisletildi; mevcut yedi bordro yeniden yapilandirildi. Metropol
cuzdani bordro/yan hak baglamina tasindi ve finans toplamlarindan ayri tutuldu.
70 test, Ruff, format, JavaScript, SQLite butunluk ve canli 390 px mobil kontrolleri
basarili oldu; Genel Bakis, Hareketler, Finansal Urunler ve Bordrolar ekranlarinda yatay
tasma veya tarayici konsol hatasi bulunmadi.
Nihai ekran denetimi `belgeler/PANEL_NIHAI_DENEYIM_PLANI.md` dosyasina kaydedildi.
Mobil sekmeler yatay kayan satirdan dort esit sutunlu gezinmeye, aylik grafik sutunlari
320 px'e kadar daralabilen yapıya gecirildi. Ozet kartlarinda ikon ve ad tek baslikta
birleserek tekrar eden nokta isaretleri kaldirildi. Finansal Urunler banka bazli acilir
gruplara donusturuldu; hesapta net hareket, kartta donem farki, kredide kalan borc ana
sonuc olarak sunulur. Bordrolar ay bazli ozet liste ve tum kalemleri gosteren detay
modalina ayrildi; teknik kaynak metinleri ile ayri Metropol/yemek cuzdan karti kaldirildi.
Bordro detayi calisma gunleri ve daha genis yasal kesinti/matrah alanlariyla tamamlandi.
74 test, Ruff, format, JavaScript ve 320 px canli dort ekran regresyonu basarili oldu;
belge ve ana gezinmede yatay kayma bulunmadi.
Hareketler, Finansal Urunler ve Bordrolar ekranlari Genel Bakis ile ayni anlamsal ikon
diline getirildi. Ozet kartlari gelir, gider, banka, urun ve bordro anlamina uygun
cizgi ikonlari ile renklendirildi; hesap, kart ve kredi urunleri ayri renk aileleriyle,
bordro kazanc, kesinti ve yan haklari kendi simgeleriyle gosterilir. Canli 639 px mobil
gorunumde her detay ekraninda ikonlarin olustugu ve yatay tasma bulunmadigi dogrulandi.
Tum mevcut ve yeni ekranlar icin `belgeler/PANEL_ARAYUZ_STANDARDI.md` arayuz sozlesmesi
olusturuldu ve nihai mimariye baglandi. Ekran omurgasi baglam, donem, tanim, ozet,
filtre, detay ve alt bilgi olarak sabitlendi. Ikincil eylemler 40 px tek satir standardina,
modallar mobil dahil ekran merkezine, filtre ve detay arasi bosluk 16 px'e getirildi.
Mobil kategori satirinda ad ve tutar birlikte gorunur; grafik cubugu dar ekranda gizlenir.
Tum ekranlara ortalanmis `© 2026 Mehmet Karacan` alt bilgisi eklendi. Canli 639 px
kontrolde modal merkez farki sifir ve yatay tasma sifir olarak dogrulandi.
OSB referansindaki sistem tercihi, elle degistirme ve cihazda hatirlama davranisi panelin
ortak tema standardina uyarlandi. Acik temanin finansal anlam renkleri korunurken koyu
tema saf siyah yerine lacivert sayfa ve kart yuzeyleri kullanir. Ust cubuktaki gunes/ay
dugmesi erisilebilir etiketini mevcut temaya gore gunceller. Canli 390 px kontrolde dort
ana ekran koyu temada yatay tasma olmadan calisti ve tercih yenileme sonrasinda korundu.
Koyu temada acik paletten kalan mor/altin ikon kutulari, urun durum rozetleri, marka
isareti, bekleyen kayit uyarisi ve halka grafik tabani koyu yuzeylerle eslestirildi.
Canli dort ekran parlaklik taramasinda beyaz kalan kontrol sayisi sifir; 390 px mobilde
yatay tasma sifir ve tarayici uyari/hata kaydi yoktur.
Tema secimi Sistem, Acik ve Koyu olmak uzere uc moda ayrildi. Varsayilan Sistem modu
isletim sistemi tercihini anlik izler; elle secilen Acik/Koyu cihazda saklanir ve yeniden
Sistem secildiginde bu kayit temizlenir. Genel Bakis finansal urun banka ikonlarinin koyu
temada beyaz kalmasi giderildi. Canli panelde uc mod, yenileme sonrasi davranis ve banka
ikon zemini dogrulandi.
Kategori listesindeki kayitlar, Son Hareketler ile ayni liste dilini kullanacak bicimde
ince ayirici cizgilerle ayrildi; ilk satirda gereksiz ust cizgi gosterilmez ve koyu tema
ayirici rengi ortak yuzey standardini izler.
Ana ekranlarin bilgi sirasi ortaklastirildi. Ekran adi/aciklamasi, yil, ay, tek arama
alani ve varsa ekrana ozgu filtreler ayni ust panelde yer alir; bunun ardindan ozetler
ve kayitlar gelir. Donem secimi acik sekme dahil tum panel verisini yeniler; detay
ekranlarindaki yinelenen arama alani kaldirildi.
Mobil form kontrollerinin metin boyutu 16 px tabanina getirildi. Boylece iOS Safari
arama veya filtre alanina odaklanirken sayfayi otomatik buyutmez ve klavye kapandiginda
yaklasmis gorunumde kalma sorunu olusmaz.
Besinci ana sekme olarak Gelenler eklendi. Belge ve/veya aciklama standart multipart
formuyla yerel gelenler alanina yazilir; uzanti, 25 MB boyut, guvenli ad ve SHA-256
tekrar kontrolleri uygulanir. Belge aciklamasi tarama disi metadata, yalniz aciklama
Markdown kaynagidir. Yeni kaynak mevcut parser ile taranir ancak otomatik onaylanmaz.
Ekranda tarama ozeti, giris formu ve donem/arama baglamina uyan son kaynaklar bulunur.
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
Uc parcalik profesyonel panel yol haritasi `belgeler/PANEL_3_PARCA_UYGULAMA_PLANI.md`
dosyasina yazildi. Birinci parca tamamlandi: baslik ve rozetler cumle duzenine getirildi;
aylik nakit ritmi ile gider paylari, kategoriler ile son hareketler esit yukseklikte
yerlestirildi. Gelir ve gider kategorileri tek sekmeli panelde birlestirildi.
Son hareketler canonical kaydi degistirmeyen hesap defteri gorunumune gecirildi. Transfer
kaynak hesapta kirmizi cikis ve hedef hesapta yesil giris olmak uzere iki ayakla gorunur.
Belirsiz kaynaklar sahte banka veya kart olarak sunulmaz; ic `gecis` hesaplari kullanici
hesap listesinden gizlenir ve hareket satirinda anlasilir karsi hesap etiketi kullanilir.
Parca 2'nin banka dosyasi temeli eklendi. Is Bankasi ve Halkbank kurum basligi altinda
vadesiz hesap, kredi karti ve kredi kayitlari birlikte gosterilir. Kartlarda harcama,
odeme/iade, faiz, vergi/komisyon ve donem farki ayridir. Banka toplamlarinda kurum ici
transferler giris/cikisi sisirmez. Tum analiz katmaninda kesin raporlama taban tarihi
01.01.2026 olarak uygulanir; API 2026 oncesi yil secimini reddeder.
Halkbank tam paket yeniden denetlendi. XLSX hesap hareketleri icin iki ayri vadesiz
hesabi koruyan parser eklendi; eski toplu Halkbank hesap baglari kaynak kanitiyla dogru
hesaplara tasindi. Paket hareketlerinin buyuk bolumu mevcut canonical islemlere ek kanit
olarak baglandi, yalniz gercekten eksik olanlar yeni islem oldu. Kredi izleme XLSX'i kalan
odeme planinin tamamini yapilandirdi. Kaynakta birlesik gelen faiz+vergi+fon, faiz diye
uydurulmadan `finansman_maliyeti` alaninda tutulur ve kalan taksitler plan kalemlerine
aktarilir. Paket ve acilmis belgeler yalniz Git disindaki yerel kasadadir.
Uc yeni kart hareketi ekran goruntusu yerel gelenler kasasinda korunup `gorsel_ocr`
ile yeniden tarandi. Toplam 92 ham OCR satiri ve 20 pozitif bekleyen aday olustu;
kullanici onayi verilmedigi icin hicbiri canonical finans hareketine veya rapor
toplamlarina eklenmedi. Parser hatasinda yeni kaynak kaydinin rollback ile sessizce
kaybolmasi giderildi; bundan sonra dosya `HATALI` durumunda ve hassas olmayan hata
turuyle gorunur kalir.
Ana gezinmedeki Genel Bakis, Hareketler, Finansal Urunler, Bordrolar ve Belge Yukle
basliklari masaustunde 13 px'e, mobilde 10 px'e buyutuldu. Dar ekranda etiketler
kesilmek yerine iki satira sarilir ve yatay kayma olusturmaz.
Gelen belgeler icin zorunlu alan kalite kapisi eklendi. Pozitif finansal aday ureten
ancak islem tarihi cikartilamayan kaynaklar `KARANTINA` durumuna alinir; otomatik
taramalarda yeniden islenmez, onayli hareketlere ve finans toplamlarina gecmez.
Genel Bakis karantina sayisini ve Gelenleri Ac eylemini gosterir. Gelenler listesi
eksik tarih sayisini, nedeni ve tarih iceren ekstre ya da daha net goruntu yukleme
yonlendirmesini acik/koyu temada gosterir. Uc yeni kart goruntusu sifreli yedek
sonrasinda yeniden taranarak karantinaya alindi; 20 tarihsiz aday onaysiz kaldi.
Is Bankasi kart hareketi ekran goruntuleri icin tarih sutunu ile hareket satirlarini
birlikte okuyan ozel OCR profili eklendi. Uc kaynak yeniden islendi ve karantinadan
cikarildi; ekrandaki cakisan satirlar ile daha onceki kart ekstresi kanitlari
mutabakatla birlestirildi. Toplam 16 kaynak satiri 14 benzersiz canonical harekete
baglandi, tarihsiz ve baglanmamis kayit kalmadi. Ilk iki goruntude kart numarasi
gorunmedigi icin, ayni hareket zincirindeki kanitli kart hesabi tum gruba aktarildi;
hareketlerin tamami kredi karti hesabinda ve kategorili olarak dogrulandi. Beklemede
ve gerceklesen kaynak durumlari ham kanitta korunur. Gercek veri degisikliginden once
yeni sifreli yerel yedek alindi.
Mobil detay ekraninda ortak 290 px liste yuksekliginin Hareketler kartini gereksiz
kisalttigi giderildi. Detay listesi artik ekran yuksekligine gore 430-620 px arasinda
uzar, kendi icinde kayar ve alt guvenli alan korunurken footer boslugu azalir. 390x844
mobil kontrolde yatay tasma olmadan 523 px liste ve kaydirilabilir kart dogrulandi.
Kisi borcu D2 modeli salt-okunur ozet servisi ve `/analiz/kisi-borclari` API'si ile
uygulamaya baglandi. Asil birim bakiyesi kullandirimlardan onayli anapara odemeleri
dusulerek hesaplanir; en son degerleme bakiyeyle uyusmuyorsa TL karsiligi guncel kabul
edilmez. Kullanici kanitiyla bir acik iliski, bir kullandirim ve bir kismi odeme Git
disindaki yerel kasaya kaydedildi. Kanittaki son degerleme tarihi takvimsel olarak
gecersiz oldugu icin tahmin edilmedi ve kayit `degerleme_gerekli` durumunda birakildi.
Keychain bu kisitli oturumda kullanilamadigindan mutasyon oncesi SQLite cevrimici yedegi
yalniz sahibinin okuyabildigi Git disi yerel dosyada tutuldu; kalici sifreli yedek
politikasi degistirilmedi.

Yerel PostgreSQL uygulama runtime prova kapisi icin tam kalite kapisi 145 test (3 opsiyonel
test atlandi), coverage %81,49; Ruff format/check ve strict mypy ile temiz gecti.
Kategori ve hareket salt-okunur adaptoru PostgreSQL'de normalize rapor view'i,
islem ayaklari, finansal urunler ve ekstre/kart odemesi kanitlarini kullanir. Tum
yil/tur/kategori filtrelerinde hareketlerin UUID, zaman, yon, tutar, aciklama ve
kategori semantigi SQLite ile esittir; PostgreSQL hareketlerinde hesabi belirsiz
sunum satiri kalmamistir.

## Bilinen Riskler / Blokerler
GitHub Actions run 31749002394 kodu calistirmadan hesap odeme/harcama limiti nedeniyle
durdu. Ayni zincir Python 3.12.14 ile yerelde gecti. FastAPI test istemcisinde upstream
deprecation uyarisi vardir; islevsel bloker degildir. Otomatik GitHub Actions
tetikleyicileri P1 ile yeniden acildi ancak run 31964506920 ayni hesap odeme/harcama
engeliyle tek adim calistirmadan durdu. Private repository icin branch protection ve
ruleset API'leri GitHub Pro yukseltmesi istemektedir. Bu iki harici engel giderilmeden
P1 kabul kriterleri tamamlanmis sayilmaz ve rapor geregi P2'ye gecilmez. Gecici yerel
koruma olarak paylasilan pre-push kancasi lock, Ruff, mypy, coverage, test ve migration
kontrollerini zorunlu tutar.
Kullanici talebiyle Backend CI ve Security workflow'lari GitHub'da manuel olarak
devre disi birakildi. API ile kapatilamayan GitHub-yonetimli Dependabot Updates icin
etkin config `.github/dependabot.yml.disabled` adiyla park edildi. Yerel pre-push kapisi
aktif kalir; workflow'lar kullanici istediginde yeniden acilacaktir.

## Sonraki Gorev
PostgreSQL gecisi `belgeler/POSTGRESQL_GECIS_ANA_TAKIP_PLANI.md` durum panosu ve kabul
standardi ile izlenecek. Ilk pilot `KISI_BORCU` dilimi kanitli olarak gecti. Ortak
`KURUM` dilimi, personel ve finansal urunlerin gercek foreign key bagimliligi nedeniyle
one alindi. Kurum/birim sozlugu, ORM, iki DB migration kontrati, gercek legacy kurum
ETL'si, ikinci kosu, UUID/kod/FK mutabakati ve PostgreSQL restore tatbikati tamamlandi;
dilim `GECTI`.
`PERSONEL_BORDRO` dilimi bastan sona tamamlandi ve `GECTI`. Git disi acik kisi/isveren
UUID eslemesi olusturuldu; dokuz yerel kaynak kaniti hash ile bulundu. Dry-run, hata
enjeksiyonlu atomic rollback, ilk gercek aktarim, sifir yeni satirli ikinci aktarim,
UUID/FK/domain mutabakati, bordro liste/detay API golge okuma ve ayri PostgreSQL restore
tatbikati gecti. Bilinmeyen kalem veya yetim bag yoktur; bordro aktarimi canonical gelir,
gider ve islem sayisini degistirmedi. `bordro_odeme_eslesmesi` hedef canonical kimlige
bagimli oldugundan planlandigi gibi `KAYNAK_ISLEM` diliminde kurulacak.
Tum yerel domain ve guvenlik kapilari tamamlandi. Sonraki adim yalniz acik kullanici
onayiyla gercek Neon staging, private EU R2 ve Container kaynaklarini olusturmak;
cloud prova/restore sonrasinda ayri bakim penceresi onayiyla cutover yapmaktir.
Yerel PostgreSQL 17 icin Compose tanimi, kalici pilot ile ayri kontrat test veritabani,
Git disi `.env.postgres.local` secret uretimi ve tek komutlu setup yardimcisi eklendi.
Gercek env dosyasi `0600` izinli ve Git tarafindan yok sayiliyor. SSH tunelinin kullandigi
varsayilan porta dokunulmadan pilot 55433 portuna alindi. Container saglikli, pilot
veritabani `d5e8f3b0c721` Alembic head revision'inda ve PostgreSQL sema/migration kontrat
testleri gecti. SQLite tek yazma otoritesi olarak devam ediyor.
Kisi borcu yerel PostgreSQL pilot ETL'si tamamlandi. Mutasyon oncesi sifreli tam yedek
alinip restore edildi; dry-run kalici kayit birakmadi, hata enjeksiyonu transaction'i
tamamen geri aldi. Ilk aktarim sonrasi ikinci kosu sifir yeni satir uretti. Kaynak/hedef
sayilari, UUID set hash'leri, asil birim bakiyesi, yetim FK sonucu, service ve REST API
cevabi aynidir. PostgreSQL dump ayri test veritabanina restore edilip UUID setleriyle
dogrulandi. `KISI_BORCU` dilimi kanitli olarak `GECTI`; SQLite uygulamanin tek yazma
otoritesi olmaya devam ediyor.
Kurum katalogu icin migration oncesi PostgreSQL custom dump alindi. `kurum` ve
`kurum_birimi` tablolari SQLite/PostgreSQL migration zincirine eklendi; UUID
degismezligi ile ust-alt birimin ayni kuruma ait olma kurali iki motorda dogrulandi.
Pilot sema genisletildi, mevcut kisi borcu UUID ve satir ozetleri degismedi. Henuz
gercek kurum satiri aktarilmamisti. Ardindan kurum ETL dry-run ve hata enjeksiyonu
kalici satir birakmadan gecti; temiz ilk aktarimdan sonraki ikinci kosu sifir yeni satir
uretti. UUID, kod, tur ve yetim FK mutabakati gecti. ETL sonrasi PostgreSQL custom dump
ayri gecici veritabanina restore edilerek ayni UUID/kod kumeleri dogrulandi. Kaynakta
olmayan kurum birimi tahmin edilmedi. SQLite uygulamanin tek yazma otoritesidir.

Personel cekirdek migration'i oncesi Git disi PostgreSQL custom dump alindi.
Migration'dan sonra dort yeni hedef tablo bos, mevcut kurum ve kisi borcu satir/UUID
ozetleri degismemistir. SQLite ve PostgreSQL kontrat testleri gecmistir. Pilot gercek
bordro aktarimi yapilmadi; mevcut iki kisi arasindan bordro sahibini kanitsiz secmemek
icin acik, yerel esleme kabul kapisi olarak tutulur.

Normalize bordro kanit migration'i oncesi ikinci Git disi PostgreSQL custom dump
alindi ve okunabilirligi dogrulandi. `bordro_kaydi`, `bordro_kalemi`,
`bordro_yan_hak`, `ucret_bildirimi_kaniti` ve `ucret_bildirimi_eslesmesi` tablolari
pilot semada gercek kaynaklardan idempotent olarak dolduruldu. Yerel acik esleme ve ETL
manifestleri Git disinda, `0600` izinlidir. Aktarim oncesi ve sonrasi custom dump'lar
alinmis; son dump ayri veritabaninda restore edilip ayni mutabakatla dogrulanmistir.
Legacy bordro tablolari ve SQLite yazma yolu etkilenmemistir.

Personel/bordro ETL ve golge okuma degisiklikleriyle tam kalite kapisi 111 test,
2 beklenen skip, Ruff, format, mypy ve %83,91 coverage ile gecti. Ayrica gercek
PostgreSQL 17 sema/migration kontrat paketi ve pilot verify ayri calistirildi; ikisi de
basarilidir. Git disi final manifestte yetim FK, bilinmeyen kalem ve yeni satir farki
sifirdir.

Ust cubuktaki gorunur Guncel rozeti kaldirildi. Durum ve hata metinleri ekran
okuyucular icin gorunmez canli bolgede korunur.
Gelen belge ve aciklama ekrani ana gezinmede `Belge Yukle` adi ile acikca gorunur.

## Son Commit
Yerel kalici runtime PostgreSQL'e gecirildi. Temiz `akilli_kasa_runtime_pilot` hedefi
11 domain ETL'siyle dolduruldu; ikinci kosu sifir yeni satir, bagimsiz verify sifir
yetim foreign key ve golge okuma esligi verdi. Plan kalemlerinin 36'si tasindi. Kaynak
kanitini bordro, kredi veya kisi borcu ETL'sinin once olusturmasi halinde de kaynak
UUID'si korunur. LaunchAgent yalniz `akilli_kasa_app` rolunu alan
`postgres_local.py serve` yolunu kullanir; migration/admin secret'i runtime surecine
verilmez. SQLite, onceki PostgreSQL pilot ve Git disi custom dump geri donus
kaynaklari olarak korunur. Gercek cloud kaynagi olusturulmadi; cloud cutover yapilmadi.
