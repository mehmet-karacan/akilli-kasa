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
import { girisBlogu, olcuIzgarasi, paraOlcusu } from "../bilesen/olcu.js";

export async function genelBakisCiz(kap) {
  const veri = await getir(UCLAR.dashboard({}));
  tazelikCubuguCiz(veri.veri_tazeligi);

  kap.textContent = "";
  const bas = tarihBicimle(veri.donem.baslangic);
  const bit = tarihBicimle(veri.donem.bitis);
  kap.append(
    girisBlogu(
      "PANO",
      "Genel Bakis",
      `${bas} – ${bit} donemi. Hesaplanamayan degerler gerekcesiyle ` +
        "birlikte gosterilir; bos birakilmaz.",
    ),
  );

  const varlik = veri.varlik_ozeti;
  const donem = veri.donem_ozeti;
  kap.append(
    olcuIzgarasi([
      paraOlcusu("Toplam Varlik", varlik.toplam_varlik, varlik.para_birimi, "bank", null),
      paraOlcusu("Toplam Borc", varlik.toplam_borc, varlik.para_birimi, "card", "olumsuz"),
      paraOlcusu("Net Varlik", varlik.net_varlik, varlik.para_birimi, "finance", null),
      paraOlcusu("Donem Geliri", donem.donem_geliri, donem.para_birimi, "income", "olumlu"),
      paraOlcusu("Donem Gideri", donem.donem_gideri, donem.para_birimi, "expense", "olumsuz"),
    ]),
  );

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



function kapsamNotu(metin) {
  const not = document.createElement("p");
  not.className = "kapsam-notu";
  not.textContent = metin;
  return not;
}
