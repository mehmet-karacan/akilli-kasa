# Dashboard Tasarim Kararlari

## Amac

Ana ekran veri girisi veya onay ekrani degildir. Tek isi, onayli finansal durumu
hizli ve dogru okunur bir ozet halinde gostermektir.

## Arastirma Sonuclari

- Zaman serisi gelir ve giderleri yan yana sutunlarla gosterilir.
- Kesin kategori karsilastirmasi sirali yatay cubuklarla yapilir.
- Halka grafik yalniz butun icindeki payi hizli gostermek icin kullanilir; ilk dort
  dilimden sonraki kategoriler `Diger` basliginda birlestirilir.
- Grafikler yalniz renge dayanmaz; ad, tutar, yuzde ve islem sayisi metinle verilir.
- Grafiklerin ekran okuyucu icin metinsel/tablo karsiligi bulunur.

Kaynaklar:

- https://learn.microsoft.com/en-us/power-bi/create-reports/service-dashboards-design-tips
- https://designsystem.nsw.gov.au/docs/content/methods/charts-and-graphs.html
- https://atlassian.design/foundations/color-new/data-visualization-color/

## Veri Kurali

Finans toplamlarina yalniz canonical ve onayli islemler girer. Tutar adayi bulunan fakat
onaylanmamis kaynak kayitlari grafiklere katilmaz; sayilari ayri bir bilgi bandinda
gosterilir. Kategori atanmamis canonical islemler `Kategorisiz` olarak gorunur kalir.
