# V2 Kabul Matrisi

**Durum:** FAZ A BAGLAYICI — FAZ B VE C DURUMLARI ISLENDI (2026-08-26)
**Otorite:** [V2_MIMARI_KARARLARI.md](V2_MIMARI_KARARLARI.md) > bu belge.

Bu belge her kullanici beklentisini; kaynak dosya ailesine, domaine,
parser'a, API'ye, UI'ya, zorunlu teste ve kabul kanitina baglar.
Faz ilerledikce **Durum** sutunu guncellenir.

**Durum degerleri:** `TASARLANDI` (Faz A), `UYGULANDI`, `DOGRULANDI`, `KABUL`.

---

## 1. Ana kullanici beklentileri

### G-01 — Tum banka, kart ve kredi hareketleri

| Alan | Deger |
|---|---|
| **Kullanici beklentisi** | "Butun banka, kart ve kredi hareketlerimi tek yerde gormek istiyorum." |
| **Kaynak dosya ailesi** | `BANKA_HESAP_EKSTRESI_PDF`, `KART_EKSTRESI_PDF`, `KART_DONEM_ICI_HAREKETLER_PDF`, `KREDI_ODEME_PLANI_XLSX` |
| **Domain/tablo** | `islem`, `islem_ayagi`, `islem_kaynagi`, `hesap_ekstresi_satiri`, `kart_ekstresi_satiri`, `kredi_odeme_olayi` |
| **Parser/validator** | `HalkbankHesapEkstresiPdfParserV2`, `IsbankHesapEkstresiPdfParserV2`, `HalkbankKartEkstresiPdfParserV2`, `IsbankKartEkstresiPdfParserV2`, `IsbankKartDonemIciPdfParserV2` / `V-H1..V-H6`, `V-K1..V-K7` |
| **API** | `GET /api/v2/hareketler` |
| **UI** | Hareketler ekrani |
| **Zorunlu test** | `T-01..T-08` her aile icin; `G5` kapsam dagilimi; `I-C1` |
| **Kabul kaniti** | Kapsam raporu: hesap+kart+kredi aileleri icin `beklenen = islenen + atlanan` |
| **Faz** | D, E, F |
| **Durum** | `TASARLANDI` |

### G-02 — Hareketin hangi fiziksel/sanal/ek karttan geldigi

| Alan | Deger |
|---|---|
| **Kullanici beklentisi** | "Bu harcama asil kartimdan mi, ek karttan mi, sanal karttan mi?" |
| **Kaynak dosya ailesi** | `KART_EKSTRESI_PDF`, `KART_DONEM_ICI_HAREKETLER_PDF` |
| **Domain/tablo** | `kart`, **`kart_ekstresi_satiri.kart_id`**, `islem_ayagi.kart_id`, `kaynak_kayit.bolum_baglami` |
| **Parser/validator** | `IsbankKartEkstresiPdfParserV2` bolum baglami durum makinesi / `V-K2`, `card_section_context_persistence` |
| **API** | `GET /api/v2/kartlar/{uuid}/hareketler`, `GET /api/v2/kart-hesaplari/{uuid}/hareketler` |
| **UI** | Urun detayi "Kartlar" bolumu + tekil kart filtresi + `kapsam_uyarisi` |
| **Zorunlu test** | Bolum basligi olmayan ekstre -> `KART_BELIRSIZ`, satir kaybi yok; `G1.11` bilesik FK; `I-C5` |
| **Kabul kaniti** | Ek kart filtresi yalniz o kartin satirlarini doner; `kart_belirsiz_satir` sayaci arayuzde gorunur |
| **Faz** | B, D, F |
| **Durum** | `TASARLANDI` |

> Bu satir Faz A'nin en somut sema karari olan K-06'ya dayanir.
> Bugun `kart_ekstresi_satiri` `kart_id` tasimamaktadir (B-11).

### G-03 — Arti/eksi urun hareket defteri

