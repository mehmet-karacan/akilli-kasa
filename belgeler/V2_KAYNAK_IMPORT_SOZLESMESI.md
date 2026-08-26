# V2 Kaynak ve Ice Aktarma Sozlesmesi

**Durum:** FAZ A — BAGLAYICI
**Otorite:** [V2_MIMARI_KARARLARI.md](V2_MIMARI_KARARLARI.md) > [V2_HEDEF_VERI_MODELI.md](V2_HEDEF_VERI_MODELI.md) > bu belge.
**Kanit:** [V2_MIMARI_INCELEME_KANITLARI.md](V2_MIMARI_INCELEME_KANITLARI.md)

Bu belge, ozel kaynak belgelerinin kanit zincirine nasil donusturuldugunun
sozlesmesidir. **Hicbir gercek dosya adi, hash, IBAN, kart/hesap referansi
veya finansal tutar bu belgede yer almaz.**

---

## 1. Ozel manifestin yapisi

Tam 81 dosyanin exact relative path, SHA-256, boyut, belge ailesi, parser,
hedef komponent, validator ve gizlilik alanlari yerel ve **Git disi** ozel
manifest dosyasindadir. Manifestin yerel kimligi ortam degiskeniyle verilir:

```text
AKILLI_KASA_BELGE_KOKU        = <yerel mutlak yol>
AKILLI_KASA_KAYNAK_KATALOGU   = <yerel mutlak yol>.json
AKILLI_KASA_REGEX_KATALOGU    = <yerel mutlak yol>.md
```

**Baglayici kurallar.**

- Bu yollar koda gomulmez, `.env` ornegine yazilmaz, loglanmaz.
- Manifest `.gitignore` ile korumaya alinmistir.
- Kod icinde **tekil gercek dosya adi veya gercek kimlikleyici hard-code
  edilemez**; yalnizca belge ailesi ve glob sozlesmesi kullanilir.

### 1.1 Manifest kayit semasi (alan sozlesmesi)

```text
relative_path        NFC normalize edilmis goreli yol
file_name            dosya adi
extension            uzanti
size_bytes           boyut
sha256               icerik ozeti
mime_guess           tahmini MIME
period_hint          belgeden bagimsiz donem ipucu (otorite degil)
privacy              gizlilik sinifi ve maskeleme gereksinimi
institution_code     kurum kodu
document_family      belge ailesi
detector_profile     dedektor profili
parser_profile       parser profili
ocr_strategy         OCR stratejisi
ingest_policy        ice aktarma politikasi
target_components    hedef tablolar
validators           zorunlu validator kodlari
notes                serbest not
```

`period_hint` **otorite degildir**. Donem her zaman belge iceriginden
dogrulanir (K-04 / global kural: dosya adi tek basina urun veya donem
kimligi degildir).

### 1.2 Beklenen envanter ve dogrulama kapisi

```text
81 fiziksel dosya
66 PDF
11 PNG
 2 RAR
 1 XLS
 1 XLSX
```

Faz A'da bu envanter salt okunur dogrulanmistir:

```text
Beklenen : 81 / 66 PDF / 11 PNG / 2 RAR / 1 XLS / 1 XLSX
Gercek   : 81 / 66 PDF / 11 PNG / 2 RAR / 1 XLS / 1 XLSX
SHA-256  : 81 / 81 eslesti
Fark     : yok
```

**Kapi kurali.** Hash veya dosya sayisi farkliysa **hicbir veri islemi
yapilmaz**; fark mimari raporda belirtilir ve G3 kapisi acilmaz.

### 1.3 Unicode normalizasyonu — zorunlu kural

Manifest yollari **NFC** bicimindedir; macOS APFS dosya adlarini **NFD**
bicimde dondurur. Ham string karsilastirmasi Turkce karakter iceren
yollarda **yanlis sonuc** verir.

Faz A olcumu: NFC normalizasyonu **olmadan** 81 dosyanin 69'u "katalog disi"
gorunmustur; normalizasyon uygulandiginda fark **sifira** dusmustur (B-31).

```text
KURAL M-01
  Manifest ile dosya sistemi arasindaki her yol karsilastirmasi
  unicodedata.normalize("NFC", yol) uzerinden yapilir.
  Bu kural manifest tarama, idempotency kontrolu ve yeniden isleme
  akislarinin tamaminda gecerlidir.
```

Bu kural olmadan ikinci import kosusunda 69 dosya "yeni dosya" sanilir ve
dosya adi uzerinden yurutulen her kontrol yaniltir. `sha256` kontrolu bu
hatayi yakalar, ancak yol tabanli manifest eslesmesi ve
`manifest_yol_hmac` tekilligi bozulur.

#### M-01'in ikinci yuzu: glob deseni de bir karsilastirmadir

Faz D'de olculen ikinci bir tuzak: **ham `glob`/`rglob` Turkce desenlerde
sessiz eksik sonuc verir.** Ayni dizinde ayni desen icin:

```text
NFC desenli rglob     ->  1 dosya
NFD desenli rglob     ->  4 dosya
NFC normalize ederek  ->  5 dosya
```

Hicbir ham glob dogru DEGILDIR; yalniz **iki tarafi da normalize eden**
karsilastirma dogrudur. Bu belgenin 2. bolumundeki belge ailesi glob
sozlesmesi bu yuzden dogrudan `Path.glob` ile uygulanamaz;
`ice_aktarma.manifest.nfc_esles` uzerinden uygulanmalidir.

