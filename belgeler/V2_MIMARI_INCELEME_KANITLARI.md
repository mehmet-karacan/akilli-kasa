# V2 Mimari Inceleme Kanitlari

Bu belge Faz A'da gercek kod, migration, parser, API, test ve arayuz dosyalari
uzerinden dogrulanan bulgulari kaydeder. Belge iddia degil kanit belgesidir;
her bulgu bir dosya yolu ve satir referansi tasir.

Otorite sirasi ve kardes belgeler icin bkz. [V2_MIMARI_KARARLARI.md](V2_MIMARI_KARARLARI.md).

- Inceleme tarihi: 2026-08-25
- Inceleme baslangic referansi: `main` / `52dcbd3517b6ed67369a79b1c7a35ca4d7185d2a`
- Inceleme yontemi: salt okunur kod okumasi, `alembic` lineage cozumlemesi,
  mevcut test/lint komutlarinin baseline calistirilmasi, ozel kaynak kokunun
  salt okunur SHA-256 dogrulamasi.
- Uretim kodu, migration, gercek veri importu veya veritabani sifirlamasi
  yapilmamistir.

---

## 1. Incelenen gercek kod yollari

| Alan | Yol | Olcu |
|---|---|---|
| Paket tanimi | `pyproject.toml` | 1 dosya |
| Migration lineage | `migrations/versions/*.py` | 24 revision |
| Legacy domain | `src/akilli_kasa/domain/models.py` | 16 tablo |
| Hedef domain | `src/akilli_kasa/{kimlik,kurum,finansal_urun,banka_kart,hareket_hedef,kredi_hedef,kisi_borcu,personel,mutabakat_hedef,rapor_hedef}/models.py` | 74 tablo |
| Parser katmani | `src/akilli_kasa/ice_aktarma/**` | 14 modul |
| Kredi parser | `src/akilli_kasa/kredi/**` | 4 modul |
| Analiz/rapor | `src/akilli_kasa/analiz/service.py` | ~1100 satir |
| API | `src/akilli_kasa/api/routes.py` | 40 endpoint |
| Gecis scriptleri | `scripts/*.py` | 19 script |
| Testler | `tests/**` | 61 dosya |
| Arayuz | `arayuz/index.html` | tek dosya |
| Mevcut belgeler | `belgeler/**` | 26 belge |

Toplam Python dosyasi: 128 (`src` + `scripts`).

---

## 2. Baseline komut ciktilari (maskeli ozet)

Kod degistirilmeden calistirildi.

```text
ruff check .            -> All checks passed!
ruff format --check .   -> 264 files already formatted
mypy                    -> Success: no issues found in 25 source files
pytest --cov            -> 205 passed, 4 skipped, 78 warnings in 46.09s
coverage TOTAL          -> 7431 stmt / 1194 miss / 80.00%  (fail_under = 80)
alembic head            -> e2f4a6b8c901 (tek dogrusal lineage, 24 revision)
```

### Bulgu B-01 — mypy kapsami uygulamanin %20'sinden azini goruyor

`pyproject.toml` `[tool.mypy] files` yalnizca `src/akilli_kasa/config.py`,
`src/akilli_kasa/db` ve `scripts` dizinlerini kapsar. 128 Python dosyasindan
yalnizca 25'i tip denetiminden gecmektedir. Butun domain modelleri, parser'lar,
mutasyon servisleri ve API route'lari tip denetimi disindadir.

**Sonuc:** "mypy strict temiz" ifadesi V2 icin guvence degildir.
V2'de `files` kapsami paket kokune cikarilmalidir.

### Bulgu B-02 — coverage esigi kil payi geciyor

Toplam kapsam tam olarak `80.00%`, esik `fail_under = 80`. Kritik finans
modullerinin kapsami esigin cok altindadir:

```text
src/akilli_kasa/mutabakat/service.py        25%
src/akilli_kasa/kredi/halkbank_excel.py     49%
src/akilli_kasa/kredi/isbankasi.py          55%
src/akilli_kasa/kategorilendirme/service.py 74%
```

Mutabakat motoru — V2'nin kanit zincirindeki en kritik bilesen — bugun
%25 kapsamla calismaktadir.

