# V2 API ve Arayuz Sozlesmesi

**Durum:** FAZ A — BAGLAYICI
**Otorite:** [V2_MIMARI_KARARLARI.md](V2_MIMARI_KARARLARI.md) > [V2_HEDEF_VERI_MODELI.md](V2_HEDEF_VERI_MODELI.md) > bu belge.
**Kanit:** [V2_MIMARI_INCELEME_KANITLARI.md](V2_MIMARI_INCELEME_KANITLARI.md)

Bu belgedeki butun ornek request/response govdeleri **sentetik ve
maskelidir**; gercek veri icermez.

---

## 1. Genel API kurallari

```text
A-01  Butun uclar /api/v2 onekiyle yasar. Mevcut 40 legacy uc
      (/hesaplar, /islemler, /kategoriler, ...) V2'de bulunmaz.
A-02  Disariya id degil uuid verilir. Sayisal id API yuzeyinde YOKTUR.
A-03  ORM nesnesi dogrudan API cevabi YAPILMAZ (AGENTS.md md. 7);
      her uc icin ayri Pydantic response semasi vardir.
A-04  Para degerleri string olarak serialize edilir ("1234.56");
      JSON float KULLANILMAZ.
A-05  Zaman degerleri ISO 8601 + offset ("2026-03-04T14:05:00+03:00").
      Saat bilinmiyorsa zaman alani null, tarih alani dolu doner.
A-06  P2/P3 sinifi alanlar yetki kontrolunden gecer; P3 alanlar
      HICBIR cevapta yer almaz.
A-07  Tarih filtreleri her uc icin KENDI domainine gore tanimlanir.
      Global alt sinir YOKTUR (K-08).
A-08  Listeleme uclari cursor tabanli sayfalama kullanir
      (limit + next_cursor); offset kullanilmaz.
A-09  Butun listeleme cevaplari veri_tazeligi blogu tasir.
A-10  Hata cevabi makine okunur kod tasir; serbest metin hata yoktur.
```

### 1.1 Tarih filtresi sozlesmesi (K-08 karsiligi)

Bugun 8 endpoint `Query(2026, ge=2026)` imzasi tasimaktadir ve 2026 oncesi
istek HTTP 422 doner (B-23). V2'de:

| Uc | Tarih parametreleri | Alt sinir |
|---|---|---|
| `/api/v2/dashboard` | `donem_baslangici`, `donem_bitisi` | Yok; varsayilan **current year** |
| `/api/v2/hareketler` | `baslangic`, `bitis` | Yok; veriden turetilir |
| `/api/v2/bordrolar` | `yil`, `ay` | Yok; **2022 dahil erisilebilir** |
| `/api/v2/yaklasan-odemeler` | `ufuk_gunu` (varsayilan 30) | Bugun |
| `/api/v2/takvim` | `ay` (`YYYY-MM`) | Yok |
| `/api/v2/kaynaklar` | `ilk_gorulme_baslangici` | Yok |

**Baglayici kural.** Varsayilan donem bir **sunum tercihi**dir; bir veri
kisiti degildir. Kullanici acikca daha eski bir donem isterse istek
reddedilmez.

### 1.2 Hata sozlesmesi

```json
{
  "hata": {
    "kod": "URUN_BULUNAMADI",
    "mesaj": "Istenen finansal urun bulunamadi.",
    "detay": {"uuid": "00000000-0000-0000-0000-000000000000"}
  }
}
```

`kod` degerleri kapali kumedendir. `detay` icinde P2/P3 sinifi alan bulunamaz
(R-04).

---

## 2. Endpoint listesi

