# V1 Tasarım Dilinin V2'ye Taşınması

**Durum: on iki ekran V1 düzeninde; kabuk, dönem çubuğu ve Türkçe metin
geçişi tamam. Ölçülen kapsama:
V2 CSS 23.356 bayt / V1 41.880 bayt (%56), ikon 21/21, ekran 12/12
(2026-08-27). Kalan tek madde kullanıcı kabulü (T8.3).**

Bu belge yarıda kalan işi kurtarmak içindir. Her satır tek bir iştir ve
tamamlandığında burada işaretlenir. Kontrol listesi bölüm 6'dadır.

---

## 1. Amaç ve sınır

V1 paneli (`arayuz/index.html`) olgun bir görsel dile sahiptir; V2
arayüzünde (`arayuz_v2/`) görsel dil yoktur, yalnızca erişilebilirlik
varsayılanları vardır. Bütün V2 stili 334 satır, temanın tamamı 43
satırdır.

**Taşınacak:** renk/tipografi/yüzey token'ları, kabuk ve üst bar düzeni,
gezinme deseni, bileşen dili (panel, ölçü kartı, liste, rozet, modal,
form alanı), ekran yerleşim desenleri.

**Taşınmayacak:** V1'in JavaScript'i. V1 tek dosyadır (525 satır, en uzun
satırı 4068 karakter, bulgu B-27) ve V2'nin bağlayıcı kapıları F-02
(dosya ≤400 satır), F-03 (satır ≤120 karakter), F-04 (fetch yalnız
`istemci.js`), F-05 (innerHTML yok) bunu reddeder.

Ayrım şudur: **stil taşınır, mimari taşınmaz.** V2 ekranları sunum sınıfı
değil semantik sınıf adı kullandığı için (`.kart`, `.buyuk-deger`,
`.kapsam-notu`) tasarımın büyük kısmı yalnız `stil/` altındaki dört
dosyada değişir; 11 ekran dosyasına dokunulmaz.

---

## 2. Envanter A — Tasarım standartları

### 2.1 Renk token'ları (V1'de hazır, iki tema)

Açık tema:

```text
--ink #17233c      --muted #69758a    --paper #f4f7fb
--card #ffffff     --line #dfe6ef
--blue #2864dc     --blue-soft #eaf0ff
--green #148665    --green-soft #e4f5ef
--coral #df604c    --coral-soft #fff0ec
--gold #d59a26     --violet #7766cc
```

Koyu tema (`[data-theme="dark"]`):

```text
--ink #edf3ff      --muted #9babc0    --paper #0b1220
--card #111c2e     --line #26364d
--blue #72a2ff     --blue-soft #172a4c
--green #49cda3    --green-soft #12382f
--coral #ff806c    --coral-soft #3b211f
--gold #f3bd4f     --violet #a99aff
```

Her ana rengin bir **soft** karşılığı vardır; rozet/simge zeminleri bu
çiftten kurulur. V2'de bu ikilik yok.

### 2.2 Tipografi

```text
--display  Georgia, "Times New Roman", serif      başlıklar
--body     Inter, -apple-system, "Segoe UI"       gövde
--utility  ui-monospace, "SFMono-Regular"         sayılar
```

Üç aile ayrımı V1'in karakterini taşıyan asıl unsurdur. V2 tek aile
(sistem fontu) kullanır. Ölçek örnekleri: bölüm başlığı `24px/1.15`
display; modal başlığı `28px/1.1` display; ölçü değeri
`clamp(20px, 2.4vw, 29px)` ve `letter-spacing: -.035em`; yardımcı metin
`11-12px`.

### 2.3 Yüzey

```text
--radius 22px
--shadow 0 18px 50px rgba(31,49,78,.08)     koyu temada rgba(0,0,0,.28)
gövde zemini: linear-gradient(180deg,#eef3fa 0,#f8fafc 340px,var(--paper))
panel gölgesi: 0 8px 28px #1b31530b
ölçü kartı gölgesi: 0 7px 22px #1b31530a, hover 0 13px 30px #1b315317
```

V2'de gölge ve yuvarlama yoktur; yüzeyler düz çizgiyle ayrılır.

### 2.4 Hareket

`transition: border-color .18s ease, box-shadow .18s ease` (ölçü kartı
hover). `prefers-reduced-motion` bloğu V1'de de vardır; V2'de de var
(E-09) ve korunacak.

---

## 3. Envanter B — Düzen standartları

