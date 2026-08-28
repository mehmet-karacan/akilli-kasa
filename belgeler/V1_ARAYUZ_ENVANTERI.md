# V1 Arayüz Envanteri

Bu belge V1 panelinin (`arayuz/index.html`) **koddan mekanik olarak**
çıkarılmış envanteridir; izlenim değil ölçümdür.

```text
CSS kuralı        484
CSS sınıfı        172
JS fonksiyonu     50
render fonksiyonu 11
stil bloğu        41.880 bayt (tek dosya içinde)
```

---

## 1. Kabuk yapısı

V1 tek sayfadır; bütün görünümler `main.shell` içinde yaşar.

```text
body
  main.shell
    header.topbar        marka (mark + ad) | top-actions (live, theme-picker)
    nav.primary-nav      6 sekme, yapışkan, yatay kaydırmalı
    section.period-bar   Yıl | Ay | Arama  (yapışkan)
    div#dashboardView    pano (aşağıda)
    section.detail-view  liste görünümü (sekmeden açılır)
    footer.app-footer
  modal-backdrop x4      kategori, bordro, borç, borç formu
```

## 2. Pano kompozisyonu

```text
section.hero
  div      > p.eyebrow + h1 + p.hero-copy
  button.net-card > span + strong + p + div.balance-line
section.kpis          4 x button.kpi
  span.kpi-symbol + span.kpi-label(i + metin) + strong + small
aside.pending-note    onay bekleyen kayıt uyarısı + eylem
div.insight-grid
  section.panel > section-head + tag > div.cash-chart
  section.panel > section-head + tag > div.donut-wrap > div.donut
div.detail-grid
  section.panel.category-panel > section-head + account-tabs > category-list
  section.panel > section-head + tag > div.transactions
section.panel.accounts-panel  > institution-grid   (Finansal Ürünler)
section.panel.accounts-panel  > institution-grid   (Kişisel Borçlar)
```

## 3. Detay görünümü

```text
section.detail-view
  div.detail-summary   > detail-stat x N (ikon + başlık + değer)
  section.panel        > section-head + tag > div.transactions.detail-list
```

Sekmeye tıklanınca pano gizlenir, detay görünümü açılır (`openDetail`,
5144 bayt); filtreler
`configureDetailFilters` ile o sekmeye göre yeniden kurulur.

## 4. Render fonksiyonları

| Fonksiyon | Boyut | Ürettiği sınıflar |
|---|---|---|
| `renderAccounts` | 1081 B | account-state, institution-card, institution-head, institution-metrics |
| `renderBenefits` | 1087 B | benefit-brand, benefit-card, benefit-mark, benefit-metric, benefit-note |
| `renderCategoryPanel` | 1710 B | category-label, category-meta, category-name, category-row, category-value, mini-icon |
| `renderDebtCards` | 279 B | - |
| `renderDebtModal` | 825 B | - |
| `renderDonut` | 1268 B | donut-entry, slice |
| `renderIncomingShell` | 1532 B | file-picker, file-picker-button, file-picker-name, incoming-feedback, incoming-field, incoming-form |
| `renderKisiBorclariShell` | 301 B | debt-actions, institution-grid, text-action |
| `renderMonths` | 916 B | bar expense, bar income, month-column, month-label |
| `renderPersonDebts` | 271 B | - |
| `renderTransactions` | 395 B | - |

## 5. Bileşen envanteri

172 sınıfın tamamı, işlevine göre. `kural` sütunu o sınıfa ait CSS
kuralı sayısıdır: yüksek sayı, bileşenin durum/kırılım açısından
zengin olduğunu gösterir.

### Kabuk

| V1 sınıfı | kural |
|---|---|
| `.shell` | 4 |
| `.topbar` | 3 |
| `.brand` | 6 |
| `.mark` | 5 |
| `.live` | 4 |
| `.updated` | 2 |
| `.top-actions` | 4 |
| `.theme-picker` | 2 |
| `.theme-choice` | 6 |
| `.primary-nav` | 6 |
| `.nav-tab` | 6 |
| `.active` | 4 |
| `.app-footer` | 3 |
| `.sr-only` | 1 |

### Dönem çubuğu

| V1 sınıfı | kural |
|---|---|
| `.period-bar` | 6 |
| `.period-title` | 4 |
| `.period-field` | 7 |
| `.period-search` | 1 |
| `.filter-field` | 6 |

### Giriş

| V1 sınıfı | kural |
|---|---|
| `.hero` | 9 |
| `.hero-copy` | 1 |
| `.eyebrow` | 1 |
| `.net-card` | 9 |
| `.balance-line` | 2 |

### Ölçü

| V1 sınıfı | kural |
|---|---|
| `.kpis` | 5 |
| `.kpi` | 16 |
| `.kpi-label` | 4 |
| `.kpi-symbol` | 5 |
| `.income` | 5 |
| `.expense` | 5 |

### Panel

| V1 sınıfı | kural |
|---|---|
| `.panel` | 10 |
| `.card` | 7 |
| `.section-head` | 4 |
| `.tag` | 2 |
| `.text-action` | 2 |
| `.empty` | 2 |
| `.accounts-panel` | 1 |
| `.rich-list` | 2 |
| `.scrollable` | 1 |

### Grafik

| V1 sınıfı | kural |
|---|---|
| `.insight-grid` | 3 |
| `.cash-chart` | 6 |
| `.month-column` | 3 |
| `.month-label` | 2 |
| `.bar` | 5 |
| `.chart-legend` | 1 |
| `.legend-item` | 3 |
| `.donut` | 9 |
| `.donut-wrap` | 3 |
| `.donut-center` | 3 |
| `.base` | 2 |
| `.slice` | 4 |
| `.donut-entry` | 7 |
| `.donut-legend` | 2 |
| `.track` | 5 |

