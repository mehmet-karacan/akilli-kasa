# Panel Nihai Deneyim Plani

## Amaç

Kullanici her ekranda ilk 3-5 saniyede su uc soruya cevap alabilmelidir:

1. Bu ekran neyi gosteriyor?
2. En onemli sonuc nedir?
3. Ayrintiya veya filtreye nereden ulasirim?

## Arastirma Sonucu

- Mobilde metin ve degisken uzunluklu finans kayitlari liste olarak sunulur. Cok sutunlu
  tablo yalniz genis ekranda kullanilir.
- Kritik bilgi etkileşim arkasina saklanmaz; ozet, filtre ve detay sirasi korunur.
- Ust seviye gezinme az sayida, sabit ve tasmasiz olur. Yatay kayan sekme kullanilmaz.
- Ikon ve etiket tek bir anlamli baslik olusturur; ayni kavram nokta, rozet ve ikonla
  tekrar edilmez.
- Banka urunleri kurum -> urun -> detay hiyerarsisinde; bordrolar donem listesi -> belge
  detayi hiyerarsisinde ilerler.

## Ortak Ekran Standardi

1. Kompakt ekran basligi ve tek cumlelik kapsam.
2. En fazla dort kompakt ozet karti; ikon + ad ayni satirda, deger ikinci satirda.
3. Donem ve ekrana ozgu filtreler.
4. Tarama kolayligi olan liste veya masaustu tablosu.
5. Secilen kayit icin ayni temadaki modal/detay paneli.

## Ekranlar

### Genel Bakis

- Toplam Borc ana sonuc olarak kalir.
- Ozet sirasi: Toplam Gelir, Net Gider, Gelir-Gider Farki, Islem Sayisi.
- Finansal urunler banka bazinda tek satirlik ozetlerle sunulur.

### Hareketler

- Ozet sirasi: Net Hareket, Giris, Cikis, Kayit Sayisi.
- Filtreler: tur, hesap/kart, kategori ve arama.
- Masaustunde kolon hizali defter; mobilde iki satirli hareket listesi.

### Finansal Urunler

- Ozet sirasi: Toplam Borc, Banka Sayisi, Urun Sayisi, Aktif Yukumluluk.
- Banka gruplari acilir/kapanir; her urun ne oldugunu, durumunu ve donem sonucunu acikca
  belirtir.
- Kart satirinda harcama, odeme/iade, maliyet ve donem farki; kredi satirinda kalan borc,
  taksit ve ilerleme; hesap satirinda giris, cikis ve net hareket gosterilir.
- Urun secimi ayrintili panele gider.

### Bordrolar

- Ana ekran doneme gore sirali kompakt bordro listesidir.
- Satirda ay, hesaba odenen, brut kazanc, toplam kesinti ve yan hak toplamı vardir.
- Satir secimi; kazanc, yan hak, matrah/yasal kesinti ve ek kesintilerin tamamini gosteren
  detay panelini acar.
- Metropol/yemek cüzdani ana listeden kaldirilir. Bordrodaki yemek yardimi yan hak kalemi
  olarak korunur ve finans toplamlarina eklenmez.

## Responsive Regresyon Matrisi

- Genislikler: 320, 360, 375, 390, 430, 768, 1024 ve 1280 px.
- Her genislikte Genel Bakis, Hareketler, Finansal Urunler, Bordrolar ve acilan detay
  paneli kontrol edilir.
- Kabul: belge genisligi viewport'u asmaz; ic yatay kayan gezinme olmaz; metin ve para
  alanlari birbirini itmez; konsol hatasi yoktur.
