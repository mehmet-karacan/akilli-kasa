# Panel 3 Parca Uygulama Plani

## Hedef

Akilli Kasa'yi tek uzun Dashboard olmaktan cikarip ozetten detaya ilerleyen, her
finansal varligin ve kaynak belgenin kendi profesyonel dosyasina sahip oldugu bir
bilgi mimarisine gecirmek. Mevcut tema, tipografi ve renk dili korunur; finansal anlam
canonical modellerde, sunum mantigi salt-okunur analiz katmaninda kalir.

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
