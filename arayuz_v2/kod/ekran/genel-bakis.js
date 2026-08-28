/**
 * Genel bakis ekrani.
 *
 * Duzen V1'in panosundan birebir alindi: hero + net karti, dort olcu,
 * icgoru izgarasi (aylik ritim + paylar), detay izgarasi (dagilim +
 * son hareketler) ve kurum panelleri.
 *
 * Bu ekranin en onemli ozelligi HESAPLANAMAYANI GOSTERMESIDIR. API bir
 * degeri hesaplayamadiginda `null` doner ve gerekcesini `kapsam`
 * blogunda yazar; ekran o gerekceyi gizlemez. Bos bir kutu gostermek,
 * sifir gostermekten cok daha durusttur.
 */

import { getir } from "../api/istemci.js";
import { UCLAR } from "../api/uclar.js";
import { akisGrafigiCiz } from "../bilesen/akis-grafigi.js";
import { dagilimListesi, dilimleriHazirla, donutCiz } from "../bilesen/donut.js";
import { hareketTablosuCiz } from "../bilesen/hareket-tablosu.js";
import { ikonOlustur } from "../bilesen/ikon.js";
import { kanitPaneliniAc } from "../bilesen/kanit-paneli.js";
import { olcuIzgarasi, olcuKarti, paraOlcusu } from "../bilesen/olcu.js";
import { detayOlcusu } from "../bilesen/modal.js";
import { tazelikCubuguCiz } from "../bilesen/tazelik-cubugu.js";
import { donemAraligi } from "../durum/magaza.js";
import { paraBicimle, paraTopla, tarihBicimle } from "../yardimci/bicimleme.js";

export async function genelBakisCiz(kap) {
  const aralik = donemAraligi();
  const veri = await getir(
    UCLAR.dashboard({ donem_baslangici: aralik.baslangic, donem_bitisi: aralik.bitis }),
  );
  tazelikCubuguCiz(veri.veri_tazeligi);

  kap.textContent = "";
  kap.append(girisBolumu(veri));
  kap.append(olculer(veri));
  const bekleyen = bekleyenSeridi(veri);
  if (bekleyen) {
    kap.append(bekleyen);
  }
  kap.append(await icgoruIzgarasi(aralik));
  kap.append(await detayIzgarasi(aralik));
  kap.append(await urunPaneli());

  for (const not of veri.kapsam || []) {
    kap.append(kapsamNotu(`${not.alan}: ${not.neden}`));
  }
}

/** V1'in `hero`'su: solda baslik, sagda net kart. */
function girisBolumu(veri) {
  const bolum = document.createElement("section");
  bolum.className = "hero";

  const sol = document.createElement("div");
  const etiket = document.createElement("p");
  etiket.className = "ust-etiket";
  const bas = tarihBicimle(veri.donem.baslangic);
  const bit = tarihBicimle(veri.donem.bitis);
  etiket.textContent = `${bas} - ${bit}`;
  const baslik = document.createElement("h2");
  baslik.textContent = "Finansal Durumunuz";
  sol.append(etiket, baslik);

  bolum.append(sol, netKarti(veri.varlik_ozeti));
  return bolum;
}

/** V1'in `net-card`'i: toplam borc ve varlik/borc oran cizgisi. */
function netKarti(varlik) {
  const kart = document.createElement("div");
  kart.className = "net-karti";

  const etiket = document.createElement("span");
  etiket.textContent = "Toplam Borç";

  const deger = document.createElement("strong");
  deger.textContent =
    varlik.toplam_borc === null
      ? "Hesaplanamadı"
      : paraBicimle(varlik.toplam_borc, varlik.para_birimi);

  const not = document.createElement("p");
  not.textContent =
    varlik.net_varlik === null
      ? "Net varlık için varlık ve borcun ikisi de gerekir"
      : `Net varlık ${paraBicimle(varlik.net_varlik, varlik.para_birimi)}`;

  kart.append(etiket, deger, not);
  return kart;
}