Bu tuzak teorik degildir: Faz D kesif calismasinda bes kart ekstresinden
yalniz biri ham NFC glob ile bulunabilmistir.

---

## 2. Belge ailesi -> dedektor -> parser -> hedef eslemesi

Asagidaki tablo glob sozlesmesi duzeyindedir; gercek dosya adi icermez.

| Belge ailesi | Glob sozlesmesi | Parser profili | Ana hedef komponentler | Politika |
|---|---|---|---|---|
| `BANKA_HESAP_EKSTRESI_PDF` | `HALKBANK/<ekstre>*.pdf` | `HalkbankHesapEkstresiPdfParserV2` | `banka_hesabi`, `ek_hesap`, `hesap_ekstresi`, `hesap_ekstresi_satiri`, bakiye/ek hesap snapshot, `kaynak_*`, `islem_kaynagi` | `AUTHORITATIVE_STATEMENT_SOURCE` |
| `BANKA_HESAP_DURUM_GORUNTUSU` | `HALKBANK/TR*.png` | `HalkbankHesapDurumGorselParserV1` | `hesap_bakiye_goruntusu`, `ek_hesap_durum_goruntusu`, `kaynak_*` | `SNAPSHOT_ONLY` |
| `KREDI_ODEME_PLANI_XLSX` | `HALKBANK/*<tuketici>*.xlsx` | `HalkbankKrediOdemePlaniXlsxParserV2` | `kredi_sozlesmesi`, `kredi_odeme_plani`, `kredi_plan_taksiti`, `kredi_taksiti_bileseni`, `yukumluluk*`, `kaynak_*` | `AUTHORITATIVE_PLAN_SOURCE` |
| `KART_EKSTRESI_PDF` (HB) | `HALKBANK/*<kart>*/*_Ekstre.pdf` | `HalkbankKartEkstresiPdfParserV2` | `kart_hesabi`, `kart`, `kart_ekstresi`, `kart_ekstresi_satiri`, `kart_taksit_plani`, `kart_taksiti`, snapshot, `yukumluluk*`, `kaynak_*` | `AUTHORITATIVE_STATEMENT_SOURCE` |
| `KART_DURUM_GORUNTUSU` | `HALKBANK/*<kart>*/*.png` | `HalkbankKartDurumGorselParserV1` | `kart_durum_goruntusu`, `kaynak_*` | `SNAPSHOT_ONLY` |
| `BANKA_HESAP_EKSTRESI_PDF` (IS) | `ISBANK/TR*/*<hesap ozeti>*.pdf` | `IsbankHesapEkstresiPdfParserV2` | `hesap_ekstresi`, `hesap_ekstresi_satiri`, bakiye/ek hesap snapshot, canonical kanit | `AUTHORITATIVE_STATEMENT_SOURCE` |
| `BANKA_HESAP_DURUM_GORUNTUSU` (IS) | `ISBANK/TR*.png` | `IsbankHesapDurumGorselParserV1` | hesap ve ek hesap snapshot | `SNAPSHOT_ONLY` |
| `KART_DONEM_ICI_HAREKETLER_PDF` | `ISBANK/*/<donem ici>*.pdf` | `IsbankKartDonemIciPdfParserV2` | kesilmemis kart kaynak satirlari, kart baglami, `mutabakat_adayi` | `PENDING_ACTIVITY_SOURCE` |
| `KART_EKSTRESI_PDF` (IS) | `ISBANK/*/<kart hesap ozeti>*.pdf` | `IsbankKartEkstresiPdfParserV2` | bolum baglamli `kart_id`, ekstre/satir/taksit/yukumluluk, kaynak ve canonical kanit | `AUTHORITATIVE_STATEMENT_SOURCE` |
| `KART_TAKSIT_GORUNTUSU` | `ISBANK/*/<taksitler>*.png` | `IsbankKartTaksitGorselParserV1` | `kart_taksit_plani`, `kart_taksiti`, `yukumluluk*` | `INSTALLMENT_PLAN_EVIDENCE` |
| `KREDI_DURUM_GORUNTUSU` | `ISBANK/<ihtiyac kredisi>*.png` | `IsbankKrediDurumGorselParserV1` | `kredi_durum_goruntusu`; yalniz kaynakta bilinen sonraki taksit | `SNAPSHOT_ONLY` |
| `TOPLU_FINANSAL_DURUM_GORUNTUSU` | `ISBANK/<finansal durum>*.png` | `IsbankFinansalDurumGorselParserV1` | `net_varlik_goruntusu`, `net_varlik_goruntusu_kalemi`; **canonical islem uretmez** | `RECONCILIATION_SNAPSHOT_ONLY` |
| `KISI_BORCU_GORSEL_KANITI` | `KISISEL_BORCLAR/*.png` | `KisiBorcuGorselParserV1` | `kisi`, `kisi_borc_iliskisi`, kullandirim, odeme, degerleme, planliysa `yukumluluk` | `PERSONAL_DEBT_EVIDENCE` |
| `BORDRO_PDF` | `Is/Bordrolar/**/YYYY_MM_Bordro.pdf` | `InnovanceBordroPdfParserV2` | `personel`, `istihdam`, `bordro_kaydi`, `bordro_kalemi`, `bordro_yan_hak`, `kaynak_*` | `AUTHORITATIVE_PAYROLL_SOURCE` |
| `BORDRO_PDF` (2022-09 gorsel) | `Is/Bordrolar/**/2022_09_Bordro.pdf` | `SisoftBordroOcrParserV1` | **yalniz** `kaynak_dosya`, `kaynak_isleme`, `belge_siniflandirma` | `ICE_AKTARILMAYACAK` |
| `UCRET_ARTISI_BILDIRIMI_PDF` | `Is/Bordrolar/**/*_Ucret_Artisi.pdf` | `UcretArtisiBildirimParserV2` | `ucret_sozlesmesi`, `ucret_bildirimi_kaniti` | `COMPENSATION_CONTRACT_EVIDENCE` |
| `PRIM_OZEL_ODUL_BILDIRIMI_PDF` | `Is/Bordrolar/**/*_Prim*.pdf` | `PrimOzelOdulBildirimParserV2` | `ucret_bildirimi_kaniti`, `bordro_odeme_eslesmesi` adayi | `COMPENSATION_EVIDENCE` |
| `CALISMA_GOREV_LISTESI_XLS` | `Is/**/*.xls` | `CalismaArsiviDedektoruV1` | **yalniz** `kaynak_*` ve `belge_siniflandirma` | `NON_FINANCIAL_ARCHIVE` |
| `CALISMA_ICAP_ARSIVI_RAR` | `Is/**/*.rar` | `RarCalismaArsiviEnvanterleyiciV1` | **yalniz** `kaynak_*` ve `belge_siniflandirma` | `NON_FINANCIAL_ARCHIVE` |

