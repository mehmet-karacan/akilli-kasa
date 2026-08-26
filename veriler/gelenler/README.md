# Gelen Veriler ve Devam Rehberi

Bu dosya, projeyi ilk kez acan bir yapay zeka veya gelistiricinin gelen finans
belgelerini guvenli ve dogru yere islemesi icin baslangic noktasidir. Burada gercek
hesap numarasi, kart numarasi, kisi bilgisi veya parasal deger bulunmaz.

## Ilk Okuma Sirasi

1. `AKTIF_GOREV.md`: guncel durum, tamamlanan is ve sonraki hedef.
2. Bu dosya: gelen dosyalarin nasil siniflandirilacagi ve islenecegi.
3. `belgeler/FINAL_ARCHITECTURE.md`: nihai mimari otorite.
4. Gerekiyorsa `belgeler/BANKA_HAREKETLERI_HAZIRLIK.md`: banka, kart, onay ve kredi
   ayrintilari.

Arastirma raporlari fikir kaynagidir; mimari emir degildir. `AGENTS.md` kurallari her
zaman gecerlidir.

## Sistemin Ozeti

Akilli Kasa local-first, tek kullanicili ve moduler monolit bir finans uygulamasidir.
Python, FastAPI, Pydantic, senkron SQLAlchemy, Alembic ve SQLite kullanir. Arayuz REST
API tuketen salt-okunur bir Dashboard'dur.

Ana veri zinciri:

```text
Dosya -> KaynakDosya -> KaynakKayit -> IslemKaynagi -> Islem -> Analiz/Dashboard
```

- `KaynakDosya`: dosya hash'i, parser ve isleme durumu.
- `KaynakKayit`: degistirilmeyen ham satir ve kaynak metadatasi.
- `Islem`: kullanici onayli canonical gelir, gider veya transfer.
- `IslemKaynagi`: bir canonical islemi bir veya daha cok ham kayda baglar.
- `Hesap`: banka hesabi, kredi karti veya kredi borc hesabi.
- `Kategori`: ust/alt kategori agaci.
- `PlanKalemi`: henuz gerceklesmemis gelecek nakit akisi.
- `Kredi` ve `KrediTaksiti`: borc ve odeme plani; gider tablosundan ayridir.
- `BorcKalemi`: kaynak dosyaya bagli guncel kart, kredi veya ek hesap borc stoku.
- `KisiBorcIliskisi`: iki kisi arasindaki borcun taraflari ve asil deger birimi.
- `KisiBorcKullandirimi`, `KisiBorcOdemeOlayi` ve `KisiBorcDegerlemeGoruntusu`:
  alinan borc, gercek odeme ve tarihli TL degerlemesini birbirinden ayirir.

Para her yerde `Decimal` ve veritabaninda `Numeric` ile tutulur. `float` kullanilmaz.

## Mevcut Tamamlanmis Yetenekler

- WhatsApp ZIP sohbet aktarimi ve tutar adaylari.
- TXT/Markdown, Word, PDF ve yerel Tesseract OCR ile gorsel aktarimi.
- Is Bankasi vadesiz hesap ozeti PDF parser'i.
- Is Bankasi vadesiz hesap `.xls` dis aktarim parser'i.
- Is Bankasi kredi karti hesap ozeti PDF parser'i.
- Is Bankasi kredi karti donem ici hareket PDF parser'i.
- Is Bankasi kredi odeme plani parser'i ve yapilandirilmis kredi modeli.
- Halkbank vadesiz hesap ozeti parser'i ve mobil kredi ozeti modeli.
- Halkbank vadesiz hesap XLSX parser'i; birden cok hesabi son dort haneyle ayri tutar.
- Halkbank Paraf kredi karti ekstresi parser'i; kapali ve kullanilmamis kart durumlari.
- Halkbank kredi izleme XLSX parser'i; kalan taksitleri ve birlesik finansman maliyetini
  yapilandirir.
- Aylik bordro ile ucret artisi ve prim/ozel odul bildirimlerinin yapilandirilmis aktarimi.
- MetropolCard yan hak PDF hareketleri; yukleme ve kullanimlar kisisel finanstan ayridir.
- Dosya SHA-256 ve hareket parmak iziyle idempotent aktarim.
- Kesim noktali, atomik ve kaynak yonunu koruyan toplu onay.
- Farkli kaynaklardaki guclu eslesmeleri tek canonical isleme baglama.
- Deterministik kategori agaci ve metin kurallari.
- Gelir/gider, aylik akis, kategori, gider payi ve son islemler Dashboard'u.
- Kisa/acilir kategori listeleri ile banka hesabi ve kredi karti durum ozetleri.
- Ortak cizgi tabanli SVG kategori/finans ikonlari.
- Yerel Cloudflare Tunnel ve Access arkasinda yayin.
- Uygulama ve tunel icin macOS LaunchAgent.
- Panelde belge veya yalniz aciklama kabul eden `Gelenler` ekrani. Yuklemeler uzanti,
  boyut ve SHA-256 tekrar kontrolunden sonra yerel klasore yazilir ve taranir; bulunan
  finansal adaylar kullanici onayi olmadan canonical isleme donusmez.