| Alan | Deger |
|---|---|
| **Kullanici beklentisi** | "Her urunde neyin girdigini, neyin ciktigini dogru isaretle gormek istiyorum." |
| **Kaynak dosya ailesi** | Butun `AUTHORITATIVE_STATEMENT_SOURCE` aileleri |
| **Domain/tablo** | `islem_ayagi` (`yon`, `tutar > 0`), `islem.olay_turu` |
| **Parser/validator** | `signed_amount_direction_policy`, `signed_suffix_semantics` |
| **API** | `GET /api/v2/hareketler?urun=<uuid>` |
| **UI** | Urun detayi "Hareket defteri"; transfer etiketi (`U-04`) |
| **Zorunlu test** | `I-C2`, `I-C3`, `I-C4`; veri modeli 9.4 Ornek 1-6 |
| **Kabul kaniti** | Banka `-`/kart `+` gorunumu; transfer donem giderine girmiyor |
| **Faz** | B, D, F |
| **Durum** | `TASARLANDI` |

### G-04 — Toplam borc ve kalan odeme

| Alan | Deger |
|---|---|
| **Kullanici beklentisi** | "Toplam ne kadar borcum var, ne kadari kaldi?" |
| **Kaynak dosya ailesi** | `KART_EKSTRESI_PDF`, `KREDI_ODEME_PLANI_XLSX`, `KREDI_DURUM_GORUNTUSU`, `KART_DURUM_GORUNTUSU`, `KISI_BORCU_GORSEL_KANITI` |
| **Domain/tablo** | `borc_goruntusu`, `borc_goruntusu_kalemi`, `yukumluluk_donemi`, `kredi_plan_taksiti` |
| **Parser/validator** | `V-L1..V-L7`, `limit_debt_identity`, `snapshot_time_required` |
| **API** | `GET /api/v2/dashboard`, `GET /api/v2/yukumluluklar` |
| **UI** | Genel Bakis ozeti; `mutabakat_farki` blogu |
| **Zorunlu test** | `I-K1..I-K6`, `I-S6`; kalan tutar formulu (veri modeli 12.2) |
| **Kabul kaniti** | Kalan tutar onayli dagitimlardan turetiliyor, kolon olarak saklanmiyor |
| **Faz** | B, D, E |
| **Durum** | `TASARLANDI` |

### G-05 — Yaklasan odemeler ve bildirim zamani

| Alan | Deger |
|---|---|
| **Kullanici beklentisi** | "Ne zaman ne odeyecegimi ve bana ne zaman hatirlatilacagini gormek istiyorum." |
| **Kaynak dosya ailesi** | `KART_EKSTRESI_PDF`, `KART_TAKSIT_GORUNTUSU`, `KREDI_ODEME_PLANI_XLSX`, `KREDI_DURUM_GORUNTUSU`, `KISI_BORCU_GORSEL_KANITI` |
| **Domain/tablo** | `yukumluluk`, `yukumluluk_donemi`, `yukumluluk_islem_eslesmesi`, `hatirlatma_kurali`, `bildirim_teslimati` |
| **Parser/validator** | `due_date_ordering`, `next_installment_date_amount_pair`, `V-K7` |
| **API** | `GET /api/v2/yaklasan-odemeler`, `GET /api/v2/takvim` |
| **UI** | Yaklasan Odemeler ekrani; `BELIRSIZ` grubu ayri gosterilir (`U-05`) |
| **Zorunlu test** | `bildirim_teslimati` unique kisiti (idempotency); vade saati yoksa `null` doner, uydurulmaz |
| **Kabul kaniti** | Ayni occurrence + kural icin ikinci bildirim uretilmiyor; `PlanKalemi` kullanilmiyor |
| **Faz** | B, D, F |
| **Durum** | `TASARLANDI` |

### G-06 — Kredi ve kart taksitleri