### 2.1 Kullanici karari — 2022-09 fotografli bordro

Kullanici, 2022 Eylul fotografli bordrosunun **alinmasina gerek olmadigini**
bildirmistir. Sozlesme karsiligi:

- Dosya manifestte kalir ve `kaynak_dosya` kaydi uretilir (envanter butunlugu
  icin; 81 dosyanin tamami sisteme kayitlidir).
- `belge_siniflandirma.ice_aktarma_politikasi = 'ICE_AKTARILMAYACAK'` olur.
- `bordro_kaydi`, `bordro_kalemi` veya herhangi bir finansal kayit
  **uretilmez**.
- `SisoftBordroOcrParserV1` profili registry'de **tanimli kalir** ancak
  calistirilmaz. Kullanici isterse tek kapi acilarak etkinlestirilir.
- Bordro kapsami bu nedenle **44 belge** uzerinden dogrulanir; kabul
  matrisinde bordro kapsam sayaci buna gore okunur.

### 2.2 Finans disi arsiv siniri

`NON_FINANCIAL_ARCHIVE` ve `ICE_AKTARILMAYACAK` politikali belgeler
**canonical akista yer almaz**. Bu, uygulama katmani kurali degil
**sema kuralidir**: `belge_siniflandirma.ice_aktarma_politikasi` bu
degerleri tasiyan bir siniflandirmadan tureyen `kaynak_kayit` satiri
`islem_kaynagi` uretemez (trigger ile engellenir).

Gorev/icap arsivi 2019-2021 donemine ait olsa bile finansal rapora **girmez**
(K-08).

---

## 3. Parser mimarisi contract'lari

### 3.1 Arayuzler ve gorevleri

| Arayuz | Gorev | Girdi | Cikti |
|---|---|---|---|
| `BelgeDedektoru` | Belge ailesini ve kurumu belirler | dosya + ilk sayfa metni | `BelgeSiniflandirmaSonucu(belge_ailesi, kurum_kodu, guven, dedektor_surumu)` |
| `BelgeMetinCikarici` | Sayfa bazli metin katmani cikarir | dosya | `list[SayfaMetni(sayfa_no, metin, metin_var_mi)]` |
| `BelgeTabloCikarici` | Sayfa bazli tablo yapisi cikarir | dosya | `list[SayfaTablosu(sayfa_no, satirlar, hucre_kutulari)]` |
| `BelgeOcrCikarici` | Sayfa/bolge bazli OCR uygular | sayfa goruntusu veya bolge | `OcrSonucu(metin, kelime_kutulari, ocr_guveni)` |
| `BelgeParseri` | Ham satir/alan cikarir | sayfa metni + tablo + OCR | `list[HamSatir]` |
| `AlanNormalizer` | Tarih/tutar/para birimi/metin normalize eder | ham alan | `NormalizeAlan(deger, ham_deger, guven)` |
| `BelgeValidatoru` | Aile bazli invariantlari dogrular | `list[HamSatir]` + ozet | `DogrulamaSonucu(gecerli, ihlaller)` |
| `UrunCozumleyici` | Kaynak kaydi finansal urune baglar | referans kaniti + baglam | `UrunCozumu(finansal_urun_id, yontem, guven)` |
| `KisiCozumleyici` | Kaynak kaydi kisiye baglar | ad/alias + baglam | `KisiCozumu(kisi_id, yontem, guven, onay_gerekli_mi)` |
| `MutabakatMotoru` | Kanitlar arasi eslesme adaylari uretir | iki kanit kumesi | `list[MutabakatAdayi(skor, gerekce)]` |
| `ImportOrkestratoru` | Butun zinciri tek islem sinirinda yurutur | manifest | `ImportSonucu(isleme_sayaclari, karantina, ozet_hash)` |

### 3.2 Tipli cikti sozlesmeleri

```text
HamSatir
  sira_no            int          zorunlu, 1'den baslar
  sayfa_no           int | None   metin katmanli PDF'te zorunlu
  konum_kaniti       dict | None  {"bbox":[x0,y0,x1,y1]} veya {"satir":i,"kolon":j}
  ham_metin          str          maskelenmis ham satir
  ham_alanlar        dict         {"tutar_ham": "...", "tarih_ham": "...", ...}
  cikarim_guveni     float|None   0..1, kritik alan guveni
  ocr_guveni         float|None   0..1, motor guveni
  bolum_baglami      dict | None  {"kart_bolumu": "EK_KART", "kart_sonu_hmac": "..."}
```

