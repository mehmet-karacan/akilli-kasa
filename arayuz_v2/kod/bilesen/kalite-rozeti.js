/**
 * Kalite rozeti.
 *
 * E-05: Anlam yalniz renkle tasinmaz. Rozet her zaman METIN tasir;
 * renk yalniz destekleyicidir. Renk korlugu olan ya da yuksek kontrast
 * modunda calisan bir kullanici, rozetin ne dedigini okuyabilmelidir.
 */

export function rozetOlustur(metin, tur = "bilgi") {
  const rozet = document.createElement("span");
  rozet.className = `rozet rozet-${tur}`;
  rozet.textContent = metin;
  return rozet;
}

/** Bir hareketin kaynak niteligini rozete cevir. */
export function kaynakNiteligiRozeti(nitelik) {
  if (nitelik === "GECICI_DONEM_ICI") {
    return rozetOlustur("Gecici (donem ici)", "uyari");
  }
  if (nitelik === "MANUEL") {
    return rozetOlustur("Manuel", "bilgi");
  }
  return null;
}
