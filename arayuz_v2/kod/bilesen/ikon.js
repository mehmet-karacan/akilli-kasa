/**
 * Cizgi ikon seti.
 *
 * V1 panelinin ikonlari birebir tasindi. V1 onlari sablon dizesi ve
 * `innerHTML` ile basiyordu; V2'de `innerHTML` YASAKTIR (F-05), bu
 * yuzden sozluk SAF VERI olarak durur ve ogeler `createElementNS` ile
 * kurulur.
 *
 * Ikon SUSLEMEDIR: `aria-hidden` ile ekran okuyucudan gizlenir ve
 * anlam her zaman yanindaki metinle tasinir (E-05).
 */

const AD_ALANI = "http://www.w3.org/2000/svg";

const IKONLAR = {
  income: [
    { e: "path", d: "M12 3v14m0 0 5-5m-5 5-5-5" },
    { e: "path", d: "M5 21h14" },
  ],
  health: [
    { e: "path", d: "m10.5 13.5 3-3" },
    { e: "path", d: "M7.05 16.95a4.24 4.24 0 0 1 0-6l3.9-3.9a4.24 4.24 0 0 1 6 6l-3.9 3.9a4.24 4.24 0 0 1-6 0Z" },
  ],
  food: [
    { e: "path", d: "M7 3v8m-3-8v5a3 3 0 0 0 6 0V3M7 11v10M17 3v18m0-18c2 1 3 3 3 6v3h-3" },
  ],
  bill: [
    { e: "path", d: "M6 3h12v18l-3-2-3 2-3-2-3 2V3Z" },
    { e: "path", d: "M9 8h6m-6 4h6" },
  ],
  transport: [
    { e: "path", d: "m5 17-1 2m15-2 1 2M5 16h14l-1.5-6h-11L5 16Z" },
    { e: "circle", cx: "8", cy: "16", r: "1" },
    { e: "circle", cx: "16", cy: "16", r: "1" },
  ],
  home: [
    { e: "path", d: "m3 11 9-8 9 8" },
    { e: "path", d: "M5 10v11h14V10M9 21v-7h6v7" },
  ],
  shop: [
    { e: "path", d: "M6 8h12l1 13H5L6 8Z" },
    { e: "path", d: "M9 10V6a3 3 0 0 1 6 0v4" },
  ],
  fun: [
    { e: "path", d: "M4 6h16v12H4z" },
    { e: "path", d: "m10 9 5 3-5 3V9Z" },
  ],
  education: [
    { e: "path", d: "M4 5.5A3.5 3.5 0 0 1 7.5 2H12v18H7.5A3.5 3.5 0 0 0 4 23V5.5Z" },
    { e: "path", d: "M20 5.5A3.5 3.5 0 0 0 16.5 2H12v18h4.5A3.5 3.5 0 0 1 20 23V5.5Z" },
  ],
  finance: [
    { e: "path", d: "M3 10h18M5 10v8m4-8v8m6-8v8m4-8v8M3 21h18M12 3 3 7v3h18V7l-9-4Z" },
  ],
  transfer: [
    { e: "path", d: "m7 7 3-3m-3 3 3 3M7 7h11M17 17l-3 3m3-3-3-3m3 3H6" },
  ],
  insurance: [
    { e: "path", d: "M12 3 5 6v5c0 5 3 8 7 10 4-2 7-5 7-10V6l-7-3Z" },
    { e: "path", d: "m9 12 2 2 4-5" },
  ],
  bank: [
    { e: "path", d: "M3 10h18M5 10v8m4-8v8m6-8v8m4-8v8M3 21h18M12 3 3 7v3h18V7l-9-4Z" },
  ],
  expense: [
    { e: "path", d: "M12 21V7m0 0 5 5m-5-5-5 5" },
    { e: "path", d: "M5 3h14" },
  ],
  count: [
    { e: "path", d: "M8 6h13M8 12h13M8 18h13" },
    { e: "circle", cx: "3", cy: "6", r: "1" },
    { e: "circle", cx: "3", cy: "12", r: "1" },
    { e: "circle", cx: "3", cy: "18", r: "1" },
  ],
  card: [
    { e: "rect", x: "3", y: "5", width: "18", height: "14", rx: "2" },
    { e: "path", d: "M3 10h18M7 15h4" },
  ],
  payroll: [
    { e: "path", d: "M6 3h12v18l-3-2-3 2-3-2-3 2V3Z" },
    { e: "path", d: "M9 8h6m-6 4h6m-6 4h3" },
  ],
  calendar: [
    { e: "rect", x: "3", y: "5", width: "18", height: "16", rx: "2" },
    { e: "path", d: "M8 3v4m8-4v4M3 10h18" },
  ],
  deduction: [
    { e: "circle", cx: "12", cy: "12", r: "9" },
    { e: "path", d: "m9 15 6-6M9 9h.01M15 15h.01" },
  ],
  search: [
    { e: "circle", cx: "11", cy: "11", r: "7" },
    { e: "path", d: "m20 20-4-4" },
  ],
  other: [
    { e: "circle", cx: "12", cy: "12", r: "9" },
    { e: "path", d: "M8 12h.01M12 12h.01M16 12h.01" },
  ],
};

/** Adi verilen ikonu olustur; bilinmeyen ad `other` ikonuna duser. */
export function ikonOlustur(ad) {
  const ogeler = IKONLAR[ad] || IKONLAR.other;
  const svg = document.createElementNS(AD_ALANI, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("class", "cizgi-ikon");
  for (const tanim of ogeler) {
    const oge = document.createElementNS(AD_ALANI, tanim.e);
    for (const [anahtar, deger] of Object.entries(tanim)) {
      if (anahtar !== "e") {
        oge.setAttribute(anahtar.replace(/_/g, "-"), deger);
      }
    }
    svg.append(oge);
  }
  return svg;
}

/** Ikon adi bilinen bir ad mi? */
export function ikonVarMi(ad) {
  return Object.hasOwn(IKONLAR, ad);
}
