/**
 * Donem cubugu: V1'in `period-bar`'i.
 *
 * Donem TEK bir yerde secilir ve butun ekranlar icin gecerlidir. Her
 * ekranin kendi tarih filtresi olsaydi, iki ekran ayni anda iki farkli
 * donemi gosterir ve kullanici hangisinin gecerli oldugunu bilemezdi.
 *
 * Yil listesi UYDURULMAZ: kanitin gercekten kapsadigi araliktan
 * turetilir. V1'in arama alani TASINMADI -- `/hareketler` ucunda metin
 * aramasi yok ve calismayan bir alan, kullaniciyi veri yokmus gibi bir
 * sonuca goturur.
 */

import { getir } from "../api/istemci.js";
import { UCLAR } from "../api/uclar.js";
import { donemiAl, donemiSec } from "../durum/magaza.js";

const AY_ADLARI = [
  "Ocak",
  "Şubat",
  "Mart",
  "Nisan",
  "Mayıs",
  "Haziran",
  "Temmuz",
  "Ağustos",
  "Eylül",
  "Ekim",
  "Kasım",
  "Aralık",
];

export async function donemCubuguCiz(kap, degisti) {
  const yillar = await yilAraligi();
  const donem = donemiAl();
  kap.textContent = "";

  kap.append(baslik(donem));
  kap.append(
    secici("donem-yil", "Yıl", yilSecenekleri(yillar, donem.yil), (deger) => {
      donemiSec({ yil: deger === "" ? null : Number(deger) });
      degisti();
    }),
  );
  kap.append(
    secici("donem-ay", "Ay", aySecenekleri(donem.ay), (deger) => {
      donemiSec({ ay: deger === "" ? null : Number(deger) });
      degisti();
    }),
  );
}

function baslik(donem) {
  const kutu = document.createElement("div");
  kutu.className = "donem-basligi";
  const ust = document.createElement("h2");
  ust.textContent = donemAdi(donem);
  const alt = document.createElement("p");
  alt.textContent =
    donem.yil === null
      ? "Butun kanit araligi gosteriliyor."
      : "Secilen donem butun ekranlar icin gecerlidir.";
  kutu.append(ust, alt);
  return kutu;
}

/** Secilen donemin okunur adi. */
export function donemAdi(donem) {
  if (donem.yil === null) {
    return "Tüm dönemler";
  }
  return donem.ay === null ? `${donem.yil}` : `${AY_ADLARI[donem.ay - 1]} ${donem.yil}`;
}

function yilSecenekleri(yillar, secili) {
  return [
    { deger: "", metin: "Tüm yıllar", secili: secili === null },
    ...yillar.map((yil) => ({ deger: String(yil), metin: String(yil), secili: yil === secili })),
  ];
}

function aySecenekleri(secili) {
  return [
    { deger: "", metin: "Tüm aylar", secili: secili === null },
    ...AY_ADLARI.map((ad, sira) => ({
      deger: String(sira + 1),
      metin: ad,
      secili: sira + 1 === secili,
    })),
  ];
}

/** E-08: Alanin <label> bagi vardir. */
function secici(kimlik, etiketMetni, secenekler, secildi) {
  const kutu = document.createElement("div");
  const etiket = document.createElement("label");
  etiket.htmlFor = kimlik;
  etiket.textContent = etiketMetni;

  const alan = document.createElement("select");
  alan.id = kimlik;
  for (const secenek of secenekler) {
    const oge = document.createElement("option");
    oge.value = secenek.deger;
    oge.textContent = secenek.metin;
    oge.selected = secenek.secili;
    alan.append(oge);
  }
  alan.addEventListener("change", () => secildi(alan.value));

  kutu.append(etiket, alan);
  return kutu;
}

/**
 * Kanitin kapsadigi yillar.
 *
 * Tazelik bilgisi alinamazsa yil listesi BOS kalmaz ama uydurulmaz da:
 * icinde bulunulan yil tek secenek olur ve kullanici yine de "tum
 * yillar" secebilir.
 */
async function yilAraligi() {
  try {
    const veri = await getir(UCLAR.dashboard({}));
    const tazelik = veri.veri_tazeligi || {};
    const ilk = Number(String(tazelik.en_eski_kanit_tarihi || "").slice(0, 4));
    const son = Number(String(tazelik.en_yeni_kanit_tarihi || "").slice(0, 4));
    if (!ilk || !son) {
      return [new Date().getFullYear()];
    }
    const yillar = [];
    for (let yil = son; yil >= ilk; yil -= 1) {
      yillar.push(yil);
    }
    return yillar;
  } catch {
    return [new Date().getFullYear()];
  }
}