### Kategori

| V1 sınıfı | kural |
|---|---|
| `.category-panel` | 3 |
| `.category-list` | 2 |
| `.category-row` | 11 |
| `.category-name` | 1 |
| `.category-value` | 3 |
| `.category-label` | 1 |
| `.category-meta` | 2 |
| `.category-total` | 1 |
| `.category-toggle` | 5 |
| `.income-categories` | 2 |

### Hareket

| V1 sınıfı | kural |
|---|---|
| `.transactions` | 3 |
| `.transaction` | 12 |
| `.tx-icon` | 3 |
| `.tx-main` | 5 |
| `.tx-amount` | 4 |
| `.tx-category` | 4 |
| `.detail-list` | 10 |

### Detay

| V1 sınıfı | kural |
|---|---|
| `.detail-view` | 5 |
| `.detail-grid` | 3 |
| `.detail-summary` | 2 |
| `.detail-stat` | 10 |
| `.detail-stat-icon` | 8 |
| `.detail-stat-title` | 1 |
| `.detail-toolbar` | 1 |
| `.detail-filter-group` | 3 |
| `.detail-heading` | 2 |

### Hesap

| V1 sınıfı | kural |
|---|---|
| `.account-grid` | 3 |
| `.account-card` | 14 |
| `.account-top` | 1 |
| `.account-kind` | 2 |
| `.account-state` | 4 |
| `.account-flow` | 5 |
| `.account-limit` | 1 |
| `.account-limit-label` | 2 |
| `.account-tabs` | 3 |
| `.account-tab` | 6 |
| `.account-detail-card` | 4 |
| `.account-detail-grid` | 2 |
| `.account-detail-metrics` | 3 |

### Ürün

| V1 sınıfı | kural |
|---|---|
| `.product-groups` | 1 |
| `.product-grid` | 4 |
| `.product-card` | 11 |
| `.product-icon` | 7 |
| `.product-type` | 4 |
| `.product-metrics` | 3 |
| `.product-metric` | 7 |
| `.product-heading` | 3 |
| `.product-primary` | 4 |
| `.product-state` | 4 |
| `.card-product` | 9 |
| `.credit-product` | 1 |
| `.bank-group` | 8 |
| `.bank-group-head` | 5 |
| `.bank-group-title` | 2 |
| `.institution-grid` | 3 |
| `.institution-card` | 3 |
| `.institution-head` | 6 |
| `.institution-metrics` | 4 |

### Bordro

| V1 sınıfı | kural |
|---|---|
| `.payroll-cards` | 1 |
| `.payroll-card` | 3 |
| `.payroll-card-button` | 3 |
| `.payroll-head` | 4 |
| `.payroll-net` | 4 |
| `.payroll-line` | 3 |
| `.payroll-row` | 3 |
| `.payroll-title` | 3 |
| `.payroll-overview` | 11 |
| `.payroll-sections` | 2 |
| `.payroll-section` | 5 |
| `.payroll-metric-icon` | 4 |

### Modal

| V1 sınıfı | kural |
|---|---|
| `.modal` | 5 |
| `.modal-backdrop` | 3 |
| `.modal-head` | 4 |
| `.modal-body` | 3 |
| `.modal-close` | 3 |
| `.modal-actions` | 2 |
| `.modal-summary` | 2 |
| `.modal-stat` | 4 |
| `.modal-open` | 1 |

### Kişi borcu

| V1 sınıfı | kural |
|---|---|
| `.debt-actions` | 1 |
| `.debt-icon` | 3 |

### Belge yükleme

| V1 sınıfı | kural |
|---|---|
| `.incoming-layout` | 2 |
| `.incoming-main` | 6 |
| `.incoming-form` | 4 |
| `.incoming-field` | 8 |
| `.incoming-submit` | 2 |
| `.incoming-feedback` | 1 |
| `.incoming-help` | 1 |
| `.incoming-icon` | 1 |
| `.incoming-list` | 1 |
| `.incoming-records` | 4 |
| `.incoming-row` | 4 |
| `.incoming-state` | 4 |
| `.file-picker` | 3 |
| `.file-picker-button` | 4 |
| `.file-picker-name` | 1 |

### Durum

| V1 sınıfı | kural |
|---|---|
| `.pending-note` | 5 |
| `.pending-action` | 2 |
| `.pending-note-actions` | 2 |
| `.quarantine` | 1 |
| `.quarantined` | 2 |
| `.error` | 1 |
| `.failed` | 1 |
| `.waiting` | 1 |
| `.closed` | 4 |
| `.show` | 2 |
| `.tone-income` | 2 |
| `.tone-expense` | 2 |
| `.tone-gold` | 2 |
| `.tone-violet` | 3 |
| `.line-icon` | 6 |
| `.mini-icon` | 2 |

### Yan haklar

| V1 sınıfı | kural |
|---|---|
| `.benefit-panel` | 1 |
| `.benefit-card` | 4 |
| `.benefit-brand` | 4 |
| `.benefit-mark` | 1 |
| `.benefit-metric` | 3 |
| `.benefit-note` | 1 |

## 6. Tasarım standartları

```text
font   --display Georgia serif | --body Inter | --utility mono
renk   ink muted paper card line + blue green coral gold violet (+soft)
yüzey  --radius 22px | --shadow 0 18px 50px rgba(31,49,78,.08)
zemin  linear-gradient(180deg,#eef3fa,#f8fafc 340px,paper)
tema   açık + [data-theme=dark] + prefers-color-scheme
kırılım 360 / 430 / 650 / 960 px
```