| Yontem | Uc | Amac |
|---|---|---|
| `GET` | `/api/v2/dashboard` | Genel bakis ozeti |
| `GET` | `/api/v2/hareketler` | Canonical hareket defteri |
| `GET` | `/api/v2/hareketler/{uuid}` | Tekil hareket + ayaklar + kanit |
| `GET` | `/api/v2/finansal-urunler` | Urun listesi ve ozetleri |
| `GET` | `/api/v2/finansal-urunler/{uuid}` | Urun detayi |
| `GET` | `/api/v2/kart-hesaplari/{uuid}/hareketler` | Kart hesabi geneli hareket |
| `GET` | `/api/v2/kartlar/{uuid}/hareketler` | Tekil kart hareketleri |
| `GET` | `/api/v2/krediler/{uuid}` | Kredi detayi, plan, taksitler |
| `GET` | `/api/v2/kisi-borclari/{uuid}` | Kisi borcu zaman cizgisi |
| `GET` | `/api/v2/bordrolar` | Bordro listesi (2022-2026) |
| `GET` | `/api/v2/bordrolar/{uuid}` | Bordro detayi ve kalemleri |
| `GET` | `/api/v2/yukumluluklar` | Yukumluluk listesi |
| `GET` | `/api/v2/yaklasan-odemeler` | Ufuk icindeki vadeler |
| `GET` | `/api/v2/takvim` | Ay bazli vade takvimi |
| `GET` | `/api/v2/importlar` | Import kosulari |
| `GET` | `/api/v2/importlar/{uuid}` | Import kapsam raporu |
| `GET` | `/api/v2/kaynaklar/{uuid}` | Kaynak belge kanit detayi |
| `GET` | `/api/v2/yatirimlar` | Yatirim ozeti (feature flag) |
| `GET` | `/api/v2/oneriler` | Oneri listesi (feature flag) |

---

## 3. Ornek contract'lar (sentetik ve maskeli)

### 3.1 `GET /api/v2/dashboard`

```text
GET /api/v2/dashboard?donem_baslangici=2026-03-01&donem_bitisi=2026-03-31
```

```json
{
  "donem": {"baslangic": "2026-03-01", "bitis": "2026-03-31"},
  "ozet": {
    "toplam_varlik": "128450.00",
    "toplam_borc": "76310.00",
    "net_varlik": "52140.00",
    "donem_geliri": "45000.00",
    "donem_gideri": "31280.00",
    "para_birimi": "TRY"
  },
  "yaklasan_odeme_ozeti": {
    "yedi_gun": {"adet": 2, "tutar": "8450.00"},
    "otuz_gun": {"adet": 5, "tutar": "19730.00"},
    "gecikmis": {"adet": 0, "tutar": "0.00"}
  },
  "mutabakat_farki": {
    "kaynak": "TOPLU_FINANSAL_DURUM_GORUNTUSU",
    "gozlem_zamani": "2026-03-28T21:10:00+03:00",
    "snapshot_net_varlik": "52190.00",
    "turetilmis_net_varlik": "52140.00",
    "fark": "50.00",
    "aciklama": "Snapshot sonrasi kaydedilen bir hareket var."
  },
  "veri_tazeligi": {
    "son_import_zamani": "2026-03-29T09:14:00+03:00",
    "en_eski_kanit_tarihi": "2022-01-31",
    "en_yeni_kanit_tarihi": "2026-03-28",
    "acik_mutabakat_adayi": 3,
    "kart_belirsiz_satir": 4
  }
}
```

**Kurallar.** `donem_geliri` ve `donem_gideri` **transferleri icermez**
(K-05 / `mv_aylik_ozet`). `mutabakat_farki` bir hata degil, olculen ve
aciklanan farktir (V-S5).

### 3.2 `GET /api/v2/hareketler`

```text
GET /api/v2/hareketler?urun=<uuid>&baslangic=2026-03-01&bitis=2026-03-31&limit=50
```