### Bulgu B-03 — PostgreSQL yolu varsayilan pakette hic test edilmiyor

`pytest -rs` ciktisi, atlanan 4 testin tamaminin PostgreSQL testleri
oldugunu gosterir:

```text
SKIPPED tests/entegrasyon/test_migrations.py:1470
        Gecici PostgreSQL migration testi etkinlestirilmedi
SKIPPED tests/entegrasyon/test_postgresql_app_rolu_duman.py:165
SKIPPED tests/entegrasyon/test_postgresql_pilot_golge_okuma.py:88
SKIPPED tests/entegrasyon/test_postgresql_uyumlulugu.py:19
```

**Sonuc:** Mevcut "PostgreSQL gecisi tamam" belgeleri, varsayilan CI/lokal
kosuda hic calismayan testlere dayanmaktadir. V2'de PostgreSQL testleri
opsiyonel degil zorunlu kapi olmalidir (bkz. G1).

### Bulgu B-04 — CI ile pre-push hook farkli alembic head bekliyordu

```text
.github/workflows/ci-backend.yml : test "$(alembic current)" = "f19b2d4c6e80 (head)"
.githooks/pre-push               : test "$current"          = "e2f4a6b8c901 (head)"
gercek head                      : e2f4a6b8c901
```

CI, 12 revision geride kalmis bir head degerini dogruluyordu; yani migration
kapisi uzun suredir yanlis calisiyordu. Kullanici talimatiyla her iki gate de
bu calistirmada devre disi birakilmistir
(`.github/workflows/*.disabled`, `.githooks/pre-push.disabled`).
Bu, mimari isin degil harici surec yapilandirmasinin bulgusudur.

---

## 3. Legacy / hedef tablo catismalari

Toplam 90 `__tablename__` tanimi bulundu. Bunlarin 16'si `domain/models.py`
icindeki legacy set, 74'u hedef modullerdedir. Ayni kavram icin iki tablo
ayni runtime model setinde yasamaktadir:

| Kavram | Legacy tablo (`domain/models.py`) | Hedef tablo | Modul |
|---|---|---|---|
| Banka hesabi | `hesap` | `banka_hesabi` | `banka_kart` |
| Kredi sozlesmesi | `kredi` | `kredi_sozlesmesi` | `kredi_hedef` |
| Kredi taksiti | `kredi_taksiti` | `kredi_plan_taksiti` | `kredi_hedef` |
| Kategori | `kategori` | `kategori_tanimi` | `mutabakat_hedef` |
| Kural | `kural`, `kural_uygulama` | `kategorilendirme_kurali`, `kural_uygulama_kaydi` | `mutabakat_hedef` |
| Mutabakat adayi | `mutabakat_adayi` | `kayit_mutabakat_adayi` | `mutabakat_hedef` |
| Karsi taraf | `isyeri`, `isyeri_alias` | `karsi_taraf`, `karsi_taraf_aliasi` | `mutabakat_hedef` |
| Bordro | `bordro` | `bordro_kaydi`, `bordro_kalemi` | `personel` |
| Ucret bildirimi | `ucret_bildirimi` | `ucret_bildirimi_kaniti` | `personel` |
| Yan hak | `yan_hak_cuzdani`, `yan_hak_hareketi` | `yan_hak_tanimi`, `bordro_yan_hak` | `personel` |
| Kisi borcu | `borc_kalemi` | `kisi_borc_iliskisi` + 3 tablo | `kisi_borcu` |
| Butce | `plan_kalemi` | (hedef karsiligi yok) | — |

Ayrica `islem` ve `islem_kaynagi` legacy `domain/models.py` icinde kalmis,
`islem_ayagi` ve `islem_bileseni` ise `hareket_hedef` icine tasinmistir.
Yani **canonical hareket modeli iki modul arasinda bolunmus durumdadir**;
`islem` legacy tarafta, ayaklari hedef taraftadir.

### Bulgu B-05 — Uretim parser'i legacy tablolara yaziyor

