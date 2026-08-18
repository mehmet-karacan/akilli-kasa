# PostgreSQL Rapor ve Snapshot Sozlugu

## Kapsam ve otorite

Bu belge `RAPOR_SNAPSHOT` diliminin anlamsal ve fiziksel sozlesmesidir. Kaynak SQLite
yazma otoritesi, yerel PostgreSQL ise pilot/golge okuma hedefidir. Raporlar canonical
hareketi yeniden uretmez; salt-okunur view'lar ve tarihli kanit snapshot'lari uzerinden
hesaplanir.

## Akis ve stok ayrimi

- Gelir, gider, iade, aylik nakit ve kategori raporlari canonical `islem` ile tek
  gecerli `islem_kategori_atamasi`ndan turetilir.
- Transfer gelir/gider degildir. Iade giderden bir kez dusulur.
- Kart odemesi, kredi odeme plani, gelecek taksit ve ekstre toplami borca ikinci kez
  eklenmez.
- Borc bir akim degil stoktur. `borc_goruntusu` belirli kesim anini,
  `borc_goruntusu_kalemi` bu kesitte bir kez sayilan kurum/urun kalemini,
  `borc_goruntusu_kaynagi` kaynak belgeleri tutar.
- Farkli para birimleri kur kaniti olmadan tek toplamda birlestirilmez.

## Fiziksel tablolar

- `hesap_bakiye_goruntusu`: Banka hesabinin tarihli muhasebe ve/veya kullanilabilir
  bakiye kaniti. Kaynakta yapilandirilmis bakiye kaniti bulunmadigi icin mevcut ETL
  sifir satir uretmistir; ekran goruntusundeki rakam tahmin edilmemistir.
- `borc_goruntusu`: Kesim zamani, para birimi, kaynak sistemi, durum ve kalemlerle
  mutabik toplam.
- `borc_goruntusu_kalemi`: Kurum, opsiyonel finansal urun, kalem turu ve tutar.
  Kurum-seviyeli toplu kart borcunda urun bagi bilerek bostur; kredi ve ek hesap
  kalemleri tek hedef urune baglidir.
- `borc_goruntusu_kaynagi`: Snapshot ile kaynak dosya arasindaki tekil kanit bagi.

Tum snapshot tablolari append-only ve UUID-degismezdir. Duzeltme yeni kaynak ve yeni
kesim satiriyla yapilir; mevcut satir guncellenmez veya silinmez. Header toplami ile
kalem toplami ETL ve restore kabul kapisinda zorunlu mutabakat kontroludur.

## Salt-okunur view'lar

- `rapor_islem_v`: Canonical hareket + tek gecerli kategori atamasi.
- `rapor_aylik_nakit_v`: Yil/ay bazinda gelir, net gider ve rapora dahil islem sayisi.
- `rapor_kategori_ozeti_v`: Yil/ay/tur/kategori bazinda tutar ve adet.
- `rapor_guncel_borc_kalemi_v`: Her para birimi icin en yeni onayli kesitin kalemleri.
- `rapor_guncel_borc_ozeti_v`: En yeni kesitin kalemlerden turetilen toplami ve veri
  yasi icin kesim zamani.

View SQL'i Alembic migration'inda PostgreSQL ve SQLite tarih fonksiyonlari icin ayri,
ayni anlami koruyan ifadelerle kurulur. Uygulama `rapor_hedef.service` uzerinden ORM
nesnesi sizdirmadan DTO sozlugu dondurur.

## Gercek veri ve golge okuma sonucu

- Dord aktif, kaynakli legacy borc kalemi tek TRY kesitinde bir kez sayildi.
- Bir header, dort kalem ve uc tekil kaynak dosya bagi olustu.
- Toplam borc kalemlerden turetilen toplamla ve mevcut dashboard toplamiyla esittir.
- 2026 finans ozeti, aylik nakit, gider/gelir kategori dagilimlari ve borc ozeti
  SQLite ile PostgreSQL'de bire bir aynidir.
- Bes rapor view'i iki veritabaninda kuruldu; yetim FK sifirdir.
- Dry-run, hata enjeksiyonu, ikinci sifir-yazim, constraint testi ve PostgreSQL
  dump/restore dogrulamasi basarilidir.

## Kalan uygulama gecisi

Cloud ve cutover yapilmadan mevcut `/api/v1/analiz/*` endpoint'lerinin yazma kaynagi
degismez. Cloud kabulunde ayni DTO kontrati target service'e yonlendirilir ve shadow
farki sifir olmadan trafik acilmaz. Sonraki dilim `CLOUD_PROVA`dir; gercek cloud
kaynagi olusturma ve finans verisi yukleme yeni acik yetki gerektirir.
