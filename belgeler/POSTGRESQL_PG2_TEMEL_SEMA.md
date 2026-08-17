# PostgreSQL D1-D2 Temel Sema Kaydi

## Otorite notu

Bu dosyanin onceki PG2 tasarimi gecersizdir. Guncel sema otoritesi
`POSTGRESQL_SEMA_ANAYASASI.md`, hedef harita
`POSTGRESQL_NIHAI_TABLO_TASARIM_PLANI.md` ve uygulama sirasi
`POSTGRESQL_GECIS_VE_DOGRULAMA_PLANI.md` dosyalaridir.

## D1 kimlik ve denetim

- `kisi`, `kullanici`, `kullanici_kimlik_saglayici`
- `rol`, `yetki`, temporal `rol_yetki`, temporal `kullanici_rol`
- append-only `denetim_olayi`
- dogrudan `kullanici` audit baglari; ayri araci kimlik tablosu yok
- yeni kayit icin UUIDv4, legacy aktarim icin deterministik UUIDv5
- iki asamali, uc credentialless teknik kullanicili bootstrap

## D2 kisi borcu ve degerleme

- `deger_birimi`
- `kisi_borc_iliskisi`
- append-only `kisi_borc_kullandirimi`
- append-only `kisi_borc_odeme_olayi`
- append-only `kisi_borc_degerleme_goruntusu`

Ana borc birimi TRY, doviz veya tanimli altin birimi olabilir. TL karsiligi, borcun
kendisi degil; kaynak ve zaman damgasi bulunan bir degerleme goruntusudur. Farkli
birimle odeme yapildiginda hem odenen miktar hem ana borctan dusulen miktar saklanir.

## Dogrulama

- Yerel SQLite upgrade-downgrade-upgrade basarili.
- Gecici PostgreSQL 17 bos sema ve tam migration zinciri basarili.
- Teknik kullanici, IdP, UUID degismezligi ve append-only kurallari testlidir.
- Eksik degerleme paketi ve ayni kisinin iki taraf olmasi reddedilir.
- Gercek finans verisi test fixture'ina veya Git'e eklenmemistir.

## Sonraki dilim

Finansal urun, hesap, kart, kredi, ekstre, canonical hareket ayaklari, bordro ve kaynak
kaniti tablolarinin tablo sozlukleri tamamlanacak; her dilim ayni SQLite/PostgreSQL
kontrat testinden gececektir. Sifir finans farki ve restore tatbikati olmadan cloud
cutover yapilmaz.
