/**
 * Hareket defteri ekrani.
 *
 * Sayfalama IMLEC tabanlidir; "sonraki sayfa" dugmesi API'nin verdigi
 * imleci kullanir. Sayfa numarasi hesaplanmaz: araya yeni satir
 * girdiginde numaralar kayar ve kullanici bir hareketi hic gormeden
 * gecebilir.
 */

import { getir } from "../api/istemci.js";
import { UCLAR } from "../api/uclar.js";
import { hareketTablosuCiz } from "../bilesen/hareket-tablosu.js";
import { kanitPaneliniAc } from "../bilesen/kanit-paneli.js";
import { tazelikCubuguCiz } from "../bilesen/tazelik-cubugu.js";
import { duyur } from "../yardimci/erisilebilirlik.js";

export async function hareketlerCiz(kap, secenekler = {}) {
  kap.textContent = "";
  const baslik = document.createElement("h2");
  baslik.textContent = "Hareketler";
  kap.append(baslik);

  const liste = document.createElement("div");
  kap.append(liste);

  const durum = { imlec: null, urun: secenekler.urun || null };
  await sayfaYukle(liste, durum, true);
}

async function sayfaYukle(liste, durum, ilk) {
  const veri = await getir(UCLAR.hareketler({ cursor: durum.imlec, urun: durum.urun, limit: 50 }));
  tazelikCubuguCiz(veri.veri_tazeligi);

  if (ilk) {
    liste.textContent = "";
  }
  const eskiDugme = liste.querySelector(".sonraki-sayfa");
  if (eskiDugme) {
    eskiDugme.remove();
  }

  if (veri.hareketler.length === 0 && ilk) {
    const bos = document.createElement("p");
    bos.className = "bos-durum";
    bos.textContent = "Bu filtreyle hareket bulunamadi.";
    liste.append(bos);
    return;
  }

  liste.append(
    hareketTablosuCiz(veri.hareketler, {
      baslik: "Canonical hareket defteri",
      kanitAcildi: async (uuid, tetikleyen) => {
        const detay = await getir(UCLAR.hareket(uuid));
        kanitPaneliniAc(detay, tetikleyen);
      },
    }),
  );
  duyur(`${veri.hareketler.length} hareket yuklendi.`);

  if (veri.next_cursor) {
    const dugme = document.createElement("button");
    dugme.type = "button";
    dugme.className = "dugme sonraki-sayfa";
    dugme.textContent = "Sonraki sayfa";
    dugme.addEventListener("click", async () => {
      durum.imlec = veri.next_cursor;
      await sayfaYukle(liste, durum, false);
    });
    liste.append(dugme);
  }
}
