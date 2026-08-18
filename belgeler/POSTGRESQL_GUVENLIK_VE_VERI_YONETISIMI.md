# PostgreSQL Guvenlik ve Veri Yonetisimi Sozlesmesi

## 1. Kapsam ve kararlar

Bu belge PostgreSQL cloud provasi ve cutover oncesi zorunlu guvenlik/operasyon
otoritesidir. Ilk faz tek guvenilir kisisel kasa kapsamidir; ikinci interaktif kullanici
veya ayri hane gelmeden tenant kolonu eklenmez. Ikinci guvenilmeyen kullanici oncesi
veri kapsami ve yatay yetki testleri yeni kabul kapisidir.

- Cloud RPO: en fazla 5 dakika.
- Cloud RTO: en fazla 60 dakika.
- PITR saklama: en az 30 gun.
- Sifreli mantiksal yedek: haftalik, 12 geri donus noktasi.
- Uygulama/audit logu: 30 gun; secret ve tam finansal referans yazilmaz.
- Maliyet: gercek kaynak olusturma ve ucretli plan secimi kullanicinin ayrica onaylayacagi
  harcama kapisidir. Bu onaydan once yinelenen cloud maliyeti sifirdir.

## 2. PII ve saklama matrisi

| Veri | Sinif | Amac | Erisim | Maskeleme | Saklama / silme etkisi |
| --- | --- | --- | --- | --- | --- |
| Kisi adi | Kisisel | Sahiplik, hamil, kisi borcu | Finans yoneticisi | Liste disinda gerekirse bas harf | Iliski/kanit omru; talepte anonimlestirme |
| E-posta, telefon | Kisisel | Giris esleme/iletisim | Kullanici yoneticisi | Log/API ozetinde maskeli | Hesap omru + 1 yil; sonra anonim |
| Dogum tarihi | Kisisel-yuksek | Yalniz acik domain ihtiyaci | Kullanici yoneticisi | Varsayilan API'de yok | Varsayilan NULL; gereksizse toplanmaz |
| Access issuer/subject | Kimlik | Degismez IdP esleme | Sistem yoneticisi | Subject hash'i auditte | Bag gecmisi hesap omru + 2 yil |
| Banka/kart/IBAN referansi | Finansal-yuksek | Urun ve hareket mutabakati | Finans yoneticisi | Yalniz maskeli son hane | Finans kaniti ile 10 yil |
| Hareket aciklamasi/karsi taraf | Finansal+kisisel | Siniflandirma ve kanit | Finans yoneticisi | Logda yok; listede sinirli | 10 yil; anonimlestirme duzeltme zinciriyle |
| Bordro/ucret/yan hak | Cok yuksek | Ucret kaniti ve rapor | Bordro yetkisi | Genel raporda toplu | 10 yil; ham belgeyle ayni politika |
| Ham PDF/Word/fotograf | Cok yuksek | Kanit ve yeniden isleme | Belge/bordro yetkisi | API'de icerik yok | 10 yil; private R2, talepte tombstone + expiry |
| Karantina belgesi | Cok yuksek | Eksik veriyi duzeltme | Belge yetkisi | Liste yalniz durum/uyari | 90 gun; karar yoksa silme adayi raporu |
| Denetim olayi | Guvenlik | Kim neyi ne zaman yapti | Sistem yoneticisi | Allowlist ozet | En az 2 yil, append-only |
| Operasyon logu | Guvenlik | Hata ve performans | Operasyon | Otomatik redaction | 30 gun |
| PostgreSQL/R2 yedegi | Tum siniflar | Felaket kurtarma | Ayrik operasyon kimligi | Sifreli | PITR 30 gun; haftalik 12 nokta |

Silme istegi canli kayitta anonimlestirme veya tombstone ile uygulanir. Append-only
finansal kanit sessizce degistirilmez; duzeltme/iptal zinciri kurulur. Yedeklerdeki
eski kopya saklama suresi dolunca kaybolur; geri yukleme yapilirsa silme manifesti yeniden
uygulanir. Tam kart, CVV, parola, OTP, token, cookie ve gereksiz tam IBAN hicbir tabloda,
R2 metadata'sinda, audit JSON'unda veya logda tutulmaz.

## 3. Kimlik ve yetki sozlesmesi

- Cloud profili PostgreSQL URL'ye ek olarak Access `issuer`, `audience` ve JWKS URL
  olmadan baslamaz.
- JWT yalniz RS256 allowlist'iyle; imza, `iss`, `aud`, `iat`, `exp`, `sub` ve varsa
  `nbf` kontrol edilerek acilir. E-posta yetki anahtari degildir.
- Kalici esleme `(issuer, subject)` etkin tekilligiyle yapilir. Rebind eski bagi
  sonlandirip yeni tarihsel satir ve append-only audit olayi uretir.
- Teknik kullanici IdP bagi veya interaktif rol alamaz. Worker olayinda yuruten teknik,
  varsa tetikleyen insan kullanicidir.
- Her API endpoint'i `ENDPOINT_YETKI_MATRISI` icinde olmak zorundadir. Bilinmeyen endpoint
  cloud profilinde varsayilan olarak reddedilir.
- Rol/yetki ve kullanici/rol araliklari cakismayamaz, fiziksel silinemez. Yetki kodu
  deployment katalogudur ve degistirilemez.

## 4. Denetim ve secret kurallari

`denetim_olayi` DB tetikleyicisi ve app rol grant'iyle UPDATE/DELETE'e kapalidir.
Audit JSON yalniz `guvenlik.denetim.OLAY_ALAN_ALLOWLIST` alanlarini ve 4096 bayti kabul
eder. Token, cookie, parola, CVV, tam IBAN, kart numarasi ve ham veri reddedilir.
Uygulama log filtresi PostgreSQL parolasini, anahtar-deger secret'larini ve tam IBAN'i
maskeler. Gercek cloud URL'leri sadece Cloudflare/Neon secret store ve yerel Git disi
env'de bulunur.

## 5. PostgreSQL roller

- `akilli_kasa_migration`: schema USAGE/CREATE; DDL yalniz kontrollu migration isinde.
- `akilli_kasa_app`: schema USAGE ve gerekli DML; DDL yok; audit ve snapshotlarda
  UPDATE/DELETE yok.
- `akilli_kasa_readonly`: SELECT; DML ve DDL yok.

Uc rol `NOSUPERUSER`, `NOCREATEDB`, `NOCREATEROLE`, `NOINHERIT`tir. Cloud container
yalniz app secret'ini alir; migration ve readonly secret'lari container runtime'ina
verilmez.

## 6. Kabul kanitlari

- SQLite ve PostgreSQL'de bootstrap, teknik/insan ayrimi, temporal cakisma, tarihsel
  silme yasagi, UUID ve append-only tetikleyicileri testlidir.
- Access token testleri yanlis imza/issuer/audience/sureyi reddeder.
- Tum API endpoint isimleri yetki matrisiyle bire bir testlidir.
- Log redaction ve audit allowlist/boyut testleri vardir.
- Yerel PostgreSQL'de uc rol kontrati `scripts/postgres_roles.py` ile tekrar calisabilir.
