# PostgreSQL Gecis ve Dogrulama Plani

## 1. Hedef

Local profil calismaya devam ederken cloud profili Neon PostgreSQL Frankfurt ve
Cloudflare Containers uzerinde hazirlamak; gercek finans verisini aciklanamayan bir
kurus fark olmadan, geri donulebilir bir bakim penceresinde tasimak.

Bu plan hazirlik ve kabul kapilaridir. PostgreSQL hesabi acmak, cloud kaynagi yaratmak
ve gercek veri yuklemek ayri ve acik uygulama adimlaridir.

## 2. Hedef profil

- PostgreSQL: yonetilen Neon, AWS Frankfurt bolgesi.
- Uygulama: Cloudflare Container, EU jurisdiction/uygun WEUR yerlesimi.
- Belge deposu: private R2 EU jurisdiction.
- Veritabani erisimi: ilk fazda FastAPI -> TLS -> PostgreSQL, SQLAlchemy + psycopg 3.
- Hyperdrive: Worker tabanli sorgu katmani dogmadan kullanilmaz.
- Local profil: SQLite + yerel obje deposu calismaya devam eder.

## 3. Kabul kapilari

### PG0 - Karar ve veri sozlesmesi

Teslimatlar:

- ADR-0016 saglayici ve baglanti karari.
- `POSTGRESQL_SEMA_ANAYASASI.md`.
- `POSTGRESQL_HEDEF_VERI_MODELI.md`.
- PII envanteri ve saklama kararlari.
- RPO, RTO ve yedek retention karari.

Kabul:

- Tablo/kolon standardi onayli.
- Aktor, PK, para, tarih ve soft-delete politikalari acik.
- Gercek veri veya cloud secret'i olusturulmamis.

### PG1 - Surucu ve cift veritabani test profili

Isler:

- `psycopg` uygulama bagimliligini ekle.
- Config'e `db_profile`, pool boyutu, timeout, TLS ve uygulama adi ayarlari ekle.
- PostgreSQL engine icin `pool_pre_ping`, sinirli pool ve statement timeout belirle.
- Testlerde gecici PostgreSQL 17/18 ortami kur.
- Ayni repository/service testlerini SQLite ve PostgreSQL'de calistir.

Kabul:

- Bos PostgreSQL'e Alembic head basariyla kurulur.
- SQLite testleri gerilemez.
- Numeric, timezone, JSON, FK ve unique davranis farklari testlidir.
- Secret URL loglarda gorunmez.

Geri donus:

- PostgreSQL profile kapatilir; local SQLite varsayilani degismez.

### PG2 - Kanonik v2 model iskeleti

Isler:

- Aktor/audit tablolarini ekle.
- Kurum, finansal urun, sahiplik ve maskeli referans modelini ekle.
- Banka hesabi, kart hesabi, fiziksel/sanal kart, ek hesap ve kredi uzantilarini ekle.
- Hesap/kart ekstresi ve tarihli urun durum projection'larini ekle.
- Dis transferler icin karsi taraf ve karsi taraf hesabi modelini ekle.
- Kisi/personel/istihdam modelini ekle.
- Bordro normalize tablolarini ekle.
- Kaynak isleme denemesi ve obje adresi modelini ekle.
- Borc snapshot tablolarini ekle.

Strateji:

- Mevcut tablolar bir anda yeniden adlandirilmaz.
- Yeni tablolar yan yana olusturulur.
- Backfill tekrar calistirilabilir ve checkpoint'li olur.
- Uyumluluk repository'si eski API contract'ini korur.

Kabul:

- Yeni kolonlar kanonik fiziksel siradadir.
- Tum yeni tablolarin FK/CHECK/UNIQUE ve audit kurallari testlidir.
- Backfill ikinci calismada yeni satir uretmez.

### PG3 - Bordro domain gecisi

Isler:

- Mevcut `bordro.kalemler` JSON verisini normalize `bordro_kalemi` satirlarina ac.
- Isveren metnini `kurum`, bordroyu `istihdam` ile esle.
- Ucret artisini `ucret_sozlesmesi`, prim/ozel odulu uygun belge/bordro kalemine ayir.
- Yan haklari tanim ve donem tahakkukuna ayir.
- Bordro ile maas banka hareketi icin aday mutabakat uret; otomatik gelir yaratma.

