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
