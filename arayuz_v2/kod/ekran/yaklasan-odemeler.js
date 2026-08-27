/**
 * Yaklasan odemeler ekrani.
 *
 * `BELIRSIZ` grubu GIZLENMEZ. Kaynakta vadesi ya da tutari olmayan bir
 * yukumluluk vardir ve kullanicinin eksik veriyi gormesi bir kabul
 * kriteridir; listeden dusurmek sorunu ortadan kaldirmaz, yalnizca
 * gorunmez kilar.
 *
 * Duzen V1'in kart dilinden: ustte olculer, altta grup kartlari.
 */

import { getir } from "../api/istemci.js";
import { UCLAR } from "../api/uclar.js";
import {
  degerSatiri,
  girisBlogu,
  kartListesi,
  olcuIzgarasi,
  olcuKarti,
  paraOlcusu,
  veriKarti,
} from "../bilesen/olcu.js";
import { rozetOlustur } from "../bilesen/kalite-rozeti.js";
import { paraBicimle, tarihBicimle } from "../yardimci/bicimleme.js";

const GRUP_BASLIKLARI = {
  gecikmis: "Gecikmiş",
  bu_hafta: "Bu hafta",
  bu_ay: "Ufuk içinde",
  belirsiz: "Belirsiz (kaynakta eksik)",
};

/** Gecikmis olan bir vade, gelecekteki vadelerden daha aciltir. */
const GRUP_TONU = {
  gecikmis: "olumsuz",
  belirsiz: "olumsuz",
};

export async function yaklasanOdemelerCiz(kap) {
  const veri = await getir(UCLAR.yaklasanOdemeler({ ufuk_gunu: 90 }));
  kap.textContent = "";

  kap.append(
    girisBlogu(
      "TAKVIM",
      "Yaklaşan Ödemeler",
      `${tarihBicimle(veri.ufuk.baslangic)} – ${tarihBicimle(veri.ufuk.bitis)} ufku. ` +
        "Tutarı ya da vadesi bilinmeyen yükümlülük gizlenmez.",
    ),
  );

  kap.append(
    olcuIzgarasi([
      olcuKarti("Vade sayısı", String(veri.toplam.adet), "calendar", null),
      paraOlcusu(
        "Toplam tutar",
        veri.toplam.tutar,
        veri.toplam.para_birimi,
        "bill",
        "olumsuz",
      ),
      olcuKarti("Gecikmiş", String(veri.gruplar.gecikmis.length), "count", "olumsuz"),
      olcuKarti("Belirsiz", String(veri.gruplar.belirsiz.length), "search", null),
    ]),
  );

  const liste = kartListesi();
  let vadeVar = false;
  for (const [anahtar, vadeler] of Object.entries(veri.gruplar)) {
    if (vadeler.length === 0) {
      continue;
    }
    vadeVar = true;
    liste.append(grupKarti(anahtar, vadeler));
  }
  kap.append(liste);

  if (!vadeVar) {
    const bos = document.createElement("p");
    bos.className = "bos-durum";
    bos.textContent = "Bu ufukta ödenecek vade bulunmuyor.";
    kap.append(bos);
  }
}

function grupKarti(anahtar, vadeler) {
  const toplam = vadeler.reduce((birikim, vade) => birikim + (vade.kalan === null ? 0 : 1), 0);
  const kart = veriKarti({
    baslik: GRUP_BASLIKLARI[anahtar] || anahtar,
    altBaslik: `${vadeler.length} vade`,
    vurguEtiketi: "Tutarı bilinen",
    vurguDegeri: `${toplam}/${vadeler.length}`,
    vurguTonu: GRUP_TONU[anahtar] === "olumsuz" ? "yon-azalis" : null,
  });

  for (const vade of vadeler) {
    kart.append(vadeSatiri(vade));
  }
  return kart;
}

function vadeSatiri(vade) {
  const tarih = vade.vade_tarihi ? tarihBicimle(vade.vade_tarihi) : "Vade bilinmiyor";
  const kalan = vade.kalan === null ? "Tutar bilinmiyor" : paraBicimle(vade.kalan);
  const satir = degerSatiri(`${tarih} — ${vade.baslik}`, kalan);
  if (vade.aciklama) {
    satir.append(" ", rozetOlustur(vade.aciklama, "uyari"));
  }
  return satir;
}
