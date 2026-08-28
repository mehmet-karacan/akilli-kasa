/**
 * Modal (V1'in `modal-backdrop` + `modal` ailesi).
 *
 * V1'de bordro, kategori ve borc detaylari modalde acilir; liste
 * ekraninin yeri kaybolmaz. V2'de bu detaylar satir icinde aciliyordu
 * ve kullanici uzun listede yerini kaybediyordu.
 *
 * Yerli `<dialog>` uzerine kurulur: odak tuzagi ve Esc davranisi
 * tarayicidan gelir, elle kurulan bir tuzaktan daha guvenilirdir.
 * Kapaninca odak TETIKLEYEN ogeye doner (E-03).
 */

import { paraBicimle } from "../yardimci/bicimleme.js";
import { ikonOlustur } from "./ikon.js";

/**
 * Modali ac.
 *
 * `govdeCiz` govdeyi dolduran islevdir; icerik disaridan gelir ki modal
 * hicbir ekranin verisini bilmek zorunda kalmasin.
 */
export function modalAc({ baslik, altBaslik, tetikleyen, govdeCiz }) {
  const eski = document.getElementById("genel-modal");
  if (eski) {
    eski.remove();
  }

  const modal = document.createElement("dialog");
  modal.id = "genel-modal";
  modal.className = "genel-modal";

  const bas = document.createElement("header");
  bas.className = "modal-basi";
  const kutu = document.createElement("div");
  const ust = document.createElement("h2");
  ust.textContent = baslik;
  kutu.append(ust);
  if (altBaslik) {
    const alt = document.createElement("p");
    alt.textContent = altBaslik;
    kutu.append(alt);
  }

  const kapat = document.createElement("button");
  kapat.type = "button";
  kapat.className = "modal-kapat";
  kapat.setAttribute("aria-label", "Kapat");
  kapat.textContent = "×";
  kapat.addEventListener("click", () => modal.close());

  bas.append(kutu, kapat);

  const govde = document.createElement("div");
  govde.className = "modal-govdesi";
  govdeCiz(govde);

  modal.append(bas, govde);
  modal.addEventListener("close", () => {
    modal.remove();
    if (tetikleyen && typeof tetikleyen.focus === "function") {
      tetikleyen.focus();
    }
  });

  document.body.append(modal);
  modal.showModal();
  return modal;
}

/** V1'in `modal-summary`'si: modal basinda olcu bloklari. */
export function modalOzeti(olculer) {
  const kutu = document.createElement("div");
  kutu.className = "modal-ozeti";
  for (const olcu of olculer) {
    kutu.append(modalOlcusu(olcu));
  }
  return kutu;
}

/** V1'in `modal-stat`'i. */
function modalOlcusu({ etiket, deger, paraBirimi, ikon, ton }) {
  const oge = document.createElement("div");
  oge.className = ton ? `modal-olcusu ${ton}` : "modal-olcusu";

  if (ikon) {
    const isaret = document.createElement("span");
    isaret.className = "modal-olcu-simgesi";
    isaret.setAttribute("aria-hidden", "true");
    isaret.append(ikonOlustur(ikon));
    oge.append(isaret);
  }

  const ad = document.createElement("span");
  ad.textContent = etiket;
  const tutar = document.createElement("strong");
  tutar.textContent = paraBirimi ? paraBicimle(deger, paraBirimi) : String(deger);
  oge.append(ad, tutar);
  return oge;
}

/** V1'in `detail-stat`'i: ikonlu ozet blogu. */
export function detayOlcusu({ etiket, deger, ikon, ton }) {
  const oge = document.createElement("div");
  oge.className = ton ? `detay-olcusu ${ton}` : "detay-olcusu";

  const bas = document.createElement("div");
  bas.className = "detay-olcu-basi";
  const isaret = document.createElement("span");
  isaret.className = "detay-olcu-simgesi";
  isaret.setAttribute("aria-hidden", "true");
  isaret.append(ikonOlustur(ikon));
  const ad = document.createElement("span");
  ad.textContent = etiket;
  bas.append(isaret, ad);

  const govde = document.createElement("strong");
  govde.textContent = deger;

  oge.append(bas, govde);
  return oge;
}