```json
{
  "hareketler": [
    {
      "uuid": "11111111-1111-1111-1111-111111111111",
      "olay_tarihi": "2026-03-04",
      "olay_zamani": "2026-03-04T14:05:00+03:00",
      "olay_turu": "HARCAMA",
      "aciklama": "ORNEK MARKET",
      "kategori": {"kod": "MARKET", "ad": "Market"},
      "ayak": {
        "yon": "-",
        "tutar": "250.00",
        "para_birimi": "TRY",
        "urun": {"uuid": "...", "gorunen_ad": "Paraf Kart ****1234"},
        "kart": {
          "uuid": "...",
          "gorunen_ad": "Ek kart ****5678",
          "kart_formu": "FIZIKSEL",
          "hamil_turu": "EK"
        }
      },
      "kalite_durumu": "TAM",
      "kanit_sayisi": 1
    },
    {
      "uuid": "22222222-2222-2222-2222-222222222222",
      "olay_tarihi": "2026-03-20",
      "olay_zamani": null,
      "olay_turu": "TRANSFER",
      "aciklama": "Kart borcu odemesi",
      "kategori": null,
      "ayak": {
        "yon": "-",
        "tutar": "370.00",
        "para_birimi": "TRY",
        "urun": {"uuid": "...", "gorunen_ad": "Vadesiz hesap ****9012"},
        "kart": null
      },
      "karsi_ayak": {
        "yon": "+",
        "tutar": "370.00",
        "urun": {"uuid": "...", "gorunen_ad": "Paraf Kart ****1234"}
      },
      "kalite_durumu": "TAM",
      "kanit_sayisi": 2
    }
  ],
  "next_cursor": "...",
  "veri_tazeligi": {"son_import_zamani": "2026-03-29T09:14:00+03:00"}
}
```

**Kurallar.**

- `urun` parametresi verildiginde her hareket **o urunun ayagi** gorunumuyle
  doner; transfer ise `karsi_ayak` bilgilendirme amaciyla eklenir.
- `olay_zamani` `null` olabilir; saat bilinmiyorsa **uydurulmaz** (A-05).
- `kart` alani `null` ise ve `kalite_durumu` `KART_BELIRSIZ` ise, arayuz
  bunu rozetle gosterir.

### 3.3 `GET /api/v2/hareketler/{uuid}` — kanit drilldown

```json
{
  "uuid": "11111111-1111-1111-1111-111111111111",
  "olay_tarihi": "2026-03-04",
  "olay_turu": "HARCAMA",
  "durum": "ONAYLI",
  "ayaklar": [
    {"yon": "-", "tutar": "250.00", "para_birimi": "TRY",
     "urun": {"uuid": "...", "gorunen_ad": "Paraf Kart ****1234"},
     "kart": {"uuid": "...", "gorunen_ad": "Ek kart ****5678"},
     "bilesenler": []}
  ],
  "kanitlar": [
    {
      "kaynak_kayit_uuid": "...",
      "kaynak_uuid": "...",
      "belge_ailesi": "KART_EKSTRESI_PDF",
      "gorunen_ad": "Kart ekstresi 2026-03",
      "sayfa_no": 2,
      "sira_no": 17,
      "konum_kaniti": {"bbox": [72.0, 410.5, 523.0, 424.0]},
      "cikarim_guveni": 0.99,
      "ocr_guveni": null,
      "kart_cozumleme_yontemi": "BOLUM_BAGLAMI"
    }
  ],
  "mutabakat": {"durum": "ESLESTI", "aday_sayisi": 1}
}
```

**Kural (A-06).** `ham_metin` ve `ham_alanlar` (P3) bu cevapta **yoktur**.
Yalnizca konum ve guven kaniti doner.

### 3.4 `GET /api/v2/finansal-urunler/{uuid}` — urun detayi

```json
{
  "uuid": "...",
  "gorunen_ad": "Paraf Kart ****1234",
  "urun_turu": "KART_HESABI",
  "kurum": {"kod": "HALKBANK", "ad": "Halkbank"},
  "ozet": {
    "donem_borcu": "4310.00",
    "asgari_odeme": "860.00",
    "kullanilabilir_limit": "15690.00",
    "toplam_limit": "20000.00",
    "son_odeme_tarihi": "2026-04-08"
  },
  "kartlar": [
    {"uuid": "...", "gorunen_ad": "Asil kart ****1234",
     "kart_formu": "FIZIKSEL", "hamil_turu": "ASIL", "durum": "AKTIF"},
    {"uuid": "...", "gorunen_ad": "Ek kart ****5678",
     "kart_formu": "FIZIKSEL", "hamil_turu": "EK", "durum": "AKTIF"},
    {"uuid": "...", "gorunen_ad": "Sanal kart ****9900",
     "kart_formu": "SANAL", "hamil_turu": "ASIL", "durum": "AKTIF"}
  ],
  "bolumler": [
    "ozet", "hareket_defteri", "ekstreler", "kartlar", "taksitler",
    "yukumlulukler", "odemeler", "snapshot_gecmisi", "kaynak_kanitlari",
    "veri_kalitesi"
  ],
  "veri_kalitesi": {
    "kart_belirsiz_satir": 4,
    "acik_mutabakat_adayi": 1,
    "son_kanit_tarihi": "2026-03-28",
    "kanit_dosya_sayisi": 5
  }
}
```