`src/akilli_kasa/kredi/halkbank_excel.py:83-119` Halkbank kredi odeme planini
`Hesap`, `Kredi` ve `KrediTaksiti` (legacy) tablolarina yazar. Hedef
`kredi_sozlesmesi` / `kredi_odeme_plani` / `kredi_plan_taksiti` tablolari
bu akista hic kullanilmaz.

**Sonuc:** Legacy set olu kod degildir; uretim ice aktarma yolunun tasiyicisidir.
Kademeli sokum mumkun degildir; V2 rebaseline gerekcelidir.

---

## 4. Kaynak kanit zinciri acigi

### Bulgu B-06 — `kaynak_kayit` sayfa ve bounding box kaniti tasimiyor

`src/akilli_kasa/domain/models.py:90-107` alanlari:

```text
sira_no, ham_metin, ham_veri (JSON), islem_zamani, tutar,
para_birimi, aciklama, gonderen, kaynak_hesap_referansi, kayit_turu
```

`sayfa_no` yok, bounding box yok, alan bazli ham kanit yok.
Gorev 7. bolumun "her kaynak satirinda sayfa, bounding box/row ordinal ve ham
alan kaniti bulunmali" sarti bugun karsilanmamaktadir.

### Bulgu B-07 — Yeni parser surumu eski kaydi yapisal olarak ezmek zorunda

`src/akilli_kasa/domain/models.py:92`:

```python
__table_args__ = (UniqueConstraint("kaynak_dosya_id", "sira_no"),)
```

Unique anahtarda `kaynak_isleme_id` yoktur. Ayni dosya yeni bir parser surumuyle
yeniden islendiginde ayni `sira_no` degerleri geri gelir ve kayit **eklenemez**;
mevcut satirin guncellenmesi veya silinmesi gerekir.

Bu, gorevin 4.2 maddesindeki "yeni parser surumu eski sonucu sessizce ezmemeli"
kuralini **sema duzeyinde imkansiz** kilar.

### Bulgu B-08 — Parser kimligi yanlis tabloda tutuluyor

`kaynak_dosya.parser_adi` / `parser_surumu` (`domain/models.py:47-48`) dosya
satirinda tutulur. `kaynak_isleme` tablosu zaten `isleyici_adi`,
`isleyici_surumu` ve `deneme_no` tasir. Dosya seviyesindeki alanlar her yeniden
islemede uzerine yazilir ve hangi surumun hangi satiri urettigi kaybolur.

### Bulgu B-09 — Kaynak dosya gercek yolu ve gercek adi acik metin saklaniyor

```text
kaynak_dosya.orijinal_ad   String(255)
kaynak_dosya.saklanan_yol  String(500)
```

Ozel kaynak kokundeki dosya adlari kurum, urun ve donem bilgisi tasimaktadir.
Bu alanlar bugun maskesiz saklanmaktadir. V2'de gizlilik sinifi ve saklama
politikasi tanimlanmalidir (bkz. V2_HEDEF_VERI_MODELI PII bolumu).

### Bulgu B-10 — `belge_siniflandirma` tablosu hic yok

Gorevin 4.2 zinciri `kaynak_isleme -> belge_siniflandirma -> kaynak_kayit`
gerektirir. Kod tabaninda `belge_siniflandirma`, `kaynak_urun_eslesmesi` ve
`kaynak_kisi_eslesmesi` tablolari bulunmamaktadir. Belge ailesi bilgisi
yalnizca calisma zamaninda parser secimiyle ortuk olarak belirlenmektedir.

---

## 5. Kart mimarisi acigi

### Bulgu B-11 — `kart_ekstresi_satiri` dogrudan `kart_id` tasimiyor

`src/akilli_kasa/hareket_hedef/models.py:214-241` kolonlari:

```text
kart_ekstresi_id, kaynak_kayit_id, sira_no, islem_zamani, satir_turu,
tutar, para_birimi, taksit_sirasi, toplam_taksit, aciklama
```

`kart_id` yoktur. `kart` tablosu (`banka_kart/models.py:164`) fiziksel/sanal
(`kart_formu`) ve asil/ek (`hamil_turu`) ayrimini dogru modeller, fakat ekstre
satiri bu ayrima baglanamaz.

