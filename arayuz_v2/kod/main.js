/**
 * Uygulama girisi ve yonlendirme.
 *
 * Kural F-01: Native ES modules kullanilir; bundle araci ZORUNLU
 * DEGILDIR (risk R-03). Yerel-once bir uygulamanin calismasi bir
 * derleme adimina bagli olmamalidir.
 */

import { ApiHatasi } from "./api/istemci.js";
import { ikonOlustur } from "./bilesen/ikon.js";
import { donemCubuguCiz } from "./bilesen/donem-cubugu.js";
import { belgeMerkeziCiz } from "./ekran/belge-merkezi.js";
import { genelBakisCiz } from "./ekran/genel-bakis.js";
import { hareketlerCiz } from "./ekran/hareketler.js";
import { urunlerCiz } from "./ekran/finansal-urunler.js";
import { urunDetayCiz } from "./ekran/urun-detay.js";
import { bordrolarCiz } from "./ekran/bordrolar.js";
import { kartAtamaCiz } from "./ekran/kart-atama.js";
import { kartHareketleriCiz } from "./ekran/kart-hareketleri.js";
import { kisiBorclariCiz } from "./ekran/kisi-borclari.js";
import { yukumluluklarCiz } from "./ekran/yukumluluklar.js";
import { mutabakatCiz } from "./ekran/mutabakat.js";
import { yaklasanOdemelerCiz } from "./ekran/yaklasan-odemeler.js";
import { anaIcerigeOdaklan, duyur } from "./yardimci/erisilebilirlik.js";
import { temayiBagla } from "./yardimci/tema.js";

const VARSAYILAN_YOL = "#/genel-bakis";

/** Klavye kisayollari: `g` sonra bir harf. */
const GIT_KISAYOLLARI = {
  g: "#/genel-bakis",
  h: "#/hareketler",
  u: "#/urunler",
  y: "#/odemeler",
  o: "#/bordrolar",
  t: "#/kart-hareketleri",
  l: "#/yukumluluklar",
  i: "#/kisi-borclari",
  m: "#/mutabakat",
  k: "#/kart-atama",
  b: "#/belgeler",
};

let gitBekleniyor = false;

async function yonlendir() {
  const kap = document.getElementById("ekran");
  const yol = window.location.hash || VARSAYILAN_YOL;
  gezinmeyiIsaretle(yol);

  try {
    if (yol.startsWith("#/urunler/")) {
      await urunDetayCiz(kap, yol.slice("#/urunler/".length));
    } else if (yol.startsWith("#/urunler")) {
      await urunlerCiz(kap, {
        urunSecildi: (uuid) => {
          window.location.hash = `#/urunler/${uuid}`;
        },
      });
    } else if (yol.startsWith("#/hareketler")) {
      await hareketlerCiz(kap);
    } else if (yol.startsWith("#/odemeler")) {
      await yaklasanOdemelerCiz(kap);
    } else if (yol.startsWith("#/bordrolar")) {
      await bordrolarCiz(kap);
    } else if (yol.startsWith("#/kart-hareketleri")) {
      await kartHareketleriCiz(kap);
    } else if (yol.startsWith("#/yukumluluklar")) {
      await yukumluluklarCiz(kap);
    } else if (yol.startsWith("#/kisi-borclari")) {
      await kisiBorclariCiz(kap);
    } else if (yol.startsWith("#/mutabakat")) {
      await mutabakatCiz(kap);
    } else if (yol.startsWith("#/kart-atama")) {
      await kartAtamaCiz(kap);
    } else if (yol.startsWith("#/belgeler")) {
      await belgeMerkeziCiz(kap);
    } else {
      await genelBakisCiz(kap);
    }
  } catch (hata) {
    hatayiGoster(kap, hata);
  }
  anaIcerigeOdaklan();
}

function gezinmeyiIsaretle(yol) {
  for (const bag of document.querySelectorAll(".gezinme-bagi")) {
    const aktif = yol.startsWith(bag.getAttribute("href"));
    if (aktif) {
      bag.setAttribute("aria-current", "page");
    } else {
      bag.removeAttribute("aria-current");
    }
  }
}

function hatayiGoster(kap, hata) {
  kap.textContent = "";
  const kutu = document.createElement("p");
  kutu.className = "kapsam-notu";
  if (hata instanceof ApiHatasi) {
    kutu.textContent = `${hata.kod}: ${hata.message}`;
  } else {
    kutu.textContent = "Beklenmeyen bir hata oluştu.";
  }
  kap.append(kutu);
  duyur(kutu.textContent);
}

function kisayollariBagla() {
  document.addEventListener("keydown", (olay) => {
    const hedef = olay.target;
    if (hedef && (hedef.tagName === "INPUT" || hedef.tagName === "TEXTAREA")) {
      return;
    }
    if (olay.key === "g") {
      gitBekleniyor = true;
      return;
    }
    if (gitBekleniyor && GIT_KISAYOLLARI[olay.key]) {
      window.location.hash = GIT_KISAYOLLARI[olay.key];
    }
    gitBekleniyor = false;
  });
}

function modaliBagla() {
  const modal = document.getElementById("kanit-modali");
  const kapat = document.getElementById("kanit-kapat");
  if (kapat && modal) {
    kapat.addEventListener("click", () => modal.close());
  }
}

/**
 * Donem cubugu bir kez cizilir, secim degistiginde ekran YENIDEN
 * yuklenir. Cubugun kendisi yeniden cizilmez; aksi halde kullanicinin
 * odagi her secimde kaybolur.
 */
async function donemiBagla() {
  const kap = document.getElementById("donem-cubugu");
  if (!kap) {
    return;
  }
  await donemCubuguCiz(kap, () => {
    donemiBagla();
    yonlendir();
  });
}

window.addEventListener("hashchange", yonlendir);
function markayiCiz() {
  const isaret = document.getElementById("marka-isareti");
  if (isaret && isaret.childElementCount === 0) {
    isaret.append(ikonOlustur("finance"));
  }
}

window.addEventListener("DOMContentLoaded", () => {
  markayiCiz();
  temayiBagla();
  donemiBagla();
  kisayollariBagla();
  modaliBagla();
  yonlendir();
});
