/**
 * Veri tazeligi cubugu.
 *
 * Bir finans ekrani, verinin NE ZAMANA kadar guncel oldugunu ve ne
 * kadarinin kesin oldugunu soylemeden guven vermez. Acik mutabakat
 * adayi sayisi da buraya girer: kullanicinin gordugu toplamin bir
 * kismi henuz onaylanmamis eslesmelere baglidir.
 */

import { tarihBicimle } from "../yardimci/bicimleme.js";

export function tazelikCubuguCiz(tazelik) {
  const kap = document.getElementById("tazelik");
  if (!kap) {
    return;
  }
  kap.textContent = "";
  if (!tazelik) {
    return;
  }

  const parcalar = [];
  if (tazelik.son_import_zamani) {
    parcalar.push(`Son içe aktarma: ${tarihBicimle(tazelik.son_import_zamani)}`);
  }
  if (tazelik.en_eski_kanit_tarihi && tazelik.en_yeni_kanit_tarihi) {
    const bas = tarihBicimle(tazelik.en_eski_kanit_tarihi);
    const bit = tarihBicimle(tazelik.en_yeni_kanit_tarihi);
    parcalar.push(`Kanıt aralığı: ${bas} - ${bit}`);
  }
  if (tazelik.acik_mutabakat_adayi > 0) {
    parcalar.push(`Açık mutabakat adayı: ${tazelik.acik_mutabakat_adayi}`);
  }
  if (tazelik.kart_belirsiz_satir > 0) {
    parcalar.push(`Kartı belirsiz satır: ${tazelik.kart_belirsiz_satir}`);
  }
  kap.textContent = parcalar.join("  •  ");
}
