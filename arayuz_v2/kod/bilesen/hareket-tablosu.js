/**
 * Hareket tablosu.
 *
 * Kural F-05: DOM'a `innerHTML` ile metin YAZILMAZ. Aciklama alanlari
 * banka belgelerinden gelir ve isyeri adi her turlu karakteri
 * icerebilir; `textContent` kullanmak bunu bastan imkansiz kilar.
 *
 * E-06: Tabloda `<caption>` ve `<th scope>` bulunur.
 */

import { paraBicimle, tarihBicimle, yonMetni, zamanBicimle } from "../yardimci/bicimleme.js";
import { kaynakNiteligiRozeti } from "./kalite-rozeti.js";

const BASLIKLAR = ["Tarih", "Aciklama", "Urun", "Yon", "Tutar", "Kanit"];

export function hareketTablosuCiz(hareketler, { baslik, kanitAcildi }) {
  const kap = document.createElement("div");
  kap.className = "tablo-kabi";

  const tablo = document.createElement("table");
  tablo.className = "hareket-tablosu";

  const yazi = document.createElement("caption");
  yazi.textContent = baslik;
  tablo.append(yazi);

  const ustBaslik = document.createElement("thead");
  const baslikSatiri = document.createElement("tr");
  for (const ad of BASLIKLAR) {
    const hucre = document.createElement("th");
    hucre.scope = "col";
    hucre.textContent = ad;
    baslikSatiri.append(hucre);
  }
  ustBaslik.append(baslikSatiri);
  tablo.append(ustBaslik);

  const govde = document.createElement("tbody");
  for (const hareket of hareketler) {
    govde.append(satirOlustur(hareket, kanitAcildi));
  }
  tablo.append(govde);

  kap.append(tablo);
  return kap;
}

function satirOlustur(hareket, kanitAcildi) {
  const satir = document.createElement("tr");
  const ayak = hareket.ayak || {};

  satir.append(hucre("Tarih", tarihMetni(hareket)));

  const aciklamaHucresi = hucre("Aciklama", hareket.aciklama || "—");
  const rozet = kaynakNiteligiRozeti(hareket.kaynak_niteligi);
  if (rozet) {
    aciklamaHucresi.append(" ", rozet);
  }
  satir.append(aciklamaHucresi);

  satir.append(hucre("Urun", ayak.urun ? ayak.urun.gorunen_ad : "—"));
  satir.append(hucre("Yon", yonMetni(ayak.yon)));

  const tutarHucresi = hucre("Tutar", paraBicimle(ayak.tutar, ayak.para_birimi));
  tutarHucresi.className = ayak.yon === "+" ? "sayi yon-artis" : "sayi yon-azalis";
  satir.append(tutarHucresi);

  const kanitHucresi = document.createElement("td");
  kanitHucresi.dataset.baslik = "Kanit";
  const dugme = document.createElement("button");
  dugme.type = "button";
  dugme.className = "dugme";
  dugme.textContent = `Kanit (${hareket.kanit_sayisi})`;
  dugme.addEventListener("click", () => kanitAcildi(hareket.uuid, dugme));
  kanitHucresi.append(dugme);
  satir.append(kanitHucresi);

  return satir;
}

function tarihMetni(hareket) {
  const saat = zamanBicimle(hareket.olay_zamani);
  const tarih = tarihBicimle(hareket.olay_tarihi);
  return saat ? `${tarih} ${saat}` : tarih;
}

function hucre(baslik, metin) {
  const td = document.createElement("td");
  td.dataset.baslik = baslik;
  td.textContent = metin;
  return td;
}