Son kontrol durumunda onceki kullanici onayi kapsamindaki pozitif finansal adaylar
tamamlanmistir. Bundan sonra gelen yeni ham hareketler yeni bir onay kesim noktasi
alinana kadar bekleyen kalir.

## Gelen Dosya Nereye Gider?

| Gelen tur | Tanimlayici | Kod yolu | Sonuc |
|---|---|---|---|
| WhatsApp ZIP | Tek sohbet `.txt` dosyasi iceren ZIP | `ice_aktarma/whatsapp.py` | Ham mesaj kayitlari |
| TXT veya Markdown | `.txt`, `.md` | `ice_aktarma/belgeler.py` | Ham metin kayitlari |
| Word | `.docx` | `ice_aktarma/belgeler.py` | Paragraf ve tablo kayitlari |
| Genel PDF | Banka/kart profiline uymayan PDF | `ice_aktarma/belgeler.py` | Metin veya OCR kayitlari |
| Gorsel | PNG, JPEG, TIFF, WebP | `ice_aktarma/belgeler.py` | Yerel OCR kayitlari |
| Is Bankasi hesap ozeti | Hesap ozeti hareket tablosu | `ice_aktarma/isbankasi.py` | `BANKA_HAREKETI` |
| Is Bankasi hesap XLS | Tarih/saat, imzali tutar, bakiye ve aciklama sutunlari | `ice_aktarma/isbankasi_excel.py` | Hesap referansli `BANKA_HAREKETI` |
| Is Bankasi kart ekstresi | Kredi karti hesap ozeti ve taksit sutunu | `ice_aktarma/isbankasi_kart.py` | Harcama, iade ve kart odemesi |
| Is Bankasi donem ici kart | Sonunda arti/eksi isareti bulunan hareket tablosu | `ice_aktarma/isbankasi_donem_ici.py` | Harcama, iade ve kart odemesi |
| Is Bankasi kredi plani | Kredi odeme plani tablosu | `kredi/isbankasi.py` | Kredi ve kredi taksitleri |
| Halkbank hesap ozeti | Tarih, imzali tutar, bakiye ve aciklama tablosu | `ice_aktarma/halkbank.py` | `BANKA_HAREKETI` |
| Halkbank hesap XLSX | Hesap bilgileri ile islem tarihi/aciklama/tutar/bakiye sutunlari | `ice_aktarma/halkbank_excel.py` | Hesap referansli `BANKA_HAREKETI` |
| Halkbank kart ekstresi | Paraf, kart numarasi ve limit alanlari | `ice_aktarma/halkbank_kart.py` | Harcama, iade ve kart odemesi |
| Halkbank kredi ozeti | Mobil kredi bilgisi ekranlari | `kredi/halkbank.py` | Kredi ozeti ve bilinen sonraki taksit |
| Halkbank kredi XLSX | Kredi ozeti ve odenmemis taksit tablosu | `kredi/halkbank_excel.py` | Tam kalan plan ve finansman maliyeti |
| Bakiye/limit ekran goruntusu | Mobil uygulama ozeti | Yerel arsiv | Islem degil, kaynak kanit |
| Guncel borc ozeti | Kart, kredi veya ek hesap borc ekran goruntusu | `BorcKalemi` | Kaynakli borc stoku; gelir/gider hareketi degil |
| Kisi borcu kaniti | Kisi, ana birim, kullandirim, odeme ve kur bilgisi | `kisi_borcu/` | Tarafli borc iliskisi, olaylar ve tarihli degerleme |
| Aylik bordro | Ucret bordrosu ve donem alani | `bordro/service.py` | Bordro, kazanc ve kesinti ozeti |
| Ucret/prim bildirimi | Ucret artisi veya ozel odul yazisi | `bordro/service.py` | Dogrulayici ucret bildirimi |
| MetropolCard hareketleri | Isyeri, tarih, tutar, cuzdan ve hareket tablosu | `yan_hak/service.py` | Gider disi yan hak yukleme/kullanimlari |