### 3.5 `GET /api/v2/kartlar/{uuid}/hareketler` — kart filtresi

```text
GET /api/v2/kartlar/<ek-kart-uuid>/hareketler?baslangic=2026-03-01
```

```json
{
  "kart": {"uuid": "...", "gorunen_ad": "Ek kart ****5678",
           "kart_formu": "FIZIKSEL", "hamil_turu": "EK"},
  "kart_hesabi": {"uuid": "...", "gorunen_ad": "Paraf Kart ****1234"},
  "toplam": {"harcama": "120.00", "iade": "0.00", "para_birimi": "TRY"},
  "satirlar": [
    {"islem_zamani": "2026-03-06T11:20:00+03:00", "satir_turu": "HARCAMA",
     "tutar": "120.00", "aciklama": "ORNEK ECZANE",
     "kart_cozumleme_yontemi": "BOLUM_BAGLAMI", "kalite_durumu": "TAM",
     "hareket_uuid": "..."}
  ],
  "kapsam_uyarisi": {
    "kart_belirsiz_satir": 4,
    "mesaj": "Bu kart hesabinda 4 satirin karti belirlenemedi; tekil kart filtresinde gorunmezler."
  }
}
```

**Kural.** `kapsam_uyarisi` **zorunludur**. Tekil kart filtresi eksik veri
gosterebilir; kullanicidan bu gizlenmez (K-06).

### 3.6 `GET /api/v2/yaklasan-odemeler`

```text
GET /api/v2/yaklasan-odemeler?ufuk_gunu=30
```

```json
{
  "ufuk": {"baslangic": "2026-03-29", "bitis": "2026-04-28"},
  "gruplar": {
    "gecikmis": [],
    "bu_hafta": [
      {"uuid": "...", "yukumluluk_turu": "KART_EKSTRESI",
       "urun": {"uuid": "...", "gorunen_ad": "Paraf Kart ****1234"},
       "vade_tarihi": "2026-04-08", "vade_zamani": null,
       "toplam_odeme_tutari": "4310.00", "asgari_odeme_tutari": "860.00",
       "odenen": "0.00", "kalan": "4310.00", "durum": "BEKLIYOR",
       "kanit": {"kaynak_uuid": "...", "belge_ailesi": "KART_EKSTRESI_PDF"}}
    ],
    "bu_ay": [
      {"uuid": "...", "yukumluluk_turu": "KREDI_TAKSITI",
       "urun": {"uuid": "...", "gorunen_ad": "Ihtiyac kredisi ****3456"},
       "vade_tarihi": "2026-04-10", "vade_zamani": null,
       "toplam_odeme_tutari": "3200.00", "asgari_odeme_tutari": null,
       "odenen": "0.00", "kalan": "3200.00", "durum": "BEKLIYOR"}
    ],
    "belirsiz": [
      {"uuid": "...", "yukumluluk_turu": "KISI_BORCU",
       "vade_tarihi": null, "toplam_odeme_tutari": null,
       "durum": "BELIRSIZ",
       "aciklama": "Kaynakta vade bilgisi yok; tarih uydurulmadi."}
    ]
  },
  "toplam": {"adet": 5, "tutar": "19730.00", "para_birimi": "TRY"}
}
```

**Kurallar.**

