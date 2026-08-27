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
import { tarihBicimle } from "../yardimci/bicimleme.js";
import {
  degerSatiri,
  girisBlogu,
  olcuIzgarasi,
  olcuKarti,
  paraOlcusu,
} from "../bilesen/olcu.js";

export async function urunDetayCiz(kap, uuid) {
  const urun = await getir(UCLAR.urun(uuid));
  kap.textContent = "";

  kap.append(
    girisBlogu(
      urun.urun_turu.replace(/_/g, " "),
      urun.gorunen_ad,
      `${urun.kurum.ad}. Gosterim adi gercek numara tasimaz; yalniz son ` +
        "dort hane gorunur ve o da maskeli referans kanitindan gelir.",
    ),
  );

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
  return olcuIzgarasi([
    olcuKarti("Hareket sayisi", String(ozet.hareket_sayisi), "count", null),
    paraOlcusu("Giris toplami", ozet.giris_toplami, ozet.para_birimi, "income", "olumlu"),
    paraOlcusu("Cikis toplami", ozet.cikis_toplami, ozet.para_birimi, "expense", "olumsuz"),
    olcuKarti("Ilk hareket", tarihBicimle(ozet.ilk_hareket_tarihi), "calendar", null),
    olcuKarti("Son hareket", tarihBicimle(ozet.son_hareket_tarihi), "calendar", null),
  ]);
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

  bolum.append(
    degerSatiri("Kanit dosyasi", String(kalite.kanit_dosya_sayisi)),
    degerSatiri("Son kanit tarihi", tarihBicimle(kalite.son_kanit_tarihi)),
    degerSatiri("Referans kaniti", String(kalite.referans_sayisi)),
  );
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