Parser secim sirasi `ice_aktarma/registry.py` dosyasindadir. Ozel banka ve kart
parser'lari genel PDF parser'indan once gelmelidir. Kredi odeme plani ayri yapilandirilmis
servisle islenir; genel finansal aday havuzuna satir satir atilmaz.

## Dosya Sistemi Kurali

- Gercek gelen dosyalar `veriler/gelenler/` altinda kaynak turune gore alt klasorde
  tutulur.
- Panelden yuklenen belge aciklamalari `veriler/gelenler/.aciklamalar/` altinda tarama
  disi metadata olarak tutulur; belge yoksa aciklama tarihli `.md` kaynagi olur.
- Veritabani ve geri donus yedekleri `veriler/yedekler/` altindadir.
- Gercek PDF, resim, ekstre, metin ciktisi ve `.db` dosyasi Git'e alinmaz.
- Bu `README.md` ile `.gitkeep` gelenler klasorundeki tek takip edilebilir dosyalardir.
- Gecici PDF render'lari `tmp/pdfs/` altinda tutulur ve commit edilmez.
- Dosya adinda hassas tanimlayici varsa belgede veya commit mesajinda tekrar edilmez.

## Standart Ice Aktarma Akisi

1. `git status --short` ile kullanici degisikliklerini belirle ve koru.
2. Dosyayi once salt-okunur incele. PDF ise metin katmanini ve sayfa render'ini kontrol et.
3. Gercek degerleri terminal ciktisina, loga, fixture'a veya dokumana yazma. Yalniz kayit
   adedi, tarih araligi, parser adi ve eksik alan sayisi gibi guvenli ozetleri raporla.
4. Mutasyondan once `veriler/akilli_kasa.db` dosyasinin tarihli yedegini al.
5. Dosyayi uygun `veriler/gelenler/<kaynak-turu>/` alt klasorune kopyala ve
   `git check-ignore` ile disarida kaldigini dogrula.
6. Ozel format varsa once sentetik veriyle parser testi yaz. Gercek finans verisini teste
   kopyalama.
7. Dosya SHA-256 ve gerekiyorsa hareket parmak iziyle tekrar aktarimi engelle.
8. Ice aktarimdan sonra kayit adedi, tarih araligi, parmak izi tekrari ve hesap referansini
   hassas degerleri gostermeden dogrula.
9. Ayni dosyayi ikinci kez isle; yeni kayit olusmadigini kanitla.
10. Test, Ruff, format, migration, diff ve status kontrollerini calistir.

## Onay Akisi ve Kesim Noktasi

Kullanici "simdiye kadarki bekleyenleri onayliyorum" dediginde yeni dosyayi ice
aktarmadan once su islemler yapilir:

1. Pozitif ve baglanmamis `KaynakKayit` sayisini ve en buyuk kimligini belirle.
2. Bu en buyuk kimligi acik onay kesim noktasi olarak kaydet.
3. Veritabanini yedekle.
4. `KaynakTopluOnayServisi.onayla(kesim_noktasi)` calistir.
5. Kesim noktasindan once pozitif bekleyen kaydin sifir oldugunu dogrula.
6. Ancak bundan sonra yeni dosyayi ice aktar. Yeni kayitlar eski onaya dahil edilmez.

Toplu onay tek transaction'dir. Hata olursa grup geri alinir. Sifir tutarli puan,
indirim ve bilgi satirlari finansal aday degildir.

## Finansal Anlam Kurallari

### Banka hesabi

- Isaretli pozitif hareket gelir, negatif hareket gider yonudur.
- Bakiye, limit ve bilgi satiri islem degildir.
- Hesaplar arasi EFT/havale transferdir; gelir veya gider degildir.
- Yalniz maas ve prim gercek gelir kabul edilir. Diger tanimsiz hesap girisleri,
  kullanici politikasina gore hesaplar arasi transfer olarak tutulur.

### Kredi karti

- Harcama canonical giderdir ve kaynak hesap kredi kartidir.
- Iade/iptal `IADE` hareketidir; gelir toplamına eklenmez ve net giderden dusulur.
- Kart odemesi banka hesabindan kredi kartina transferdir; gider degildir.
- Onceki ekstre borcu, limit, faiz orani ve ekstre toplami hareket degildir.
- Kart limiti `Hesap.limit_tutari` alaninda tutulur; finansal harekete donusturulmez.
- Kapatilan kart `aktif=false`, kullanima acik ama hic kullanilmamis kart `aktif=true`
  olarak tutulur. Kullanilmamis kart icin yapay sifir tutarli hareket uretilmez.
- Ayni ekstrede ayni gun/tutar/aciklamali iki satir gercek tekrar olabilir; otomatik
  birlestirilmez.