```text
.shell        width:min(1240px, 100% - 40px); margin:auto; padding:28px 0 64px
.topbar       flex, marka solda / eylemler sağda, gap 20px
.brand        marka işareti (43px kare, radius 14px) + display font ad
.live         nabız noktalı hap: 999px radius, yeşil, 11px kalın
.theme-picker 3 seçenekli küçük düğme grubu, aria-pressed ile durum
.primary-nav  yapışkan (top 10px), tek satır, overflow-x:auto,
              gizli kaydırma çubuğu, backdrop-filter: blur(14px),
              radius 15px, yarı saydam zemin
.nav-tab      flex:0 0 auto, radius 11px, 700 13px, nowrap
.period-bar   yapışkan (top 68px) filtre çubuğu, 4 sütunlu ızgara,
              blur'lu yarı saydam zemin
.kpis         4 sütun → 960px'te 2 → 650px'te 2 → 430px'te 2 (yatay kart)
```

**Kırılım noktaları çelişiyor.** V1: 360 / 430 / 650 / 960. V2 sözleşmesi
RS-01: ≤640 mobil, 641–1024 tablet, >1024 masaüstü ve bu **testle
zorunlu**. Taşımada V1'in değerleri V2'nin kırılımlarına uyarlanır;
V1'in kırılım sayıları taşınmaz.

**Gezinme farkı.** V1'in 6 sekmesi 430px altında `repeat(6,1fr)` ızgaraya
düşer. V2'de 11 ekran var; 6 sütunlu ızgara birebir taşınamaz. Temel
alınacak desen yapışkan + yatay kaydırılan tek satır şerittir (RS-02 ile
zaten uyumlu).

---

## 4. Envanter C — Bileşen dili ve sınıf eşlemesi

V1 sınıf adları İngilizce ve sunumsaldır; V2 Türkçe ve semantiktir. Proje
standardı Türkçe adlandırmadır: **stiller taşınır, sınıf adları taşınmaz.**

| V1 | V2 karşılığı | Durum |
|---|---|---|
| `.shell` | `.ana` (mevcut) | genişlik/dolgu taşınacak |
| `.topbar` | `.ust-bar` (mevcut) | düzen taşınacak |
| `.brand` + `.mark` | `.marka` + `.marka-isareti` (yeni) | işaret yok |
| `.live` | `.tazelik-cubugu` (mevcut) | hap görünümü taşınacak |
| `.theme-picker` | `.tema-secici` (yeni) + `yardimci/tema.js` | yok |
| `.primary-nav` | `.gezinme` (mevcut) | şerit deseni taşınacak |
| `.nav-tab` | `.gezinme-bagi` (mevcut) | hap görünümü taşınacak |
| `.panel` | `.kart` (mevcut) | yüzey dili taşınacak |
| `.kpi` / `.kpis` | `.olcu-karti` / `.olcu-izgarasi` (yeni) | `.kart-izgarasi` var, dili yok |
| `.kpi-symbol` | `.olcu-simgesi` (yeni) | yok |
| `.section-head` | `.bolum-basligi` (yeni) | yok |
| `.eyebrow` | `.ust-etiket` (yeni) | yok |
| `.tag` | `.rozet` (mevcut) | görünüm taşınacak |
| `.empty` | `.bos-durum` (mevcut) | kesik çerçeve taşınacak |
| `.text-action` | `.dugme` (mevcut) | görünüm taşınacak |
| `.filter-field` / `.period-bar` | `.filtre-alani` / `.filtre-cubugu` (yeni) | yok |
| `.transaction` / `.tx-*` | `.hareket-tablosu` satırları (mevcut) | yoğunluk/ton taşınacak |
| `.modal` / `.modal-backdrop` | `.kanit-modali` (`<dialog>`, mevcut) | görünüm `<dialog>`'a uyarlanacak |
| `.tone-income` / `.tone-expense` | `.yon-artis` / `.yon-azalis` (mevcut) | renk çifti taşınacak |

V1'e özgü ve V2'de karşılığı olmayan, **şimdilik taşınmayacak** olanlar:
`.donut`, `.cash-chart`, `.slice`, `.chart-legend` (grafik dili),
`.incoming-*` (belge yükleme akışı — ayrı iş), `.payroll-*`,
`.account-*`, `.product-*`, `.institution-*` (bunların V2'de kendi
ekranları var; yerleşimleri bölüm 6'daki T7'de tek tek ele alınacak).

---

## 5. Envanter D — Ekran yapıları

