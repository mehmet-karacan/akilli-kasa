/**
 * Aylik nakit akisi grafigi (V1'in `cash-chart`'i).
 *
 * Cubuk yuksekligi SUNUCUNUN verdigi olcekten hesaplanir: `en_yuksek`
 * degeri API'den gelir ve oran tek bir bolme ile bulunur. Arayuz kendi
 * olcegini cikarsaydi butun tutarlari sayiya cevirmek zorunda kalirdi
 * ve kurus hesabi kayan noktaya emanet edilirdi (kural A-04).
 *
 * Bolme yalniz GORSEL yuksekligi bulmak icin yapilir; ekranda gosterilen
 * her tutar yine string olarak bicimlenir.
 *
 * Grafik SUSLEME DEGILDIR ama tek basina da birakilmaz: her ayin
 * degerleri metin olarak da okunabilir (E-05) ve grafigin altinda
 * tablo bicimli bir ozet durur.
 */

import { paraBicimle } from "../yardimci/bicimleme.js";

const AY_KISALTMALARI = [
  "Oca",
  "Şub",
  "Mar",
  "Nis",
  "May",
  "Haz",
  "Tem",
  "Ağu",
  "Eyl",
  "Eki",
  "Kas",
  "Ara",
];

export function akisGrafigiCiz(veri) {
  const bolum = document.createElement("div");

  if (veri.aylar.length === 0) {
    const bos = document.createElement("p");
    bos.className = "bos-durum";
    bos.textContent = "Bu dönemde akış verisi yok.";
    bolum.append(bos);
    return bolum;
  }

  const grafik = document.createElement("div");
  grafik.className = "akis-grafigi";
  const olcek = _sayiya(veri.en_yuksek);
  for (const ay of veri.aylar) {
    grafik.append(ayKolonu(ay, olcek, veri.para_birimi));
  }
  bolum.append(grafik);

  bolum.append(gosterge());
  bolum.append(ozetTablosu(veri));
  return bolum;
}

function ayKolonu(ay, olcek, paraBirimi) {
  const kolon = document.createElement("div");
  kolon.className = "ay-kolonu";

  kolon.append(cubuk(ay.gelir, olcek, "gelir", `Gelir ${paraBicimle(ay.gelir, paraBirimi)}`));
  kolon.append(cubuk(ay.gider, olcek, "gider", `Gider ${paraBicimle(ay.gider, paraBirimi)}`));

  const etiket = document.createElement("span");
  etiket.className = "ay-etiketi";
  etiket.textContent = ayAdi(ay.ay);
  kolon.append(etiket);
  return kolon;
}

function cubuk(tutar, olcek, tur, baslik) {
  const oge = document.createElement("span");
  oge.className = `cubuk cubuk-${tur}`;
  const oran = olcek > 0 ? Math.round((_sayiya(tutar) / olcek) * 100) : 0;
  oge.style.height = `${Math.max(oran, 1)}%`;
  oge.title = baslik;
  return oge;
}

function gosterge() {
  const kutu = document.createElement("div");
  kutu.className = "grafik-gostergesi";
  for (const [tur, metin] of [
    ["gelir", "Gelir"],
    ["gider", "Gider"],
  ]) {
    const oge = document.createElement("span");
    oge.className = "gosterge-ogesi";
    const kare = document.createElement("i");
    kare.className = `gosterge-kare ${tur}`;
    oge.append(kare, metin);
    kutu.append(oge);
  }
  return kutu;
}

/**
 * Grafigin metin karsiligi.
 *
 * Bir cubugun boyu, ekran okuyucuda da yuksek kontrast modunda da
 * okunmaz. Ayni veri tabloda durur; grafik onun yerine gecmez.
 */
function ozetTablosu(veri) {
  const kabi = document.createElement("div");
  kabi.className = "tablo-kabi";
  const tablo = document.createElement("table");

  const yazi = document.createElement("caption");
  yazi.textContent = "Aylık gelir ve gider";
  tablo.append(yazi);

  const ust = document.createElement("thead");
  const satir = document.createElement("tr");
  for (const ad of ["Ay", "Gelir", "Gider", "Net"]) {
    const hucre = document.createElement("th");
    hucre.scope = "col";
    hucre.textContent = ad;
    satir.append(hucre);
  }
  ust.append(satir);
  tablo.append(ust);

  const govde = document.createElement("tbody");
  for (const ay of veri.aylar) {
    govde.append(ozetSatiri(ay, veri.para_birimi));
  }
  tablo.append(govde);
  kabi.append(tablo);
  return kabi;
}

function ozetSatiri(ay, paraBirimi) {
  const satir = document.createElement("tr");
  satir.append(hucre("Ay", ayAdi(ay.ay), null));
  satir.append(hucre("Gelir", paraBicimle(ay.gelir, paraBirimi), "sayi yon-artis"));
  satir.append(hucre("Gider", paraBicimle(ay.gider, paraBirimi), "sayi yon-azalis"));
  const net = _sayiya(ay.net) >= 0 ? "sayi yon-artis" : "sayi yon-azalis";
  satir.append(hucre("Net", paraBicimle(ay.net, paraBirimi), net));
  return satir;
}

function hucre(baslik, metin, sinif) {
  const td = document.createElement("td");
  td.dataset.baslik = baslik;
  td.textContent = metin;
  if (sinif) {
    td.className = sinif;
  }
  return td;
}

/** "2026-05" -> "May 26" */
function ayAdi(deger) {
  const [yil, ay] = String(deger).split("-");
  return `${AY_KISALTMALARI[Number(ay) - 1]} ${yil.slice(2)}`;
}

/**
 * Yalniz GORSEL oran icin sayiya cevirir.
 *
 * Bu deger hicbir zaman ekrana yazilmaz ve baska bir tutarla
 * toplanmaz; yalniz cubugun yuzdesini bulur.
 */
function _sayiya(deger) {
  return Number(String(deger ?? "0"));
}
