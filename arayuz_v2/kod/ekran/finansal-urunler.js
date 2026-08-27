/**
 * Finansal urun listesi ekrani.
 *
 * Duzen V1'in urun kartindan tasindi: ikon, tur etiketi, ad ve alttaki
 * uc olcu. Olculer VAR OLAN alanlardan gelir (kurum, hareket sayisi,
 * para birimi); V1'in bakiye/limit olculeri bu ucta YOK ve bos bir
 * kutu cizmek, olmayan bir olcuyu varmis gibi gosterir.
 *
 * Gosterim adi GERCEK NUMARA TASIMAZ; yalniz son dort hane gorunur ve
 * o da maskeli referans kanitindan gelir.
 */

import { getir } from "../api/istemci.js";
import { UCLAR } from "../api/uclar.js";
import { ikonOlustur } from "../bilesen/ikon.js";
import { rozetOlustur } from "../bilesen/kalite-rozeti.js";
import { tazelikCubuguCiz } from "../bilesen/tazelik-cubugu.js";
import { girisBlogu } from "../bilesen/olcu.js";

/** Urun turunun ikonu. Bilinmeyen tur `other` ikonuna duser. */
const TUR_IKONU = {
  BANKA_HESABI: "bank",
  KART_HESABI: "card",
  KREDI: "finance",
  KREDI_KARTI: "card",
};

export async function urunlerCiz(kap, { urunSecildi }) {
  const veri = await getir(UCLAR.urunler());
  tazelikCubuguCiz(veri.veri_tazeligi);

  kap.textContent = "";
  kap.append(
    girisBlogu(
      "URUN",
      "Finansal Urunler",
      `${veri.urunler.length} urun. Gosterim adi gercek numara tasimaz; ` +
        "yalniz son dort hane gorunur.",
    ),
  );

  if (veri.urunler.length === 0) {
    const bos = document.createElement("p");
    bos.className = "bos-durum";
    bos.textContent = "Henuz finansal urun turetilmedi.";
    kap.append(bos);
    return;
  }

  const izgara = document.createElement("div");
  izgara.className = "urun-izgarasi";
  for (const urun of veri.urunler) {
    izgara.append(urunKarti(urun, urunSecildi));
  }
  kap.append(izgara);
}

function urunKarti(urun, urunSecildi) {
  const kart = document.createElement("section");
  kart.className = "urun-karti";

  const bas = document.createElement("div");
  bas.className = "urun-karti-basi";

  const isaret = document.createElement("span");
  isaret.className = "ikon-rozeti notr";
  isaret.append(ikonOlustur(TUR_IKONU[urun.urun_turu] || "other"));

  const metin = document.createElement("div");
  const tur = document.createElement("span");
  tur.className = "urun-turu";
  tur.textContent = urun.urun_turu.replace(/_/g, " ");
  const ad = document.createElement("h3");
  ad.textContent = urun.gorunen_ad;
  metin.append(tur, ad);

  bas.append(isaret, metin);
  if (urun.durum !== "AKTIF") {
    bas.append(rozetOlustur(urun.durum.replace(/_/g, " "), "uyari"));
  }
  kart.append(bas);

  const olculer = document.createElement("div");
  olculer.className = "urun-olculeri";
  olculer.append(
    olcu("Kurum", urun.kurum.ad),
    olcu("Hareket", String(urun.hareket_sayisi)),
    olcu("Birim", urun.para_birimi),
  );
  kart.append(olculer);

  const dugme = document.createElement("button");
  dugme.type = "button";
  dugme.className = "dugme";
  dugme.textContent = "Detay";
  dugme.addEventListener("click", () => urunSecildi(urun.uuid));
  kart.append(dugme);

  return kart;
}

function olcu(etiket, deger) {
  const kutu = document.createElement("div");
  kutu.className = "urun-olcusu";
  const ust = document.createElement("span");
  ust.textContent = etiket;
  const alt = document.createElement("b");
  alt.textContent = deger;
  kutu.append(ust, alt);
  return kutu;
}
