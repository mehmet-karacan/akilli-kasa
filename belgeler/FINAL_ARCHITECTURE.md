# Nihai Mimari

Akilli Kasa, tek surecte calisan local-first bir moduler monolittir. Python 3.12+, FastAPI, Pydantic v2/Settings, senkron SQLAlchemy 2, Alembic ve SQLite kullanir. API `/api/v1` ile surumlenir; domain mantigi API ve arayuzden ayridir.

Mimari iki calisma profiline evrilir. Local profil SQLite ve yerel obje deposunu
korur. Onayli cloud hedefi ayni domain/application cekirdegiyle EU PostgreSQL, private
R2, Cloudflare Queues, ayri belge worker'i, FastAPI icin Cloudflare Containers ve
Workers Static Assets kullanir. Provider farklari infrastructure adapter'larinda kalir.
Cloud gecisi `ADR-0013`, `ADR-0014` ve `ADR-0015` kararlarindaki sirali kabul kapilarina
tabidir; P0-P8 tamamlanmadan gercek finans verisi cloud'a tasinmaz.

Cloud PostgreSQL saglayicisi Neon AWS Frankfurt; ilk baglanti deseni Cloudflare
Container'dan TLS uzerinden senkron SQLAlchemy ve psycopg 3 ile dogrudan erisimdir.
Hyperdrive ilk fazda kullanilmaz. Bu karar `ADR-0016` ile; tablo, kolon, audit ve
migration standartlari `belgeler/POSTGRESQL_SEMA_ANAYASASI.md` ile; hedef domain/tablo
haritasi `belgeler/POSTGRESQL_HEDEF_VERI_MODELI.md` ile yonetilir. Gercek veri gecisi
`belgeler/POSTGRESQL_GECIS_VE_DOGRULAMA_PLANI.md` kapilari tamamlanmadan baslamaz.
Gecisin guncel dilim durumu, kabul kanitlari ve ilerleme gunlugu
`belgeler/POSTGRESQL_GECIS_ANA_TAKIP_PLANI.md` dosyasinda tek yerden izlenir.
Banka, hesap, kart hesabi, fiziksel kart, ekstre, canonical hareket, karsi taraf,
kredi, taksit, bakiye ve borc snapshot ayrimlarinin kolon sozlesmesi
`belgeler/POSTGRESQL_FINANSAL_DOMAIN_SOZLUGU.md` dosyasindadir.
Ortak banka/isveren/saglayici katalogu `belgeler/POSTGRESQL_KURUM_SOZLUGU.md`,
personel-istihdam-ucret-bordro-kalem-yan hak ayrimi ise
`belgeler/POSTGRESQL_PERSONEL_BORDRO_SOZLUGU.md` ile yonetilir. Personel ve finansal
urunler gercek kurum foreign key'i kullanir; serbest isveren/banka metni hedef
semanin kalici bagi olmaz.

Veri zinciri `KaynakDosya -> KaynakKayit -> Islem`dir. Ham veri degistirilmez; bir Islem birden cok kaynaktan destek alabilir. Para `Decimal`/`Numeric`, para birimi ISO 4217 kodudur. GELIR, GIDER, gider azaltan IADE ve kaynak-hedef hesapli TRANSFER desteklenir. Isyeri alias'lari ayri satirlardir; kategori agactir.

Banka bazli hesap ve kredi karti ekstreleri ozel parser'larla ham kaynak zincirine girer.
Kaynak banka bilgisi hesap yonlendirmesinde korunur; bir bankanin hareketi baska bankanin
hesabina yazilmaz.
Toplu onay acik kaynak kimligi kesim noktasi ile atomik calisir; sonradan gelen dosyalari
onceki onaya katmaz. Kart odemesi ve hesaplar arasi hareketler gider degil transferdir.
Bakiye, limit, ekstre toplami ve sifir tutarli puan/bilgi satirlari finansal islem olmaz.
Kullanici gelir politikasinda maas ve prim gelir; harcama iadesi gider duzeltmesi;
diger tanimsiz hesap girisleri transferdir. Iade gelir toplamına eklenmez ve net giderden
dusulur.
Kart limiti nullable `Hesap.limit_tutari` alaninda hesap ozelligi olarak tutulur. Kartin
kullanima acik veya kapali olmasi `Hesap.aktif` ile izlenir; kullanilmamis kart icin
yapay hareket uretilmez.

