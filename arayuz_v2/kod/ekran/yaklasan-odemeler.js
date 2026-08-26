/**
 * Yaklasan odemeler ekrani.
 *
 * `BELIRSIZ` grubu GIZLENMEZ. Kaynakta vadesi ya da tutari olmayan bir
 * yukumluluk vardir ve kullanicinin eksik veriyi gormesi bir kabul
 * kriteridir; listeden dusurmek sorunu ortadan kaldirmaz, yalnizca
 * gorunmez kilar.
 */

import { getir } from "../api/istemci.js";
import { UCLAR } from "../api/uclar.js";
import { paraBicimle, tarihBicimle } from "../yardimci/bicimleme.js";

const GRUP_BASLIKLARI = {
  gecikmis: "Gecikmis",
  bu_hafta: "Bu hafta",
  bu_ay: "Ufuk icinde",
  belirsiz: "Belirsiz (kaynakta eksik)",
};

export async function yaklasanOdemelerCiz(kap) {
  const veri = await getir(UCLAR.yaklasanOdemeler({ ufuk_gunu: 90 }));
  kap.textContent = "";

  const baslik = document.createElement("h2");
  baslik.textContent = "Yaklasan Odemeler";
  kap.append(baslik);

  const ozet = document.createElement("p");
  ozet.textContent =
    `${tarihBicimle(veri.ufuk.baslangic)} – ${tarihBicimle(veri.ufuk.bitis)} • ` +
    `${veri.toplam.adet} vade • ${paraBicimle(veri.toplam.tutar, veri.toplam.para_birimi)}`;
  kap.append(ozet);

  let vadeVar = false;
  for (const [anahtar, vadeler] of Object.entries(veri.gruplar)) {
    if (vadeler.length === 0) {
      continue;
    }
    vadeVar = true;
    kap.append(grupBolumu(GRUP_BASLIKLARI[anahtar] || anahtar, vadeler));
  }

  if (!vadeVar) {
    const bos = document.createElement("p");
    bos.className = "bos-durum";
    bos.textContent = "Bu ufukta odenecek vade bulunmuyor.";
    kap.append(bos);
  }
}

function grupBolumu(baslik, vadeler) {
  const bolum = document.createElement("section");
  bolum.className = "kart";

  const ust = document.createElement("h3");
  ust.textContent = `${baslik} (${vadeler.length})`;
  bolum.append(ust);

  const liste = document.createElement("ul");
  for (const vade of vadeler) {
    liste.append(vadeMaddesi(vade));
  }
  bolum.append(liste);
  return bolum;
}

function vadeMaddesi(vade) {
  const oge = document.createElement("li");
  const tarih = vade.vade_tarihi ? tarihBicimle(vade.vade_tarihi) : "Vade bilinmiyor";
  const kalan = vade.kalan === null ? "Tutar bilinmiyor" : paraBicimle(vade.kalan);
  oge.textContent = `${tarih} — ${vade.baslik} — ${kalan}`;
  if (vade.aciklama) {
    const not = document.createElement("span");
    not.className = "rozet rozet-uyari";
    not.textContent = vade.aciklama;
    oge.append(" ", not);
  }
  return oge;
}