- `kalan` her zaman **turetilir** (bkz. veri modeli 12.2 formulu).
- `vade_zamani` `null` olabilir; **saat uydurulmaz**.
- `BELIRSIZ` grubu gizlenmez; kullanicinin eksik veriyi gormesi
  bir kabul kriteridir.

### 3.7 `GET /api/v2/takvim`

```json
{
  "ay": "2026-04",
  "zaman_dilimi": "Europe/Istanbul",
  "gunler": [
    {"tarih": "2026-04-08", "vadeler": [
      {"uuid": "...", "yukumluluk_turu": "KART_EKSTRESI",
       "kalan": "4310.00", "durum": "BEKLIYOR"}
    ]},
    {"tarih": "2026-04-10", "vadeler": [
      {"uuid": "...", "yukumluluk_turu": "KREDI_TAKSITI",
       "kalan": "3200.00", "durum": "BEKLIYOR"}
    ]}
  ],
  "bildirimler": [
    {"yukumluluk_donemi_uuid": "...", "planlanan_zaman": "2026-04-05T09:00:00+03:00",
     "kanal": "UYGULAMA_ICI", "durum": "PLANLANDI"}
  ]
}
```

### 3.8 `GET /api/v2/bordrolar` — 2022-2026

```text
GET /api/v2/bordrolar?yil=2022
```

```json
{
  "yil": 2022,
  "bordrolar": [
    {"uuid": "...", "donem": "2022-08", "isveren": "ORNEK KURUM",
     "brut": "18500.00", "net_odenen": "13920.00",
     "kanit": {"kaynak_uuid": "...", "belge_ailesi": "BORDRO_PDF"}}
  ],
  "kapsam": {
    "beklenen_donem": 12,
    "mevcut_donem": 4,
    "ice_aktarilmayan": [
      {"donem": "2022-09", "neden": "ICE_AKTARILMAYACAK",
       "aciklama": "Fotografli bordro kullanici karariyla kapsam disi."}
    ]
  }
}
```

**Kural.** `yil=2022` istegi **kabul edilir**. Bugunku `ge=2026` kisiti
(B-23) kaldirilmistir. `kapsam.ice_aktarilmayan` blogu, kullanici karariyla
disarida birakilan donemi acikca gosterir; sessiz eksik veri yoktur.

### 3.9 `GET /api/v2/importlar/{uuid}` — kapsam raporu

```json
{
  "uuid": "...",
  "baslama_zamani": "2026-03-29T09:00:00+03:00",
  "bitis_zamani": "2026-03-29T09:14:00+03:00",
  "durum": "TAMAMLANDI",
  "kapsam": {
    "manifest_dosya_sayisi": 81,
    "islenen_dosya": 77,
    "atlanan_dosya": 4,
    "karantina_dosya": 0
  },
  "belge_ailesi_kapsami": [
    {"aile": "BORDRO_PDF", "beklenen": 45, "islenen": 44, "atlanan": 1},
    {"aile": "KART_EKSTRESI_PDF", "beklenen": 10, "islenen": 10, "atlanan": 0},
    {"aile": "CALISMA_ICAP_ARSIVI_RAR", "beklenen": 2, "islenen": 0, "atlanan": 2}
  ],
  "uretilen": {
    "kaynak_kayit": 4812, "islem": 1240, "islem_ayagi": 1418,
    "yukumluluk_donemi": 96
  },
  "kalite": {"kart_belirsiz_satir": 4, "acik_mutabakat_adayi": 3},
  "invariant_ihlali": [],
  "ikinci_kosu_yeni_kayit": 0
}
```

### 3.10 `GET /api/v2/kaynaklar/{uuid}` — kanit detayi

```json
{
  "uuid": "...",
  "gorunen_ad": "Kart ekstresi 2026-03",
  "belge_ailesi": "KART_EKSTRESI_PDF",
  "kurum": {"kod": "HALKBANK"},
  "boyut_bayt": 184320,
  "uzanti": ".pdf",
  "ilk_gorulme_zamani": "2026-03-29T09:02:00+03:00",
  "islemeler": [
    {"uuid": "...", "isleyici_adi": "HalkbankKartEkstresiPdfParserV2",
     "isleyici_surumu": "2.0", "deneme_no": 1, "durum": "TAMAMLANDI",
     "uretilen_kayit_sayisi": 46, "guncel_mi": true}
  ],
  "uretilen_domain": {
    "kart_ekstresi": 1, "kart_ekstresi_satiri": 46,
    "islem": 44, "yukumluluk_donemi": 1
  },
  "karantina": []
}
```