**Sonuc:** "Bu hareket hangi ek karttan geldi?" sorusu mevcut semayla
cevaplanamaz. Gorev 4.5 ve kabul matrisi bu kolonu zorunlu kilar.

### Bulgu B-12 — Bolum baglami (section context) mekanizmasi yok

`src/akilli_kasa/ice_aktarma/isbankasi_kart.py` satir bazli regex ile calisir;
`SANAL KART NO` / `EK KART NO` bolum basliklarini sonraki satirlara tasiyan
bir durum makinesi bulunmamaktadir.

---

## 6. Parser mimarisi acigi

### Bulgu B-13 — PDF OCR all-or-nothing

`src/akilli_kasa/ice_aktarma/belgeler.py`, `PdfParser.parse`:

```python
sayfalar = [(sayfa.extract_text() or "").strip() for sayfa in PdfReader(yol).pages]
ocr = not any(sayfalar)
```

Tek bir sayfada metin katmani varsa **butun belge** OCR'siz kabul edilir.
Karma belgelerde (metin katmanli sayfalar + taranmis sayfalar) taranmis
sayfalar sessizce bos gecilir. Gorev 7'nin "sayfa bazli fallback" sarti
karsilanmamaktadir.

### Bulgu B-14 — Gorsel parser'da kor kirpma koordinatlari

`belgeler.py`, `GorselParser.parse` icinde oransal kirpma degerleri gomulu:

```python
gorsel.crop((int(genislik*0.015), int(yukseklik*0.226),
             int(genislik*0.125), int(yukseklik*0.889)))
```

Bu degerler tek bir ekran goruntusu duzenine gore kalibre edilmistir; farkli
cihaz/cozunurluk/uygulama surumunde sessizce yanlis alan okur. Duzen tespiti
veya capa etiketi tabanli bolge secimi yoktur.

### Bulgu B-15 — Tarih dosya adindan ve dosya mtime'indan uretiliyor

`belgeler.py`:

```python
dosya_yili(yol.name, datetime.fromtimestamp(yol.stat().st_mtime).year)
```

Belge icinde yil yoksa dosya sistemi degistirilme zamani kullanilmaktadir.
Bu, "kaynaktan bilinmeyen tarih uydurulmaz" kuralinin dogrudan ihlalidir ve
dosya kopyalama islemi tarihi degistirdigi icin **deterministik de degildir**.

### Bulgu B-16 — Merkezi, surumlu regex registry yok

62 regex kullanimi 26 ayri module dagilmistir. En yogun dosyalar:

```text
ice_aktarma/isbankasi_kart_gorsel.py   9
bordro/service.py                      6
ice_aktarma/isbankasi_kart.py          5
ice_aktarma/halkbank_kart.py           4
```

`src` altinda `regex` veya `desen` adli merkezi kayit modulu bulunmamaktadir.
Regex sonucunu domain kaydi uretmeden once gecirecek zorunlu bir validator
katmani da yoktur.

### Bulgu B-17 — XLSX kolon harfi koordinatiyla okunuyor

`src/akilli_kasa/ice_aktarma/xlsx.py` satirlari `{"A": ..., "B": ...}` sozlugune
cevirir; `src/akilli_kasa/kredi/halkbank_excel.py:44-70` bu harflere dogrudan
baglidir (`satir["B"]`, `satir["E"]`, `ozet["G"]`). Baslik seti dogrulanir
ancak veri kolonu konumu sabit varsayilir; bankanin kolon eklemesi sessiz
yanlis eslesme uretir.

Ayrica `xlsx.py` yalnizca `xl/worksheets/sheet.xml` yolunu okur. Salt okunur
kontrolde eldeki gercek kredi plani dosyasinda bu yol **mevcuttur**, dolayisiyla
bugun calismaktadir; ancak standart XLSX ureticileri `sheet1.xml` yazar ve
`workbook.xml` iliskisi hic cozulmemektedir. Bu, dogrulanmis bir hata degil
kayitli bir kirilganliktir.

### Bulgu B-18 — Kredi taksit bilesenleri sifir olarak uyduruluyor

`src/akilli_kasa/kredi/halkbank_excel.py:56-60`:

```python
"faiz": Decimal("0"),
"kkdf": Decimal("0"),
"bsmv": Decimal("0"),
"finansman_maliyeti": _para(satir["D"]),   # toplam maliyet
```

Kaynak belgede ayrismamis olan faiz/KKDF/BSMV bilesenleri `NULL` yerine `0`
yazilmaktadir. `0` "bilinmiyor" degil "sifir tutar" anlamina gelir; rapor
katmani bunu gercek deger sanir.

### Bulgu B-19 — Kredi planinda hicbir aritmetik invariant yok

Ayni dosyada su kontrollerin hicbiri bulunmamaktadir:

```text
brut taksit ~= finansman maliyeti + anapara
kalan anapara monoton azalir
son kalan anapara = 0
ozet kalan taksit adedi/tutari ile satirlarin mutabakati
```

### Bulgu B-20 — Yeniden import destructive

`src/akilli_kasa/kredi/halkbank_excel.py:117-119`:

```python
session.execute(delete(KrediTaksiti).where(KrediTaksiti.kredi_id == kredi.id))
session.add_all(KrediTaksiti(kredi_id=kredi.id, **x) for x in plan.taksitler)
session.commit()
```

Her yeni surumde taksit satirlari **silinip yeniden yazilir**. Append-only
kanit ilkesinin tersidir; gecmis plan revizyonu geri donulemez bicimde kaybolur.
Ayrica `session.commit()` parser servisinin icindedir; tek bir import
orkestratoru islem sinirini yonetemez.

### Bulgu B-21 — Urun kimligi serbest metin hesap adiyla cozuluyor

Ayni dosya:

```python
select(Hesap).where(Hesap.ad == f"Halkbank kredi •••• {plan.referans_sonu}")
```

Urun cozumlemesi bir gosterim dizesinin birebir esitligine baglidir. Gosterim
metni degisirse yeni bir hesap olusur ve kredi ikiye bolunur.

---

## 7. Tarih kisiti bulgulari

### Bulgu B-22 — Global 01.01.2026 raporlama tabani

`src/akilli_kasa/analiz/service.py:29-34`:

```python
RAPOR_BASLANGICI = datetime(2026, 1, 1)

def _yil_araligi(yil, ay=None):
    if yil < RAPOR_BASLANGICI.year:
        raise ValueError("Raporlama 01.01.2026 tarihinde baslar")
```

2026 oncesi her sorgu **istisna firlatir**; bos sonuc bile donmez.

### Bulgu B-23 — API sozlesmesi 2026 oncesini reddediyor

`src/akilli_kasa/api/routes.py` icinde 8 endpoint su imzayi tasir:

```python
yil: int = Query(2026, ge=2026)
```

Etkilenen uclar: `/analiz/ozet`, `/analiz/kategoriler`, `/analiz/aylar`,
`/analiz/dashboard`, `/analiz/hareketler`, `/analiz/bordrolar`,
`/analiz/banka-dosyalari`, `/gelenler`.

**Sonuc:** `/analiz/bordrolar?yil=2022` isteği HTTP 422 doner. Kullanicinin
2022-2026 bordro erisimi beklentisi **API sozlesmesi duzeyinde imkansizdir**.
Elde 45 bordro PDF'i bulunmasina ragmen bunlarin buyuk kismi hicbir zaman
goruntulenemez.

### Bulgu B-24 — Kategorilendirme de 2026 tabanli

`src/akilli_kasa/kategorilendirme/service.py:391,418`:

```python
Islem.islem_zamani >= datetime(2026, 1, 1)
```

### Bulgu B-25 — Parser varsayilaninda da 2026 tabani var

`src/akilli_kasa/ice_aktarma/halkbank_excel.py:41`:

```python
def __init__(self, baslangic_tarihi: date = date(2026, 1, 1)) -> None:
```

Tarih tabani tek noktada degil, en az dort katmanda (parser, servis, analiz,
API) bagimsiz olarak tekrarlanmistir.

---

## 8. Kimlik ve gizlilik bulgulari

### Bulgu B-26 — Maskeleme dogru, deterministik cozumleme anahtarsiz