### Taksitler

- Gerceklesen ekstre taksiti harcamadir.
- Gelecek taksit `PlanKalemi`dir; gerceklesmeden `Islem` yapilmaz.
- Ayni taksit hem plan hem gerceklesen gider olarak toplama iki kez girmez.

### Kredi

- Kredi anaparasi ve kalan borc tek seferlik gider degildir.
- Kredi odemesi borcu azaltan nakit cikisidir; banka hareketiyle eslestirilir.
- Faiz ve vergiler anaparadan ayri tutulur.
- Odeme planinin her satiri `KrediTaksiti`; gelecek taksit ayni zamanda nakit akis
  planidir.
- Yeni odeme plani ayni kredi hesabini gunceller, ikinci kredi olusturmaz.
- Toplam borc yalniz aktif `BorcKalemi` satirlarindan hesaplanir; yillik gider, kart
  harcama toplami ve kalan taksitler bu toplama yeniden eklenmez.

### Kisiler arasi borc

- Banka kredisi ile kisi borcu ayni tabloya yazilmaz.
- Alacakli, borclu ve borcun asil birimi `KisiBorcIliskisi` ile tanimlanir.
- Ilk veya ek borc alma `KisiBorcKullandirimi`, geri odeme `KisiBorcOdemeOlayi`dir.
- TRY ile odenen USD veya altin borcunda, odenen TRY ile anaparadan dusulen asil birim
  birlikte ve kaynakli kur/fiyatla saklanir.
- Kur veya altin fiyatindaki degisim gelir ya da gider hareketi degildir.
- TL karsiligi yalniz gecerli tarihli `KisiBorcDegerlemeGoruntusu` varsa gosterilir;
  eksik veya gecersiz tarih tahmin edilmez.

### Bordro ve ucret bildirimleri

- Bordro banka maas hareketinin kanitidir; ikinci bir `Islem` veya gelir olusturmaz.
- Donem, aylik net/brut ucret, kazanc toplami, yasal/ek kesinti ve toplam odenen ayri
  alanlarda tutulur. Kazanc eksi kesintiler toplam odenene esit olmalidir.
- Prim/ozel odul bordro toplaminda yer aliyorsa bildirim belgesi yeniden gelir yazmaz.
- Banka maas hareketiyle yalniz ayni donem ve tutarda tekil guclu eslesme varsa bag
  kurulabilir; belirsiz eslesme zorlanmaz.

### Yan hak cüzdanlari

- Isveren yuklemesi maas, prim veya banka geliri degildir.
- Yan hakla yapilan kullanim kisisel gider toplamına girmez.
- Ayni tarih ve tutardaki mevcut gider ancak isyeri/aciklama da destekliyorsa yan hak
  hareketine baglanip rapor disina alinir.
- Belgede bulunmayan yukleme veya onceki donem bakiyesi tahmin edilmez.

## Kategori Kurallari

Kategori agaci ve metin desenleri `kategorilendirme/service.py` dosyasindadir.
Mevcut ana gruplar saglik, yeme-icme, faturalar, ulasim, konut, alisveris, eglence,
egitim, finansal gider, sigorta, kredi karti, kredi, diger ve gelirlerdir.

- Ilac/eczane -> Saglik / Eczane ve ilac.
- Maas -> Gelirler / Maas; prim -> Gelirler / Prim.
- Kart veya harcama iadesi -> Duzeltmeler / Harcama iadesi.
- Diger tanimsiz para girisi -> Transfer / Hesaplar arasi transfer.
- Anadolu Sigorta ve sigorta desenleri -> Sigorta / Diger sigorta.
- Kart odemesi -> Transfer / Kart odemesi.
- Bakiye bildirimi -> Rapor disi.
- Eslesmeyen gider -> Diger gider.
- Eslesmeyen gelir -> Diger gelir.

Yeni kural eklerken genel alt dize cakismalarina dikkat et. Ornegin `taksiti` icindeki
`taksi` yanlis ulasim eslesmesi uretebilir; daha ozel kural genel kuraldan once gelmelidir.

## Gizlilik ve Guvenlik

- Gercek finansal veri Git, log, test fixture'i, dokuman veya commit mesajina girmez.
- Hesap/kart/kredi icin uygulamada yalniz gerekli maskeli referans veya son dort hane
  kullanilir.
- Hassas tutarlari debug amaciyla yazdirma. Sayim ve yapisal dogrulama yeterlidir.
- Gercek dosya test icin kullanilabilir ama test kaynagina veya snapshot'a kopyalanamaz.
- Kullanici istemeden dis servise finansal dosya yuklenmez.
- Yerel veritabanini veya gelenler klasorunu silme. Geri donus icin once yedek al.

