# Panel 3 Parca Uygulama Plani

## Hedef

Akilli Kasa'yi tek uzun Dashboard olmaktan cikarip ozetten detaya ilerleyen, her
finansal varligin ve kaynak belgenin kendi profesyonel dosyasina sahip oldugu bir
bilgi mimarisine gecirmek. Mevcut tema, tipografi ve renk dili korunur; finansal anlam
canonical modellerde, sunum mantigi salt-okunur analiz katmaninda kalir.

## Yeni Bilgi Mimarisi ve Etkilesim Plani

Dashboard tek basina bir detay ekrani degil, tum finansal alanlara acilan salt-okunur
bir kontrol merkezidir. Akis her yerde `bilgi -> ozet -> detay -> kaynak` sirasini izler.
Rapor yili tum ekranlarin ortak baglamidir ve 01.01.2026 taban tarihinden onceye inmez.

### Asama 1 - Navigasyon, Modal ve Ortak Bilesen Temeli

Durum: Tamamlandi.

- Ana vurgu kartinda kaynakli `Toplam Borc` gosterilir.
- Dort ozet karti `Toplam Gelir`, `Net Gider`, `Islem Sayisi` ve
  `<Yil> Gelir - Gider Farki` olur.
- Kart ve grup basliklarinda Turkce baslik duzeni kullanilir; ortak bilesenlerde ayni
  metin, odak, hover ve klavye davranisi uygulanir.
- Ozet kartlarinin tamami klavye ile de etkinlestirilebilir ve ilgili detay gorunumune
  gider.
- Gider payi halka dilimi veya lejant satiri secildiginde ayni Dashboard uzerinde
  kategori detay modali acilir. Modal toplam, oran, islem sayisi ve ilgili hareketleri
  gosterir; daha genis kategori calismasina gecis icin ayrica eylem sunar.
- `Tumunu Gor` kontrolleri listeyi Dashboard icinde uzatmak yerine ilgili detay
  gorunumune gider.
- Hareket, hesap/kart ve bordro ekranlari icin ortak sayfa kabugu, filtre
  cubugu, ozet karti, liste satiri, bos durum ve durum rozeti sozlesmesi kurulur.
- Modal odak tuzagi, Escape ile kapanma, arka plan kaydirma kilidi ve mobil alt
  panel davranisi desteklenir.
- Ust ana sekmeler `Genel Bakis`, `Hareketler`, `Borclar`, `Hesaplar ve Kartlar` ve
  `Bordrolar` olarak her ekranda gorunur; varsayilan sekme `Genel Bakis`tir. Kategori
  ayrintisi yeni ekran yerine `Hareketler` icindeki kategori filtresini kullanir.
- Her detay ekrani ayni sirayi izler: yil/arama ve alana ozgu filtreler, uc kartli ozet,
  ardindan kaydirilabilir detay listesi.
- OSB referansindaki sabit filtre mantigi Akilli Kasa temasina uyarlandi: sekmelerin
  altindaki tek `Donem` seridi yil ve ayi Genel Bakis dahil tum ekranlara uygular.
  Ekran basliklari kompakt, geri oku olmadan ve ortak sekme navigasyonuyla sunulur.

### Asama 2 - Uzmanlasmis Detay Ekranlari

Durum: Uygulaniyor. Ortak ekran kabuklari hazir; banka urun dosyalari, kisi sahipligi
ve belge kaynak gecisleri derinlestirilecektir.

- `Hareketler`: gelir, gider, iade ve transfer sekmeleri; yil, tarih, banka, hesap,
  kart, kategori ve kisi filtreleri; transferin iki ayagini koruyan defter gorunumu.
  Dashboard kategori listesi ve kategori modali bu ekrani secili tur/kategoriyle acar.
- `Borclar`: banka bazli kart, kredi ve ek hesap borcu; kaynak tarihi, taksit ve
  yaklasan odeme gorunumu.
