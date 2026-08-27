/**
 * Ortak yerlesim bilesenleri: giris blogu, olcu karti, veri karti.
 *
 * V1'in `hero`, `kpi` ve `payroll-card` desenleri burada TEK YERDE
 * durur. On bir ekranin her birine kopyalansaydi, bir olcunun yazi
 * boyutu bir ekranda degisir ve digerlerinde kalirdi; ayni sayi iki
 * ekranda iki farkli sey gibi gorunurdu (F-06'nin ayni gerekcesi).
 */

import { paraBicimle } from "../yardimci/bicimleme.js";
import { ikonOlustur } from "./ikon.js";

/** Ekran girisi: ust etiket, ad ve kapsam cumlesi. */
export function girisBlogu(ustEtiket, ad, altBaslik) {
  const bolum = document.createElement("section");
  bolum.className = "hero";
  const kutu = document.createElement("div");

  const etiket = document.createElement("p");
  etiket.className = "ust-etiket";
  etiket.textContent = ustEtiket;

  const baslik = document.createElement("h2");
  baslik.textContent = ad;

  kutu.append(etiket, baslik);
  if (altBaslik) {
    const alt = document.createElement("p");
    alt.textContent = altBaslik;
    kutu.append(alt);
  }
  bolum.append(kutu);
  return bolum;
}

/** Olcu izgarasi: V1'in dort sutunlu KPI seridi. */
export function olcuIzgarasi(kartlar) {
  const izgara = document.createElement("div");
  izgara.className = "olcu-izgarasi";
  izgara.append(...kartlar);
  return izgara;
}

/**
 * Olcu karti.
 *
 * `deger` null ise "Hesaplanamadi" yazilir ve SAYI GIBI gosterilmez.
 * Ton degerin isaretinden degil ANLAMINDAN gelir: pozitif bir borc iyi
 * haber degildir. Simge susleme oldugu icin ekran okuyucudan gizlenir;
 * anlami etiket tasir (E-05).
 */
export function olcuKarti(baslik, deger, ikon, ton) {
  const kart = document.createElement("section");
  kart.className = ton ? `olcu-karti ${ton}` : "olcu-karti";

  const isaret = document.createElement("span");
  isaret.className = "olcu-simgesi";
  isaret.setAttribute("aria-hidden", "true");
  isaret.append(ikonOlustur(ikon));

  const etiket = document.createElement("p");
  etiket.className = "olcu-etiketi";
  etiket.textContent = baslik;

  const govde = document.createElement("p");
  govde.className = "buyuk-deger";
  if (deger === null || deger === undefined || deger === "") {
    govde.textContent = "Hesaplanamadi";
    govde.classList.add("hesaplanamadi");
  } else {
    govde.textContent = deger;
  }

  kart.append(isaret, etiket, govde);
  return kart;
}

/** Para degeri tasiyan olcu karti. */
export function paraOlcusu(baslik, tutar, paraBirimi, ikon, ton) {
  const deger = tutar === null || tutar === undefined ? null : paraBicimle(tutar, paraBirimi);
  return olcuKarti(baslik, deger, ikon, ton);
}

/**
 * Veri karti: V1'in `payroll-card`'i.
 *
 * Basligin karsisinda tek bir VURGU degeri durur; kartin cevabini
 * verdigi soru odur. Govde, `degerSatiri` ile doldurulur.
 */
export function veriKarti({ baslik, altBaslik, ikon, vurguEtiketi, vurguDegeri, vurguTonu }) {
  const kart = document.createElement("section");
  kart.className = "veri-karti";

  const bas = document.createElement("div");
  bas.className = "veri-karti-basi";

  // Ikon ve baslik TEK grup olur; aksi halde `space-between` ucunu de
  // birbirinden ayirir ve ikon basligin degil kartin solunda kalir.
  const kimlik = document.createElement("div");
  kimlik.className = "veri-karti-kimlik";
  if (ikon) {
    const rozet = document.createElement("span");
    rozet.className = "ikon-rozeti notr";
    rozet.append(ikonOlustur(ikon));
    kimlik.append(rozet);
  }

  const sol = document.createElement("div");
  const ust = document.createElement("h3");
  ust.textContent = baslik;
  sol.append(ust);
  if (altBaslik) {
    const alt = document.createElement("p");
    alt.textContent = altBaslik;
    sol.append(alt);
  }
  kimlik.append(sol);
  bas.append(kimlik);

  if (vurguDegeri !== undefined) {
    const vurgu = document.createElement("div");
    vurgu.className = "veri-vurgusu";
    const etiket = document.createElement("span");
    etiket.textContent = vurguEtiketi || "";
    const deger = document.createElement("strong");
    if (vurguTonu) {
      deger.className = vurguTonu;
    }
    deger.textContent = vurguDegeri;
    vurgu.append(etiket, deger);
    bas.append(vurgu);
  }

  kart.append(bas);
  return kart;
}

/** Kart govdesinde etiket/deger satiri. */
export function degerSatiri(etiket, deger) {
  const satir = document.createElement("div");
  satir.className = "deger-satiri";
  const sol = document.createElement("span");
  sol.textContent = etiket;
  const sag = document.createElement("b");
  sag.textContent = deger;
  satir.append(sol, sag);
  return satir;
}

/** Kart listesi kabi. */
export function kartListesi() {
  const liste = document.createElement("div");
  liste.className = "kart-listesi";
  return liste;
}