**Kural (A-06).** `orijinal_ad`, `saklanan_yol`, `sha256` ve `ham_metin`
(P3) bu cevapta **yoktur**. `gorunen_ad` turetilmis, maskeli bir addir.

---

## 4. Feature flag'li uclar

`/api/v2/yatirimlar` ve `/api/v2/oneriler` varsayilan olarak **kapalidir**.

```json
{
  "hata": {
    "kod": "OZELLIK_KAPALI",
    "mesaj": "Bu ozellik su anda etkin degil.",
    "detay": {"ozellik": "yatirimlar", "faz": "G"}
  }
}
```

HTTP durum kodu `404` doner (ozelligin varligi sizdirilmaz).

`/api/v2/oneriler` acildiginda her oneri **zorunlu** olarak su alanlari
tasir (I-A1):

```json
{
  "uuid": "...",
  "baslik": "...",
  "aciklama": "...",
  "veri_kesim_zamani": "2026-03-29T09:14:00+03:00",
  "model_surumu": "...",
  "harness_surumu": "...",
  "kanitlar": [{"tur": "TURETILMIS_OZET", "referans": "..."}],
  "onay": {"durum": "BEKLIYOR", "onaylayan": null, "zaman": null}
}
```

**Kural.** Ajan hicbir kosulda finansal kayit degistiremez; degisiklik
yalnizca `onay.durum = "ONAYLANDI"` sonrasi kullanici oturumunda gerceklesir
(I-A3).

---

## 5. Bilgi mimarisi — ana ekranlar

```text
Genel Bakis
Hareketler
Finansal Urunler
Yaklasan Odemeler
Kisi Borclari
Bordrolar
Belge ve Ice Aktarma Merkezi
Yatirimlar          (feature flag)
Oneriler            (feature flag)
```

| Ekran | Birincil soru | Ana uc |
|---|---|---|
| Genel Bakis | "Durumum ne?" | `/dashboard` |
| Hareketler | "Para nereye gitti?" | `/hareketler` |
| Finansal Urunler | "Hangi urunde ne var?" | `/finansal-urunler` |
| Yaklasan Odemeler | "Ne zaman ne odeyecegim?" | `/yaklasan-odemeler`, `/takvim` |
| Kisi Borclari | "Kim bana ne borclu?" | `/kisi-borclari/{uuid}` |
| Bordrolar | "2022'den bugune ne kazandim?" | `/bordrolar` |
| Belge ve Ice Aktarma | "Bu rakam nereden geliyor?" | `/importlar`, `/kaynaklar/{uuid}` |

### 5.1 Finansal urun detayi — zorunlu bolumler

```text
urun ozeti
hareket defteri
ekstreler
kartlar ve kart filtresi
taksitler
yukumlulukler / yaklasan odeme
odemeler ve dagitimlar
snapshot gecmisi
kaynak kanitlari
veri tazeligi / kalite durumu
```

Her bolum ayri veri cagrisi yapar; urun detayi tek dev response degildir.

### 5.2 Drilldown akislari