```text
DogrulamaSonucu
  gecerli    bool
  ihlaller   list[Ihlal(kod, mesaj, satir_no | None, beklenen, gorulen)]
```

`Ihlal.kod` daima bolum 6'daki karantina sozlugunden gelir; serbest metin
hata kodu **yasaktir**.

### 3.3 Zorunlu davranislar

```text
P-01  PDF OCR all-or-nothing OLAMAZ. Fallback SAYFA BAZLIDIR.
P-02  Metin + tablo + bounding box bilgisi gerektiginde birlikte korunur.
P-03  XLSX baslik/kolon sozlesmesiyle okunur; tekil hucre koordinati
      kor hard-code edilemez.
P-04  Regex'ler merkezi, surumlu registry'de bulunur; parser dosyalarina
      dagilmaz.
P-05  Regex sonucu validator'dan gecmeden domain kaydi uretemez.
P-06  OCR confidence ve kritik alan confidence AYRI tutulur.
P-07  Karantina gerekceleri makine okunur kodlarla verilir.
P-08  Her kaynak satirinda sayfa, bbox/row ordinal ve ham alan kaniti bulunur.
P-09  Deterministik anahtarlar gercek PII'yi aciga cikarmaz (HMAC, keyed).
P-10  Import ikinci kosuda SIFIR yeni finansal sonuc uretir.
P-11  Parser hicbir kosulda commit yapmaz; islem sinirini orkestrator yonetir.
P-12  Parser hicbir kosulda DELETE/UPDATE calistirmaz (append-only).
P-13  Kaynakta bulunmayan tarih, saat, tutar veya bilesen UYDURULMAZ.
```

**P-01 karsiligi.** Bugunku kod `ocr = not any(sayfalar)` yazmaktadir (B-13):
tek bir sayfada metin varsa butun belge OCR'siz kabul edilir. V2 sozlesmesi:

```text
her sayfa icin:
    metin = metin_katmani(sayfa)
    eger metin bos veya cok kisa ise:
        metin = ocr(sayfa)
        sayfa.kaynak = 'OCR'
    degilse:
        sayfa.kaynak = 'METIN_KATMANI'
```

Sayfa kaynagi (`METIN_KATMANI` / `OCR`) `kaynak_kayit.ham_alanlar` icinde
kanit olarak saklanir.

**P-11 ve P-12 karsiligi.** Bugunku kredi parser'i `session.commit()` cagirir
ve taksitleri `delete` ile silip yeniden yazar (B-20). V2'de her ikisi de
yasaktir.

**P-13 karsiligi.** Bugunku gorsel parser belgede yil yoksa dosya adindan ve
dosya `mtime`'indan yil turetmektedir (B-15). Dosya kopyalama `mtime`'i
degistirdigi icin bu deterministik bile degildir. V2'de tarih bulunamazsa
satir `TARIH_GECERSIZ` koduyla karantinaya gider.

### 3.4 Gorsel/OCR bolge secimi

Bugunku gorsel parser sabit oransal kirpma koordinatlari kullanmaktadir
(B-14). V2 sozlesmesi:

```text
G-01  Bolge secimi CAPA ETIKETI ile yapilir: OCR once tam sayfada calisir,
      etiket metni ("Son Odeme Tarihi", "Kalan Borc" gibi) bulunur,
      deger o etiketin kelime kutusuna gore goreli konumdan okunur.
G-02  Sabit oransal kirpma yalnizca capa bulunamadiginda ve
      DUSUK GUVEN isaretiyle kullanilir.
G-03  Capa bulunamayan kritik alan icin deger uretilmez;
      OCR_GUVENI_DUSUK koduyla karantinaya gider.
```

---

## 4. Merkezi regex ve dogrulama registry'si

Bugun 62 regex kullanimi 26 module dagilmistir ve merkezi registry yoktur
(B-16). V2'de tek modul:

```text
src/akilli_kasa/ice_aktarma/desen_registry.py
```

### 4.1 Registry sozlesmesi

```text
Desen
  anahtar        str    ORNEK: "TR_AMOUNT"
  surum          str    ORNEK: "1.0"
  desen          re.Pattern
  aciklama       str
  ornek_maskeli  list[str]   sentetik, gercek deger icermez
  validator      str | None  zorunlu validator kodu
```

**Kurallar.**

- Bir parser, registry'de kayitli olmayan bir regex kullanamaz.
- Desen degisirse `surum` artar; eski surum registry'de kalir.
  `kaynak_isleme.isleyici_surumu` hangi desen surumunun kullanildigini kaydeder.
- `validator` alani dolu olan bir desenin sonucu, o validator'dan gecmeden
  domain kaydi uretemez (P-05).

### 4.2 Desen aileleri

Ozel regex katalogundaki 71 desen anahtari asagidaki ailelere gore
repository terminolojisine aktarilir. **Gercek desen govdeleri ve gercek
ornek degerler ozel katalogda kalir; bu belgeye kopyalanmaz.**