/** V1'in dort KPI'si. */
function olculer(veri) {
  const donem = veri.donem_ozeti;
  return olcuIzgarasi([
    paraOlcusu("Toplam Gelir", donem.donem_geliri, donem.para_birimi, "income", "olumlu"),
    paraOlcusu("Net Gider", donem.donem_gideri, donem.para_birimi, "expense", "olumsuz"),
    olcuKarti("İşlem Sayısı", String(donem.islem_sayisi), "count", null),
    paraOlcusu(
      "Gelir - Gider Farkı",
      fark(donem),
      donem.para_birimi,
      "finance",
      farkTonu(donem),
    ),
  ]);
}

/** Gelir - gider farki. Cikarma da kurus tamsayisiyla yapilir. */
function fark(donem) {
  return paraTopla([donem.donem_geliri, `-${donem.donem_gideri}`]);
}

function farkTonu(donem) {
  return fark(donem).startsWith("-") ? "olumsuz" : "olumlu";
}

/**
 * Bekleyen kayit seridi (V1'in `pending-note`'u).
 *
 * Onaylanmamis transfer adaylari donem giderini yukseltir. Serit bunu
 * bir sayiyla soyler ve karar ekranina gotururur; uyari degil OLCUMDUR.
 */
function bekleyenSeridi(veri) {
  const donem = veri.donem_ozeti;
  const acik = veri.veri_tazeligi ? veri.veri_tazeligi.acik_mutabakat_adayi : 0;
  if (!donem.transfer_adayi_sayisi && !acik) {
    return null;
  }

  const serit = document.createElement("aside");
  serit.className = "bekleyen-serit";

  const metin = document.createElement("span");
  metin.textContent =
    `${donem.transfer_adayi_sayisi} transfer adayı dönem giderinde: ` +
    paraBicimle(donem.transfer_adayi_tutari, donem.para_birimi);

  const eylemler = document.createElement("div");
  eylemler.className = "bekleyen-eylemler";
  const sayi = document.createElement("b");
  sayi.textContent = `${acik} açık aday`;
  const bag = document.createElement("a");
  bag.className = "dugme";
  bag.href = "#/mutabakat";
  bag.textContent = "Mutabakata git";
  eylemler.append(sayi, bag);

  serit.append(metin, eylemler);
  return serit;
}

/** V1'in `insight-grid`'i: aylik ritim + paylar. */
async function icgoruIzgarasi(aralik) {
  const izgara = document.createElement("div");
  izgara.className = "icgoru-izgarasi";
  izgara.append(await ritimPaneli(aralik), await paylarPaneli(aralik));
  return izgara;
}

async function ritimPaneli(aralik) {
  const panel = document.createElement("section");
  panel.className = "kart";
  try {
    const akis = await getir(
      UCLAR.aylikAkis({ baslangic: aralik.baslangic, bitis: aralik.bitis }),
    );
    panel.append(bolumBasi("Aylık Nakit Ritmi", `${akis.aylar.length} dönem`));
    panel.append(akisGrafigiCiz(akis));
  } catch {
    panel.append(bolumBasi("Aylık Nakit Ritmi", null), bosNot("Akış yüklenemedi."));
  }
  return panel;
}

async function paylarPaneli(aralik) {
  const panel = document.createElement("section");
  panel.className = "kart";
  try {
    const dagilim = await getir(
      UCLAR.urunDagilimi({ baslangic: aralik.baslangic, bitis: aralik.bitis }),
    );
    panel.append(bolumBasi("Çıkış Payları", "İlk 4"));
    if (dagilim.paylar.length === 0) {
      panel.append(bosNot("Bu dönemde çıkış yok."));
      return panel;
    }
    const dilimler = dilimleriHazirla(dagilim.paylar);
    panel.append(donutCiz(dilimler, dagilim.toplam, dagilim.para_birimi));
  } catch {
    panel.append(bolumBasi("Çıkış Payları", null), bosNot("Dağılım yüklenemedi."));
  }
  return panel;
}

/** V1'in `detail-grid`'i: dagilim listesi + son hareketler. */
async function detayIzgarasi(aralik) {
  const izgara = document.createElement("div");
  izgara.className = "detay-izgarasi";
  izgara.append(await dagilimPaneli(aralik), await sonHareketler(aralik));
  return izgara;
}

