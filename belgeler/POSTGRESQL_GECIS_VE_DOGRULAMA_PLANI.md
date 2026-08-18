# PostgreSQL Gecis ve Dogrulama Plani

## 1. Hedef

Local profil calismaya devam ederken cloud profili Neon PostgreSQL Frankfurt ve
Cloudflare Containers uzerinde hazirlamak; gercek finans verisini aciklanamayan bir
kurus fark olmadan, geri donulebilir bir bakim penceresinde tasimak.

Bu plan hazirlik ve kabul kapilaridir. PostgreSQL hesabi acmak, cloud kaynagi yaratmak
ve gercek veri yuklemek ayri ve acik uygulama adimlaridir.

Guncel dilim durumu, `GECTI` kanitlari ve siradaki is yalniz
`POSTGRESQL_GECIS_ANA_TAKIP_PLANI.md` dosyasinda tutulur. Bu belgedeki PG numaralari
operasyon kapilaridir; domain ilerleme anahtari degildir.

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

Kararlar `POSTGRESQL_GUVENLIK_VE_VERI_YONETISIMI.md` dosyasinda kilitlidir: cloud RPO
5 dakika, RTO 60 dakika, PITR 30 gun ve tablo/alan bazli PII matrisi.

Kabul:

- Tablo/kolon standardi onayli.
- Kullanici audit, ID/UUID, para, tarih ve secici yasam dongusu politikalari acik.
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

- Kisi, kullanici, IdP esleme, temporal rol/yetki ve denetim tablolarini ekle.
- Credentialless teknik kullanicilari iki asamali bootstrap ile ekle.
- Kurum, finansal urun, sahiplik ve maskeli referans modelini ekle.
- Banka hesabi, kart hesabi, fiziksel/sanal kart ve ek hesap uzantilarini ekle.
- Versiyonlu kredi odeme plani, taksit bileseni, odeme olayi ve dagitimini ekle.
- Kisiler arasi borc, kullandirim, odeme ve degerleme tablolarini ekle.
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
- Her tablonun sozlugunde gereken FK/CHECK/UNIQUE, audit ve yasam dongusu testlidir.
- Backfill ikinci calismada yeni satir uretmez.
- `aktor_id`, `public_id` ve kimliksiz bag tablosu yeni semada yoktur.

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
- Kredi/taksitleri versiyonlu plan ve odeme dagitimi modeline tasi.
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

1. Teknik kullanici bootstrap, insan kullanici ve temporal RBAC.
2. Kisi, kurum, personel, istihdam.
3. Kategori, isyeri, kural ve referanslar.
4. Kaynak dosya, isleme ve kaynak kayit.
5. Finansal urun, hesap, kart, kredi planlari ve kisi borclari.
6. Canonical islem, islem ayaklari/bilesenleri ve kaynak baglari.
7. Bordro, kalem, ucret ve yan hak.
8. Borc snapshot ve plan kalemleri.
9. Mutabakat ve audit olaylari.

ETL kurallari:

- Parametreli SQL/SQLAlchemy kullanilir; SQL metni string birlestirme yok.
- Her kaynak satirinin hedef kimligi mapping tablosu veya manifestte tutulur.
- Yeni kayit UUIDv4, legacy backfill sabit namespace UUIDv5 kullanir.
- Batch checkpoint ve dry-run desteklenir.
- Gercek degerler konsola yazilmaz; yalniz sayi, hash ve invariant sonucu loglanir.
- Aktarim sonu identity sequence'leri ayarlanir.

Kabul:

- Ayni snapshot ikinci kez aktarildiginda yeni hedef kayit yok.
- Yetim FK sifir.
- Kaynak manifest hash'leri ayni.
- Bir kurus aciklanamayan fark yok.
- Kaynak ve hedef UUID set hash'leri tekrar calistirmada ayni.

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
6. Sureli salt-okunur kabul penceresini tamamla.
7. Yazma profilini PostgreSQL'e cevir.
8. Yakindan izleme penceresini baslat.

Rollback:

- Cloud'da yeni kullanici yazisi yoksa URL/config SQLite'a geri alinir.
- Yeni cloud yazisi varsa geriye sessizce donulmez. Test edilmis delta export/ters
  aktarim uygulanir veya onayli forward-fix karari kullanilir.
- SQLite kesim kopyasi degistirilmeden saklanir.
- Cutover manifesti sema revision, kaynak hash, satir sayisi, UUID set hash'i ve
  finans invariant hash'ini icerir.

## 4. Finansal dogrulama matrisi

| Alan | Dogrulama |
| --- | --- |
| Kaynak | dosya/kayit sayisi, SHA-256, sira no unique |
| Islem | tur/ay/para birimi toplami, kaynak bagi, yetim hesap/kategori |
| Transfer | kaynak-hedef, iki defa raporlanmama, kurum ici netleme |
| Iade | gelir olmama, net gider azaltma |
| Kart | harcama, odeme, faiz, taksit ve limitin ayri kalmasi |
| Kredi | anapara, faiz, vergi, kalan anapara ve taksit denklemi |
| Kisi borcu | asil birim, kullandirim-odeme, kur/fiyat ve TL degerleme |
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

## 6. Cloud kaynagi oncesi karar durumu

1. Hedef veri kaybi toleransi: RPO en fazla 5 dakika.
2. Hedef geri donus suresi: RTO en fazla 60 dakika.
3. PITR/yedek saklama: en az 30 gun; haftalik 12 sifreli mantiksal nokta.
4. PII kapsami ve gereksiz alanlar: yonetisim matrisinde tanimli; dogum tarihi ve
   telefon acik domain ihtiyaci yoksa varsayilan NULL.
5. Cloud hesabi/plan maliyet ust siniri: gercek kaynak olusturmadan once kullanicinin
   ayrica onaylayacagi tek kalan harcama kararidir; o zamana kadar limit sifirdir.

## 7. Sirali guvenlik ve gecis kapilari

1. G0: Otorite belgelerinde tek terminoloji; aktif semada `aktor/public_id` yok.
2. G1: Bootstrap ve teknik kullanici threat modeli iki DB'de testli.
3. G2: Access JWT, `(issuer, subject)`, audience ve rebind sozlesmesi testli.
4. G3: Temporal RBAC, varsayilan deny ve endpoint/use-case yetki matrisi testli.
5. G4: Append-only DB yetkileri, audit JSON allowlist ve PII matrisi tamam.
6. G5: UUIDv4/v5 ve idempotent migration kimlik sozlesmesi tamam.
7. G6: SQLite/PostgreSQL parity, failure injection ve ETL resume tamam.
8. G7: Restore, cutover ve rollback/forward-fix game day basarili.

G0-G5 bitmeden D1 fiziksel sema; G6-G7 bitmeden gercek cloud veri cutover'i yapilmaz.