```text
AKIS 1 — Urun -> kart -> hareket -> kanit
  Finansal Urunler
    -> urun karti tiklanir
      -> "Kartlar" bolumu: asil / ek / sanal kart listesi
        -> tekil kart tiklanir  (GET /kartlar/{uuid}/hareketler)
          -> hareket tiklanir   (GET /hareketler/{uuid})
            -> "Kanitlar": belge ailesi, sayfa no, konum, guven
              -> kaynak tiklanir (GET /kaynaklar/{uuid})

AKIS 2 — Yaklasan odeme -> yukumluluk -> kanit
  Yaklasan Odemeler
    -> vade tiklanir
      -> yukumluluk donemi: toplam / asgari / odenen / kalan
        -> "Odemeler": eslesen islemler ve dagitim tutarlari
          -> "Kanit": vadenin okundugu belge

AKIS 3 — Kalite uyarisi -> cozumleme
  Urun detayi "Veri Kalitesi"
    -> "4 satirin karti belirsiz" tiklanir
      -> KART_BELIRSIZ satir listesi
        -> satir icin manuel kart atamasi (onay kayitli)

AKIS 4 — Bordro -> banka hareketi
  Bordrolar
    -> bordro tiklanir
      -> kalemler (kazanc / kesinti / bilgi)
        -> "Odeme eslesmesi": banka maas hareketi
          -> ayni olay oldugu ACIKCA gosterilir (cift gelir yok)
```

### 5.3 Gorunurluk kurallari

```text
U-01  Her finansal rakamin yaninda kanit erisimi bulunur.
      Kanitsiz rakam gosterilmez.
U-02  Kalite durumu (KART_BELIRSIZ, mutabakat bekliyor) GIZLENMEZ;
      rozet olarak gosterilir.
U-03  Veri tazeligi her ekranda gorunur: son import zamani ve
      en yeni kanit tarihi.
U-04  Transfer islemleri hareket listesinde gorunur fakat
      gelir/gider toplamlarina GIRMEZ; arayuz bunu etiketle belirtir.
U-05  BELIRSIZ durumlu yukumluluk gizlenmez; ayri grupta gosterilir.
U-06  Ice aktarilmayan belge (2022-09 gibi) kapsam blogunda
      ACIKCA listelenir.
U-07  P3 alanlar hicbir ekranda gosterilmez.
```

---

## 6. Moduler frontend klasor plani

Bugun arayuz tek dosyadir: 112 900 bayt, 525 satir, en uzun satir
4 068 karakter (B-27). V2'de:

```text
arayuz/
  index.html                    yalniz iskelet ve modul girisi
  stil/
    temel.css                   reset, tipografi, renk degiskenleri
    duzen.css                   grid, responsive kirilim noktalari
    bilesen.css                 kart, tablo, rozet, modal
    tema.css                    acik/koyu tema degiskenleri
  kod/
    main.js                     uygulama girisi, yonlendirme
    api/
      istemci.js                fetch sarmalayici, hata sozlesmesi
      uclar.js                  /api/v2 uc tanimlari
    durum/
      magaza.js                 merkezi state
      secici.js                 turetilmis gorunum secicileri
    bilesen/
      urun-karti.js
      hareket-tablosu.js
      kanit-paneli.js
      kalite-rozeti.js
      takvim.js
      tazelik-cubugu.js
    ekran/
      genel-bakis.js
      hareketler.js
      finansal-urunler.js
      urun-detay.js
      yaklasan-odemeler.js
      kisi-borclari.js
      bordrolar.js
      belge-merkezi.js
      yatirimlar.js             feature flag
      oneriler.js               feature flag
    yardimci/
      bicimleme.js              para, tarih, maskeleme
      erisilebilirlik.js        odak yonetimi, duyuru
```

**Kurallar.**

```text
F-01  Native ES modules kullanilir; bundle araci zorunlu degildir (R-03).
F-02  Bir dosya 400 satiri asmaz.
F-03  Bir satir 120 karakteri asmaz.
F-04  Bilesen dosyasi dogrudan fetch YAPMAZ; yalniz api/istemci.js kullanir.
F-05  Ekran dosyasi DOM'a dogrudan innerHTML ile guvenilmeyen metin yazmaz.
F-06  Para bicimleme tek yerde (bicimleme.js) yapilir.
```

---

## 7. Desktop / mobil / erisilebilirlik kriterleri

Bunlar **baglayici kabul kriteridir** (K-11), iyilestirme onerisi degildir.

### 7.1 Responsive

```text
RS-01  Kirilim noktalari: <=640px (mobil), 641-1024px (tablet), >1024px (masaustu)
RS-02  Mobilde yatay kaydirma YOKTUR; genis tablolar kendi
       overflow-x konteynerinde kayar.
RS-03  Hareket tablosu mobilde kart duzenine gecer.
RS-04  Dokunma hedefi en az 44x44 px.
RS-05  Urun detay bolumleri mobilde akordeon olur.
```

