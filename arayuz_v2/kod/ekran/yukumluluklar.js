/**
 * Yukumluluk ekrani.
 *
 * `kalan_toplam` saklanmis bir kolondan degil, vadelerden ve
 * ONAYLANMIS odemelerden turetilir. Tutari bilinmeyen vade toplama
 * girmez; bu yuzden vade sayisi ile bekleyen vade sayisi AYRI gosterilir
 * ve eksik veri gizlenmez.
 */

import { getir } from "../api/istemci.js";
import { UCLAR } from "../api/uclar.js";
import { paraBicimle, tarihBicimle } from "../yardimci/bicimleme.js";
import {
  degerSatiri,
  girisBlogu,
  kartListesi,
  olcuIzgarasi,
  olcuKarti,
  paraOlcusu,
  veriKarti,
} from "../bilesen/olcu.js";

export async function yukumluluklarCiz(kap) {
  const veri = await getir(UCLAR.yukumluluklar({}));
  kap.textContent = "";

  kap.append(
    girisBlogu(
      "YÜKÜMLÜLÜK",
      "Yükümlülükler",
      "Kalan toplam saklanmış bir kolondan değil, vadelerden ve onaylanmış " +
        "ödemelerden türetilir.",
    ),
  );

  if (veri.toplam === 0) {
    const bos = document.createElement("p");
    bos.className = "bos-durum";
    bos.textContent = "Kayıtlı yükümlülük yok.";
    kap.append(bos);
    return;
  }

  const bekleyen = veri.yukumluluklar.reduce((toplam, y) => toplam + y.bekleyen_vade, 0);
  const vade = veri.yukumluluklar.reduce((toplam, y) => toplam + y.vade_sayisi, 0);
  kap.append(
    olcuIzgarasi([
      olcuKarti("Yukumluluk", String(veri.toplam), "bill", null),
      paraOlcusu("Kalan toplam", veri.kalan_genel_toplam, "TRY", "finance", "olumsuz"),
      olcuKarti("Bekleyen vade", String(bekleyen), "calendar", null),
      olcuKarti("Toplam vade", String(vade), "count", null),
    ]),
  );

  const liste = kartListesi();
  for (const yukumluluk of veri.yukumluluklar) {
    liste.append(yukumlulukKarti(yukumluluk));
  }
  kap.append(liste);
}

function yukumlulukKarti(yukumluluk) {
  const kart = veriKarti({
    baslik: yukumluluk.baslik,
    altBaslik:
      `${yukumluluk.yukumluluk_turu.replace(/_/g, " ")} • ` +
      `${yukumluluk.tekrar_deseni} • ${yukumluluk.durum}`,
    vurguEtiketi: "Kalan toplam",
    vurguDegeri: paraBicimle(yukumluluk.kalan_toplam, yukumluluk.para_birimi),
    vurguTonu: "yon-azalis",
  });

  kart.append(
    degerSatiri("Vade sayısı", String(yukumluluk.vade_sayisi)),
    degerSatiri("Bekleyen vade", String(yukumluluk.bekleyen_vade)),
    degerSatiri("İlk vade", tarihBicimle(yukumluluk.ilk_vade)),
    degerSatiri("Son vade", tarihBicimle(yukumluluk.son_vade)),
  );

  if (yukumluluk.bekleyen_vade < yukumluluk.vade_sayisi) {
    const not = document.createElement("p");
    not.className = "kapsam-notu";
    const fark = yukumluluk.vade_sayisi - yukumluluk.bekleyen_vade;
    not.textContent =
      `${fark} vade kalan toplama girmiyor: ödenmiş ya da tutarı kaynakta ` +
      "bulunmayan vadeler toplama katılmaz.";
    kart.append(not);
  }
  return kart;
}
