/**
 * Merkezi durum.
 *
 * Ekranlar veriyi kendi arasinda paylasmaz; hepsi buradan okur. Aksi
 * halde iki ekran ayni veriyi iki farkli anda cekip birbirinden farkli
 * toplam gosterebilir ve kullanici hangisine inanacagini bilemez.
 */

const durum = {
  tazelik: null,
  urunler: null,
  hataMesaji: null,
};

const aboneler = new Set();

export function durumuAl() {
  return { ...durum };
}

export function durumuGuncelle(parca) {
  Object.assign(durum, parca);
  for (const abone of aboneler) {
    abone(durumuAl());
  }
}

export function aboneOl(geriCagri) {
  aboneler.add(geriCagri);
  return () => aboneler.delete(geriCagri);
}

/**
 * Secili donem.
 *
 * Donem ekranlarin DISINDA tutulur: ayni anda iki ekran acilmaz ama
 * ekranlar arasinda gezinirken secim korunur. `yil` null ise butun
 * kanit araligi, `ay` null ise yilin tamami gecerlidir.
 */
const donem = { yil: null, ay: null };

export function donemiAl() {
  return { ...donem };
}

export function donemiSec(parca) {
  Object.assign(donem, parca);
  // Yil kaldirilirsa ay tek basina anlamsizdir.
  if (donem.yil === null) {
    donem.ay = null;
  }
}

/**
 * Secili donemin tarih araligi.
 *
 * Donem secilmemisse ALT SINIR KOYULMAZ (kural A-07): varsayilan donem
 * bir sunum tercihidir, veri kisiti degildir.
 */
export function donemAraligi() {
  if (donem.yil === null) {
    return { baslangic: null, bitis: null };
  }
  if (donem.ay === null) {
    return { baslangic: `${donem.yil}-01-01`, bitis: `${donem.yil}-12-31` };
  }
  const ay = String(donem.ay).padStart(2, "0");
  const sonGun = new Date(donem.yil, donem.ay, 0).getDate();
  return {
    baslangic: `${donem.yil}-${ay}-01`,
    bitis: `${donem.yil}-${ay}-${String(sonGun).padStart(2, "0")}`,
  };
}
