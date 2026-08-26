/**
 * Kart hareketleri ekrani.
 *
 * Iki gorunum arasindaki fark KASITLIDIR ve kullanicidan gizlenmez:
 * hesap gorunumu karti belirsiz satirlari DAHIL eder, tekil kart
 * gorunumu ETMEZ. `kapsam_uyarisi` bu farki olcerek bildirir (K-06).
 */

import { getir } from "../api/istemci.js";
import { UCLAR } from "../api/uclar.js";
import { rozetOlustur } from "../bilesen/kalite-rozeti.js";
import { paraBicimle, tarihBicimle, yonMetni } from "../yardimci/bicimleme.js";
import { duyur } from "../yardimci/erisilebilirlik.js";

export async function kartHareketleriCiz(kap) {
  const kartlar = await getir(UCLAR.kartlar());
  kap.textContent = "";

  const baslik = document.createElement("h2");
  baslik.textContent = "Kart Hareketleri";
  kap.append(baslik);

  if (kartlar.length === 0) {
    const bos = document.createElement("p");
    bos.className = "bos-durum";
    bos.textContent = "Henuz kimliklendirilmis kart yok. Kart Atama ekranina bakin.";
    kap.append(bos);
    return;
  }

  const icerik = document.createElement("div");
  kap.append(kartSecici(kartlar, icerik), icerik);
  await kartiGoster(icerik, kartlar[0].uuid);
}

function kartSecici(kartlar, icerik) {
  const bolum = document.createElement("section");
  bolum.className = "kart";

  const etiket = document.createElement("label");
  etiket.htmlFor = "kart-secici";
  etiket.textContent = "Kart";
  const secim = document.createElement("select");
  secim.id = "kart-secici";
  for (const kart of kartlar) {
    const secenek = document.createElement("option");
    secenek.value = kart.uuid;
    secenek.textContent = `${kart.gorunen_ad} — ${kart.hamil.gorunen_ad}`;
    secim.append(secenek);
  }
  secim.addEventListener("change", () => kartiGoster(icerik, secim.value));
  bolum.append(etiket, secim);
  return bolum;
}

async function kartiGoster(icerik, kartUuid) {
  const veri = await getir(UCLAR.kartHareketleri(kartUuid, { limit: 200 }));
  icerik.textContent = "";

  icerik.append(ozetBolumu(veri));
  icerik.append(kapsamBolumu(veri.kapsam_uyarisi));
  if (veri.satirlar.length === 0) {
    const bos = document.createElement("p");
    bos.className = "bos-durum";
    bos.textContent = "Bu kartta hareket bulunamadi.";
    icerik.append(bos);
    return;
  }
  icerik.append(satirTablosu(veri.satirlar));
  duyur(`${veri.satirlar.length} kart hareketi yuklendi.`);
}

function ozetBolumu(veri) {
  const izgara = document.createElement("div");
  izgara.className = "kart-izgarasi";
  izgara.append(
    kucukKart("Kart", veri.kart ? veri.kart.gorunen_ad : "—"),
    kucukKart("Kart hesabi", veri.kart_hesabi.gorunen_ad),
    kucukKart("Harcama", paraBicimle(veri.toplam.harcama, veri.toplam.para_birimi)),
    kucukKart("Odeme", paraBicimle(veri.toplam.odeme, veri.toplam.para_birimi)),
  );
  return izgara;
}

function kapsamBolumu(uyari) {
  const not = document.createElement("p");
  not.className = uyari.kart_belirsiz_satir > 0 ? "kapsam-notu" : "bos-durum";
  not.textContent = uyari.mesaj;
  if (uyari.kart_belirsiz_satir > 0) {
    not.append(` Toplam ${paraBicimle(uyari.kart_belirsiz_tutar)}.`);
  }
  return not;
}

function satirTablosu(satirlar) {
  const kabi = document.createElement("div");
  kabi.className = "tablo-kabi";
  const tablo = document.createElement("table");
  tablo.className = "hareket-tablosu";

  const yazi = document.createElement("caption");
  yazi.textContent = "Kart ekstresi satirlari";
  tablo.append(yazi);

  const ust = document.createElement("thead");
  const baslikSatiri = document.createElement("tr");
  for (const ad of ["Tarih", "Aciklama", "Tur", "Yon", "Tutar"]) {
    const hucre = document.createElement("th");
    hucre.scope = "col";
    hucre.textContent = ad;
    baslikSatiri.append(hucre);
  }
  ust.append(baslikSatiri);
  tablo.append(ust);

  const govde = document.createElement("tbody");
  for (const satir of satirlar) {
    govde.append(satirOlustur(satir));
  }
  tablo.append(govde);
  kabi.append(tablo);
  return kabi;
}

function satirOlustur(satir) {
  const tr = document.createElement("tr");
  tr.append(hucre("Tarih", tarihBicimle(satir.islem_tarihi)));

  const aciklama = hucre("Aciklama", satir.aciklama || "—");
  if (satir.toplam_taksit) {
    aciklama.append(
      " ",
      rozetOlustur(`Taksit ${satir.taksit_sirasi}/${satir.toplam_taksit}`, "bilgi"),
    );
  }
  if (satir.kalite_durumu !== "TAM") {
    aciklama.append(" ", rozetOlustur(satir.kalite_durumu.replace(/_/g, " "), "uyari"));
  }
  tr.append(aciklama);

  tr.append(hucre("Tur", satir.satir_turu.replace(/_/g, " ")));
  tr.append(hucre("Yon", yonMetni(satir.yon)));

  const tutar = hucre("Tutar", paraBicimle(satir.tutar, satir.para_birimi));
  tutar.className = satir.yon === "+" ? "sayi yon-artis" : "sayi yon-azalis";
  tr.append(tutar);
  return tr;
}

function kucukKart(baslik, deger) {
  const kart = document.createElement("section");
  kart.className = "kart";
  const ust = document.createElement("h3");
  ust.textContent = baslik;
  const govde = document.createElement("p");
  govde.className = "buyuk-deger";
  govde.textContent = deger;
  kart.append(ust, govde);
  return kart;
}

function hucre(baslik, metin) {
  const td = document.createElement("td");
  td.dataset.baslik = baslik;
  td.textContent = metin;
  return td;
}
