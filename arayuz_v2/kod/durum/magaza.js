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