async function dagilimPaneli(aralik) {
  const panel = document.createElement("section");
  panel.className = "kart";
  panel.append(bolumBasi("Ürün Bazında Çıkış", null));
  try {
    const dagilim = await getir(
      UCLAR.urunDagilimi({ baslangic: aralik.baslangic, bitis: aralik.bitis }),
    );
    if (dagilim.paylar.length === 0) {
      panel.append(bosNot("Bu dönemde çıkış yok."));
      return panel;
    }
    panel.append(
      dagilimListesi(
        dilimleriHazirla(dagilim.paylar),
        dagilim.toplam,
        dagilim.para_birimi,
        (uuid) => {
          window.location.hash = `#/urunler/${uuid}`;
        },
      ),
    );
  } catch {
    panel.append(bosNot("Dağılım yüklenemedi."));
  }
  return panel;
}

async function sonHareketler(aralik) {
  const panel = document.createElement("section");
  panel.className = "kart";
  panel.append(bolumBasi("Son Hareketler", "Son 8"));
  try {
    const veri = await getir(
      UCLAR.hareketler({ baslangic: aralik.baslangic, bitis: aralik.bitis, limit: 8 }),
    );
    if (veri.hareketler.length === 0) {
      panel.append(bosNot("Bu dönemde hareket yok."));
      return panel;
    }
    panel.append(
      hareketTablosuCiz(veri.hareketler, {
        kaydirilabilir: true,
        baslik: "Dönemin son hareketleri",
        kanitAcildi: async (uuid, tetikleyen) => {
          const detay = await getir(UCLAR.hareket(uuid));
          kanitPaneliniAc(detay, tetikleyen);
        },
      }),
    );
  } catch {
    panel.append(bosNot("Hareketler yüklenemedi."));
  }
  return panel;
}

/** V1'in `accounts-panel`'i: urunler kurum kartlarinda. */
async function urunPaneli() {
  const panel = document.createElement("section");
  panel.className = "kart";
  panel.append(bolumBasi("Finansal Ürünler", null));
  try {
    const veri = await getir(UCLAR.urunler());
    const gruplar = new Map();
    for (const urun of veri.urunler) {
      const ad = urun.kurum.ad;
      gruplar.set(ad, [...(gruplar.get(ad) || []), urun]);
    }
    const izgara = document.createElement("div");
    izgara.className = "kurum-izgarasi";
    for (const [kurum, urunler] of gruplar) {
      izgara.append(kurumKarti(kurum, urunler));
    }
    panel.append(izgara);
  } catch {
    panel.append(bosNot("Ürünler yüklenemedi."));
  }
  return panel;
}

function kurumKarti(kurum, urunler) {
  const kart = document.createElement("button");
  kart.type = "button";
  kart.className = "kurum-karti";
  kart.addEventListener("click", () => {
    window.location.hash = "#/urunler";
  });

  const bas = document.createElement("div");
  bas.className = "kurum-karti-basi";
  const isaret = document.createElement("span");
  isaret.className = "ikon-rozeti notr";
  isaret.append(ikonOlustur("bank"));
  const ad = document.createElement("h4");
  ad.textContent = kurum;
  bas.append(isaret, ad);

  const hareket = urunler.reduce((toplam, urun) => toplam + urun.hareket_sayisi, 0);
  kart.append(bas);

  const olculer = document.createElement("div");
  olculer.className = "kurum-olculeri";
  olculer.append(
    detayOlcusu({ etiket: "Ürün", deger: String(urunler.length), ikon: "bank" }),
    detayOlcusu({ etiket: "Hareket", deger: String(hareket), ikon: "count" }),
  );
  kart.append(olculer);
  return kart;
}

/** V1'in `section-head`'i: baslik solda, etiket sagda. */
function bolumBasi(ad, etiketMetni) {
  const bas = document.createElement("div");
  bas.className = "bolum-basligi";
  const kutu = document.createElement("div");
  const baslik = document.createElement("h3");
  baslik.textContent = ad;
  kutu.append(baslik);
  bas.append(kutu);
  if (etiketMetni) {
    const etiket = document.createElement("span");
    etiket.className = "rozet rozet-bilgi";
    etiket.textContent = etiketMetni;
    bas.append(etiket);
  }
  return bas;
}

function bosNot(metin) {
  const not = document.createElement("p");
  not.className = "bos-durum";
  not.textContent = metin;
  return not;
}

function kapsamNotu(metin) {
  const not = document.createElement("p");
  not.className = "kapsam-notu";
  not.textContent = metin;
  return not;
}
