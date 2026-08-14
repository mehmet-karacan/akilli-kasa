# Banka Hareketleri Hazirlik Plani

## Kapsam

- Baslangic tarihi: 1 Ocak 2026.
- Kaynaklar: bankanin sagladigi CSV, XLSX veya PDF hareket dokumu.
- Her banka ve dosya formati icin acik sutun esleme profili kullanilir.

## Ice Aktarma Kurallari

1. Tarih, aciklama, tutar, para birimi ve hesap referansi ham haliyle korunur.
2. Dosya SHA-256 degeri ve islem parmak izi tekrar aktarimi engeller.
3. Bakiye, limit ve bilgilendirme satirlari finansal islem sayilmaz.
4. Kredi karti ve hesap odemeleri gider degil transfer olarak ele alinir.
5. Banka hareketleri mevcut belge ve mesaj kayitlariyla tutar, tarih ve aciklama
   benzerligine gore mutabakat adayi olur.
6. Kategori servisi canonical islem olustugunda otomatik calisir; eslesmeyen giderler
   `Diger gider`, eslesmeyen gelirler `Diger gelir` kategorisine girer.

## Dosya Geldiginde

Once dosya semasi ve tarih/tutar bicimi salt-okunur incelenir. Gercek finansal veri
test fixture'ina, Git'e veya loglara alinmaz. Parser sentetik esdegerlerle test edilir;
ardindan gercek dosya yerel `veriler/` alaninda islenir.

## Is Bankasi PDF Profili

- Hesap ozeti basligi ve tablo alanlariyla banka formati otomatik taninir.
- Islem tarihi/saat, imzali tutar, bakiye, ek hesap bakiyesi, kanal, islem kodu,
  islem turu ve aciklama ham kayitta korunur.
- Isaretli tutar `GELIR`/`GIDER` yonunu belirler; para degeri `Decimal` olarak islenir.
- 1 Ocak 2026 oncesindeki hareketler aktarim disinda kalir.
- Tarih, imzali tutar ve normalize aciklamadan olusan SHA-256 parmak izi, cakisan
  ekstrelerdeki ayni hareketin tekrar kaydini engeller.
- Ham banka kayitlari mutabakat/onay tamamlanmadan canonical finans toplamlarina girmez.

## Is Bankasi Kredi Karti PDF Profili

- Kart yalniz banka, kart turu ve son dort hane referansiyla yerel olarak tanimlanir.
- Ekstre satirlari harcama, iade, kart odemesi ve diger alacak hareketi olarak ayrilir.
- Onceki donem borcu, limit, faiz orani ve ekstre toplam satirlari finansal hareket olmaz.
- Taksit sirasi ve toplam taksit sayisi ham hareket uzerinde korunur.
- Kart odemeleri gider degil, banka hesabi ile kredi karti arasinda transfer adayidir.
- Gelecek taksitler gerceklesen harcamadan ayri plan kalemi olarak izlenir; yeniden gider
  yazilmaz.
- PDF ve ekran goruntuleri yalniz Git disindaki yerel veri alaninda saklanir.

## Halkbank PDF ve Kredi Ozeti Profili

- Hesap ozeti satirlarinda tarih, imzali tutar, bakiye ve aciklama korunur.
- 1 Ocak 2026 oncesindeki hareketler aktarim disinda kalir.
- Kaynak banka `halkbank` olarak tutulur; onayda Halkbank vadesiz hesabina yonlendirilir.
- Ust bilgideki bakiye, kredi limiti ve kullanilabilir limit finansal hareket olmaz.
- Mobil kredi ozetindeki ana kredi bilgileri ayri borc hesabina yazilir.
- Tam odeme plani yoksa yalniz acikca bildirilen sonraki taksit `PlanKalemi` olur;
  bilinmeyen aylar veya anapara/faiz dagilimi tahmin edilmez.

## Halkbank Kredi Karti PDF Profili

- Paraf ekstreleri kart numarasi ve toplam kredi limiti alanlariyla otomatik taninir.
- Tarihli satirlar harcama, iade/alacak ve kart odemesi olarak ayrilir; sarmali
  aciklamalar tek harekette birlestirilir.
- Ekstre bakiyesi, limit, kullanilabilir limit ve puan ozetleri hareket sayilmaz.
- Kart limiti hesap ozelligidir. Kapali kart pasif tutulur; aktif fakat hic
  kullanilmamis kart icin finansal hareket uretilmez.
- Halkbank icin hesap, kredi ve kart kaynak toplama asamasi tamamlanmistir. Yeni belge
  gelirse mevcut idempotent aktarim ve acik onay kesim noktasi kurallari uygulanir.

## Toplu Onay ve Kesim Noktasi

- Toplu onay acik bir en fazla kaynak kaydi kimligiyle sinirlanir; sonradan eklenen
  dosyalar ayni onaya yanlislikla dahil olmaz.
- Kredi karti hareketleri banka hareketlerinden once islenir; kart odemesi banka
  hesabindan ilgili kredi kartina transfer olur.
- Banka hareketinin isaretli yonu gelir/gider kararinda korunur.
- Ayni kaynak dosyadaki esit tarih, tutar ve aciklamali hareketler gercek tekrar kabul
  edilerek ayri tutulur. Farkli dosyalardaki guclu tarih, tutar ve metin eslesmeleri tek
  canonical isleme baglanabilir.
- Sifir tutarli puan, indirim ve bilgi satirlari finansal aday sayacina girmez.
- Toplu onay tek veritabani transaction'inda tamamlanir; hata halinde tum grup geri alinir.

## Kredi Odeme Plani

- Kredi, banka hesabindan ve kredi kartindan ayri bir borc hesabi olarak modellenir.
- Yalniz kredi referansinin son dort hanesi uygulama veritabaninda tanimlayici olarak
  kullanilir; kaynak PDF Git disinda saklanir.
- Her taksitte tarih, taksit tutari, anapara, faiz, KKDF, BSMV, kalan anapara, odeme
  tarihi/tutari ve durum ayri alanlarda tutulur.
- Kredi tutari veya kalan toplam borc tek seferlik gider degildir. Bekleyen taksitler
  planlanan nakit cikisi; gercek odemeler banka hareketiyle eslestirilecek transfer/borc
  kapama hareketidir.
- Ayni PDF hash ile tekrar aktarilmaz. Yeni bir odeme plani ayni kredi hesabini ve taksit
  satirlarini gunceller; ikinci bir kredi olusturmaz.