| Alan | Deger |
|---|---|
| **Kullanici beklentisi** | "Kredi ve kart taksitlerimin planini, kacinci taksitte oldugumu gormek istiyorum." |
| **Kaynak dosya ailesi** | `KREDI_ODEME_PLANI_XLSX`, `KART_TAKSIT_GORUNTUSU`, `KART_EKSTRESI_PDF` |
| **Domain/tablo** | `kredi_odeme_plani`, `kredi_plan_taksiti`, `kredi_taksiti_bileseni`, `kart_taksit_plani`, `kart_taksiti`, `kart_taksit_yansimasi` |
| **Parser/validator** | `HalkbankKrediOdemePlaniXlsxParserV2`, `IsbankKartTaksitGorselParserV1` / `V-L3..V-L6`, `installment_sequence_contiguous` |
| **API** | `GET /api/v2/krediler/{uuid}` |
| **UI** | Urun detayi "Taksitler" bolumu |
| **Zorunlu test** | `I-K1..I-K6`; ayrismayan maliyet icin bilesen satiri yazilmiyor (`0` yazilmiyor) |
| **Kabul kaniti** | Plan revizyonu append-only; eski revizyon `ARSIV` durumunda korunuyor |
| **Faz** | B, D |
| **Durum** | `TASARLANDI` |

> Bugun taksitler her importta silinip yeniden yaziliyor (B-20) ve
> `faiz`/`kkdf`/`bsmv` `0` olarak uyduruluyor (B-18).

### G-07 — Kisi borcu zaman cizgisi

| Alan | Deger |
|---|---|
| **Kullanici beklentisi** | "Kime ne kadar borc verdim, ne kadari geri geldi, ne zaman?" |
| **Kaynak dosya ailesi** | `KISI_BORCU_GORSEL_KANITI` |
| **Domain/tablo** | `kisi_borc_iliskisi`, `kisi_borc_kullandirimi`, `kisi_borc_odeme_olayi`, `kisi_borc_degerleme_goruntusu`, `deger_birimi` |
| **Parser/validator** | `KisiBorcuGorselParserV1` / `V-B1..V-B5` |
| **API** | `GET /api/v2/kisi-borclari/{uuid}` |
| **UI** | Kisi Borclari ekrani; zaman cizgisi |
| **Zorunlu test** | `I-B1..I-B3`; taraf onay kapisi; gecersiz tarih tahmin edilmiyor |
| **Kabul kaniti** | Kisi eslestirmesi manuel onay kaydiyla; kur x miktar = TL kimligi saglaniyor |
| **Faz** | B, D, F |
| **Durum** | `TASARLANDI` |

### G-08 — Bordro gecmisi (2022-2026)

| Alan | Deger |
|---|---|
| **Kullanici beklentisi** | "2022'den bugune butun bordrolarimi gormek istiyorum." |
| **Kaynak dosya ailesi** | `BORDRO_PDF`, `UCRET_ARTISI_BILDIRIMI_PDF`, `PRIM_OZEL_ODUL_BILDIRIMI_PDF` |
| **Domain/tablo** | `personel`, `istihdam`, `ucret_sozlesmesi`, `bordro_kaydi`, `bordro_kalemi`, `bordro_yan_hak`, `ucret_bildirimi_kaniti`, `bordro_odeme_eslesmesi` |
| **Parser/validator** | `InnovanceBordroPdfParserV2`, `UcretArtisiBildirimParserV2`, `PrimOzelOdulBildirimParserV2` / `V-P1..V-P6` |
| **API** | `GET /api/v2/bordrolar`, `GET /api/v2/bordrolar/{uuid}` |
| **UI** | Bordrolar ekrani; `kapsam.ice_aktarilmayan` blogu |
| **Zorunlu test** | `GET /api/v2/bordrolar?yil=2022` **200 doner** (bugun 422 donuyor); `I-P1`, `I-P3` |
| **Kabul kaniti** | 44 bordro ice aktarildi; 2022-09 acikca `ICE_AKTARILMAYACAK` olarak listelendi |
| **Faz** | B, D, E, F |
| **Durum** | `TASARLANDI` |

