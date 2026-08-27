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
import { ikonOlustur } from "../bilesen/ikon.js";

export async function genelBakisCiz(kap) {
  const veri = await getir(UCLAR.dashboard({}));
  tazelikCubuguCiz(veri.veri_tazeligi);

  kap.textContent = "";
  const bas = tarihBicimle(veri.donem.baslangic);
  const bit = tarihBicimle(veri.donem.bitis);
  kap.append(
    giris("Genel Bakis", `${bas} – ${bit} donemi. Hesaplanamayan degerler ` +
      "gerekcesiyle birlikte gosterilir; bos birakilmaz."),
  );

  const izgara = document.createElement("div");
  izgara.className = "olcu-izgarasi";
  const varlik = veri.varlik_ozeti;
  const donem = veri.donem_ozeti;
  izgara.append(
    olcuKarti("Toplam Varlik", varlik.toplam_varlik, varlik.para_birimi, "bank", null),
    olcuKarti("Toplam Borc", varlik.toplam_borc, varlik.para_birimi, "card", "olumsuz"),
    olcuKarti("Net Varlik", varlik.net_varlik, varlik.para_birimi, "finance", null),
    olcuKarti("Donem Geliri", donem.donem_geliri, donem.para_birimi, "income", "olumlu"),
    olcuKarti("Donem Gideri", donem.donem_gideri, donem.para_birimi, "expense", "olumsuz"),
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

/** Giris blogu: V1'in `hero`'su. Ad ustte, kapsam altta. */
function giris(ad, altBaslik) {
  const bolum = document.createElement("section");
  bolum.className = "hero";
  const kutu = document.createElement("div");
  const etiket = document.createElement("p");
  etiket.className = "ust-etiket";
  etiket.textContent = "PANO";
  const baslik = document.createElement("h2");
  baslik.textContent = ad;
  const alt = document.createElement("p");
  alt.textContent = altBaslik;
  kutu.append(etiket, baslik, alt);
  bolum.append(kutu);
  return bolum;
}

/**
 * Olcu karti.
 *
 * Ton, degerin ISARETINDEN degil ANLAMINDAN gelir: pozitif bir borc
 * iyi haber degildir. Simge yalniz susleme oldugu icin ekran
 * okuyucudan gizlenir; anlami etiket tasir (E-05).
 */
function olcuKarti(baslik, deger, paraBirimi, simge, ton) {
  const kart = document.createElement("section");
  kart.className = ton ? `olcu-karti ${ton}` : "olcu-karti";

  const isaret = document.createElement("span");
  isaret.className = "olcu-simgesi";
  isaret.setAttribute("aria-hidden", "true");
  isaret.append(ikonOlustur(simge));

  const etiket = document.createElement("p");
  etiket.className = "olcu-etiketi";
  etiket.textContent = baslik;

  const govde = document.createElement("p");
  govde.className = "buyuk-deger";
  if (deger === null || deger === undefined) {
    govde.textContent = "Hesaplanamadi";
    govde.classList.add("hesaplanamadi");
  } else {
    govde.textContent = paraBicimle(deger, paraBirimi);
  }

  kart.append(isaret, etiket, govde);
  return kart;
}

function kapsamNotu(metin) {
  const not = document.createElement("p");
  not.className = "kapsam-notu";
  not.textContent = metin;
  return not;
}