| Aile | Anahtar ornekleri | Zorunlu validator |
|---|---|---|
| Bosluk/temel | `WS`, `OPT_WS` | — |
| Tarih | `DATE_DMY`, `DATE_TR_TEXT`, `TIME_HM` | `tarih_gecerli` |
| Tutar | `TR_AMOUNT`, `EN_AMOUNT`, `PERCENT_TR` | `tutar_ayristirilabilir` |
| Kimlikleyici | `IBAN_FULL`, `IBAN_MASKED`, `CARD_MASKED`, `CARD_LAST4_CONTEXT`, `HESAP_NO_ETIKETLI`, `MUSTERI_NO_ETIKETLI`, `SUBE_ETIKETLI`, `TC_KIMLIK_ADAYI`, `VERGI_NO_ADAYI` | `iban_mod97`, `maskeleme_zorunlu` |
| Halkbank hesap | `HALKBANK_ACCOUNT_DETECTOR`, `HB_ACCOUNT_NO`, `HB_ACCOUNT_TYPE`, `HB_IBAN`, `HB_BRANCH`, `HB_BALANCE`, `HB_OVERDRAFT_LIMIT`, `HB_ROW_START`, `HB_SIGNED_AMOUNT` | `bakiye_zinciri`, `acilis_kapanis` |
| Halkbank kart | `HB_CARD_LIMIT`, `HB_CARD_AVAILABLE`, `HB_CARD_PERIOD_DEBT`, `HB_CARD_MINIMUM`, `HB_CARD_CUT_DATE`, `HB_CARD_DUE_DATE`, `HB_CARD_FUTURE_INSTALLMENTS` | `ekstre_ozeti_mutabakati` |
| Halkbank kredi | `HALKBANK_LOAN_SUMMARY_HEADERS`, `HALKBANK_LOAN_SCHEDULE_HEADERS` | `required_headers`, `taksit_aritmetigi` |
| Is Bankasi hesap | `ISBANK_ACCOUNT_DETECTOR`, `ISBANK_DATETIME`, `ISBANK_CHANNEL`, `ISBANK_ROW_AMOUNT`, `ISBANK_TRAILING_SIGNED_AMOUNT` | `bakiye_zinciri`, `kanal_kodu_kumesi` |
| Is Bankasi kart | `ISBANK_CARD_SECTION`, `ISBANK_CARD_ROW_START`, `ISBANK_INSTALLMENT`, `ISBANK_INSTALLMENT_AMOUNT`, `ISBANK_INSTALLMENT_PERIOD`, `ISBANK_INSTALLMENT_CUT_DATE`, `ISBANK_INSTALLMENT_DUE_DATE` | `bolum_baglami_tasinir`, `ekstre_ozeti_mutabakati` |
| Kredi durumu | `LOAN_REF`, `LOAN_REMAINING_TOTAL`, `LOAN_REMAINING_PRINCIPAL`, `LOAN_NEXT_INSTALLMENT_DATE`, `LOAN_NEXT_INSTALLMENT_AMOUNT`, `LOAN_CLOSING_AMOUNT`, `LOAN_PROGRESS` | `snapshot_zamani_zorunlu` |
| Kisi borcu | `PERSONAL_DEBT_ACTION`, `PERSONAL_DEBT_RATE_QUANTITY`, `PERSONAL_DEBT_TRY_EVENT` | `kur_miktar_kimligi`, `taraf_onay_kapisi` |
| Bordro | `PAYROLL_TITLE`, `PAYROLL_LEGACY_TITLE`, `PAYROLL_PERIOD_NUMERIC`, `PAYROLL_MONTHLY_GROSS`, `PAYROLL_MONTHLY_NET`, `PAYROLL_EARNINGS_TOTAL`, `PAYROLL_EXTRA_DEDUCTIONS`, `PAYROLL_TOTAL_PAID`, `PAYROLL_SGK_DAYS` | `bordro_aritmetigi`, `donem_kimligi` |
| Ucret bildirimi | `COMPENSATION_NOTICE_DATE`, `COMPENSATION_EFFECTIVE_DATE`, `COMPENSATION_RATE`, `COMPENSATION_NET_AMOUNT` | `gecerlilik_tarihi_zorunlu` |
| Taksit ortak | `INSTALLMENT` | `taksit_sirasi_tutarli` |
| Finans disi | `WORK_ARCHIVE_HINT` | `finansal_sonuc_uretilmez` |

### 4.3 Ortak normalizasyon kurallari

```text
N-01  Turkce tutar: binlik ".", ondalik ","  -> Decimal
N-02  Ingilizce tutar: binlik ",", ondalik "." -> Decimal
N-03  Hangi bicimin gecerli oldugu BELGE AILESINE gore secilir;
      satir bazinda tahmin edilmez
N-04  Tutar Decimal'dir; float KULLANILMAZ (AGENTS.md md. 6)
N-05  Tarih: gun.ay.yil ve Turkce ay adi desteklenir; iki haneli yil
      GENISLETILMEZ, karantinaya gider
N-06  Saat yoksa yalniz DATE yazilir; saat uydurulmaz
N-07  Para birimi belgeden okunur; varsayilan TRY ATANMAZ,
      bulunamazsa PARA_BIRIMI_BELIRSIZ
N-08  Metin normalizasyonu Turkce buyuk/kucuk harf kurallarina uyar
      (I/i, I/i ayrimi)
N-09  Butun yol karsilastirmalari NFC normalize edilir (M-01)
N-10  Bir satirda birden fazla tutar adayi varsa ve belge ailesi tekil
      tutar bekliyorsa: BIRDEN_FAZLA_TUTAR_BELIRSIZ
```

---

## 5. Aile bazli zorunlu dogrulamalar

### 5.1 Hesap ekstresi