> **Kullanici karari:** 2022 Eylul fotografli bordrosu kapsam disidir.
> Beklenen 45 belgeden 44'u ice aktarilir; 1'i kaynak kaydi ve
> siniflandirmasiyla sistemde kalir fakat finansal kayit uretmez.

### G-09 — Yatirim extension point

| Alan | Deger |
|---|---|
| **Kullanici beklentisi** | "Ileride yatirimlarimi da buraya baglayabilmeliyim." |
| **Kaynak dosya ailesi** | (Faz A'da kaynak yok) |
| **Domain/tablo** | `yatirim_hesabi`, `yatirim_araci`, `yatirim_islemi`, `yatirim_lotu`, `yatirim_pozisyon_goruntusu`, `piyasa_fiyati` |
| **Parser/validator** | Faz G |
| **API** | `GET /api/v2/yatirimlar` (feature flag, kapaliyken 404) |
| **UI** | Yatirimlar ekrani (feature flag) |
| **Zorunlu test** | Flag kapaliyken 404; sema `alembic upgrade head` ile kuruluyor |
| **Kabul kaniti** | Tablolar mevcut ve bos; hicbir baska domain bu tablolara bagimli degil |
| **Faz** | B (sema), G (islevsellik) |
| **Durum** | `TASARLANDI` |

### G-10 — Ajan/harness oneri ve onay siniri

| Alan | Deger |
|---|---|
| **Kullanici beklentisi** | "Bir ajan bana oneri verebilsin ama iznim olmadan hicbir seyi degistirmesin." |
| **Kaynak dosya ailesi** | (Faz A'da kaynak yok) |
| **Domain/tablo** | `ajan_baglanti_profili`, `ajan_calistirma`, `onerim_istegi`, `onerim`, `onerim_kaniti`, `onerim_onayi` |
| **Parser/validator** | Faz G |
| **API** | `GET /api/v2/oneriler` (feature flag) |
| **UI** | Oneriler ekrani (feature flag) |
| **Zorunlu test** | `I-A1..I-A5`; `erisim_modu` varsayilani `SALT_OKUNUR`; `gonderilen_baglam` P3 alan icermiyor |
| **Kabul kaniti** | Kanitsiz oneri yazilamiyor; onaysiz finansal degisiklik imkansiz |
| **Faz** | B (sema), G (islevsellik) |
| **Durum** | `TASARLANDI` |

### G-11 — Veri kaynagi ve kanit gorunurlugu

| Alan | Deger |
|---|---|
| **Kullanici beklentisi** | "Bu rakam nereden geliyor? Hangi belgenin hangi sayfasindan?" |
| **Kaynak dosya ailesi** | Tumu |
| **Domain/tablo** | `kaynak_dosya`, `kaynak_isleme`, `belge_siniflandirma`, `kaynak_kayit` (`sayfa_no`, `konum_kaniti`), `islem_kaynagi` |
| **Parser/validator** | `P-08` (sayfa + bbox + ham alan kaniti) |
| **API** | `GET /api/v2/hareketler/{uuid}` (`kanitlar` blogu), `GET /api/v2/kaynaklar/{uuid}` |
| **UI** | Kanit paneli; `U-01` kanitsiz rakam gosterilmez |
| **Zorunlu test** | `G7.6` kanitsiz islem = 0; `G7.7`, `G7.8`; P3 alan API cevabinda yok |
| **Kabul kaniti** | Her hareketten sayfa ve konum kanidina drilldown calisiyor |
| **Faz** | B, C, F |
| **Durum** | `TASARLANDI` |

### G-12 — Guvenli sifirdan import

| Alan | Deger |
|---|---|
| **Kullanici beklentisi** | "Gerekirse her seyi sifirdan, kaynak belgelerimden yeniden kurabilmeliyim." |
| **Kaynak dosya ailesi** | 81 dosyanin tamami |
| **Domain/tablo** | Tumu |
| **Parser/validator** | `ImportOrkestratoru` / `O-01..O-06`, 4 katmanli idempotency |
| **API** | `GET /api/v2/importlar`, `GET /api/v2/importlar/{uuid}` |
| **UI** | Belge ve Ice Aktarma Merkezi |
| **Zorunlu test** | `G3` dry-run, `G5` ilk import, `G6` sifir yeni kayit, `T-08` NFC/NFD |
| **Kabul kaniti** | Ikinci kosuda butun sayaclar 0; kapsam raporu 77 islenen / 4 atlanan |
| **Faz** | C, E |
| **Durum** | `TASARLANDI` |

---

## 2. Teknik kabul kalemleri

| ID | Gereksinim | Domain/tablo | Test | Kanit | Faz | Durum |
|---|---|---|---|---|---|---|
| `T-01` | Legacy tablolar V2 semasinda bulunmuyor | — | `G1.13` | 95 tabloluk V2 semasinda legacy ad yok; sozlesme testi dogruluyor | B | **`DOGRULANDI`** |
| `T-02` | Tek Alembic head, ayri lineage | `migrations_v2` | `G1.1`, `G1.2` | `migrations_v2` tek base tek head; eski lineage'a revision eklenmedi | B | **`DOGRULANDI`** |
| `T-03` | Production runtime'da dialect dallanmasi yok | `v2/oturum.py` | `dialect.name` aramasi bos | V2 paketinde dallanma yok; SQLite baglantisi `ValueError` ile reddediliyor | B | **`DOGRULANDI`** |
| `T-04` | `kaynak_kayit` unique anahtari `(kaynak_isleme_id, sira_no)` | `kaynak_kayit` | `G1.12` | Canli DB testi: yeni isleme ayni `sira_no` ile kendi satirini uretti | B | **`DOGRULANDI`** |
| `T-05` | `IMMUTABLE` tablolarda UPDATE/DELETE trigger'i calisiyor | 20 tablo | `G1.9`, `G7.2` | 58 tetikleyici kurulu; canli DB'de `EXCEPTION` firlatiyor. Uygulama rolu ayrica grant almiyor (G1.19) | B | **`DOGRULANDI`** |
| `T-06` | Sayfa bazli OCR fallback | `ice_aktarma/cikarici.py` | Karma belge fixture'i | Karma PDF'te metinli sayfa METIN_KATMANI, taranmis sayfa OCR isaretlendi | C | **`DOGRULANDI`** |
| `T-07` | Merkezi surumlu regex registry | `ice_aktarma/desen_registry.py` | Kayitsiz desen `KeyError` veriyor | 17 ortak desen; her biri surum, validator bagi ve sentetik ornek tasiyor | C | **`DOGRULANDI`** |
| `T-08` | OCR ve alan guveni ayri | `kaynak_kayit`, `HamSatir` | `P-06` | OcrGuvenEsigi iki ayri esik uyguluyor; OCR satiri guvensiz olusturulamiyor | C | **`DOGRULANDI`** |
| `T-09` | Anahtarli HMAC cozumleme | `finansal_urun_referansi`, `v2/gizli_anahtar.py` | `G2.4` | Sema + anahtar yonetimi tamam: Keychain birincil, 0600 dosya fallback; anahtar repo ve DB disinda | B, C | **`DOGRULANDI`** |
| `T-10` | Tam kimlikleyici hicbir kolonda acik degil | Tumu | Sema taramasi + `R-01` | Sema tarafinda dogrulandi: yalniz `CHAR(4)` son dort ve HMAC; dosya adi/yolu sifreli. Parser tarafi Faz C | B, C | `UYGULANDI` |
| `T-11` | NFC yol normalizasyonu | `ice_aktarma/manifest.py` | NFD/NFC fixture | Gercek kokte NFC olmadan 69 dosya katalog disi gorunuyor, normalize sonrasi fark sifir | C | **`DOGRULANDI`** |
| `T-12` | Parser commit/delete yapmiyor | `ice_aktarma/sozlesme.py` | `P-11`, `P-12` | Protokol veritabani almiyor; islem sinirini yalniz orkestrator yonetiyor | C | **`DOGRULANDI`** |
| `T-13` | mypy paket kokunu kapsiyor | `pyproject.toml` | `mypy` kapsam sayaci | 25 -> 50 dosya; `src/akilli_kasa/v2` tamami dahil. Legacy moduller hala disarida | B | `UYGULANDI` (kismi) |
| `T-14` | PostgreSQL testleri atlanmiyor | `tests/entegrasyon` | `G1.15` | V2 sozlesme testlerinin atlanan sayisi 0; baglanti yoksa acik hatayla basarisiz. Legacy 4 skip Faz E'de kalkacak | B | **`DOGRULANDI`** (V2 icin) |
| `T-15` | Parser/validator kapsami >= %90 | `ice_aktarma/**` | `G4.4` | Butun moduller >= %90; toplam %94 | C | **`DOGRULANDI`** |
| `T-16` | Frontend moduler; dosya <= 400 satir | `arayuz/kod/**` | `F-02`, `F-03` | Arayuz testi | F | `TASARLANDI` |
| `T-17` | Responsive ve a11y kriterleri | Arayuz | `RS-01..RS-05`, `E-01..E-10` | Genisletilmis `test_arayuz_responsive.py` | F | `TASARLANDI` |
| `T-18` | Global 2026 tarih tabani yok | `v2` sema, `analiz`, `api` | `?yil=2022` 200 doner | V2 semasinda 2026 tabani yok (`donem_yili BETWEEN 1900 AND 2999`); API karsiligi Faz F | B, F | `UYGULANDI` (sema) |
| `T-19` | Finans disi arsiv canonical akista yok | `belge_siniflandirma` | Trigger testi | Canli DB: `NON_FINANCIAL_ARCHIVE` ve `ICE_AKTARILMAYACAK` reddedildi, `AUTHORITATIVE_STATEMENT_SOURCE` kabul edildi | B | **`DOGRULANDI`** |
| `T-20` | Manuel onaylar reset'te korunuyor | Ayri export | Faz C tasarimi | Export/import tur-tur dogrulaniyor | C | `TASARLANDI` |

---

## 3. Guvenlik ve gizlilik kabul kalemleri

| ID | Gereksinim | Test | Kanit | Faz | Durum |
|---|---|---|---|---|---|
| `S-01` | P3 alan hicbir API cevabinda yok | Sema + uc testi | Response semasinda P3 alan yok | F | `TASARLANDI` |
| `S-02` | P2/P3 alan loglanmiyor | `R-03` filtresi | Log filtresi testi | B | `TASARLANDI` |
| `S-03` | Denetim ozeti allowlist'ten geciyor | Mevcut test korunur | `DenetimOzetiHatasi` firlatiyor | B | `TASARLANDI` |
| `S-04` | Uygulama rolu DDL tasimiyor | `G1.16` | Uygulama rolu DDL almadi; migration rolu CREATEDB tasimiyor (restore denemesinde dogrulandi) | B | **`DOGRULANDI`** |
| `S-05` | Uygulama rolu eski DB'ye baglanamiyor | `G1.18` | Baglanti reddi | E | `TASARLANDI` |
| `S-06` | RAR arsiv guvenligi (`A-01..A-07`) | Sentetik saldiri senaryolari | traversal, symlink, uye sayisi, boyut ve bomba korumalari calisiyor; iki gercek RAR uye acilmadan envanterlendi | C | **`DOGRULANDI`** |
| `S-07` | Destructive komut token'siz calismiyor | Script testi | Cikis kodu 1, yazma yok | E | `TASARLANDI` |
| `S-08` | Ajan P3 alan almiyor | `I-A4` | `gonderilen_baglam` denetimi | G | `TASARLANDI` |
| `S-09` | Gercek veri Git'e girmiyor | `.gitignore` + tarama | Ozel katalog ve belge koku ignore'da | A | **`DOGRULANDI`** |
| `S-10` | Gercek mutlak yol log/env/Git'te yok | Tarama | `R-06` | A | **`DOGRULANDI`** |

---

## 4. Faz A kabul kriterleri karsiligi

| Faz A kriteri | Karsilik | Durum |
|---|---|---|
| Kod, migration, API, parser, script, test ve UI katmanlari gercek dosyalardan incelendi | Kanitlar bolum 1-11, 31 bulgu | **`DOGRULANDI`** |
| Legacy/target/dialect ayrimi tablo ve servis duzeyinde belgelendi | Kanitlar bolum 3, B-05, B-30 | **`DOGRULANDI`** |
| Temiz V2 PostgreSQL rebaseline baglayici karara donustu | Kararlar K-01 | **`DOGRULANDI`** |
| Butun minimum domain/tablo envanteri tanimlandi | Veri modeli bolum 3-14, 16, 17 | **`DOGRULANDI`** |
| Kart ekstre satirinda kart kimligi ve section-context kurali | Veri modeli 7.1, karar K-06 | **`DOGRULANDI`** |
| Yukumluluk, donem, odeme eslesmesi, kalan tutar, hatirlatma, bildirim | Veri modeli bolum 12, karar K-07 | **`DOGRULANDI`** |
| 81 ozel dosya ailesinin parser ve hedef eslesmesi | Import sozlesmesi bolum 2 | **`DOGRULANDI`** |
| Halkbank kredi XLSX aritmetik invariantlari | Veri modeli 8.3, import 5.3 | **`DOGRULANDI`** |
| Is Bankasi donem ici/ekstre overlap politikasi | Import sozlesmesi 5.2 (V-K6) | **`DOGRULANDI`** |
| 2022-09 OCR bordro profili ve 2022-2026 bordro erisimi | Import 2.1, 5.5; veri modeli bolum 11 | **`DOGRULANDI`** |
| Finans disi XLS/RAR belgeler canonical akistan cikarildi | Import 2.2; veri modeli 5.4 | **`DOGRULANDI`** |
| Yatirim ve ajan/harness extension point'leri guvenli sinirlarla | Veri modeli bolum 14, karar K-10 | **`DOGRULANDI`** |
| V2 API/UI contract'i urun/kart/yukumluluk/source drilldown iceriyor | API sozlesmesi bolum 3, 5.2 | **`DOGRULANDI`** |
| Guvenli reset/import/cutover/rollback kapilari yazildi | Gecis plani G0-G11 | **`DOGRULANDI`** |
| Hicbir gercek PII, belge veya finansal deger Git'e eklenmedi | `S-09`, `S-10` | **`DOGRULANDI`** |
| Hicbir production kod, migration veya gercek veri degisikligi yapilmadi | Yalniz `belgeler/**`, `.github`, `.githooks`, `.gitignore` degisti | **`DOGRULANDI`** |
| `git diff --check` temiz | Her commit oncesi calistirildi | **`DOGRULANDI`** |
| Faz B'ye otomatik gecilmedi | `AKTIF_GOREV.md` durumu | **`DOGRULANDI`** |

---

## 4.1 Faz B uygulama durumu (2026-08-26)

Faz B'de kurulan ve **calisir durumda dogrulanan** yapilar:

```text
95 V2 tablosu, ayri akilli_kasa_v2 veritabaninda
migrations_v2 / alembic_v2.ini  tek base, tek head
320 CHECK, 175 UNIQUE, 157 FK, 437 indeks, 0 float kolon
58 yazma koruma tetikleyicisi (20 IMMUTABLE + 37 APPEND_ONLY + 1 politika)
99 yasam dongusunden turetilmis GRANT ifadesi
7 sistem katalogu, idempotent seed
562 test gecti (205'ten), kapsam %81.31 (%80.00'den)
```

**Faz B'de KAPSAM DISI birakilanlar** (ayri fazlara ait):

| Konu | Neden | Faz |
|---|---|---|
| HMAC anahtari uretimi ve secret store | R-02 karari acik; sema hazir, anahtar yonetimi ayri | B sonu / C |
| Parser, normalizer, validator | Ice aktarma platformu | C |
| Gercek kaynak parser'lari | Kaynak belge ailesi bazli | D |
| Gercek veri importu | Kaynak kanitlardan uretim | E |
| `/api/v2` ve moduler arayuz | API ve UI | F |
| Yatirim ve ajan islevselligi | Sema kuruldu, islevsellik ayri onay gerektiriyor | G |
| Legacy runtime'in emekliye ayrilmasi | Cutover G9'da; legacy bugun calismaya devam ediyor | E |

---

## 5. Faz dagilimi ozeti

| Faz | Kapsam | Bagli kabul kalemleri |
|---|---|---|
| **A** | Mimari kilit (bu calistirma) | `S-09`, `S-10` + butun `TASARLANDI` satirlarin kaynagi |
| **B** | V2 sema ve cekirdek | `T-01..T-05`, `T-09`, `T-10`, `T-13`, `T-14`, `T-18`, `T-19`, `S-02..S-04`, `G-09`/`G-10` sema kismi |
| **C** | Ice aktarma platformu | `T-06..T-08`, `T-11`, `T-12`, `T-15`, `T-20`, `S-06`, `G-11`, `G-12` |
| **D** | Gercek kaynak parser'lari | `G-01..G-08` parser kismi |
| **E** | Gercek import ve cutover | `G-12`, `S-05`, `S-07`, G0-G11 kapilari |
| **F** | API ve moduler UI | `T-16`, `T-17`, `S-01`, `G-01..G-08` UI kismi |
| **G** | Yatirim ve ajan/harness | `G-09`, `G-10` islevsellik, `S-08` |

---

## 6. Acik riskler (kararlar belgesinden takip)

| ID | Baslik | Karar ne zaman | Durum |
|---|---|---|---|
| `R-01` | V2 Alembic lineage yerlesimi | Faz B basi | Oneri: ayri dizin + ayri ini |
| `R-02` | HMAC anahtar yonetimi | Faz C basi | **KAPATILDI**: Keychain birincil, `0600` dosya fallback uygulandi |
| `R-03` | Frontend build araci | Faz F basi | Oneri: native ES modules |
| `R-04` | Bildirim kanali | Faz F | Oneri: yalniz uygulama ici |
| `R-05` | Otomatik mutabakat esikleri | `G5` ciktisi | Oneri: ilk importta otomatik onay kapali |
| `R-06` | Cloud gecisinin korunmasi | Kilitli | K-03 |

---

## Ilgili belgeler

- [V2_MIMARI_KARARLARI.md](V2_MIMARI_KARARLARI.md)
- [V2_HEDEF_VERI_MODELI.md](V2_HEDEF_VERI_MODELI.md)
- [V2_KAYNAK_IMPORT_SOZLESMESI.md](V2_KAYNAK_IMPORT_SOZLESMESI.md)
- [V2_API_VE_ARAYUZ_SOZLESMESI.md](V2_API_VE_ARAYUZ_SOZLESMESI.md)
- [V2_GECIS_RESET_VE_GERI_DONUS_PLANI.md](V2_GECIS_RESET_VE_GERI_DONUS_PLANI.md)
- [V2_MIMARI_INCELEME_KANITLARI.md](V2_MIMARI_INCELEME_KANITLARI.md)
