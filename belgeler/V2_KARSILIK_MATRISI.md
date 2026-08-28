# V2 Karşılık Matrisi

[V1_ARAYUZ_ENVANTERI.md](V1_ARAYUZ_ENVANTERI.md) belgesindeki 172 V1
sınıfının her birinin V2 karşılığı. Amaç: V2 ekranı açıldığında V1 gibi
görünmesi.

```text
VAR        130  taşındı
EKSIK       14  veri var, yapılabilir
VERI YOK    21  besleyecek veri ya da uç yok
V1'E OZGU    7  V2'de karşılığı olmayan işlev
```

---

## Kabuk

| V1 | V2 | Durum |
|---|---|---|
| `.shell` | `kabuk` | ✅ VAR |
| `.topbar` | `ust-bar` | ✅ VAR |
| `.brand` | `marka` | ✅ VAR |
| `.mark` | `marka-isareti` | ✅ VAR |
| `.live` | `tazelik-cubugu` | ✅ VAR |
| `.updated` | `tazelik-cubugu` | ✅ VAR |
| `.top-actions` | `ust-eylemler` | ✅ VAR |
| `.theme-picker` | `tema-secici` | ✅ VAR |
| `.theme-choice` | `tema-dugmesi` | ✅ VAR |
| `.primary-nav` | `gezinme` | ✅ VAR |
| `.nav-tab` | `gezinme-bagi` | ✅ VAR |
| `.active` | `aria-current` | ✅ VAR |
| `.app-footer` | `alt-bilgi` | ✅ VAR |
| `.sr-only` | `gorsel-gizli` | ✅ VAR |

## Dönem çubuğu

| V1 | V2 | Durum |
|---|---|---|
| `.period-bar` | `donem-cubugu` | ✅ VAR |
| `.period-title` | `donem-basligi` | ✅ VAR |
| `.period-field` | `donem-cubugu label+select` | ✅ VAR |
| `.period-search` | - | ⛔ VERI YOK |
| `.filter-field` | `filtre-alani` | ✅ VAR |

## Giriş

| V1 | V2 | Durum |
|---|---|---|
| `.hero` | `hero` | ✅ VAR |
| `.hero-copy` | `hero p` | ✅ VAR |
| `.eyebrow` | `ust-etiket` | ✅ VAR |
| `.net-card` | `net-karti` | ✅ VAR |
| `.balance-line` | - | ⬜ EKSIK |

## Ölçü

| V1 | V2 | Durum |
|---|---|---|
| `.kpis` | `olcu-izgarasi` | ✅ VAR |
| `.kpi` | `olcu-karti` | ✅ VAR |
| `.kpi-label` | `olcu-etiketi` | ✅ VAR |
| `.kpi-symbol` | `olcu-simgesi` | ✅ VAR |
| `.income` | `olcu-karti.olumlu` | ✅ VAR |
| `.expense` | `olcu-karti.olumsuz` | ✅ VAR |

## Panel

| V1 | V2 | Durum |
|---|---|---|
| `.panel` | `kart` | ✅ VAR |
| `.card` | `kart` | ✅ VAR |
| `.section-head` | `bolum-basligi` | ✅ VAR |
| `.tag` | `rozet` | ✅ VAR |
| `.text-action` | `dugme` | ✅ VAR |
| `.empty` | `bos-durum` | ✅ VAR |
| `.accounts-panel` | `kart` | ✅ VAR |
| `.rich-list` | `kaydirilabilir` | ✅ VAR |
| `.scrollable` | `kaydirilabilir` | ✅ VAR |

## Grafik

| V1 | V2 | Durum |
|---|---|---|
| `.insight-grid` | `icgoru-izgarasi` | ✅ VAR |
| `.cash-chart` | `akis-grafigi` | ✅ VAR |
| `.month-column` | `ay-kolonu` | ✅ VAR |
| `.month-label` | `ay-etiketi` | ✅ VAR |
| `.bar` | `cubuk` | ✅ VAR |
| `.chart-legend` | `grafik-gostergesi` | ✅ VAR |
| `.legend-item` | `gosterge-ogesi` | ✅ VAR |
| `.donut` | `halka` | ✅ VAR |
| `.donut-wrap` | `halka-kabi` | ✅ VAR |
| `.donut-center` | `halka-ortasi` | ✅ VAR |
| `.base` | `halka-taban` | ✅ VAR |
| `.slice` | `halka-dilimi` | ✅ VAR |
| `.donut-entry` | `dagilim-satiri` | ✅ VAR |
| `.donut-legend` | `dagilim-listesi` | ✅ VAR |
| `.track` | `oran-rayi` | ✅ VAR |

## Kategori