```text
V-H1  IBAN mod-97 dogrulamasi
V-H2  Urun referans tutarliligi (belge ici referans ile cozulen urun ayni)
V-H3  acilis_bakiyesi + SUM(hareketler) = kapanis_bakiyesi   (tolerans 0.01)
V-H4  Varsa her satir sonrasi bakiye zinciri tutarli
V-H5  Ek hesap limiti/bakiyesi ISLEM DEGILDIR -> yalniz snapshot
V-H6  Kendi hesaplari arasi transfer CIFT SAYILMAZ (tek islem, iki ayak)
```

### 5.2 Kart ekstresi

```text
V-K1  Hesap kesim tarihi < son odeme tarihi; donem tutarli
V-K2  Bolum basligi kart context persistence (SANAL/EK KART bolumu)
V-K3  Ekstre ozetleri ile satir toplamlari arasindaki fark RAPORLANIR
      (sifir olmak zorunda degildir, ACIKLANMAK zorundadir)
V-K4  Kart odemesi ve iade AYRI satir turleridir
V-K5  Orijinal taksitli alisveris toplami ile donem taksidi AYRI tutulur
V-K6  Donem ici belge ile sonraki ekstre ORTUSME mutabakati yapilir
V-K7  Asgari odeme ISLEM DEGILDIR
```

**V-K6 ortusme politikasi.** `KART_DONEM_ICI_HAREKETLER_PDF` kesilmemis
donemin kanitidir. Ayni harcama daha sonra `KART_EKSTRESI_PDF` icinde
tekrar gorunur. Kural:

```text
1. Donem ici belge kaynak satirlari YAZILIR (kanit korunur).
2. Donem ici satirlar canonical islem uretir ve ilgili islem
   'GECICI_DONEM_ICI' kaynak niteligiyle isaretlenir.
3. Sonraki ekstre geldiginde MutabakatMotoru ayni tarih/tutar/aciklama
   uclusu icin mutabakat_adayi uretir.
4. Aday onaylandiginda ekstre satiri OTORITE olur; donem ici satirdan
   turemis islem_ayagi IPTAL durumuna gecer (silinmez).
5. Aday onaylanmazsa iki kanit da acik kalir ve arayuzde
   "mutabakat bekliyor" olarak gorunur.
```

Hicbir asamada satir silinmez; ayni harcamanin iki kez sayilmasi
`islem` durumu uzerinden engellenir.

### 5.3 Kredi XLSX

```text
V-L1  required header set (ozet basliklari + plan basliklari)
V-L2  Hucre turu ve tarih dogrulamasi
V-L3  brut taksit ~= finansman maliyeti + anapara   (tolerans 0.01)
V-L4  kalan anapara monoton azalir
V-L5  son kalan anapara = 0
V-L6  ozet kalan taksit adedi/toplami ile satirlarin mutabakati
V-L7  Ayrismayan finansman maliyeti UYDURULARAK BOLUNMEZ
```

**V-L7 karsiligi.** Bugunku kod `faiz`, `kkdf`, `bsmv` alanlarini `0` olarak
yazmaktadir (B-18). V2'de bu bilesenler icin **satir yazilmaz**; yalnizca
`FINANSMAN_MALIYETI` bileseni uretilir.

**XLSX okuma sozlesmesi (P-03 karsiligi).** Bugunku okuyucu
`xl/worksheets/sheet.xml` yolunu sabit varsayar ve kolonlari harfle
adresler (B-17). V2:

```text
X-01  Sayfa yolu xl/workbook.xml iliskisinden cozulur; sabit yol
      varsayilmaz.
X-02  Kolonlar BASLIK METNINDEN indekslenir; harf/koordinat ile
      adreslenmez.
X-03  Zorunlu baslik seti eksikse: BELGE_AILESI_BELIRSIZ.
X-04  Hucre turu (sayi / tarih serisi / metin) dogrulanir;
      tarih serisi epoch'a gore cevrilir.
```

### 5.4 Kisi borcu

```text
V-B1  Alacakli ve borclu FARKLI kisi
V-B2  Kisi eslestirmesi ilk importta MANUEL ONAY KAPILI
V-B3  kur x asil miktar ~= TL karsiligi   (tolerans 0.01)
V-B4  kullandirim - onayli anapara karsiligi odemeler = kalan
V-B5  Gecersiz tarih TAHMIN EDILMEZ
```

### 5.5 Bordro

```text
V-P1  Donem ve istihdam baglami zorunlu
V-P2  kazanc - yasal kesinti - ek kesinti ~= toplam odenen  (tolerans 0.01)
V-P3  Butun kalemler normalize satir (serbest metin blok saklanmaz)
V-P4  Bordro ile maas banka hareketi IKINCI KEZ GELIR URETMEZ
V-P5  2022-09 gorsel bordro icin layout OCR profili TANIMLIDIR
      fakat kullanici karariyla CALISTIRILMAZ (bkz. 2.1)
V-P6  Bordro erisimi 2022-2026 araligini kapsar; alt tarih siniri YOKTUR
```

### 5.6 Snapshot

```text
V-S1  observation time (gozlem zamani) ZORUNLU
V-S2  Snapshot canonical islem URETMEZ
V-S3  Toplu finansal durum yalnizca reconciliation check'tir
V-S4  Eski snapshot yeni snapshot tarafindan UPDATE EDILMEZ; append-only
V-S5  Snapshot ile turetilmis toplam arasindaki fark HATA DEGIL,
      olculen ve raporlanan mutabakat farkidir
```

---

## 6. Karantina kodlari

Ortak sozluk. `belge_karantina_nedeni` tablosunun seed icerigi budur.

