/**
 * Bordro ekrani.
 *
 * Tarih filtresinin ALT SINIRI YOKTUR (karar K-08): bordrolar 2022'ye
 * kadar gider. Legacy'de sekiz endpoint 2026 oncesini reddediyordu ve
 * 2022 bordrosu HIC gorulemiyordu (bulgu B-23).
 */

import { getir } from "../api/istemci.js";
import { UCLAR } from "../api/uclar.js";
import { paraBicimle, tarihBicimle } from "../yardimci/bicimleme.js";
import { duyur } from "../yardimci/erisilebilirlik.js";
import { degerSatiri, girisBlogu, kartListesi, veriKarti } from "../bilesen/olcu.js";

const AY_ADLARI = [
  "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
  "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık",
];

export async function bordrolarCiz(kap) {
  const veri = await getir(UCLAR.bordrolar({}));
  kap.textContent = "";

  kap.append(
    girisBlogu(
      "BORDRO",
      "Bordrolar",
      "Tarih filtresinin alt sınırı yoktur; 2022 dönemi de listede.",
    ),
  );

  if (veri.toplam === 0) {
    const bos = document.createElement("p");
    bos.className = "bos-durum";
    bos.textContent = "Henüz bordro projelenmedi.";
    kap.append(bos);
    return;
  }

  const ozet = document.createElement("p");
  ozet.textContent =
    `${veri.toplam} donem • ${veri.en_eski_donem} – ${veri.en_yeni_donem} • ` +
    `net toplam ${paraBicimle(veri.net_toplam)}`;
  kap.append(ozet);

  const detay = document.createElement("div");
  const liste = kartListesi();
  for (const bordro of veri.bordrolar) {
    liste.append(bordroKarti(bordro, detay));
  }
  kap.append(liste, detay);
}

/**
 * Bordro karti: V1'in `.payroll-card`'i.
 *
 * Net odenen sag ustte ve buyuk; belgenin bildirdigi toplam odur.
 * Kalem toplami ile bu deger BIRBIRINDEN TURETILMEZ -- 44 bordronun
 * hicbirinde aritmetik kimlik saglanmiyor ve fark gizlenmez.
 */
function bordroKarti(bordro, detayKabi) {
  const kart = veriKarti({
    baslik: `${AY_ADLARI[bordro.donem_ayi - 1]} ${bordro.donem_yili}`,
    altBaslik: `${bordro.kalem_sayisi} kalem`,
    vurguEtiketi: "Net ödenen",
    vurguDegeri: paraBicimle(bordro.net_odenen, bordro.para_birimi),
    vurguTonu: "yon-artis",
  });

  kart.append(degerSatiri("Brüt kazanç", paraBicimle(bordro.brut_kazanc, bordro.para_birimi)));
  kart.append(
    degerSatiri("Ödeme tarihi", bordro.odeme_tarihi ? tarihBicimle(bordro.odeme_tarihi) : "—"),
  );

  const dugme = document.createElement("button");
  dugme.type = "button";
  dugme.className = "dugme";
  dugme.textContent = "Kalemler";
  dugme.addEventListener("click", async () => {
    const detay = await getir(UCLAR.bordro(bordro.uuid));
    detayKabi.textContent = "";
    detayKabi.append(detayBolumu(detay));
    duyur(`${detay.kalemler.length} bordro kalemi yüklendi.`);
    detayKabi.scrollIntoView({ block: "nearest" });
  });
  kart.append(dugme);
  return kart;
}

function detayBolumu(detay) {
  const bolum = document.createElement("section");
  bolum.className = "kart";

  const baslik = document.createElement("h3");
  baslik.textContent = `${AY_ADLARI[detay.donem_ayi - 1]} ${detay.donem_yili} kalemleri`;
  bolum.append(baslik);

  const not = document.createElement("p");
  not.className = "kapsam-notu";
  not.textContent = detay.kapsam_notu;
  bolum.append(not);

  const turler = document.createElement("p");
  turler.textContent = Object.entries(detay.kalem_toplamlari)
    .map(([tur, tutar]) => `${tur.replace(/_/g, " ")}: ${paraBicimle(tutar)}`)
    .join("  •  ");
  bolum.append(turler);

  const kabi = document.createElement("div");
  kabi.className = "tablo-kabi";
  const tablo = document.createElement("table");

  const yazi = document.createElement("caption");
  yazi.textContent = "Bordro kalemleri";
  tablo.append(yazi);

  const ust = document.createElement("thead");
  const satir = document.createElement("tr");
  for (const ad of ["Tür", "Kalem", "Tutar"]) {
    const hucre = document.createElement("th");
    hucre.scope = "col";
    hucre.textContent = ad;
    satir.append(hucre);
  }
  ust.append(satir);
  tablo.append(ust);

  const govde = document.createElement("tbody");
  for (const kalem of detay.kalemler) {
    const tr = document.createElement("tr");
    tr.append(hucre("Tür", kalem.kalem_turu.replace(/_/g, " ")));
    tr.append(hucre("Kalem", kalem.kalem_adi));
    const tutar = hucre("Tutar", paraBicimle(kalem.tutar, kalem.para_birimi));
    tutar.className = "sayi";
    tr.append(tutar);
    govde.append(tr);
  }
  tablo.append(govde);
  kabi.append(tablo);
  bolum.append(kabi);
  return bolum;
}

function hucre(baslik, metin) {
  const td = document.createElement("td");
  td.dataset.baslik = baslik;
  td.textContent = metin;
  return td;
}