Gelecek nakit akisi `PlanKalemi` ile canonical islemlerden ayri tutulur. Kredi borcu
`Kredi` ve `KrediTaksiti` modellerinde anapara, faiz, vergiler, kalan anapara ve odeme
durumuyla izlenir. Kredi tutari veya kalan borc tek seferlik gider sayilmaz; gerceklesen
odeme banka hareketiyle eslestirilir.
Tam odeme plani yoksa kredi ozeti ayri alanlarda tutulur ve yalniz kaynaktan bilinen
sonraki taksit planlanir; kalan taksit dagilimi tahmin edilmez.
Guncel borc stoku yillik gelir-gider akisindan ayri `BorcKalemi` modelidir. Her kalem
zorunlu bir `KaynakDosya` kanitina baglidir; kredi karti, kredi ve ek hesap borclari
yalniz aktif en guncel goruntuden bir kez toplanir. Kredi plani, kart harcama toplami,
gelecek taksit veya yillik net gider yeniden borc stokuna eklenmez. Dashboard'daki
`Yillik nakit farki` bir akis gostergesidir ve toplam borc veya net varlik degildir.

Bordro ve ucret bildirimleri canonical para hareketinden ayri kanit modelleridir.
`Bordro` aylik kazanc, kesinti ve toplam odeneni; `UcretBildirimi` ucret artisi veya
prim/ozel odul belgesini tutar. Bordro banka maas hareketini ikinci kez gelir yazmaz;
yalniz tekil ve guclu donem/tutar eslesmesi kurulabilir.

SQLite baglantilarinda foreign key zorlanir; migration'lar batch uyumludur. Veri yolu ayardandir. Analiz canonical islemlerden dinamik hesaplanir.

Kurallar JSON kosul/eylem, oncelik, aktiflik, stop-processing ve audit ile deterministik calisir; `eval()` kullanilmaz. Mutabakat once tarih/tutar/kaynakla aday daraltir, sonra aciklanabilir agirlikli RapidFuzz skoru verir. Varsayilan politika otomatik merge yerine kullanici onayidir.