## Kod Haritasi

| Sorumluluk | Yol |
|---|---|
| ORM modelleri | `src/akilli_kasa/domain/models.py` |
| Canonical islem olusturma | `src/akilli_kasa/domain/canonical.py` |
| Genel import ve idempotency | `src/akilli_kasa/ice_aktarma/service.py` |
| Parser secimi | `src/akilli_kasa/ice_aktarma/registry.py` |
| Banka hesabi parser'i | `src/akilli_kasa/ice_aktarma/isbankasi.py` |
| Halkbank parser'i | `src/akilli_kasa/ice_aktarma/halkbank.py` |
| Kredi karti parser'lari | `src/akilli_kasa/ice_aktarma/isbankasi_kart.py`, `src/akilli_kasa/ice_aktarma/isbankasi_donem_ici.py`, `src/akilli_kasa/ice_aktarma/halkbank_kart.py` |
| Kredi odeme plani | `src/akilli_kasa/kredi/isbankasi.py` |
| Halkbank kredi ozeti | `src/akilli_kasa/kredi/halkbank.py` |
| Kisi borcu ve degerleme | `src/akilli_kasa/kisi_borcu/models.py`, `src/akilli_kasa/kisi_borcu/service.py` |
| Kisi borcu PostgreSQL pilot ETL | `src/akilli_kasa/gecis/kisi_borcu.py`, `scripts/kisi_borcu_postgres_pilot.py` |
| Ortak kurum katalogu ve pilot ETL | `src/akilli_kasa/kurum/models.py`, `src/akilli_kasa/gecis/kurum.py`, `scripts/kurum_postgres_pilot.py` |
| Bordro ve ucret bildirimi | `src/akilli_kasa/bordro/service.py` |
| Atomik toplu onay | `src/akilli_kasa/onay/service.py` |
| Mutabakat skoru/karari | `src/akilli_kasa/mutabakat/` |
| Kategori agaci/kurallari | `src/akilli_kasa/kategorilendirme/service.py` |
| Dashboard analizleri | `src/akilli_kasa/analiz/service.py` |
| REST API | `src/akilli_kasa/api/routes.py` |
| Arayuz | `arayuz/index.html` |
| Migration'lar | `migrations/versions/` |

## Calistirma ve Dogrulama

```bash
.venv/bin/alembic upgrade head
.venv/bin/pytest
.venv/bin/ruff check .
.venv/bin/ruff format --check .
git diff --check
git status --short
```

Yerel PostgreSQL kisi borcu pilotu UUID koruyan, atomic ve idempotent ETL kullanir.
Dry-run, apply, ikinci apply ve verify kanitlari yalniz Git disi
`veriler/gecis-manifestleri/` altinda tutulur; manifest hassas deger yazmaz.
Kurum pilotu yalniz yapisal isveren, banka ve yan hak saglayici alanlarini okur;
hesap adindan kurum veya kaynakta olmayan kurum birimi tahmin etmez.

Yerel saglik kontrolu: `http://127.0.0.1:8000/api/v1/saglik`

Yerel Dashboard: `http://127.0.0.1:8000/`

Uygulama LaunchAgent etiketi: `com.mkaracan.akilli-kasa`

Tunnel LaunchAgent etiketi: `com.mkaracan.akilli-kasa-tunnel`

## Bilinen Sinirlar ve Sonraki Isler

- Dashboard su anda canonical gelir/gider ve transferleri temel alir; kredi/kart borcu,
  varlik ve gelecek taksit ozetleri icin ayri kartlar henuz eklenmedi.
- Kredi taksit planlari gercek banka odemeleri geldikce otomatik kapatilmiyor.
- Tam odeme plani olmayan kredi ozetlerinde yalniz bilinen sonraki taksit planlanir;
  kalan aylar tahmin edilmez.
- Eslesmeyen isyerleri `Diger gider`e girebilir; deterministik kurallar kontrollu
  genisletilmelidir.
- Kimlik dogrulama uygulama icinde degil, Cloudflare Access katmanindadir.
- GitHub Actions otomatik tetikleyicileri kapali; workflow yalniz manuel calisir.

## Her Gorev Sonunda Bu Rehberi Guncelle

Yeni bir kaynak formati, hesap turu, kategori kurali, onay politikasi veya veri modeli
eklendiğinde bu dosyada ilgili bolumu guncelle. `AKTIF_GOREV.md` icinde tamamlanan isi,
test sonucunu ve sonraki somut adimi yaz. Gercek finansal degerleri iki dosyaya da alma.