### 7.2 Erisilebilirlik

```text
E-01  Butun etkilesimli ogeler klavyeyle erisilebilir (Tab sirasi mantikli).
E-02  Odak gostergesi gorunur; outline: none tek basina kullanilmaz.
E-03  Modal acildiginda odak tuzagi kurulur, Esc ile kapanir,
      kapaninca odak tetikleyen ogeye doner.
E-04  Renk kontrasti WCAG AA (normal metin 4.5:1, buyuk metin 3:1).
E-05  Anlam yalniz renkle tasinmaz; kalite durumu rozet METNI de tasir
      (ornek: "Kart belirsiz").
E-06  Tablolarda <th scope> ve caption bulunur.
E-07  Dinamik guncellemeler aria-live ile duyurulur.
E-08  Butun form alanlarinin <label> bagi vardir.
E-09  prefers-reduced-motion desteklenir.
E-10  Sayfa dili lang="tr" olarak isaretlenir.
```

### 7.3 Klavye kisayollari

| Kisayol | Islev |
|---|---|
| `/` | Arama alanina odaklan |
| `g` sonra `g` | Genel Bakis |
| `g` sonra `h` | Hareketler |
| `g` sonra `u` | Finansal Urunler |
| `g` sonra `y` | Yaklasan Odemeler |
| `Esc` | Modal/panel kapat |

### 7.4 Test kapisi

```text
Mevcut tests/birim/test_arayuz_responsive.py testi korunur ve genisletilir:
  - kirilim noktasi varligi
  - yatay kaydirma yoklugu
  - dosya basina satir limiti (F-02)
  - satir uzunlugu limiti (F-03)
  - lang="tr" ve temel a11y isaretlemeleri
```

---

## 8. Legacy uc -> V2 uc eslemesi

| Legacy uc | V2 karsiligi | Not |
|---|---|---|
| `GET /hesaplar` | `GET /api/v2/finansal-urunler` | Urun turu filtresiyle |
| `GET /islemler` | `GET /api/v2/hareketler` | Ayak tabanli gorunum |
| `GET /kategoriler` | `GET /api/v2/hareketler` filtre parametresi | Ayri uc gerekmez |
| `GET /isyerleri` | Urun/hareket filtresi | Ayri uc gerekmez |
| `GET /mutabakat-adaylari` | `GET /api/v2/importlar/{uuid}` icinde | Import baglaminda |
| `GET /planlar` | Butce ekrani (Faz F sonrasi) | `yukumluluk` ile karistirilmaz |
| `GET /analiz/*` | `GET /api/v2/dashboard` | 2026 kisiti kaldirilir |
| `GET /gelenler` | `GET /api/v2/importlar` | Kapsam raporuyla |
| `POST /*` mutasyon uclari | Faz F kapsaminda yeniden tasarlanir | Faz A'da sozlesme disi |

**Not.** Faz A yalniz okuma sozlesmesini kilitler. Yazma uclari (manuel
kart atamasi, mutabakat onayi, kisi eslesmesi onayi) Faz F kapsaminda ayrica
tasarlanir; her biri `denetim_olayi` uretir.

---

## Ilgili belgeler

- [V2_MIMARI_KARARLARI.md](V2_MIMARI_KARARLARI.md)
- [V2_HEDEF_VERI_MODELI.md](V2_HEDEF_VERI_MODELI.md)
- [V2_KAYNAK_IMPORT_SOZLESMESI.md](V2_KAYNAK_IMPORT_SOZLESMESI.md)
- [V2_GECIS_RESET_VE_GERI_DONUS_PLANI.md](V2_GECIS_RESET_VE_GERI_DONUS_PLANI.md)
- [V2_KABUL_MATRISI.md](V2_KABUL_MATRISI.md)
- [V2_MIMARI_INCELEME_KANITLARI.md](V2_MIMARI_INCELEME_KANITLARI.md)
