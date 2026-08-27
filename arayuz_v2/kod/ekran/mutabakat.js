/**
 * Mutabakat ekrani.
 *
 * Otomatik onay KAPALIDIR (risk R-05): esik ancak gercek skor dagilimi
 * gorulduginde secilebilir. Bu yuzden ekran once DAGILIMI gosterir,
 * sonra adaylari; karar kullanicinindir ve tek tek verilir.
 */

import { getir, gonder } from "../api/istemci.js";
import { UCLAR } from "../api/uclar.js";
import { paraBicimle, tarihBicimle } from "../yardimci/bicimleme.js";
import { duyur } from "../yardimci/erisilebilirlik.js";
import {
  degerSatiri,
  girisBlogu,
  kartListesi,
  olcuIzgarasi,
  olcuKarti,
  veriKarti,
} from "../bilesen/olcu.js";

export async function mutabakatCiz(kap) {
  const veri = await getir(UCLAR.mutabakatAdaylari({ durum: "ACIK", limit: 50 }));
  kap.textContent = "";

  kap.append(
    girisBlogu(
      "KARAR",
      "Mutabakat Adaylari",
      "Otomatik onay kapalidir. Esik, gercek skor dagilimi gorulmeden " +
        "secilemez; her aday tek tek karara baglanir.",
    ),
  );

  kap.append(dagilimBolumu(veri));

  if (veri.adaylar.length === 0) {
    const bos = document.createElement("p");
    bos.className = "bos-durum";
    bos.textContent = "Karar bekleyen aday yok.";
    kap.append(bos);
    return;
  }

  const liste = kartListesi();
  for (const aday of veri.adaylar) {
    liste.append(adayKarti(aday, kap));
  }
  kap.append(liste);
}

/** Skor dagilimi: esik secilmeden once GORULMESI gereken sey. */
function dagilimBolumu(veri) {
  const girdiler = Object.entries(veri.skor_dagilimi);
  if (girdiler.length === 0) {
    return olcuIzgarasi([olcuKarti("Acik aday", String(veri.adaylar.length), "count", null)]);
  }
  return olcuIzgarasi(
    girdiler.map(([skor, adet]) =>
      olcuKarti(`Skor ${skor}`, `${adet} aday`, "count", Number(skor) >= 0.9 ? "olumlu" : null),
    ),
  );
}

function adayKarti(aday, kap) {
  const kart = veriKarti({
    baslik: aday.aday_turu.replace(/_/g, " "),
    altBaslik: aday.gerekce || null,
    vurguEtiketi: "Skor",
    vurguDegeri: String(aday.skor),
    vurguTonu: aday.skor >= 0.9 ? "yon-artis" : null,
  });

  for (const [etiket, taraf] of [
    ["Sol taraf", aday.sol],
    ["Sag taraf", aday.sag],
  ]) {
    if (!taraf) {
      continue;
    }
    kart.append(
      degerSatiri(
        `${etiket}: ${tarihBicimle(taraf.islem_tarihi)} — ${taraf.aciklama || "—"}`,
        paraBicimle(taraf.tutar),
      ),
    );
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
