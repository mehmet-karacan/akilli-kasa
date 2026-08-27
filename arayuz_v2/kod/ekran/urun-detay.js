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
      `${urun.kurum.ad}`,
    ),
  );

  kap.append(ozetBolumu(urun));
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
    olcuKarti("Hareket sayısı", String(ozet.hareket_sayisi), "count", null),
    paraOlcusu("Giriş toplamı", ozet.giris_toplami, ozet.para_birimi, "income", "olumlu"),
    paraOlcusu("Çıkış toplamı", ozet.cikis_toplami, ozet.para_birimi, "expense", "olumsuz"),
    olcuKarti("İlk hareket", tarihBicimle(ozet.ilk_hareket_tarihi), "calendar", null),
    olcuKarti("Son hareket", tarihBicimle(ozet.son_hareket_tarihi), "calendar", null),
  ]);
}

function kaliteBolumu(urun) {
  const kalite = urun.veri_kalitesi;
  const bolum = document.createElement("section");
  bolum.className = "kart";
  const baslik = document.createElement("h3");
  baslik.textContent = "Veri kalitesi";
  bolum.append(baslik);

  bolum.append(
    degerSatiri("Kanıt dosyası", String(kalite.kanit_dosya_sayisi)),
    degerSatiri("Son kanıt tarihi", tarihBicimle(kalite.son_kanit_tarihi)),
    degerSatiri("Referans kanıtı", String(kalite.referans_sayisi)),
  );
  return bolum;
}

async function krediBolumu(uuid) {
  const bolum = document.createElement("section");
  bolum.className = "kart";
  const baslik = document.createElement("h3");
  baslik.textContent = "Kredi planı";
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
