/**
 * Hareket defteri ekrani.
 *
 * Sayfalama IMLEC tabanlidir; "sonraki sayfa" dugmesi API'nin verdigi
 * imleci kullanir. Sayfa numarasi hesaplanmaz: araya yeni satir
 * girdiginde numaralar kayar ve kullanici bir hareketi hic gormeden
 * gecebilir.
 *
 * Filtre cubugu V1'in `period-bar`'indan tasindi. Yalniz UCUN GERCEKTEN
 * DESTEKLEDIGI uc alan var: urun, baslangic, bitis. V1'in kategori
 * filtresi tasinmadi -- V2'nin hareket ucunda kategori YOK ve calismayan
 * bir filtre, kullanicinin veriyi yanlis okumasina yol acar.
 *
 * Tarih filtresinin ALT SINIRI YOKTUR (kural A-07): kanit 2022'ye kadar
 * gider ve daha eski bir donem istenirse istek reddedilmez.
 */

import { getir } from "../api/istemci.js";
import { UCLAR } from "../api/uclar.js";
import { hareketTablosuCiz } from "../bilesen/hareket-tablosu.js";
import { kanitPaneliniAc } from "../bilesen/kanit-paneli.js";
import { tazelikCubuguCiz } from "../bilesen/tazelik-cubugu.js";
import { duyur } from "../yardimci/erisilebilirlik.js";
import { girisBlogu } from "../bilesen/olcu.js";
import { detayOlcusu } from "../bilesen/modal.js";
import { paraBicimle, paraTopla } from "../yardimci/bicimleme.js";
import { donemAraligi } from "../durum/magaza.js";

export async function hareketlerCiz(kap, secenekler = {}) {
  kap.textContent = "";
  kap.append(
    girisBlogu("DEFTER", "Hareketler", null),
  );

  // Ust cubukta secilen donem buraya VARSAYILAN olarak duser; ekranin
  // kendi tarih alanlari onu daraltabilir.
  const aralik = donemAraligi();
  const durum = {
    imlec: null,
    urun: secenekler.urun || null,
    baslangic: aralik.baslangic,
    bitis: aralik.bitis,
  };

  const izgara = document.createElement("div");
  izgara.className = "detay-izgarasi";

  const liste = document.createElement("div");
  const ozet = document.createElement("section");
  ozet.className = "kart detay-ozeti";
  izgara.append(liste, ozet);

  kap.append(await filtreCubugu(durum, liste, ozet), izgara);
  await sayfaYukle(liste, durum, true, ozet);
}

async function filtreCubugu(durum, liste, ozet) {
  const form = document.createElement("form");
  form.className = "filtre-cubugu";

  const urunAlani = document.createElement("select");
  urunAlani.id = "filtre-urun";
  const hepsi = document.createElement("option");
  hepsi.value = "";
  hepsi.textContent = "Tüm ürünler";
  urunAlani.append(hepsi);
  for (const urun of await urunSecenekleri()) {
    const secenek = document.createElement("option");
    secenek.value = urun.uuid;
    secenek.textContent = urun.gorunen_ad;
    secenek.selected = urun.uuid === durum.urun;
    urunAlani.append(secenek);
  }
  form.append(etiketle("filtre-urun", "Ürün"), urunAlani);

  const baslangic = tarihAlani(form, "filtre-baslangic", "Başlangıç", durum.baslangic);
  const bitis = tarihAlani(form, "filtre-bitis", "Bitiş", durum.bitis);

  const dugme = document.createElement("button");
  dugme.type = "submit";
  dugme.className = "dugme";
  dugme.textContent = "Uygula";
  form.append(dugme);

  form.addEventListener("submit", async (olay) => {
    olay.preventDefault();
    durum.urun = urunAlani.value || null;
    durum.baslangic = baslangic.value || null;
    durum.bitis = bitis.value || null;
    durum.imlec = null;
    await sayfaYukle(liste, durum, true, ozet);
  });
  return form;
}

/**
 * Urun secenekleri.
 *
 * Urun listesi alinamazsa filtre cubugu YINE de cizilir: tarih
 * filtreleri urun listesinden bagimsizdir ve bir ucun sessizce
 * bosalmasi butun ekrani goturmemelidir.
 */
async function urunSecenekleri() {
  try {
    const veri = await getir(UCLAR.urunler());
    return veri.urunler;
  } catch {
    return [];
  }
}

/**
 * Yan ozet: V1'in `detail-summary` paneli.
 *
 * Toplamlar LISTELENEN satirlardan cikarilir ve baslik bunu soyler;
 * sayfalama devam ederken butun donemin toplamiymis gibi gosterilseydi
 * kullanici eksik bir toplama bakardi.
 */
function ozetiCiz(ozet, liste) {
  const satirlar = [...liste.querySelectorAll("tbody tr")];
  const girisler = [];
  const cikislar = [];
  for (const satir of satirlar) {
    const hucre = satir.querySelector(".sayi");
    if (!hucre) {
      continue;
    }
    const tutar = hucre.dataset.tutar || "0";
    (hucre.classList.contains("yon-artis") ? girisler : cikislar).push(tutar);
  }

  const giris = paraTopla(girisler);
  const cikis = paraTopla(cikislar);
  const net = paraTopla([giris, `-${cikis}`]);

  ozet.textContent = "";
  const baslik = document.createElement("h3");
  baslik.textContent = `Listelenen ${satirlar.length} hareket`;
  ozet.append(baslik);
  ozet.append(
    detayOlcusu({ etiket: "Giriş", deger: paraBicimle(giris), ikon: "income", ton: "olumlu" }),
    detayOlcusu({ etiket: "Çıkış", deger: paraBicimle(cikis), ikon: "expense", ton: "olumsuz" }),
    detayOlcusu({ etiket: "Net", deger: paraBicimle(net), ikon: "finance", ton: null }),
  );
}

function etiketle(kimlik, metin) {
  const etiket = document.createElement("label");
  etiket.htmlFor = kimlik;
  etiket.textContent = metin;
  return etiket;
}

/** E-08: Butun form alanlarinin <label> bagi vardir. */
function tarihAlani(form, kimlik, metin, deger) {
  const alan = document.createElement("input");
  alan.id = kimlik;
  alan.type = "date";
  if (deger) {
    alan.value = deger;
  }
  form.append(etiketle(kimlik, metin), alan);
  return alan;
}

async function sayfaYukle(liste, durum, ilk, ozet) {
  const veri = await getir(
    UCLAR.hareketler({
      cursor: durum.imlec,
      urun: durum.urun,
      baslangic: durum.baslangic,
      bitis: durum.bitis,
      limit: 50,
    }),
  );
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
    bos.textContent = "Bu filtreyle hareket bulunamadı.";
    liste.append(bos);
    return;
  }

  liste.append(
    hareketTablosuCiz(veri.hareketler, {
      baslik: "Hareket defteri",
      kanitAcildi: async (uuid, tetikleyen) => {
        const detay = await getir(UCLAR.hareket(uuid));
        kanitPaneliniAc(detay, tetikleyen);
      },
    }),
  );
  duyur(`${veri.hareketler.length} hareket yüklendi.`);
  ozetiCiz(ozet, liste);

  if (veri.next_cursor) {
    const dugme = document.createElement("button");
    dugme.type = "button";
    dugme.className = "dugme sonraki-sayfa";
    dugme.textContent = "Sonraki sayfa";
    dugme.addEventListener("click", async () => {
      durum.imlec = veri.next_cursor;
      await sayfaYukle(liste, durum, false, ozet);
    });
    liste.append(dugme);
  }
}
