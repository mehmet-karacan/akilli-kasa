/**
 * Halka grafik (V1'in `donut`'u).
 *
 * Daire cevresi uzerinde `stroke-dasharray` ile dilim cizilir. V1 bunu
 * `innerHTML` ile basiyordu; burada `createElementNS` kullanilir (F-05).
 *
 * Dilim sayisi SINIRLIDIR: V1 ilk dortu gosterir, gerisini "diger"de
 * toplar. Yirmi dilimli bir halka bir sey anlatmaz.
 *
 * Halka tek basina birakilmaz; yanindaki liste ayni veriyi oran
 * cubuklariyla ve TUTARLA gosterir (E-05).
 */

import { paraBicimle, paraTopla } from "../yardimci/bicimleme.js";

const AD_ALANI = "http://www.w3.org/2000/svg";
const YARICAP = 42;
const CEVRE = 2 * Math.PI * YARICAP;

/** V1'in palet sirasi: mavi, yesil, mercan, mor, altin. */
const RENKLER = ["--mavi", "--yesil", "--mercan", "--mor", "--altin"];

export const AZAMI_DILIM = 4;

/** Paylari ilk `AZAMI_DILIM` + "diger" olacak sekilde topla. */
export function dilimleriHazirla(paylar) {
  const ilkler = paylar.slice(0, AZAMI_DILIM);
  const kalan = paylar.slice(AZAMI_DILIM);
  if (kalan.length === 0) {
    return ilkler.map((pay, sira) => ({ ...pay, renk: RENKLER[sira % RENKLER.length] }));
  }
  // Toplama kurus tamsayisiyla yapilir; "diger" dilimi de bir tutardir
  // ve kayan noktaya emanet edilmez.
  const digerToplam = paraTopla(kalan.map((pay) => pay.tutar));
  return [
    ...ilkler.map((pay, sira) => ({ ...pay, renk: RENKLER[sira % RENKLER.length] })),
    {
      urun_uuid: "",
      gorunen_ad: `Diğer (${kalan.length})`,
      tutar: digerToplam,
      renk: RENKLER[AZAMI_DILIM % RENKLER.length],
    },
  ];
}

export function donutCiz(dilimler, toplam, paraBirimi) {
  const kutu = document.createElement("div");
  kutu.className = "halka-kabi";

  const halka = document.createElement("div");
  halka.className = "halka";

  const svg = document.createElementNS(AD_ALANI, "svg");
  svg.setAttribute("viewBox", "0 0 100 100");
  svg.setAttribute("aria-hidden", "true");
  svg.append(daire("halka-taban", CEVRE, 0, null));

  const olcek = Number(toplam || 0);
  let baslangic = 0;
  for (const dilim of dilimler) {
    const oran = olcek > 0 ? Number(dilim.tutar || 0) / olcek : 0;
    const uzunluk = CEVRE * oran;
    svg.append(daire("halka-dilimi", uzunluk, baslangic, dilim.renk));
    baslangic += uzunluk;
  }
  halka.append(svg);

  const orta = document.createElement("div");
  orta.className = "halka-ortasi";
  const ust = document.createElement("span");
  ust.textContent = "Toplam çıkış";
  const deger = document.createElement("strong");
  deger.textContent = paraBicimle(toplam, paraBirimi);
  orta.append(ust, deger);
  halka.append(orta);

  kutu.append(halka);
  return kutu;
}

function daire(sinif, uzunluk, kaydirma, renk) {
  const oge = document.createElementNS(AD_ALANI, "circle");
  oge.setAttribute("class", sinif);
  oge.setAttribute("cx", "50");
  oge.setAttribute("cy", "50");
  oge.setAttribute("r", String(YARICAP));
  oge.setAttribute("stroke-dasharray", `${uzunluk} ${CEVRE}`);
  oge.setAttribute("stroke-dashoffset", String(-kaydirma));
  if (renk) {
    oge.setAttribute("stroke", `var(${renk})`);
  }
  return oge;
}

/**
 * Halkanin metin karsiligi: oran cubuklu liste (V1'in `category-list`'i).
 */
export function dagilimListesi(dilimler, toplam, paraBirimi, secildi) {
  const liste = document.createElement("div");
  liste.className = "dagilim-listesi";
  const olcek = Number(toplam || 0);

  for (const dilim of dilimler) {
    const satir = document.createElement(dilim.urun_uuid ? "button" : "div");
    satir.className = "dagilim-satiri";
    if (dilim.urun_uuid) {
      satir.type = "button";
      satir.addEventListener("click", () => secildi(dilim.urun_uuid));
    }

    const ust = document.createElement("div");
    ust.className = "dagilim-basi";
    const ad = document.createElement("span");
    ad.className = "dagilim-adi";
    ad.textContent = dilim.gorunen_ad;
    const tutar = document.createElement("b");
    tutar.className = "sayi";
    tutar.textContent = paraBicimle(dilim.tutar, paraBirimi);
    ust.append(ad, tutar);

    const ray = document.createElement("div");
    ray.className = "oran-rayi";
    const dolgu = document.createElement("i");
    const yuzde = olcek > 0 ? Math.round((Number(dilim.tutar || 0) / olcek) * 100) : 0;
    dolgu.style.width = `${Math.max(yuzde, 1)}%`;
    dolgu.style.background = `var(${dilim.renk})`;
    ray.append(dolgu);

    satir.append(ust, ray);
    liste.append(satir);
  }
  return liste;
}