| V1 | V2 | Durum |
|---|---|---|
| `.category-panel` | - | ⛔ VERI YOK |
| `.category-list` | `dagilim-listesi` | ✅ VAR |
| `.category-row` | `dagilim-satiri` | ✅ VAR |
| `.category-name` | `dagilim-adi` | ✅ VAR |
| `.category-value` | `dagilim-basi b` | ✅ VAR |
| `.category-label` | - | ⛔ VERI YOK |
| `.category-meta` | - | ⛔ VERI YOK |
| `.category-total` | - | ⛔ VERI YOK |
| `.category-toggle` | - | ⬜ EKSIK |
| `.income-categories` | - | ⛔ VERI YOK |

## Hareket

| V1 | V2 | Durum |
|---|---|---|
| `.transactions` | `hareket-tablosu` | ✅ VAR |
| `.transaction` | `hareket-tablosu tr` | ✅ VAR |
| `.tx-icon` | `ikon-rozeti` | ✅ VAR |
| `.tx-main` | `hareket-metni` | ✅ VAR |
| `.tx-amount` | `sayi` | ✅ VAR |
| `.tx-category` | - | ⛔ VERI YOK |
| `.detail-list` | `kaydirilabilir` | ✅ VAR |

## Detay

| V1 | V2 | Durum |
|---|---|---|
| `.detail-view` | `detay-izgarasi` | ✅ VAR |
| `.detail-grid` | `detay-izgarasi` | ✅ VAR |
| `.detail-summary` | `detay-ozeti` | ✅ VAR |
| `.detail-stat` | `detay-olcusu` | ✅ VAR |
| `.detail-stat-icon` | `detay-olcu-simgesi` | ✅ VAR |
| `.detail-stat-title` | `detay-olcu-basi` | ✅ VAR |
| `.detail-toolbar` | `filtre-cubugu` | ✅ VAR |
| `.detail-filter-group` | `filtre-cubugu` | ✅ VAR |
| `.detail-heading` | `bolum-basligi` | ✅ VAR |

## Hesap

| V1 | V2 | Durum |
|---|---|---|
| `.account-grid` | - | ⬜ EKSIK |
| `.account-card` | - | ⬜ EKSIK |
| `.account-top` | - | ⬜ EKSIK |
| `.account-kind` | - | ⬜ EKSIK |
| `.account-state` | - | ⬜ EKSIK |
| `.account-flow` | - | ⬜ EKSIK |
| `.account-limit` | - | ⛔ VERI YOK |
| `.account-limit-label` | - | ⛔ VERI YOK |
| `.account-tabs` | - | ⬜ EKSIK |
| `.account-tab` | - | ⬜ EKSIK |
| `.account-detail-card` | - | ⬜ EKSIK |
| `.account-detail-grid` | - | ⬜ EKSIK |
| `.account-detail-metrics` | - | ⬜ EKSIK |

## Ürün

| V1 | V2 | Durum |
|---|---|---|
| `.product-groups` | `kurum-grubu` | ✅ VAR |
| `.product-grid` | `urun-izgarasi` | ✅ VAR |
| `.product-card` | `urun-karti` | ✅ VAR |
| `.product-icon` | `ikon-rozeti` | ✅ VAR |
| `.product-type` | `urun-turu` | ✅ VAR |
| `.product-metrics` | `urun-olculeri` | ✅ VAR |
| `.product-metric` | `urun-olcusu` | ✅ VAR |
| `.product-heading` | `bolum-basligi` | ✅ VAR |
| `.product-primary` | - | ⬜ EKSIK |
| `.product-state` | `rozet` | ✅ VAR |
| `.card-product` | `urun-karti.kart-urunu` | ✅ VAR |
| `.credit-product` | `urun-karti.kart-urunu` | ✅ VAR |
| `.bank-group` | `kurum-grubu` | ✅ VAR |
| `.bank-group-head` | `kurum-basi` | ✅ VAR |
| `.bank-group-title` | `kurum-basi h3` | ✅ VAR |
| `.institution-grid` | `kurum-izgarasi` | ✅ VAR |
| `.institution-card` | `kurum-karti` | ✅ VAR |
| `.institution-head` | `kurum-karti-basi` | ✅ VAR |
| `.institution-metrics` | `kurum-olculeri` | ✅ VAR |

## Bordro

| V1 | V2 | Durum |
|---|---|---|
| `.payroll-cards` | `kart-listesi` | ✅ VAR |
| `.payroll-card` | `veri-karti` | ✅ VAR |
| `.payroll-card-button` | `veri-karti` | ✅ VAR |
| `.payroll-head` | `veri-karti-basi` | ✅ VAR |
| `.payroll-net` | `veri-vurgusu` | ✅ VAR |
| `.payroll-line` | `deger-satiri` | ✅ VAR |
| `.payroll-row` | `deger-satiri` | ✅ VAR |
| `.payroll-title` | `veri-karti h3` | ✅ VAR |
| `.payroll-overview` | `modal-ozeti` | ✅ VAR |
| `.payroll-sections` | `modal-govdesi` | ✅ VAR |
| `.payroll-section` | `modal-olcusu` | ✅ VAR |
| `.payroll-metric-icon` | `modal-olcu-simgesi` | ✅ VAR |

## Modal