| Kod | Anlam | Cozum yolu |
|---|---|---|
| `BELGE_AILESI_BELIRSIZ` | Dedektor guven esigini gecemedi | Manuel aile atamasi |
| `URUN_REFERANSI_BELIRSIZ` | Kaynak kayit finansal urune cozulemedi | Manuel urun eslesmesi |
| `KISI_ESLESMESI_ONAY_GEREKLI` | Kisi cozumlemesi manuel onay bekliyor | Kullanici onayi |
| `OCR_GUVENI_DUSUK` | OCR veya kritik alan guveni esik altinda | Yeniden tarama / manuel giris |
| `TARIH_GECERSIZ` | Tarih okunamadi veya gecersiz | Manuel tarih girisi |
| `PARA_BIRIMI_BELIRSIZ` | Para birimi belgeden okunamadi | Manuel secim |
| `BIRDEN_FAZLA_TUTAR_BELIRSIZ` | Satirda birden fazla tutar adayi | Manuel secim |
| `BAKIYE_ZINCIRI_TUTARSIZ` | V-H3 / V-H4 ihlali | Belge yeniden okunur |
| `EKSTRE_OZETI_TUTARSIZ` | V-K3 ihlali aciklanamadi | Fark raporu incelenir |
| `TAKSIT_ARITMETIGI_TUTARSIZ` | V-L3 / V-L4 / V-L5 / V-L6 ihlali | Plan yazilmaz |
| `KAYNAK_DONEMI_CAKISIYOR` | Ayni urun icin cakisan donem belgesi | Mutabakat |
| `KAYNAK_DOSYA_BOZUK` | Dosya acilamadi veya imza uyusmadi | Dosya yenilenir |
| `DESTEKLENMEYEN_ARSIV` | Arsiv guvenlik limitlerini asti | Arsiv acilmaz |
| `FINANSAL_OLMAYAN_BELGE` | Politika geregi canonical akista yeri yok | Bilgi; hata degil |

**Kural.** `kaynak_isleme.hata_kodu` ve `kaynak_karantina.neden_kodu`
yalnizca bu kumeden deger alir. Serbest metin hata kodu yasaktir (P-07).

---

## 7. Idempotency ve mutabakat katmanlari

Idempotency tek katmanli degildir. Dort katman sirayla calisir:

```text
KATMAN 1 — Dosya kimligi
  kaynak_dosya.sha256 UNIQUE
  Ayni icerik ikinci kez yuklenirse yeni kaynak_dosya acilmaz.

KATMAN 2 — Isleme kimligi
  UNIQUE (kaynak_dosya_id, isleyici_adi, isleyici_surumu, deneme_no)
  Ayni dosya + ayni parser surumu tekrar calistirilirsa ayni isleme
  bulunur; yeni kaynak_kayit uretilmez.

KATMAN 3 — Determinizm kanidi
  kaynak_isleme.ozet_hash
  Ayni dosya + ayni parser surumu AYNI ozet_hash uretmelidir.
  Farkli ozet_hash determinizm ihlalidir; import DURUR.

KATMAN 4 — Belgeler arasi mutabakat
  Ayni ekonomik olay farkli belgelerde gorunebilir
  (donem ici hareket <-> ekstre; bordro <-> banka maas hareketi).
  Bu katman SHA-256 ile cozulemez; MutabakatMotoru gerektirir.
```

**G6 kabul kurali.** Ikinci import kosusu:

```text
yeni kaynak_dosya      = 0
yeni kaynak_isleme     = 0   (ayni parser surumuyle)
yeni kaynak_kayit      = 0
yeni islem             = 0
yeni islem_ayagi       = 0
yeni yukumluluk_donemi = 0
ozet_hash farki        = 0
```

Bunlardan herhangi biri sifirdan farkliysa cutover **yapilmaz**.

---

## 8. RAR ve arsiv guvenligi

RAR dosyalari yerel ortamda `unrar`/`7z` ile **yalnizca guvenli gecici
dizine** acilabilir.

```text
A-01  Cikarim hedefi mkdtemp ile olusturulan izole dizindir;
      is bittiginde silinir.
A-02  Path traversal korumasi: "..", mutlak yol ve surucu harfi iceren
      uye REDDEDILIR.
A-03  Symlink ve hardlink uyeleri REDDEDILIR.
A-04  Uye sayisi limiti, tekil uye boyutu limiti ve toplam acilim boyutu
      limiti ZORUNLUDUR (arsiv bombasi korumasi).
A-05  Sikistirma orani esigi asilirsa DESTEKLENMEYEN_ARSIV.
A-06  Acilan uyeler FINANSAL PARSER ZINCIRINE SOKULMAZ; yalnizca
      uye manifesti (ad, boyut, tur) belge_siniflandirma kanitina yazilir.
A-07  Uye adlari da P3 sinifidir; acik metin loglanmaz.
```

Bu kurallar saglanmadan hicbir arsiv acilmaz.

---

## 9. PII redaction ve log politikasi

```text
R-01  Parser, ham metni kaynak_kayit'a yazmadan once tam kimlikleyici
      desenlerini maskeler (IBAN, kart no, hesap no, TCKN, vergi no).
R-02  Maskeleme oncesi ham deger yalnizca BELLEKTE yasar ve
      yalnizca HMAC uretimi icin kullanilir.
R-03  Log satirlarinda P2 ve P3 sinifi alan bulunamaz.
      Mevcut logging_config.py IBAN redaction filtresi korunur ve
      kart/hesap/TCKN desenleriyle genisletilir.
R-04  Hata mesajlari belge icerigini yansitamaz; yalnizca karantina kodu,
      sayfa numarasi ve satir ordinali tasir.
R-05  Denetim olayi ozetleri guvenlik/denetim.py allowlist'inden gecer;
      ham_metin ve ham_veri anahtarlari yasaklidir (mevcut davranis korunur).
R-06  Gercek mutlak yol .env, log veya Git'e yazilmaz.
R-07  Ajan prompt'una ham belge, ham OCR metni veya P3 alan gonderilmez.
```

