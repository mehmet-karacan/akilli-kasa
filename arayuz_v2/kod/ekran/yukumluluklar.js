/**
 * Yukumluluk ekrani.
 *
 * `kalan_toplam` saklanmis bir kolondan degil, vadelerden ve
 * ONAYLANMIS odemelerden turetilir. Tutari bilinmeyen vade toplama
 * girmez; bu yuzden vade sayisi ile bekleyen vade sayisi AYRI gosterilir
 * ve eksik veri gizlenmez.
 */

import { getir } from "../api/istemci.js";
import { UCLAR } from "../api/uclar.js";
import { paraBicimle, tarihBicimle } from "../yardimci/bicimleme.js";

export async function yukumluluklarCiz(kap) {
  const veri = await getir(UCLAR.yukumluluklar({}));
  kap.textContent = "";

  const baslik = document.createElement("h2");
  baslik.textContent = "Yukumlulukler";
  kap.append(baslik);

  if (veri.toplam === 0) {
    const bos = document.createElement("p");
    bos.className = "bos-durum";
    bos.textContent = "Kayitli yukumluluk yok.";
    kap.append(bos);
    return;
  }

  const ozet = document.createElement("p");
  ozet.textContent =
    `${veri.toplam} yukumluluk • kalan toplam ${paraBicimle(veri.kalan_genel_toplam)}`;
  kap.append(ozet);

  for (const yukumluluk of veri.yukumluluklar) {
    kap.append(yukumlulukKarti(yukumluluk));
  }
}

function yukumlulukKarti(yukumluluk) {
  const kart = document.createElement("section");
  kart.className = "kart";

  const baslik = document.createElement("h3");
  baslik.textContent = yukumluluk.baslik;
  kart.append(baslik);

  const tur = document.createElement("p");
  tur.textContent =
    `${yukumluluk.yukumluluk_turu.replace(/_/g, " ")} • ` +
    `${yukumluluk.tekrar_deseni} • ${yukumluluk.durum}`;
  kart.append(tur);

  const kalan = document.createElement("p");
  kalan.className = "buyuk-deger";
  kalan.textContent = paraBicimle(yukumluluk.kalan_toplam, yukumluluk.para_birimi);
  kart.append(kalan);

  const liste = document.createElement("ul");
  liste.append(
    madde(`Vade sayisi: ${yukumluluk.vade_sayisi}`),
    madde(`Bekleyen vade: ${yukumluluk.bekleyen_vade}`),
    madde(`Ilk vade: ${tarihBicimle(yukumluluk.ilk_vade)}`),
    madde(`Son vade: ${tarihBicimle(yukumluluk.son_vade)}`),
  );
  kart.append(liste);

  if (yukumluluk.bekleyen_vade < yukumluluk.vade_sayisi) {
    const not = document.createElement("p");
    not.className = "kapsam-notu";
    const fark = yukumluluk.vade_sayisi - yukumluluk.bekleyen_vade;
    not.textContent =
      `${fark} vade kalan toplama girmiyor: odenmis ya da tutari kaynakta ` +
      "bulunmayan vadeler toplama katilmaz.";
    kart.append(not);
  }
  return kart;
}

function madde(metin) {
  const oge = document.createElement("li");
  oge.textContent = metin;
  return oge;
}