V1'in altı görünümü ve V2'deki karşılıkları:

| V1 görünümü | Yapı | V2 ekranı |
|---|---|---|
| Genel Bakış | `hero` + `kpis` (4 ölçü) + `insight-grid` (panel'ler) | `genel-bakis` |
| Hareketler | `period-bar` + `detail-grid` + `detail-list` (rich-list) | `hareketler` |
| Finansal Ürünler | `product-grid` + `product-card` + `account-tabs` | `finansal-urunler`, `urun-detay` |
| Bordrolar | `payroll-cards` + `payroll-sections` + `payroll-overview` | `bordrolar` |
| Kişisel Borçlar | `debt-cards` + modal + `debt-actions` | `kisi-borclari` |
| Belge Yükle | `incoming-layout` + `incoming-list` + `incoming-records` | `belge-merkezi` (yükleme yok) |

V2'de fazladan olan ve V1'de deseni bulunmayan ekranlar: `kart-atama`,
`kart-hareketleri`, `mutabakat`, `yaklasan-odemeler`, `yukumluluklar`.
Bunlar mevcut bileşen dilinden türetilecek; yeni desen icat edilmeyecek.

---

## 6. Kontrol listesi

Her madde tek iştir. Tamamlananın kutusu işaretlenir ve commit'i yazılır.

### T1 — Token ve tema katmanı

- [x] T1.1 V1'in açık tema paleti `stil/tema.css` içine Türkçe token adlarıyla taşındı
- [x] T1.2 V1'in koyu tema paleti taşındı (`prefers-color-scheme` + `[data-theme]` birlikte)
- [x] T1.3 Üç font ailesi (display/body/utility) token olarak tanımlandı
- [x] T1.4 `--radius`, `--shadow`, soft renk çiftleri tanımlandı
- [x] T1.5 Gövde gradient zemini uygulandı
- [x] T1.6 Kontrast ölçüldü; AA sağlamayan token düzeltildi (E-04)

### T2 — Kabuk ve üst bar

- [x] T2.1 `.ana` kabuk genişliği ve dolgusu V1 ölçüsüne getirildi
- [x] T2.2 Üst bar iki yana yaslanan düzene geçti
- [x] T2.3 Marka işareti (kare, yuvarlatılmış, gölgeli) eklendi
- [x] T2.4 Tazelik çubuğu "canlı hap" görünümüne getirildi
- [x] T2.5 Tema seçici eklendi (açık/koyu/sistem, `aria-pressed`, tercih kalıcı)

### T3 — Gezinme

- [x] T3.1 Gezinme yapışkan, tek satır, yatay kaydırılabilir şeride dönüştü
- [x] T3.2 Kaydırma çubuğu gizlendi, blur'lu yarı saydam zemin uygulandı
- [x] T3.3 Bağlar hap görünümüne geçti; aktif durum `aria-current` ile taşındı
- [x] T3.4 Mobilde dokunma hedefi ≥44px korundu (RS-04)

### T4 — Bileşen dili

- [x] T4.1 `.kart` panel yüzeyine dönüştü (radius, gölge, kenarlık)
- [x] T4.2 Ölçü kartı ve ızgarası eklendi (mobilde 2 sütun)
- [x] T4.3 Ölçü simgesi ve renk tonları (olumlu/olumsuz/nötr) eklendi
- [x] T4.4 Bölüm başlığı ve üst etiket desenleri eklendi
- [x] T4.5 Rozet ve etiket görünümü V1 diline getirildi
- [x] T4.6 Boş durum kesik çerçeveli desene geçti
- [x] T4.7 Düğme ve form alanı görünümü taşındı (odak halkası korunarak)
- [x] T4.8 V1'in 21 çizgi ikonu taşındı (`bilesen/ikon.js`, innerHTML'siz)
- [x] T4.9 Marka işareti ve ölçü kartları ikonlu
- [x] T4.10 Giriş bloğu (`hero`) eklendi

### T5 — Liste ve tablo yoğunluğu

- [x] T5.1 Hareket satırı V1 diline geçti: ikon rozeti + iki satırlı metin + mono tutar
- [x] T5.2 Tutar sütunu utility fontla ve yön rengiyle gösterildi
- [x] T5.3 Mobil kart düzeni korunarak V1 satır dili uygulandı (RS-03)

### T6 — Modal