| V1 | V2 | Durum |
|---|---|---|
| `.modal` | `kanit-modali` | ✅ VAR |
| `.modal-backdrop` | `dialog::backdrop` | ✅ VAR |
| `.modal-head` | `modal-basi` | ✅ VAR |
| `.modal-body` | `modal-govdesi` | ✅ VAR |
| `.modal-close` | `modal-kapat` | ✅ VAR |
| `.modal-actions` | `modal-govdesi` | ✅ VAR |
| `.modal-summary` | `modal-ozeti` | ✅ VAR |
| `.modal-stat` | `modal-olcusu` | ✅ VAR |
| `.modal-open` | `dialog[open]` | ✅ VAR |

## Kişi borcu

| V1 | V2 | Durum |
|---|---|---|
| `.debt-actions` | - | ⛔ VERI YOK |
| `.debt-icon` | `ikon-rozeti` | ✅ VAR |

## Belge yükleme

| V1 | V2 | Durum |
|---|---|---|
| `.incoming-layout` | - | ⛔ VERI YOK |
| `.incoming-main` | - | ⛔ VERI YOK |
| `.incoming-form` | - | ⛔ VERI YOK |
| `.incoming-field` | - | ⛔ VERI YOK |
| `.incoming-submit` | - | ⛔ VERI YOK |
| `.incoming-feedback` | - | ⛔ VERI YOK |
| `.incoming-help` | - | ⛔ VERI YOK |
| `.incoming-icon` | - | ⛔ VERI YOK |
| `.incoming-list` | `belge-merkezi tablosu` | ✅ VAR |
| `.incoming-records` | `belge-merkezi tablosu` | ✅ VAR |
| `.incoming-row` | `hareket-tablosu tr` | ✅ VAR |
| `.incoming-state` | `rozet` | ✅ VAR |
| `.file-picker` | - | ⛔ VERI YOK |
| `.file-picker-button` | - | ⛔ VERI YOK |
| `.file-picker-name` | - | ⛔ VERI YOK |

## Durum

| V1 | V2 | Durum |
|---|---|---|
| `.pending-note` | `bekleyen-serit` | ✅ VAR |
| `.pending-action` | `bekleyen-eylemler .dugme` | ✅ VAR |
| `.pending-note-actions` | `bekleyen-eylemler` | ✅ VAR |
| `.quarantine` | `rozet-uyari` | ✅ VAR |
| `.quarantined` | `rozet-uyari` | ✅ VAR |
| `.error` | `kapsam-notu` | ✅ VAR |
| `.failed` | `rozet-uyari` | ✅ VAR |
| `.waiting` | `rozet-uyari` | ✅ VAR |
| `.closed` | `rozet` | ✅ VAR |
| `.show` | - | ➖ V1'E OZGU |
| `.tone-income` | `yon-artis` | ✅ VAR |
| `.tone-expense` | `yon-azalis` | ✅ VAR |
| `.tone-gold` | `ton-altin` | ✅ VAR |
| `.tone-violet` | `ton-mor` | ✅ VAR |
| `.line-icon` | `cizgi-ikon` | ✅ VAR |
| `.mini-icon` | `cizgi-ikon` | ✅ VAR |

## Yan haklar

| V1 | V2 | Durum |
|---|---|---|
| `.benefit-panel` | - | ➖ V1'E OZGU |
| `.benefit-card` | - | ➖ V1'E OZGU |
| `.benefit-brand` | - | ➖ V1'E OZGU |
| `.benefit-mark` | - | ➖ V1'E OZGU |
| `.benefit-metric` | - | ➖ V1'E OZGU |
| `.benefit-note` | - | ➖ V1'E OZGU |

## Kalan 14 madde

Bu turda 24 madde kapatıldı (modal ailesi, detay ölçüleri, bekleyen
şeridi, kaydırılabilir listeler, kart yüzeyi, kurum ölçüleri, bordro
kırılımı, ek tonlar). Kalanlar:

1. **Hesap kartları** (`account-*`, 11 sınıf) - ürün detayında hesap
   kartı, sekmeler ve hesap detay ızgarası. Bakiye verisi hesap
   ekstresinden geliyor; kart limiti kanıtta yok.
2. `product-primary` - ürün kartında birincil değer satırı.
3. `category-toggle` - liste daraltma düğmesi.
4. `balance-line` - net kartındaki oran çizgisi (stil hazır, kullanan
   ekran yok; varlık negatif olduğu için oran anlamlı değil).

## Yapılamayanlar ve nedeni

- **Kategori ailesi (10 sınıf)** - kategori hiçbir işlemde dolu değil
  (ölçüldü: V2 0/1011, legacy 0/1335). Ürün bazlı dağılım ile karşılandı.
- **Belge yükleme ailesi (11 sınıf)** - V2'de yükleme ucu yok.
- **Kart limiti** (`account-limit*`) - limit verisi kanıtta yok.
- **Arama** (`period-search`) - `/hareketler` ucunda metin araması yok.
- **Yan haklar (6 sınıf)** - V2'de karşılığı olmayan işlev.
