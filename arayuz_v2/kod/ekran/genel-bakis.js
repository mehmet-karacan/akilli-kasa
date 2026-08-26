/**
 * Genel bakis ekrani.
 *
 * Bu ekranin en onemli ozelligi HESAPLANAMAYANI GOSTERMESIDIR. API bir
 * degeri hesaplayamadiginda `null` doner ve gerekcesini `kapsam`
 * blogunda yazar; ekran o gerekceyi gizlemez. Bos bir kutu gostermek,
 * sifir gostermekten cok daha durusttur.
 */

import { getir } from "../api/istemci.js";
import { UCLAR } from "../api/uclar.js";
import { paraBicimle, tarihBicimle } from "../yardimci/bicimleme.js";
import { tazelikCubuguCiz } from "../bilesen/tazelik-cubugu.js";

export async function genelBakisCiz(kap) {
  const veri = await getir(UCLAR.dashboard({}));
  tazelikCubuguCiz(veri.veri_tazeligi);

  kap.textContent = "";
  const baslik = document.createElement("h2");
  const bas = tarihBicimle(veri.donem.baslangic);
  const bit = tarihBicimle(veri.donem.bitis);
  baslik.textContent = `Genel Bakis — ${bas} – ${bit}`;
  kap.append(baslik);

  const izgara = document.createElement("div");
  izgara.className = "kart-izgarasi";
  const varlik = veri.varlik_ozeti;
  const donem = veri.donem_ozeti;
  izgara.append(
    ozetKarti("Toplam Varlik", varlik.toplam_varlik, varlik.para_birimi),
    ozetKarti("Toplam Borc", varlik.toplam_borc, varlik.para_birimi),
    ozetKarti("Net Varlik", varlik.net_varlik, varlik.para_birimi),
    ozetKarti("Donem Geliri", donem.donem_geliri, donem.para_birimi),
    ozetKarti("Donem Gideri", donem.donem_gideri, donem.para_birimi),
  );
  kap.append(izgara);

  if (donem.transfer_adayi_sayisi > 0) {
    kap.append(
      kapsamNotu(
        `Donem gideri, mutabakati onaylanmamis ${donem.transfer_adayi_sayisi} transfer ` +
          `adayini iceriyor (${paraBicimle(donem.transfer_adayi_tutari, donem.para_birimi)}). ` +
          "Kart borcu odemesi bir gider degil transferdir; iki ayagi birlestirilene kadar " +
          "tek yonlu cikis olarak gorunur.",
      ),
    );
  }

  for (const not of veri.kapsam || []) {
    kap.append(kapsamNotu(`${not.alan}: ${not.neden}`));
  }
}

function ozetKarti(baslik, deger, paraBirimi) {
  const kart = document.createElement("section");
  kart.className = "kart";
  const ust = document.createElement("h3");
  ust.textContent = baslik;
  const govde = document.createElement("p");
  govde.className = "buyuk-deger";
  if (deger === null || deger === undefined) {
    govde.textContent = "Hesaplanamadi";
    govde.classList.add("bos-durum");
  } else {
    govde.textContent = paraBicimle(deger, paraBirimi);
  }
  kart.append(ust, govde);
  return kart;
}

function kapsamNotu(metin) {
  const not = document.createElement("p");
  not.className = "kapsam-notu";
  not.textContent = metin;
  return not;
}