Olumlu: `banka_hesabi.iban_sonu` `String(4)` + check constraint
(`banka_kart/models.py:36,43`), `finansal_urun_referansi.referans_sonu`
`String(4)` + basamak kontrolu, `logging_config.py` IBAN redaction filtresi ve
`guvenlik/denetim.py` olay bazli alan allowlist'i mevcuttur. Tam IBAN veya kart
numarasi hicbir tabloda saklanmamaktadir.

Eksik: kod tabaninda **hicbir HMAC/keyed hash kullanimi yoktur**. Deterministik
kimlik uretimi `uuid5` ile ve repository icinde acik metin duran namespace'lerle
yapilmaktadir:

```text
gecis/kurum.py:18          KURUM_UUID_NAMESPACE = UUID("04bd7079-...")
gecis/rapor_snapshot.py:38 DEBT_SNAPSHOT_NAMESPACE = UUID("1252cfb6-...")
```

Namespace acik oldugu icin `uuid5` kisa girdiler (4 haneli referans, bilinen
BBAN yapisi) icin kaba kuvvetle geri cozulebilir. Gorev 4.3'un "gizli anahtarli
HMAC/keyed hash" sarti karsilanmamaktadir.

---

## 9. API ve arayuz bulgulari

### Bulgu B-27 — Tek dosya frontend

```text
arayuz/index.html : 112 900 bayt / 525 satir / en uzun satir 4 068 karakter
```

CSS, state yonetimi, API katmani, feature mantigi ve component render'i tek
dosyada ve cok uzun satirlarda ic icedir. Modul siniri yoktur.

### Bulgu B-28 — Urun karti drilldown akisi yok

Arayuzde yalnizca `accounts`, `transactions`, `donut`, `income`, `expense`,
`net`, `status`, `updated` kimlikleri bulunur. Finansal urun detayi, kart
filtresi, kaynak kanit gorunumu, yaklasan odeme ve takvim ekranlari
bulunmamaktadir.

### Bulgu B-29 — 40 endpoint'in hicbiri `/api/v2` sozlesmesinde degil

Mevcut uclar legacy kavramlar uzerinedir (`/hesaplar`, `/islemler`,
`/kategoriler`, `/isyerleri`, `/mutabakat-adaylari`, `/planlar`).
Gorev 10'da istenen `/api/v2/yukumluluklar`, `/api/v2/yaklasan-odemeler`,
`/api/v2/takvim`, `/api/v2/kartlar/{uuid}/hareketler`, `/api/v2/importlar`,
`/api/v2/yatirimlar`, `/api/v2/oneriler` uclarinin hicbiri yoktur.

### Bulgu B-30 — SQLite/PostgreSQL dallanmasi uretim servis kodunda

`analiz/service.py` icinde 7 ayri noktada
`session.get_bind().dialect.name == "postgresql"` dallanmasi vardir ve iki
ayri fonksiyon govdesi paralel yasar (`_son_hareketler_postgresql`,
`_banka_dosyalari_postgresql`). `planlama/service.py:10` ayni deseni tekrarlar.
Bu, gorev 4.1'in "production runtime'da dialect dallanmasi kalmayacak"
karariyla dogrudan celisir ve her rapor fonksiyonunun iki kez test edilmesini
zorunlu kilar.

---

## 10. Ozel kaynak koku dogrulamasi (salt okunur)

Ozel katalog `AKILLI_KASA_KAYNAK_KATALOGU.json` Git'e eklenmemistir
(`.gitignore` ile korumaya alinmistir).

```text
Beklenen envanter : 81 dosya / 66 PDF / 11 PNG / 2 RAR / 1 XLS / 1 XLSX
Gercek envanter   : 81 dosya / 66 PDF / 11 PNG / 2 RAR / 1 XLS / 1 XLSX
SHA-256 eslesen   : 81 / 81
Eksik dosya       : 0
Uyumsuz hash      : 0
Katalog disi dosya: 0
```

Envanter ve hash farki bulunmamistir; veri isleme kapisi (G3) acilabilir
durumdadir.

### Bulgu B-31 — macOS Unicode normalizasyon tuzagi (NFD vs NFC)

