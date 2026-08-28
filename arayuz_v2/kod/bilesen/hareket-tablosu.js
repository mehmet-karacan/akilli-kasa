/**
 * Hareket tablosu.
 *
 * Duzen V1'in liste satirindan tasindi: ikon, iki satirli ana metin,
 * sagda tek aralikli tutar. V1 bunu `div`lerle kuruyordu; burada tablo
 * KALIYOR, cunku `<caption>` ve `<th scope>` ekran okuyucuda sutun
 * basligini hucreye baglar (E-06). Gorunum tasinabilir, semantik
 * bedavaya harcanmaz.
 *
 * Tarih, urun ve yon artik ayri sutun degil, aciklamanin alt satiri.
 * V1 de boyle yapiyor: bir satirda dort sutun telefonda okunmaz.
 *
 * Kural F-05: DOM'a `innerHTML` ile metin YAZILMAZ. Aciklama alanlari
 * banka belgelerinden gelir ve isyeri adi her turlu karakteri
 * icerebilir; `textContent` kullanmak bunu bastan imkansiz kilar.
 */

import { paraBicimle, tarihBicimle, yonMetni, zamanBicimle } from "../yardimci/bicimleme.js";
import { ikonOlustur } from "./ikon.js";
import { kaynakNiteligiRozeti } from "./kalite-rozeti.js";

const BASLIKLAR = ["Hareket", "Tutar", "Kanıt"];

export function hareketTablosuCiz(hareketler, { baslik, kanitAcildi, kaydirilabilir }) {
  const kap = document.createElement("div");
  kap.className = kaydirilabilir ? "tablo-kabi kaydirilabilir" : "tablo-kabi";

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

/**
 * Satirin ikonu BILINENDEN turetilir.
 *
 * V1 ikonu kategoriden secerdi; V2'nin hareket ucunda kategori alani
 * YOK. Uydurulmus bir kategori ikonu, olmayan bir siniflandirmayi
 * varmis gibi gosterirdi. Burada yalniz olay turu ve yon kullanilir.
 */
function ikonAdi(hareket, ayak) {
  if (hareket.olay_turu === "TRANSFER") {
    return "transfer";
  }
  return ayak.yon === "+" ? "income" : "expense";
}

function satirOlustur(hareket, kanitAcildi) {
  const satir = document.createElement("tr");
  const ayak = hareket.ayak || {};
  const artis = ayak.yon === "+";

  satir.append(hareketHucresi(hareket, ayak, artis));

  const tutarHucresi = document.createElement("td");
  tutarHucresi.dataset.baslik = "Tutar";
  tutarHucresi.className = artis ? "sayi yon-artis" : "sayi yon-azalis";
  // Ham deger, yan ozetin toplayabilmesi icin satirda kalir: bicimlenmis
  // metni geri cozmek, bicimlemeyi iki yerde tanimlamak olurdu (F-06).
  tutarHucresi.dataset.tutar = String(ayak.tutar ?? "0");
  tutarHucresi.textContent = paraBicimle(ayak.tutar, ayak.para_birimi);
  satir.append(tutarHucresi);

  const kanitHucresi = document.createElement("td");
  kanitHucresi.dataset.baslik = "Kanıt";
  const dugme = document.createElement("button");
  dugme.type = "button";
  dugme.className = "dugme";
  dugme.textContent = `Kanıt (${hareket.kanit_sayisi})`;
  dugme.addEventListener("click", () => kanitAcildi(hareket.uuid, dugme));
  kanitHucresi.append(dugme);
  satir.append(kanitHucresi);

  return satir;
}

function hareketHucresi(hareket, ayak, artis) {
  const hucre = document.createElement("td");
  hucre.dataset.baslik = "Hareket";
  hucre.className = "aciklama-hucresi";

  const sarmal = document.createElement("div");
  sarmal.className = "hareket-satiri";

  const rozet = document.createElement("span");
  rozet.className = artis ? "ikon-rozeti artis" : "ikon-rozeti";
  if (hareket.olay_turu === "TRANSFER") {
    rozet.className = "ikon-rozeti notr";
  }
  rozet.append(ikonOlustur(ikonAdi(hareket, ayak)));

  const metin = document.createElement("div");
  metin.className = "hareket-metni";

  const ust = document.createElement("b");
  ust.className = "hareket-basligi";
  ust.textContent = hareket.aciklama || "-";

  const alt = document.createElement("span");
  alt.className = "hareket-alt";
  const urun = ayak.urun ? ayak.urun.gorunen_ad : "-";
  alt.textContent = `${tarihMetni(hareket)} • ${urun} • ${yonMetni(ayak.yon)}`;

  metin.append(ust, alt);
  sarmal.append(rozet, metin);
  hucre.append(sarmal);

  const rozetNitelik = kaynakNiteligiRozeti(hareket.kaynak_niteligi);
  if (rozetNitelik) {
    hucre.append(" ", rozetNitelik);
  }
  return hucre;
}

function tarihMetni(hareket) {
  const saat = zamanBicimle(hareket.olay_zamani);
  const tarih = tarihBicimle(hareket.olay_tarihi);
  return saat ? `${tarih} ${saat}` : tarih;
}