- `Hesaplar ve Kartlar`: kurum -> urun -> donem hiyerarsisi; hesap ve kart dosyalari,
  harcama, odeme, iade, faiz, vergi/komisyon ve ekstre mutabakati.
- `Bordrolar`: aylik brut/net, kazanc, kesinti, vergi, prim, ozel odul, yan hak ve
  banka maas hareketi mutabakati.

### Asama 3 - Siniflandirma Denetimi ve Kaynak Dosyalari

Durum: Asama 2 ile birlikte kademeli uygulanir.

- `Diger gider` altindaki kayitlar aciklama, isyeri, kaynak banka/kart ve tekrar eden
  metin oruntusune gore aday gruplara ayrilir.
- Bir aday grup ancak aciklanabilir kural, ornek kayit denetimi ve kullanici onayi
  sonrasinda canonical kategoriye tasinir; sadece tutara bakarak kategori verilmez.
- Kart odemesi, kredi kullandirimi, hesaplar arasi transfer, bakiye/limit bildirimi ve
  gercek harcama birbirinden ayrilir. Gider olmayan kayitlar kategori degistirmek yerine
  dogru finansal ture alinir.
- Kategori kurallari oncelik, eslesen kayit sayisi ve toplam etkiyle denetlenebilir
  bicimde raporlanir. Belirsiz kalanlar yapay kategoriye zorlanmaz.
- Kaynak belge merkezleri, parser sonucu ve canonical hareket bagini `kaynak -> kayit
  -> islem` zinciriyle gosterir; gercek belgeler Git disinda kalir.

### Ekran Haritasi

| Dashboard girisi | Hedef | Acilis baglami |
| --- | --- | --- |
| Toplam Borc | Borclar | Guncel, tum kurumlar |
| Toplam Gelir | Hareketler | Secili yil + gelir |
| Net Gider | Hareketler | Secili yil + gider/iade |
| Islem Sayisi | Hareketler | Secili yil + tum rapor kayitlari |
| Gelir - Gider Farki | Aylik Analiz | Secili yil |
| Gider Payi dilimi | Kategori modali | Secili yil + kategori |
| Kategoriler / Tumunu Gor | Hareketler | Secili yil + gelir/gider filtresi |
| Son Hareketler / Tumunu Gor | Hareketler | Secili yil |
| Hesap veya kart | Urun dosyasi | Secili yil + hesap/kart |
| Bordro ozeti | Bordrolar | Secili yil |

## Parca 1 - Gorsel Butunluk ve Hareket Defteri

Durum: Tamamlandi.

### Kapsam

- Baslik, rozet ve metriklerde cumle duzeni kullan; gereksiz tamamen buyuk harfleri
  kaldir.
- Aylik nakit ritmi ile gider paylarini ayni grid satirinda ve esit yukseklikte tut.
- Gider ve gelir kategorilerini tek sekmeli kategori panelinde birlestir.
- Kategori paneli ile son hareketler panelini ayni satirda dengeli yerlestir.
- Son hareketleri hesap defteri biciminde goster:
  - gider: kaynak hesapta eksi,
  - gelir/iade: hedef hesapta arti,
  - transfer: kaynak hesapta eksi ve hedef hesapta arti olmak uzere iki ayak.
- Hareket satirinda hesap, karsi hesap, tarih, aciklama ve tutar yonunu goster.
- Sistemsel gecis hesaplarini kullanici hesap/kart listelerinden gizle.
- Yeni belirsiz kaynaklari gorunur sahte banka veya kart hesabi yapmak yerine ic
  mutabakat hesabi olarak tut.

### Kabul Kriterleri

- Grafik kartlari masaustunde esit yuksekliktedir.
- Gelir kategorisi az oldugunda bos ve uzayan ikinci kart olusmaz.
- Transferin iki hesaptaki etkisi ard arda ve zit isaretlerle gorulur.
- Gecis hesabi ve tanimsiz kart kullanici hesap listesinde gorunmez.
- Masaustu ve mobil gorunumde yatay tasma yoktur.

