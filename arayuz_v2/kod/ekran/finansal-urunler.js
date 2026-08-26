/**
 * Finansal urun listesi ekrani.
 *
 * Gosterim adi GERCEK NUMARA TASIMAZ; yalniz son dort hane gorunur ve
 * o da maskeli referans kanitindan gelir.
 */

import { getir } from "../api/istemci.js";
import { UCLAR } from "../api/uclar.js";
import { tazelikCubuguCiz } from "../bilesen/tazelik-cubugu.js";

export async function urunlerCiz(kap, { urunSecildi }) {
  const veri = await getir(UCLAR.urunler());
  tazelikCubuguCiz(veri.veri_tazeligi);

  kap.textContent = "";
  const baslik = document.createElement("h2");
  baslik.textContent = "Finansal Urunler";
  kap.append(baslik);

  if (veri.urunler.length === 0) {
    const bos = document.createElement("p");
    bos.className = "bos-durum";
    bos.textContent = "Henuz finansal urun turetilmedi.";
    kap.append(bos);
    return;
  }

  const izgara = document.createElement("div");
  izgara.className = "kart-izgarasi";
  for (const urun of veri.urunler) {
    izgara.append(urunKarti(urun, urunSecildi));
  }
  kap.append(izgara);
}

function urunKarti(urun, urunSecildi) {
  const kart = document.createElement("section");
  kart.className = "kart";

  const baslik = document.createElement("h3");
  baslik.textContent = urun.urun_turu.replace(/_/g, " ");
  kart.append(baslik);

  const ad = document.createElement("p");
  ad.className = "buyuk-deger";
  ad.textContent = urun.gorunen_ad;
  kart.append(ad);

  const bilgi = document.createElement("p");
  bilgi.textContent = `${urun.kurum.ad} • ${urun.hareket_sayisi} hareket`;
  kart.append(bilgi);

  const dugme = document.createElement("button");
  dugme.type = "button";
  dugme.className = "dugme";
  dugme.textContent = "Detay";
  dugme.addEventListener("click", () => urunSecildi(urun.uuid));
  kart.append(dugme);

  return kart;
}
