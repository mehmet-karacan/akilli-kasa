# Akilli Kasa Arayuz Standardi

Bu belge yeni ve mevcut tum Akilli Kasa ekranlarinin ortak goruntuleme sozlesmesidir.
Amac, kullanicinin bir ekrani ilk 3-5 saniyede tanimasi ve daha once ogrendigi davranisi
yeni ekranlarda yeniden kullanabilmesidir.

## 1. Ekran Omurgasi

Her ana ekran su sirayi korur:

1. Ana gezinme: Genel Bakis, Hareketler, Finansal Urunler, Bordrolar.
2. Ortak donem: Yil ve istege bagli ay; tum ekrani etkiler.
3. Ekran tanimi: Tek bir baslik ve ne gosterdigini anlatan tek cumle.
4. Ozet: En fazla uc kart; ikon, ad ve ana deger.
5. Filtre: Yalniz o ekranda anlamli alanlar.
6. Detay: Liste, grup veya belge ozeti.
7. Alt bilgi: Ortalanmis `© 2026 Mehmet Karacan`.

Bir ekran bu siradaki bolumlerden birine ihtiyac duymuyorsa bolum atlanabilir; kalan
bolumlerin sirasi degistirilmez.

## 2. Metin ve Adlandirma

- Ayni kavram her yerde ayni adla kullanilir: `Toplam Borc`, `Toplam Gelir`,
  `Net Gider`, `Finansal Urunler`, `Bordrolar`.
- Basliklar cumle duzenindedir; her kelime anlamsiz bicimde buyuk harfle yazilmaz.
- Buton metni eylemi soyler: `Urunleri Gor`, `Tumunu Gor`, `Hareketlerde Ac`.
- Teknik kaynak, parser veya veri modeli ifadeleri son kullanici metnine girmez.
- Aciklama tek cumledir; basligin tekrarini yapmaz.

## 3. Ikon ve Renk Dili

- Gelir ve odeme: yesil.
- Gider, kesinti ve borc: mercan.
- Banka ve hesap: mavi.
- Kart ve kayit adedi: mor.
- Bordro ve belge: altin.
- Ikon, yanindaki kavramin anlamini tasir; yalniz dekor amaciyla kullanilmaz.
- Ayni kavram tum ekranlarda ayni cizgi ikonunu ve renk ailesini kullanir.

## 4. Buton Seviyeleri

- Ana sekme: yalniz ekran degistirir; secili durum lacivert zemindir.
- Sekmeli secim: ayni panel icindeki gorunumu degistirir; ornegin Gelirler/Giderler.
- Ikincil eylem: 40 px yukseklik, tek satir, mavi yumusak zemin; ornegin
  `Urunleri Gor` ve `Hareketlerde Ac`.
- Liste genisletme: panel genisliginde, ayirici cizgili `Tumunu Gor` eylemidir.
- Ayni seviyedeki butonlar ayni yukseklik, yari cap, yazi agirligi ve odak stilindedir.

## 5. Bosluk ve Hizalama

- Ozet kartlari ile filtre arasinda 14 px.
- Filtre ile detay paneli arasinda en az 16 px.
- Panel ici ana bloklar arasinda 20 px.
- Mobil liste satiri `ikon + ad + deger` olarak tek satir hiyerarsisini korur;
  ikincil meta bilgi gerekirse ikinci satira iner.
- Metin veya tutar kirpilacaksa tutar korunur, uzun aciklama kisaltilir.

## 6. Modal ve Detay Davranisi

- Modal masaustu ve mobilde gorus alaninin merkezinde acilir.
- Baslik, kisa baglam, ozet, hareketler ve eylem sirasi korunur.
- Modal ekrani asmaz; kendi govdesi dikey kayar.
- Kapatma dugmesi her modalda ayni konum ve boyuttadir.
- Sayfa baglamina gecen eylem `Hareketlerde Ac` olarak adlandirilir.

## 7. Responsive Kabul Kriteri

- 320, 390 ve 639 px genisliklerde yatay sayfa kaymasi olmaz.
- Ana gezinmedeki dort sekme ayni satirda kalir.
- Ozet kartlari, filtreler ve detay listesi birbirine temas etmez.
- Kategori adinin yaninda tutari gorunur; grafik cubugu mobilde gizlenebilir.
- Eylem metinleri iki satira bolunmez.

## 8. Tema

- Acik ve koyu tema ayni bilgi hiyerarsisini, ikon anlamini ve durum renklerini korur.
- Ilk acilista `Sistem` secilidir ve isletim sistemi tercihi anlik izlenir. Kullanici
  `Acik` veya `Koyu` secimini yaparsa bu tercih cihazda saklanir; tekrar `Sistem`
  secildiginde kayit temizlenir.
- Tema secici ust cubukta bilgisayar, gunes ve ay ikonlu tek bir kompakt kontrol grubudur.
- Koyu tema saf siyah kullanmaz; finansal okunabilirlik icin lacivert sayfa, kart ve
  ayirici yuzeyleri kullanir.

## 9. Ekran Sirasi ve Ortak Filtreler

- Her ana ekran ayni bilgi sirasini izler: ortak ust panel, ozetler ve kayitlar.
- Ortak ust panel ekran adi ve aciklamasi ile yil, ay ve tek arama alanini birlikte
  tasir. Ekrana ozgu filtreler varsa ayni panelin ikinci satirinda gosterilir.
- Yil ve ay secimi Genel Bakis, Hareketler, Finansal Urunler ve Bordrolar dahil tum
  ekran verisini yeniden yukler; ekran icinde ikinci bir donem secici bulunmaz.
- Arama alani tekrar edilmez. Hareketlerde aciklama, kisi, banka ve kategori;
  Finansal Urunlerde banka ve urun; Bordrolarda donem ve isveren icin kullanilir.
- Ekran adi veya filtrelerden once ozet karti ya da kayit listesi gosterilmez.
- Mobil arama, secim ve diger form kontrolleri en az 16 px metin kullanir; iOS Safari
  odaklanma sirasinda sayfayi otomatik yakinlastirmamalidir.
- `Gelenler` ekrani ortak ust panelden sonra tarama ozetini, yeni kayit formunu ve son
  gelen kayitlari gosterir. Kaydetme eylemi ile finansal onay ayni kontrol olamaz.
