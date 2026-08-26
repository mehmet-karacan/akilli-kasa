/**
 * Finansal urun detay ekrani.
 *
 * Urun detayinda VERI KALITESI bolumu zorunludur: kac kanit dosyasina
 * dayandigi ve son kanitin ne zaman oldugu, gosterilen toplamlara ne
 * kadar guvenilecegini belirler.
 */

import { getir } from "../api/istemci.js";
import { UCLAR } from "../api/uclar.js";
import { hareketTablosuCiz } from "../bilesen/hareket-tablosu.js";
import { kanitPaneliniAc } from "../bilesen/kanit-paneli.js";
import { paraBicimle, tarihBicimle } from "../yardimci/bicimleme.js";

export async function urunDetayCiz(kap, uuid) {
  const urun = await getir(UCLAR.urun(uuid));
  kap.textContent = "";

  const baslik = document.createElement("h2");
  baslik.textContent = urun.gorunen_ad;
  kap.append(baslik);

  const altBaslik = document.createElement("p");
  altBaslik.textContent = `${urun.kurum.ad} • ${urun.urun_turu.replace(/_/g, " ")}`;
  kap.append(altBaslik);

  kap.append(ozetBolumu(urun));
  kap.append(referansBolumu(urun));
  kap.append(kaliteBolumu(urun));

  if (urun.urun_turu === "KREDI") {
    kap.append(await krediBolumu(uuid));
  }

  const hareketler = await getir(UCLAR.hareketler({ urun: uuid, limit: 25 }));
  if (hareketler.hareketler.length > 0) {
    kap.append(
      hareketTablosuCiz(hareketler.hareketler, {
        baslik: "Son hareketler",
        kanitAcildi: async (hareketUuid, tetikleyen) => {
          const detay = await getir(UCLAR.hareket(hareketUuid));
          kanitPaneliniAc(detay, tetikleyen);
        },
      }),
    );
  }
}

function ozetBolumu(urun) {
  const ozet = urun.hareket_ozeti;
  const bolum = document.createElement("section");
  bolum.className = "kart-izgarasi";
  bolum.append(
    kucukKart("Hareket sayisi", String(ozet.hareket_sayisi)),
    kucukKart("Giris toplami", paraBicimle(ozet.giris_toplami, ozet.para_birimi)),
    kucukKart("Cikis toplami", paraBicimle(ozet.cikis_toplami, ozet.para_birimi)),
    kucukKart("Ilk hareket", tarihBicimle(ozet.ilk_hareket_tarihi)),
    kucukKart("Son hareket", tarihBicimle(ozet.son_hareket_tarihi)),
  );
  return bolum;
}

function referansBolumu(urun) {
  const bolum = document.createElement("section");
  bolum.className = "kart";
  const baslik = document.createElement("h3");
  baslik.textContent = "Maskeli referanslar";
  bolum.append(baslik);

  if (urun.referanslar.length === 0) {
    const bos = document.createElement("p");
    bos.className = "bos-durum";
    bos.textContent = "Bu urunun maskeli referans kaniti yok; kimlik dosya bazinda ayrilmis.";
    bolum.append(bos);
    return bolum;
  }

  const liste = document.createElement("ul");
  for (const referans of urun.referanslar) {
    const oge = document.createElement("li");
    oge.textContent = `${referans.referans_turu.replace(/_/g, " ")}: ****${referans.referans_sonu}`;
    liste.append(oge);
  }
  bolum.append(liste);
  return bolum;
}

function kaliteBolumu(urun) {
  const kalite = urun.veri_kalitesi;
  const bolum = document.createElement("section");
  bolum.className = "kart";
  const baslik = document.createElement("h3");
  baslik.textContent = "Veri kalitesi";
  bolum.append(baslik);

  const liste = document.createElement("ul");
  liste.append(
    madde(`Kanit dosyasi: ${kalite.kanit_dosya_sayisi}`),
    madde(`Son kanit tarihi: ${tarihBicimle(kalite.son_kanit_tarihi)}`),
    madde(`Referans kaniti: ${kalite.referans_sayisi}`),
  );
  bolum.append(liste);
  return bolum;
}

async function krediBolumu(uuid) {
  const bolum = document.createElement("section");
  bolum.className = "kart";
  const baslik = document.createElement("h3");
  baslik.textContent = "Kredi plani";
  bolum.append(baslik);

  const kredi = await getir(UCLAR.kredi(uuid));
  const not = document.createElement("p");
  not.className = "kapsam-notu";
  not.textContent = kredi.kapsam_notu;
  bolum.append(not);

  for (const plan of kredi.planlar) {
    const ozet = document.createElement("p");
    ozet.textContent =
      `Revizyon ${plan.revizyon_no} (${plan.durum}) — ` +
      `${plan.listelenen_taksit}/${plan.toplam_taksit} taksit listelendi`;
    bolum.append(ozet);
  }
  return bolum;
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

function madde(metin) {
  const oge = document.createElement("li");
  oge.textContent = metin;
  return oge;
}