- [x] T6.1 `<dialog>` V1 modal görünümüne getirildi (blur'lu arka plan, radius 24px)
- [x] T6.2 Mobilde alt sayfa (bottom sheet) davranışı eklendi
- [x] T6.3 Odak tuzağı ve geri verme davranışı bozulmadan korundu (E-03)

### T7 — Ekran yerleşimleri

- [x] T7.1 `genel-bakis` ölçü ızgarasına geçti
- [x] T7.2 `hareketler` liste düzeni + filtre çubuğu (ürün, başlangıç, bitiş —
      üçü de API'de destekli; kategori filtresi veri olmadığı için yok)
- [x] T7.3 `finansal-urunler` ürün kartı ızgarasına geçti (ikon + tür + 3 ölçü)
- [x] T7.4 `urun-detay` giriş bloğu + ölçü ızgarası + değer satırlarına geçti
- [x] T7.5 `bordrolar` bordro kartı düzenine geçti (tablo → kart; net sağ üstte)
- [x] T7.6 `kisi-borclari` veri kartı düzenine geçti (borç ve kanıt kartları)
- [x] T7.7 `yaklasan-odemeler` ölçü ızgarası + grup kartlarına geçti
- [x] T7.8 `yukumluluklar` ölçü ızgarası + veri kartına geçti
- [x] T7.9 `mutabakat` skor ölçüleri + aday kartlarına geçti
- [x] T7.10 `kart-atama` veri kartı + ikon rozetine geçti
- [x] T7.11 `kart-hareketleri` filtre çubuğu + ölçü ızgarasına geçti
- [x] T7.12 `belge-merkezi` giriş bloğu + durum ölçülerine geçti

### T8 — Kapılar

- [x] T8.1 Mevcut arayüz sözleşme testleri yeşil (F-01..F-06, RS-01..04, E-01..E-10)
- [x] T8.2 Kontrast için ölçülebilir bir kapı eklendi
- [ ] T8.3 Panelde gerçek cihazda görüldü ve kullanıcı kabul etti

### T9 — V1'e birebir yaklaşma (kullanıcı talebi, 2026-08-27)

- [x] T9.1 Kabuk yapısı V1'in `shell`'i oldu; genişlik tek yerde
- [x] T9.2 Global dönem çubuğu (Yıl/Ay) eklendi; seçim bütün ekranlarda geçerli
- [x] T9.3 Alt bilgi (footer) eklendi
- [x] T9.4 Tablo başlık satırı görsel olarak gizlendi (V1'de liste var, başlık satırı yok)
- [x] T9.5 Panoya iki sütunlu içgörü ızgarası: son hareketler + veri kapsamı
- [x] T9.6 Ürünler kuruma göre gruplandı (V1'in `bank-group`'u)
- [x] T9.7 Ekrandaki bütün metinler Türkçe karakterle yazıldı
- [x] T9.8 API'nin ekrana bastığı metinler (kapı notu, kapsam gerekçesi) Türkçeleştirildi
- [x] T9.9 Maskeli referanslar bölümü kaldırıldı
- [x] T9.10 Nakit akış grafiği taşındı (`/api/v2/aylik-akis` + `bilesen/akis-grafigi.js`)
- [~] T9.11 Kategori dağılımı (donut) — **veri yok, ölçüldü**: aşağıya bakın

---

## 6.1 Taşıma sırasında ortaya çıkanlar

**V1'in açık teması WCAG AA'yı sağlamıyordu.** Ölçüm yapılınca beş ton
eşiğin altında çıktı ve hepsi küçük puntolu metinde kullanılıyordu:
`gold` beyaz üzerinde 2.48 (UI eşiği 3.0'ın bile altında), `coral` 3.55
(tutar sütunu 11px normal metin), `muted` 4.33, `green` yumuşak zemin
üzerinde 4.02, `violet` 4.44. Ton ve doygunluk korunarak yalnız açıklık
düşürüldü. Koyu paletin otuz çiftinin tamamı zaten AA'ydı ve birebir
taşındı. Kontrast artık `test_tema_token_ciftleri_AA_saglar` ile kapıda
(T8.2).

**Gezinme deseni uyarlandı.** V1'in 6 sekmesi küçük ekranda
`repeat(6,1fr)` ızgaraya düşüyor; V2'de 11 ekran var ve o ızgara birebir
taşınamaz. Yapışkan, tek satır, yatay kaydırılan şerit temel alındı.

**Kırılım noktaları V2'nin sözleşmesinde kaldı.** V1'in 360/430/650/960
değerleri taşınmadı; taşınan, V1'in o kırılımlarda yaptığı iştir.

**`bilesen.css` 389 satır.** F-02 sınırı 400. Bir sonraki bileşen işinden
önce dosya bölünmelidir.

**Sınıf adları taşınmadı.** V1 İngilizce ve sunumsal (`.kpi`, `.panel`),
V2 Türkçe ve semantiktir (`.olcu-karti`, `.kart`). Taşınan görünümdür.

---

## 6.3 Taşıma sırasında çıkan iki kural ihlali

**`toFixed` kullanmıştım.** Kişi borçlarının TRY toplamını almak için
`Number(...).toFixed(2)` yazdım; bu hem F-06 kapısını kırıyor hem de
parayı kayan noktaya sokuyordu. Yerine `bicimleme.js` içine `paraTopla`
eklendi: toplama **kuruş tamsayısı** (BigInt) üzerinden yapılıyor,
sonuç yine string dönüyor. Arayüzde toplama kaçınılmaz olduğunda bile
`Number`'a çevrilmez.

**Ortak bileşen çıkarıldı.** `hero`, `kpi` ve `payroll-card` desenleri
on iki ekrana kopyalanacaktı; `bilesen/olcu.js` içinde tek yerde durur.
Kopyalansaydı bir ölçünün yazı boyutu bir ekranda değişir, ötekilerde
kalırdı — aynı sayı iki ekranda iki farklı şey gibi görünürdü.

---

## 6.4 Kategori dağılımı neden taşınamadı (ölçüldü, 2026-08-27)

Donut grafiği için kategori kırılımı gerekiyordu. Uç yazmadan önce veri
ölçüldü ve sonuç ikisini birden kapattı:

```text
V2     kategori tanimi 11   kategori esleme kurali 0
       islem 1011           kategorili islem 0
       isyeri 0             isyerili islem 0

Legacy islem 1335           kategorili islem 0
       kategori 0           kural 0
```

**Kategorileme hiçbir sistemde hiç doldurulmamış.** Bu bir V2 gerilemesi
değildir; V1'in donut'u da boş veri üstünde duruyordu. Dolayısıyla V1
kapanırken kaybedilen bir kategori verisi yok.

Kategori dağılımı istenirse yapılacak iş bir grafik değil, bir
**sınıflandırma yeteneğidir**: eşleme kuralları, işyeri çözümlemesi ve
—bu projenin diğer kimlik kapıları gibi— kullanıcı onayı. Ayrı bir faz
olarak ele alınmalıdır.

Nakit akış grafiği ise gerçek veriye dayanıyor ve taşındı: 1011 işlem,
8 ay. Serinin toplamı panonun dönem özetiyle **kuruşu kuruşuna** eşit ve
bu bir test kapısı (`test_seri_toplami_panonun_donem_ozetine_esittir`).

---

## 6.2 V2 API'sinde karşılığı olmadığı için taşınamayanlar

Bunlar tasarım eksiği değildir; veri yoktur. Taşınmaları için önce uç
gerekir.

| V1'deki | Gereken veri | Durum |
|---|---|---|
| Donut grafik (kategori dağılımı) | kategori kırılımı | `/dashboard` dönmüyor |
| Nakit akış grafiği | aylık gelir/gider serisi | uç yok |
| Hareket satırındaki kategori hapı | `hareket.kategori` | alan yok |
| Kategori paneli ve filtresi | kategori listesi + eşleme | uç yok |

`kategori` ve `kategori_esleme_kurali` tabloları V2 şemasında **var**;
eksik olan API yüzeyi. Kategori uçları yazıldığında bu dört öğe de
tasarım tarafında hazır bileşenlerle karşılanabilir.

Hareket satırının ikonu bu yüzden kategoriden değil, **bilinenden**
türetiliyor: olay türü TRANSFER ise `transfer`, değilse yöne göre
`income`/`expense`. Uydurulmuş bir kategori ikonu, olmayan bir
sınıflandırmayı varmış gibi gösterirdi.

---

## 7. İlgili belgeler

- [V2_API_VE_ARAYUZ_SOZLESMESI.md](V2_API_VE_ARAYUZ_SOZLESMESI.md) — bölüm 6 ve 7, bağlayıcı arayüz kuralları
- [PANEL_ARAYUZ_STANDARDI.md](PANEL_ARAYUZ_STANDARDI.md)
- [DASHBOARD_TASARIMI.md](DASHBOARD_TASARIMI.md)