## Parca 2 - Banka ve Kart Dosyalari

Durum: Uygulaniyor. Banka bazli hesap, kart ve kredi dosyalari ile 2026 yil siniri
tamamlandi. Ana ekrandaki gecici banka dosyasi listesi kaldirildi; banka ve belge detayi
ozetten detaya inen ayri deneyimde yeniden ele alinacaktir. Ekstre donem mutabakati ve
aylik kart karsilastirmasi siradaki adimdir.

### Bilgi Mimarisi

- Ana seviye: banka grubu.
- Ikinci seviye: vadesiz hesap, kredi karti ve kredi.
- Ucuncu seviye: secilen yil ve donem hareketleri, ekstreler, borclar ve planlar.

### Banka Dosyasi

- Banka bazinda toplam giris, cikis ve transfer.
- Hesap bazinda donem basi/sonu hareket ozeti.
- Karsi hesap ve mutabakat gorunumu.
- Dashboard ust cubugunda tek global yil secici; toplamlar, grafikler, hareketler,
  hesap/kart ozetleri ve banka dosyalari ayni donemi kullanir. Yeni yil verileri ayni
  modele eklenir, eski yil kaybolmaz.

### Kart Dosyasi

- Kart durumu, limit, ekstre donemi ve kullanim durumu.
- Harcama, iade, odeme, faiz, vergi, komisyon ve taksit kirilimi.
- Donem borcu, odeme toplami ve aradaki farkin aciklanmasi.
- Fazla odeme/alacak bakiyesi ile donem faizinin ayri gosterimi.
- Kaynak ekstre listesi ve aylik/yillik karsilastirma.
- Banka odemesi ile kart ekstresi arasinda mutabakat.

### Gerekli Mimari Calisma

- Kart ekstre ozet modeli: donem, kesim tarihi, son odeme, onceki borc, yeni borc,
  odeme, iade, faiz, vergi, komisyon ve kalan borc.
- Banka-kart-kredi sahipligini acik kurum iliskisiyle modelleme.
- Hareket turlerini merchant harcamasi, finansman maliyeti ve borc odemesi olarak
  ayirma.

## Parca 3 - Profesyonel Belge Merkezleri

Durum: Parca 2 sonrasinda.

### Bordro Merkezi

- Yil ve ay secimi.
- Aylik net/brut ucret, kazanc toplami, yasal kesinti, ek kesinti ve toplam odenen.
- Vergi, SGK, yan hak, prim ve ozel odul kalemleri.
- Ucret artisi zaman cizgisi.
- Bordro ile banka maas hareketi mutabakati.
- Kaynak PDF'yi yerel kanit olarak acabilme; PDF ikinci gelir olusturmaz.

### Kredi Merkezi

- Anapara, kalan borc, faiz orani, taksit, kapama tutari ve bloke bilgileri.
- Odeme plani, gerceklesen odeme ve banka hareketi mutabakati.
- Tahmin edilen veri ile belgeye dayali veriyi kesin olarak ayirma.

### Ekstre ve Hesap Ozeti Merkezi

- Kaynak dosyalarin donemsel listesi.
- Parser sonucu, eksik alan ve mutabakat durumu.
- PDF'deki temel alanlarin profesyonel kart/tablo bilesenleriyle sunumu.
- Dosya hash'i ve kaynak izi; gercek belge Git disinda kalir.

## Degismez Kurallar

- Dashboard ve detay ekranlari salt-okunurdur.
- Gercek finansal dosya, tutar ve kimlik bilgisi Git'e girmez.
- Para `Decimal`/`Numeric` olarak tutulur.
- Bordro, ekstre veya bildirim canonical islemi ikinci kez olusturmaz.
- Transfer gelir/gider toplamlarini degistirmez; iki hesap ayagi gorunur kalir.
- Her parca test, Ruff, migration, masaustu ve mobil gorsel kontrol ile tamamlanir.