Kabul:

- Her eski bordronun yeni ust kaydi ve kaynak bagi vardir.
- Kazanc, kesinti ve net denklemleri eski sonucla aynidir.
- JSON'daki tum anlamli kalemler hedef satirda veya belgeli `BILGI` kalemindedir.
- Banka maas geliri ikinci kez yazilmaz.

### PG4 - Finansal urun ve borc snapshot gecisi

Isler:

- Banka/isveren/saglayici kurumlarini tekillestir.
- `hesap` kayitlarini finansal urun ve tur uzantilarina ayir.
- Kart hesabini fiziksel/sanal karttan ayir; ana/ek kart hamilini kisiye bagla.
- Kart, hesap ve kredi sahipligini zaman aralikli urun sahipligine bagla.
- Kaynak banka/kart ekstrelerini ust belge ve yapilandirilmis satirlara ac.
- Gecis hesaplarini dahili urun veya kanitli dis karsi taraf hesabina donustur.
- Kredi/taksitleri yeni urun anahtarina tasi.
- Kaynakli borc kalemlerini snapshot ve urun kalemlerine cevir.

Kabul:

- Kart/hesap/kredi sayilari ve referans sonlari bire bir.
- Ekstre satirlarindaki kanal, banka kodu/referansi, bakiye, kart hareket turu ve taksit
  alanlari kayipsizdir.
- Kart odemesi, iade, dis transfer ve dahili transfer yonleri mevcut canonical sonucla
  aynidir.
- Toplam borc ayni kaynak tarihindeki kalemlerden bir kez hesaplanir.
- Kart odemeleri transfer, kredi bakiyesi stok, taksit odemesi nakit akisi olarak kalir.

### PG5 - Bos cloud altyapisi

Isler:

- Neon Frankfurt dev/staging/prod projelerini veya dallarini olustur.
- Roller: `akilli_kasa_migration`, `akilli_kasa_app`, `akilli_kasa_readonly`.
- Cloudflare Container EU yerlesimini ayarla.
- Private EU R2 bucket ve minimum yetkili service binding olustur.
- Secret'lari Cloudflare secret store'a koy.

Kabul:

- Uygulama rolu DDL yapamaz.
- Readonly rolu yazamaz.
- TLS zorunlu; public secret/log yok.
- Bos staging health check ve migration check basarili.

Geri donus:

- Cloud kaynaklari veri icermeden kapatilabilir; local profil etkilenmez.

### PG6 - Tekrar edilebilir ETL provasi

Aktarim sirasi:

1. Kimlik/aktor bootstrap.
2. Kisi, kurum, personel, istihdam.
3. Kategori, isyeri, kural ve referanslar.
4. Kaynak dosya, isleme ve kaynak kayit.
5. Finansal urun, kredi ve taksit.
6. Canonical islem ve kaynak baglari.
7. Bordro, kalem, ucret ve yan hak.
8. Borc snapshot ve plan kalemleri.
9. Mutabakat ve audit olaylari.

ETL kurallari:

- Parametreli SQL/SQLAlchemy kullanilir; SQL metni string birlestirme yok.
- Her kaynak satirinin hedef kimligi mapping tablosu veya manifestte tutulur.
- Batch checkpoint ve dry-run desteklenir.
- Gercek degerler konsola yazilmaz; yalniz sayi, hash ve invariant sonucu loglanir.
- Aktarim sonu identity sequence'leri ayarlanir.

Kabul:

- Ayni snapshot ikinci kez aktarildiginda yeni hedef kayit yok.
- Yetim FK sifir.
- Kaynak manifest hash'leri ayni.
- Bir kurus aciklanamayan fark yok.

### PG7 - Golge okuma ve restore tatbikati

Isler:

- Ayni salt-okunur API sorgularini SQLite ve PostgreSQL'e calistir.
- Normalize JSON API cevaplarini karsilastir.
- Aylik/urun/kategori/bordro raporlarini karsilastir.
- PostgreSQL backup/PITR restore tatbikati yap.
- Container soguk baslama, baglanti kesilmesi ve pool tukenmesi testleri yap.

Kabul:

- Finans toplamlarinda fark sifir.
- Siralama farklari explicit `ORDER BY` ile kapanmis.
- Restore hedef RTO icinde tamamlanmis.
- Uygulama DB kesintisinde kontrollu hata verir; bozuk/kismi commit yok.

### PG8 - Guvenlik ve operasyon kapisi

- Cloudflare Access ve 2FA zorunlu.
- Uygulama endpoint'leri Access arkasinda.
- CSP/CORS/cookie/secret ayarlari staging'de denetlenmis.
- PII envanteri ve log redaction testi tamam.
- Alarm: DB erisim hatasi, migration drift, kuyruk DLQ, R2 erisim hatasi.
- Runbook: deploy, migration, restore, secret rotation, incident rollback.

### PG9 - Kullanici onayli cutover

On kosullar:

- PG0-PG8 tamam.
- Kullanici bakim penceresini ve son yedegi onaylamis.
- Acik karantina/bekleyen adaylar raporlanmis; sessizce kesinlestirilmemis.

Sirali uygulama:

1. Yerel yazmalari durdur.
2. Sifreli tam yedek ve manifest al.
3. Nihai ETL'yi calistir.
4. Finansal invariant raporunu dogrula.
5. Cloud uygulamayi salt-okunur smoke test et.
6. Yazma profilini PostgreSQL'e cevir.
7. Yakindan izleme penceresini baslat.

Rollback:

- Cloud'da yeni kullanici yazisi yoksa URL/config SQLite'a geri alinir.
- Yeni cloud yazisi varsa geriye sessizce donulmez; degisiklik gunlugu ve onayli ters
  aktarim gerekir.
- SQLite kesim kopyasi degistirilmeden saklanir.

## 4. Finansal dogrulama matrisi

| Alan | Dogrulama |
| --- | --- |
| Kaynak | dosya/kayit sayisi, SHA-256, sira no unique |
| Islem | tur/ay/para birimi toplami, kaynak bagi, yetim hesap/kategori |
| Transfer | kaynak-hedef, iki defa raporlanmama, kurum ici netleme |
| Iade | gelir olmama, net gider azaltma |
| Kart | harcama, odeme, faiz, taksit ve limitin ayri kalmasi |
| Kredi | anapara, faiz, vergi, kalan anapara ve taksit denklemi |
| Borc | ayni urun/tarih icin tek aktif kalem, toplam stok |
| Bordro | kazanc - yasal kesinti - ek kesinti = net odeme semantigi |
| Yan hak | canonical gelir/gider toplamindan dislanma |
| Kategori | kategorisiz rapor kaydi ve Diger Gider regresyonu |

## 5. Performans ve baglanti baslangic degerleri

Degerler olcumle kesinlestirilir; ilk staging varsayimi:

- SQLAlchemy sync engine + psycopg 3.
- Kucuk sinirli pool; container replika sayisiyle toplam DB baglantisi hesaplanir.
- `pool_pre_ping=True`.
- Baglanti timeout'u ve statement timeout acik.
- Uzun parser/OCR isi DB transaction'i acik tutmaz.
- API transaction'i request boyunca degil, use-case boyunca kisa tutulur.
- Hyperdrive ve provider pooler ayni anda bilincli karar olmadan ust uste konmaz.

## 6. Bu hazirliktan sonra gerekli kullanici kararlari

Uygulamaya gecmeden once su degerler kesinlestirilir:

1. Hedef veri kaybi toleransi (onerilen RPO: en fazla 5 dakika).
2. Hedef geri donus suresi (onerilen RTO: en fazla 60 dakika).
3. PITR/yedek saklama suresi (onerilen minimum: 30 gun).
4. Kisi/personel tablosunda saklanmasi istenen PII alanlari.
5. Cloud hesabi/plan maliyet ust siniri.