---

## 10. Sentetik golden fixture stratejisi

**Kural.** Gercek belgeler test fixture'i olarak repository'ye **eklenmez**
(AGENTS.md md. 5). Butun fixture'lar sentetiktir.

### 10.1 Fixture uretimi

```text
tests/fixtures/sentetik/
  <belge_ailesi>/
    olumlu_temel.<uzanti>
    bicim_varyasyonu.<uzanti>
    yanlis_pozitif.<uzanti>
    ocr_gurultulu.<uzanti>
    coklu_tutar.<uzanti>
    aritmetik_ihlali.<uzanti>
```

- PDF fixture'lari `reportlab` ile uretilir (zaten dev bagimliligidir).
- PNG fixture'lari Pillow ile, gercek ekran duzenini **taklit eden fakat
  sentetik degerler tasiyan** goruntuler olarak uretilir.
- XLSX fixture'lari dogrudan zip+XML olarak uretilir.
- Butun tutarlar, tarihler, referanslar ve adlar **uydurmadir**; gercek
  belgelerden kopyalanmaz.

### 10.2 Zorunlu test seti

Her desen ve her parser profili icin en az:

```text
T-01  maskelenmis olumlu ornek        -> beklenen alanlar cikar
T-02  bicim varyasyonu                -> ayni sonuc
T-03  yanlis pozitif ornek            -> eslesme YOK
T-04  OCR gurultulu ornek             -> dusuk guven / karantina
T-05  birden fazla tutarli satir      -> BIRDEN_FAZLA_TUTAR_BELIRSIZ
T-06  aritmetik ihlali                -> ilgili TUTARSIZ kodu
T-07  ikinci kosu                     -> sifir yeni finansal sonuc
T-08  NFC/NFD yol varyasyonu          -> ayni dosya olarak taninir
```

`T-08` B-31 bulgusunun regresyon testidir ve manifest tarayicisi icin
zorunludur.

### 10.3 Kapsam kapisi

```text
Parser, normalizer, validator ve mutabakat modulleri icin
satir kapsami >= %90 olmalidir.
```

Bugun mutabakat motoru %25 kapsamla calismaktadir (B-02); bu esik Faz C
kabul kapisidir.

---

## 11. Import orkestratoru islem sinirlari

```text
O-01  Bir kaynak dosyanin islenmesi TEK transaction'dir.
      Kismi yazma yoktur: ya butun kaynak_kayit + domain sonuclari yazilir
      ya da hicbiri yazilmaz.
O-02  Karantina da bir sonuctur: kaynak_dosya, kaynak_isleme ve
      kaynak_karantina yazilir, domain sonucu yazilmaz.
O-03  Dosyalar arasi sira BELIRLENMISTIR ve deterministiktir:
        1. kurum / urun / referans kanitlari
        2. hesap ekstreleri ve snapshot
        3. kart ekstresi / donem ici / taksit ekrani
        4. kredi XLSX ve snapshot
        5. kisi borcu gorselleri
        6. bordro / ucret / prim
        7. finans disi arsiv siniflandirmasi
O-04  Mutabakat, butun kaynaklar islendikten SONRA ayri asamada calisir.
O-05  Orkestrator disinda hicbir modul commit yapmaz (P-11).
O-06  Dry-run modu butun dogrulamalari calistirir, hicbir sey yazmaz,
      tam karantina ve kapsam raporu uretir.
```

---

## 12. Kapsam raporu sozlesmesi

Her import kosusu sonunda uretilir; G5/G6 kabul kaniti budur.

```text
IMPORT KAPSAM RAPORU
  manifest_dosya_sayisi           81
  islenen_dosya                   n
  atlanan_dosya (politika geregi) n   ICE_AKTARILMAYACAK + NON_FINANCIAL_ARCHIVE
  karantina_dosya                 n
  belge_ailesi_bazli_kapsam       aile -> islenen / beklenen
  uretilen_kaynak_kayit           n
  uretilen_islem                  n
  uretilen_islem_ayagi            n
  uretilen_yukumluluk_donemi      n
  kart_belirsiz_satir             n
  acik_mutabakat_adayi            n
  invariant_ihlali                kod -> adet
  ikinci_kosu_yeni_kayit          0 olmali
```

Rapor **maskeli**dir: hicbir gercek dosya adi, tutar veya referans icermez.

---

## Ilgili belgeler

- [V2_MIMARI_KARARLARI.md](V2_MIMARI_KARARLARI.md)
- [V2_HEDEF_VERI_MODELI.md](V2_HEDEF_VERI_MODELI.md)
- [V2_API_VE_ARAYUZ_SOZLESMESI.md](V2_API_VE_ARAYUZ_SOZLESMESI.md)
- [V2_GECIS_RESET_VE_GERI_DONUS_PLANI.md](V2_GECIS_RESET_VE_GERI_DONUS_PLANI.md)
- [V2_KABUL_MATRISI.md](V2_KABUL_MATRISI.md)
- [V2_MIMARI_INCELEME_KANITLARI.md](V2_MIMARI_INCELEME_KANITLARI.md)