Ilk karsilastirmada 69 dosya "katalog disi" gorundu. Neden: APFS dosya
adlarini NFD (ayrisik) bicimde dondururken katalog NFC (birlesik) bicimde
tutmaktadir. Turkce `İ`, `Ş`, `ü` gibi karakterler iceren yollar bu yuzden
string olarak esitlenmemektedir. `unicodedata.normalize("NFC", ...)`
uygulandiginda fark **sifira** dusmustur.

**Sonuc:** V2 manifest karsilastirmasi, yol karsilastirmasini zorunlu olarak
NFC normalize etmelidir. Aksi halde ikinci import kosusunda 69 dosya "yeni
dosya" sanilir ve `sha256_idempotency` kapisi dosya adi uzerinden atlanir.
Bu bulgu import sozlesmesine bagimsiz bir kural olarak gecmistir.

---

## 11. Belge - kod celiskileri

`AGENTS.md` `belgeler/FINAL_ARCHITECTURE.md` dosyasini "nihai mimari otorite"
ilan eder. Asagidaki celiskiler kod okumasiyla dogrulanmistir:

| Belge iddiasi | Kod gercegi | Kanit |
|---|---|---|
| PostgreSQL hedef modeli tamamlandi | Uretim kredi importu legacy tablolara yaziyor | B-05 |
| Kaynak kaniti birinci sinif | Sayfa/bbox kaniti yok, parser surumu satiri ezer | B-06, B-07 |
| Kart modeli fiziksel/sanal/ek ayrimini destekliyor | Ekstre satiri karta baglanamiyor | B-11 |
| Raporlama tarih araligi yapilandirilabilir | Dort katmanda sabit 2026 tabani | B-22..B-25 |
| PostgreSQL gecis kapilari dogrulandi | Ilgili testlerin tamami varsayilan kosuda atlaniyor | B-03 |

Gorevin 6. maddesi geregi mevcut belgeler otorite kabul edilmemis, celiskiler
kod lehine kaydedilmistir.

---

## 12. Kanitlarin mimari kararlara katkisi

| Karar | Dayanan bulgular |
|---|---|
| Temiz PostgreSQL V2 rebaseline | B-05, B-07, B-30 ve legacy/hedef catisma tablosu |
| Ayri ve temiz Alembic lineage | 24 revision tek dogrusal zincir, B-04 |
| `kart_ekstresi_satiri.kart_id` zorunlu | B-11, B-12 |
| Kaynak kayitta sayfa/bbox/isleme zorunlu | B-06, B-07, B-08 |
| Sayfa bazli OCR fallback zorunlu | B-13 |
| Merkezi surumlu regex registry | B-16, B-14 |
| Kredi XLSX aritmetik invariantlari | B-18, B-19 |
| Append-only import, destructive delete yasak | B-20 |
| Anahtarli HMAC cozumleme | B-26 |
| Global 2026 tabaninin kaldirilmasi | B-22, B-23, B-24, B-25 |
| Manifest yollarinda NFC normalizasyonu | B-31 |
| Moduler frontend | B-27, B-28 |
| mypy ve PostgreSQL testlerinin zorunlu kapi olmasi | B-01, B-02, B-03 |

---

## 13. Gizlilik beyani

Bu belgede hicbir gercek dosya adi, tam IBAN/kart/hesap/kredi referansi,
gercek finansal tutar, kisi adi veya belge metni bulunmamaktadir. Ozel
katalogdan yalnizca toplam sayilar, belge ailesi kodlari ve parser profil
adlari aktarilmistir.

---

## Ilgili belgeler

- [V2_MIMARI_KARARLARI.md](V2_MIMARI_KARARLARI.md)
- [V2_HEDEF_VERI_MODELI.md](V2_HEDEF_VERI_MODELI.md)
- [V2_KAYNAK_IMPORT_SOZLESMESI.md](V2_KAYNAK_IMPORT_SOZLESMESI.md)
- [V2_API_VE_ARAYUZ_SOZLESMESI.md](V2_API_VE_ARAYUZ_SOZLESMESI.md)
- [V2_GECIS_RESET_VE_GERI_DONUS_PLANI.md](V2_GECIS_RESET_VE_GERI_DONUS_PLANI.md)
- [V2_KABUL_MATRISI.md](V2_KABUL_MATRISI.md)
