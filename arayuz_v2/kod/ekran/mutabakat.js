/**
 * Mutabakat ekrani.
 *
 * Otomatik onay KAPALIDIR (risk R-05): esik ancak gercek skor dagilimi
 * gorulduginde secilebilir. Bu yuzden ekran once DAGILIMI gosterir,
 * sonra adaylari; karar kullanicinindir ve tek tek verilir.
 */

import { getir, gonder } from "../api/istemci.js";
import { UCLAR } from "../api/uclar.js";
import { rozetOlustur } from "../bilesen/kalite-rozeti.js";
import { paraBicimle, tarihBicimle } from "../yardimci/bicimleme.js";
import { duyur } from "../yardimci/erisilebilirlik.js";

export async function mutabakatCiz(kap) {
  const veri = await getir(UCLAR.mutabakatAdaylari({ durum: "ACIK", limit: 50 }));
  kap.textContent = "";

  const baslik = document.createElement("h2");
  baslik.textContent = "Mutabakat Adaylari";
  kap.append(baslik);

  const not = document.createElement("p");
  not.className = "kapsam-notu";
  not.textContent =
    "Otomatik onay kapalidir. Esik, gercek skor dagilimi gorulmeden secilemez; " +
    "her aday tek tek karara baglanir.";
  kap.append(not);

  kap.append(dagilimBolumu(veri));

  if (veri.adaylar.length === 0) {
    const bos = document.createElement("p");
    bos.className = "bos-durum";
    bos.textContent = "Karar bekleyen aday yok.";
    kap.append(bos);
    return;
  }

  for (const aday of veri.adaylar) {
    kap.append(adayKarti(aday, kap));
  }
}

function dagilimBolumu(veri) {
  const bolum = document.createElement("section");
  bolum.className = "kart";
  const baslik = document.createElement("h3");
  baslik.textContent = "Skor dagilimi";
  bolum.append(baslik);

  const liste = document.createElement("ul");
  for (const [skor, adet] of Object.entries(veri.skor_dagilimi)) {
    const oge = document.createElement("li");
    oge.textContent = `Skor ${skor}: ${adet} aday`;
    liste.append(oge);
  }
  bolum.append(liste);
  return bolum;
}

function adayKarti(aday, kap) {
  const kart = document.createElement("section");
  kart.className = "kart";

  const baslik = document.createElement("h3");
  baslik.textContent = aday.aday_turu.replace(/_/g, " ");
  baslik.append(" ", rozetOlustur(`Skor ${aday.skor}`, "bilgi"));
  kart.append(baslik);

  if (aday.gerekce) {
    const gerekce = document.createElement("p");
    gerekce.textContent = aday.gerekce;
    kart.append(gerekce);
  }

  for (const [etiket, taraf] of [
    ["Sol", aday.sol],
    ["Sag", aday.sag],
  ]) {
    if (!taraf) {
      continue;
    }
    const satir = document.createElement("p");
    satir.textContent =
      `${etiket}: ${tarihBicimle(taraf.islem_tarihi)} • ` +
      `${paraBicimle(taraf.tutar)} • ${taraf.aciklama || "—"}`;
    kart.append(satir);
  }

  kart.append(kararDugmeleri(aday, kap));
  return kart;
}

function kararDugmeleri(aday, kap) {
  const grup = document.createElement("div");
  for (const [etiket, karar] of [
    ["Onayla", "ONAYLANDI"],
    ["Reddet", "REDDEDILDI"],
  ]) {
    const dugme = document.createElement("button");
    dugme.type = "button";
    dugme.className = "dugme";
    dugme.textContent = etiket;
    dugme.addEventListener("click", async () => {
      dugme.disabled = true;
      try {
        const sonuc = await gonder(UCLAR.adayKarari(aday.uuid), { karar });
        duyur(`Aday ${sonuc.karar.toLowerCase()}.`);
        await mutabakatCiz(kap);
      } catch (hata) {
        dugme.disabled = false;
        const uyari = document.createElement("p");
        uyari.className = "kapsam-notu";
        uyari.textContent = `${hata.kod}: ${hata.message}`;
        grup.append(uyari);
        duyur(uyari.textContent);
      }
    });
    grup.append(dugme, " ");
  }
  return grup;
}
