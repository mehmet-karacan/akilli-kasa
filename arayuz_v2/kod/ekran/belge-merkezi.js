/**
 * Belge merkezi ekrani.
 *
 * Import kosularini ve her belgenin isleme gecmisini gosterir. Eski
 * parser surumlerinin kosulari da GORUNUR: kanit zinciri APPEND_ONLY'dir
 * ve hangi kosunun canonical akisa girdigi kullanicidan gizlenmez.
 */

import { getir } from "../api/istemci.js";
import { UCLAR } from "../api/uclar.js";
import { rozetOlustur } from "../bilesen/kalite-rozeti.js";
import { tarihBicimle } from "../yardimci/bicimleme.js";
import { girisBlogu, olcuIzgarasi, olcuKarti } from "../bilesen/olcu.js";

export async function belgeMerkeziCiz(kap) {
  const veri = await getir(UCLAR.importlar({ limit: 50 }));
  kap.textContent = "";

  kap.append(
    girisBlogu(
      "KANIT",
      "Belge Merkezi",
      "Eski ayrıştırıcı sürümlerinin koşuları da görünür: kanıt zinciri " +
        "yalnızca eklenir ve hangi koşunun canonical akışa girdiği gizlenmez.",
    ),
  );

  kap.append(durumOlculeri(veri));

  const kabi = document.createElement("div");
  kabi.className = "tablo-kabi";
  const tablo = document.createElement("table");

  const yazi = document.createElement("caption");
  yazi.textContent = "Son içe aktarma koşuları";
  tablo.append(yazi);

  const ustBaslik = document.createElement("thead");
  const satir = document.createElement("tr");
  for (const ad of ["Parser", "Sürüm", "Aile", "Durum", "Kayıt", "Bitiş"]) {
    const hucre = document.createElement("th");
    hucre.scope = "col";
    hucre.textContent = ad;
    satir.append(hucre);
  }
  ustBaslik.append(satir);
  tablo.append(ustBaslik);

  const govde = document.createElement("tbody");
  for (const kosu of veri.importlar) {
    govde.append(kosuSatiri(kosu));
  }
  tablo.append(govde);
  kabi.append(tablo);
  kap.append(kabi);
}

/**
 * Durum dagilimi olcu kartlarina cevrilir.
 *
 * Karantina AYRI bir olcudur: bir belgenin karantinada olmasi, o
 * belgenin okunamadigi anlamina gelmez -- kanitin CELISKILI oldugu
 * anlamina gelir ve toplamlarin icinde eritilmemelidir.
 */
function durumOlculeri(veri) {
  const dagilim = veri.durum_dagilimi || {};
  const karantina = dagilim.KARANTINA || 0;
  return olcuIzgarasi([
    olcuKarti("İşleme koşusu", String(veri.toplam), "count", null),
    olcuKarti("Tamamlandı", String(dagilim.TAMAMLANDI || 0), "bank", "olumlu"),
    olcuKarti("Karantina", String(karantina), "search", karantina > 0 ? "olumsuz" : null),
    olcuKarti("Durum türü", String(Object.keys(dagilim).length), "other", null),
  ]);
}

function kosuSatiri(kosu) {
  const satir = document.createElement("tr");
  satir.append(hucre("Parser", kosu.isleyici_adi));
  satir.append(hucre("Sürüm", kosu.isleyici_surumu));
  satir.append(hucre("Aile", kosu.belge_ailesi || "—"));

  const durumHucresi = document.createElement("td");
  durumHucresi.dataset.baslik = "Durum";
  if (kosu.durum === "KARANTINA") {
    durumHucresi.append(rozetOlustur(kosu.hata_kodu || "Karantina", "uyari"));
  } else {
    durumHucresi.textContent = kosu.durum;
  }
  satir.append(durumHucresi);

  const kayitHucresi = hucre("Kayıt", String(kosu.uretilen_kayit_sayisi));
  kayitHucresi.className = "sayi";
  satir.append(kayitHucresi);
  satir.append(hucre("Bitiş", tarihBicimle(kosu.bitis_zamani)));
  return satir;
}

function hucre(baslik, metin) {
  const td = document.createElement("td");
  td.dataset.baslik = baslik;
  td.textContent = metin;
  return td;
}