Arayuz REST API tuketir. Kimlik dogrulama, roller ve multi-tenant simdilik yoktur. Config ve secret ayridir.
Ana arayuz ortak yil baglamini kullanan `Genel Bakis`, `Hareketler`,
`Finansal Urunler`, `Bordrolar` ve `Gelenler` sekmelerine sahiptir. Borclar ayri ve baglamsiz bir
sekme degildir; banka -> hesap/kart/kredi hiyerarsisindeki ilgili kaynaga baglidir.
Tum ekranlarin bilgi sirasi, metin dili, ikon renkleri, buton seviyeleri, bosluklari ve
responsive kabul kriterleri `belgeler/PANEL_ARAYUZ_STANDARDI.md` sozlesmesine uyar.
Genel Bakis varsayilan acilir. Kategoriler icin ayri ekran uretilmez; kategori listesi ve halka grafik modali
secili tur/kategori baglamiyla ortak `Hareketler` ekranini acar. Detay ekranlari filtre,
ozet ve detay sirasini korur; kategori halka grafigi secimi sayfa baglamini kaybetmeden
modal acar.
Dashboard ozetten detaya ilerler: kategori listeleri varsayilan olarak sinirlidir ve
kullanici isterse acilir. Banka hesabi ile kredi karti ayni salt-okunur hesap ozetinde
turune gore ayrilir; hareket toplamlari canonical `Islem` kaynak/hedef baglarindan uretilir.
Dashboard hareket defteri canonical kaydi degistirmeden sunum ayaklarina acar: gider
kaynak hesapta cikis, gelir ve iade hedef hesapta giris, transfer ise kaynakta cikis ve
hedefte giris olarak gorunur. Bu iki satir yeni finansal islem degildir ve toplam geliri
veya gideri degistirmez. Kaynagi belirsiz kayitlar icin kullanilan `gecis` hesaplari ic
mutabakat aracidir; hesap ve kart listesinde banka varligi gibi gosterilmez.
Dis transferin kendi banka hesabi canonical kaynak/hedef baginda tutulur. Karsi taraf
genel gecis hesabiyla modellenmis olsa bile kaynak aciklamada banka adi acikca varsa
arayuz bu kaniti kullanarak Yapı Kredi gibi gercek banka etiketini gosterir; banka adi
tahmin edilmez ve canonical hesap bagi degistirilmez.
Banka dosyalari kurum -> hesap/kart/kredi hiyerarsisindedir. Raporlama taban tarihi
01.01.2026'dir; bu tarihten eski canonical kayitlar Dashboard toplamlarina, kategorilere,
aylik serilere, hareket defterine veya banka dosyalarina girmez. Yil parametresi 2026'dan
once olamaz. Rapor yili kartlara veya banka dosyalarina ozel degildir; Dashboard'un ust
cubugundaki tek secim toplamlar, grafikler, kategoriler, hareket defteri, hesap/kart
ozetleri, banka dosyalari ve yan hak hareketleri icin ortak donem baglamidir. Kurum
giris/cikis toplamlari ayni banka icindeki hesap-kart transferini iki
kez saymaz; transfer hacmi canonical islem basina bir kez hesaplanir.
Ust baslikta ayri rapor yili kontrolu yoktur. Sekmelerin altindaki sabit `Donem`
filtresi yil ve istege bagli ayi tum ekranlara birlikte uygular; varsayilan baglam
`2026 / Tum Yil`dir. Detay ekranlari bu global donemi tekrar eden yerel yil filtresi
uretmez.
Halkbank XLSX hesap dis aktarimlari `HalkbankHesapExcelParser` ile okunur; hesap sonu
canonical yonlendirmede korunur ve farkli vadesiz hesaplar birlestirilmez. Ayni hareketin
PDF ve XLSX kaniti varsa yeni para hareketi yaratmak yerine mevcut canonical isleme
kaynak bagi eklenir. Halkbank kredi izleme XLSX'indeki birlesik faiz+vergi+fon tutari
`KrediTaksiti.finansman_maliyeti` alanindadir; bilesenler kaynakta ayrismiyorsa tahmin
edilmez. Kalan taksitlerin tamami `KrediTaksiti` ve gelecek `PlanKalemi` olarak izlenir.
Is Bankasi eski Excel `.xls` hesap dis aktarimlari hesap sonu, imzali tutar, bakiye ve
referansla okunur. Kart hesap ozeti ile donem ici hareket PDF'leri ayri parser profilleridir;
donem ici belgedeki sondaki arti isareti odeme/iade, eksi isareti harcama anlaminda
normalize edilir. Ayni hareket baska ekstrede veya hesap dokumunde varsa parmak izi ve
mutabakatla yeni islem yerine mevcut canonical isleme kaynak kaniti olarak baglanir.
Kart ekstresindeki `HESAPTAN AKTARIM` alacak hareketi iade degil, vadesiz hesaptan
karta yapilan odemedir ve `TRANSFER` olarak modellenir.
Dashboard ana sayfasinda gecici banka dosyalari listesi gosterilmez; bu veri ileride
kurum ve belge merkezine ozetten detaya inen ayri bir deneyim olarak yerlestirilecektir.
Isveren yemek ve benzeri yan haklari banka hesabi veya gelir degildir. `YanHakCuzdani`
bakiye anlik goruntusunu, `YanHakHareketi` ise yukleme ve kullanimlari ayri tutar.
Yukleme gelir toplamına, kullanim gider toplamına girmez. Tarih, tutar ve isyeriyle
guclu eslesen eski kisisel gider `raporlama_disi` yapilir ve yan hak hareketine baglanir;
belirsiz eslesme otomatik kapatilmaz. Eksik donemler tahmin edilmez.
Bordro detayi kazanc, matrah, yasal kesinti, ek kesinti ve birden cok yan hak kalemini
kaynak PDF'den yapilandirir. Yol, internet, yemek karti ve saglik vakfi gibi yan haklar
bordro baglaminda gorunur; gelir ve gider toplamlarina eklenmez. Metropol gibi yan hak
cuzdanlari da ayni ekranda, canonical finans toplamindan ayrilmis olarak sunulur.

`Gelenler` ekrani belge veya yalniz aciklamayi yerel `veriler/gelenler/` alanina kabul
eder. Belge yuklemeleri boyut ve uzanti sinirindan, guvenli dosya adindan ve SHA-256
tekrar kontrolunden gecer. Belgeye ait kullanici aciklamasi tarama disi yerel metadata
olarak baglanir; yalniz aciklama ise Markdown kaynak belgesi olur. Kaydetme mevcut parser
zincirini calistirabilir fakat canonical finansal islemi otomatik onaylamaz.

## Ertelenen veya reddedilenler

- DuckDB ve agir analitik ertelendi.
- Tam double-entry muhasebe ertelendi.
- Harici rule-engine ertelendi.
- Async SQLAlchemy reddedildi.
- LLM parser ertelendi. Kullanici talebiyle yerel Tesseract OCR; gorseller ve metinsiz
PDF'ler icin denetlenebilir metin cikarimi amaciyla kabul edildi.
- Authentication ve multi-tenant ertelendi.
- Mikroservis, event sourcing, CQRS, mesaj kuyrugu, dagitik cache ve Kubernetes kapsam disidir.
