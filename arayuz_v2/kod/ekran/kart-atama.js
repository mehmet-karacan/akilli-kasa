/**
 * Kart atama ekrani.
 *
 * Kart hamili kisi cozumlemesi manuel onay kapisidir: iki belgedeki
 * ayni adin ayni kisi oldugu OTOMATIK KABUL EDILEMEZ. Ekran kanitiyla
 * birlikte adaylari gosterir ve karari kullaniciya birakir.
 */

import { getir, gonder } from "../api/istemci.js";
import { UCLAR } from "../api/uclar.js";
import { rozetOlustur } from "../bilesen/kalite-rozeti.js";
import { duyur } from "../yardimci/erisilebilirlik.js";
import { degerSatiri, girisBlogu, kartListesi, veriKarti } from "../bilesen/olcu.js";

export async function kartAtamaCiz(kap) {
  const veri = await getir(UCLAR.kartAdaylari());
  kap.textContent = "";

  kap.append(girisBlogu("KAPI", "Kart Atama", veri.kapi_notu));

  if (veri.adaylar.length === 0) {
    const bos = document.createElement("p");
    bos.className = "bos-durum";
    bos.textContent = "Kanitta kart bulunamadi.";
    kap.append(bos);
    return;
  }

  const liste = kartListesi();
  for (const aday of veri.adaylar) {
    liste.append(adayKarti(aday, kap));
  }
  kap.append(liste);
}

function adayKarti(aday, kap) {
  const kart = veriKarti({
    baslik: `${aday.kart_hesabi_adi} — kart ****${aday.kart_sonu}`,
    altBaslik: `${aday.kart_formu} • ${aday.hamil_turu}`,
    ikon: "card",
    vurguEtiketi: "Kanit satiri",
    vurguDegeri: String(aday.satir_sayisi),
    vurguTonu: null,
  });

  const durum = degerSatiri("Durum", "");
  durum.lastChild.append(
    rozetOlustur(aday.atanmis_mi ? "Atanmis" : "Atanmayi bekliyor", aday.atanmis_mi ? "bilgi" : "uyari"),
  );
  kart.append(durum);

  if (aday.ham_baglam) {
    const kanit = document.createElement("p");
    kanit.className = "ham-metin";
    kanit.textContent = aday.ham_baglam;
    kart.append(kanit);
  }

  if (!aday.atanmis_mi) {
    kart.append(atamaFormu(aday, kap));
  }
  return kart;
}

function atamaFormu(aday, kap) {
  const form = document.createElement("form");
  const adAlani = alanOlustur(form, `ad-${aday.kart_sonu}`, "Kart hamili adi");
  const soyadAlani = alanOlustur(form, `soyad-${aday.kart_sonu}`, "Kart hamili soyadi");

  const dugme = document.createElement("button");
  dugme.type = "submit";
  dugme.className = "dugme";
  dugme.textContent = "Ata";
  form.append(dugme);

  form.addEventListener("submit", async (olay) => {
    olay.preventDefault();
    dugme.disabled = true;
    try {
      await gonder(UCLAR.kartAta(aday.kart_hesabi_uuid), {
        kart_sonu: aday.kart_sonu,
        kart_formu: aday.kart_formu,
        hamil_turu: aday.hamil_turu,
        gorunen_ad: `${aday.kart_formu === "SANAL" ? "Sanal kart" : "Kart"} ****${aday.kart_sonu}`,
        ad: adAlani.value,
        soyad: soyadAlani.value,
      });
      duyur(`Kart ****${aday.kart_sonu} atandi.`);
      await kartAtamaCiz(kap);
    } catch (hata) {
      dugme.disabled = false;
      const uyari = document.createElement("p");
      uyari.className = "kapsam-notu";
      uyari.textContent = `${hata.kod}: ${hata.message}`;
      form.append(uyari);
      duyur(uyari.textContent);
    }
  });
  return form;
}

/** E-08: Butun form alanlarinin <label> bagi vardir. */
function alanOlustur(form, kimlik, etiketMetni) {
  const etiket = document.createElement("label");
  etiket.htmlFor = kimlik;
  etiket.textContent = etiketMetni;
  const alan = document.createElement("input");
  alan.id = kimlik;
  alan.type = "text";
  alan.required = true;
  form.append(etiket, alan);
  return alan;
}
