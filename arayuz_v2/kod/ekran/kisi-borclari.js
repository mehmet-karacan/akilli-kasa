/**
 * Kisi borclari ekrani.
 *
 * Kapinin arkasinda kart hamilinden farkli bir sey var: BASKA BIR
 * INSANIN kimligi ve borcun YONU. "Kim kime borclu" yanlis kurulursa
 * iki kisinin mali gecmisi ters cevrilir; bu yuzden taraflar ad
 * benzerligiyle otomatik kurulmaz (dogrulama V-B2) ve ekran karari
 * kullaniciya birakir.
 *
 * Yon ekranda OK ISARETIYLE degil, "alacakli" ve "borclu" sozcukleriyle
 * tasinir: bir okun hangi yone baktigi kullaniciya gore degisebilir,
 * sozcuk degismez.
 */

import { getir, gonder } from "../api/istemci.js";
import { UCLAR } from "../api/uclar.js";
import { rozetOlustur } from "../bilesen/kalite-rozeti.js";
import { oranBicimle, paraBicimle, tarihBicimle } from "../yardimci/bicimleme.js";
import { duyur } from "../yardimci/erisilebilirlik.js";

export async function kisiBorclariCiz(kap) {
  const [borclar, adayVerisi] = await Promise.all([
    getir(UCLAR.kisiBorclari()),
    getir(UCLAR.kisiBorcuAdaylari()),
  ]);
  kap.textContent = "";

  const baslik = document.createElement("h2");
  baslik.textContent = "Kisi Borclari";
  kap.append(baslik);

  const not = document.createElement("p");
  not.className = "kapsam-notu";
  not.textContent = adayVerisi.kapi_notu;
  kap.append(not);

  kap.append(borcBolumu(borclar), adayBolumu(adayVerisi, bilinenKisiler(borclar), kap));
}

/** Kurulmus iliskilerde gecen kisiler; yeni kayit acmadan secilebilsinler. */
function bilinenKisiler(borclar) {
  const kisiler = new Map();
  for (const borc of borclar) {
    kisiler.set(borc.alacakli.uuid, borc.alacakli.gorunen_ad);
    kisiler.set(borc.borclu.uuid, borc.borclu.gorunen_ad);
  }
  return [...kisiler.entries()]
    .map(([uuid, gorunen_ad]) => ({ uuid, gorunen_ad }))
    .sort((a, b) => a.gorunen_ad.localeCompare(b.gorunen_ad, "tr"));
}

function borcBolumu(borclar) {
  const bolum = document.createElement("section");
  const baslik = document.createElement("h3");
  baslik.textContent = "Kurulmus borclar";
  bolum.append(baslik);

  if (borclar.length === 0) {
    const bos = document.createElement("p");
    bos.className = "bos-durum";
    bos.textContent = "Taraflari atanmis borc yok; asagidaki kanit kullanici kararini bekliyor.";
    bolum.append(bos);
    return bolum;
  }
  for (const borc of borclar) {
    bolum.append(borcKarti(borc));
  }
  return bolum;
}

function borcKarti(borc) {
  const kart = document.createElement("section");
  kart.className = "kart";

  const baslik = document.createElement("h4");
  baslik.textContent = `${borc.alacakli.gorunen_ad} alacakli — ${borc.borclu.gorunen_ad} borclu`;
  baslik.append(" ", rozetOlustur(borc.durum.replace(/_/g, " "), "bilgi"));
  kart.append(baslik);

  const toplam = document.createElement("p");
  toplam.className = "buyuk-deger";
  toplam.textContent = paraBicimle(borc.toplam_asil_miktar, borc.deger_birimi);
  kart.append(toplam);

  const liste = document.createElement("ul");
  liste.append(
    madde(`TRY karsiligi: ${paraBicimle(borc.toplam_try)}`),
    madde(`Baslangic: ${tarihBicimle(borc.baslangic_tarihi)}`),
    madde(`Olay sayisi: ${borc.kullandirimlar.length}`),
  );
  if (borc.aciklama) {
    liste.append(madde(`Aciklama: ${borc.aciklama}`));
  }
  kart.append(liste);

  if (borc.deger_birimi !== "TRY") {
    const not = document.createElement("p");
    not.className = "kapsam-notu";
    not.textContent =
      "TRY karsiligi her olayin KENDI TARIHINDEKI kuruyla toplanmistir; " +
      "borcun bugunku TRY karsiligi degildir.";
    kart.append(not);
  }

  kart.append(kullandirimTablosu(borc));
  return kart;
}

function kullandirimTablosu(borc) {
  const kabi = document.createElement("div");
  kabi.className = "tablo-kabi";
  const tablo = document.createElement("table");
  tablo.className = "hareket-tablosu";

  const yazi = document.createElement("caption");
  yazi.textContent = `${borc.borclu.gorunen_ad} borc olaylari`;
  tablo.append(yazi);

  const ust = document.createElement("thead");
  const baslikSatiri = document.createElement("tr");
  for (const ad of ["Tarih", "Miktar", "Kur", "TRY karsiligi", "Aciklama"]) {
    const hucre = document.createElement("th");
    hucre.scope = "col";
    hucre.textContent = ad;
    baslikSatiri.append(hucre);
  }
  ust.append(baslikSatiri);
  tablo.append(ust);

  const govde = document.createElement("tbody");
  for (const kullandirim of borc.kullandirimlar) {
    govde.append(kullandirimSatiri(kullandirim, borc.deger_birimi));
  }
  tablo.append(govde);
  kabi.append(tablo);
  return kabi;
}

function kullandirimSatiri(kullandirim, birim) {
  const tr = document.createElement("tr");
  tr.append(hucre("Tarih", tarihBicimle(kullandirim.olay_tarihi)));
  const miktar = hucre("Miktar", paraBicimle(kullandirim.asil_miktar, birim));
  miktar.className = "sayi";
  tr.append(miktar);
  const kur = hucre("Kur", oranBicimle(kullandirim.kur));
  kur.className = "sayi";
  tr.append(kur);
  const karsilik = hucre("TRY karsiligi", paraBicimle(kullandirim.try_karsiligi));
  karsilik.className = "sayi";
  tr.append(karsilik);
  tr.append(hucre("Aciklama", kullandirim.aciklama || "—"));
  return tr;
}

function adayBolumu(veri, kisiler, kap) {
  const bolum = document.createElement("section");
  const baslik = document.createElement("h3");
  baslik.textContent = "Atanmayi bekleyen kanit";
  bolum.append(baslik);

  if (veri.adaylar.length === 0) {
    const bos = document.createElement("p");
    bos.className = "bos-durum";
    bos.textContent = "Kanitta kisi borcu bulunamadi.";
    bolum.append(bos);
    return bolum;
  }

  const ozet = document.createElement("p");
  ozet.textContent = `${veri.adaylar.length} kanit • ${veri.atanmamis_borc} taraflarini bekliyor.`;
  bolum.append(ozet);

  veri.adaylar.forEach((aday, sira) => {
    bolum.append(adayKarti(aday, sira, kisiler, kap));
  });
  return bolum;
}

function adayKarti(aday, sira, kisiler, kap) {
  const kart = document.createElement("section");
  kart.className = "kart";

  const baslik = document.createElement("h4");
  baslik.textContent = aday.kaynak_gorunen_ad;
  if (aday.atanmis_mi) {
    baslik.append(" ", rozetOlustur("Atanmis", "bilgi"));
  } else {
    baslik.append(" ", rozetOlustur("Taraflari bekliyor", "uyari"));
  }
  kart.append(baslik);

  const donem = document.createElement("p");
  donem.textContent =
    `${aday.olay_sayisi} olay • ` +
    `${tarihBicimle(aday.ilk_olay)} – ${tarihBicimle(aday.son_olay)}`;
  kart.append(donem);

  const liste = document.createElement("ul");
  liste.append(
    madde(`Toplam: ${paraBicimle(aday.toplam_asil_miktar, aday.doviz_birimi)}`),
    madde(`TRY karsiligi: ${paraBicimle(aday.toplam_try)}`),
  );
  kart.append(liste);

  if (!aday.atanmis_mi) {
    kart.append(atamaFormu(aday, sira, kisiler, kap));
  }
  return kart;
}

function atamaFormu(aday, sira, kisiler, kap) {
  const form = document.createElement("form");
  const onek = `borc-${sira}`;

  const uyari = document.createElement("p");
  uyari.className = "kapsam-notu";
  uyari.textContent =
    "Kisi zaten listede varsa SECIN; ayni insan icin ikinci bir kayit acmak " +
    "onun mali gecmisini ikiye boler.";
  form.append(uyari);

  const alacakli = tarafAlani(form, `${onek}-alacakli`, "Alacakli — parayi VEREN taraf", kisiler);
  const borclu = tarafAlani(form, `${onek}-borclu`, "Borclu — parayi ALAN taraf", kisiler);

  const birim = document.createElement("p");
  birim.textContent = `Deger birimi: ${aday.doviz_birimi} (kanittan)`;
  form.append(birim);

  const aciklama = alanOlustur(form, `${onek}-aciklama`, "Aciklama (istege bagli)", false);

  const dugme = document.createElement("button");
  dugme.type = "submit";
  dugme.className = "dugme";
  dugme.textContent = "Taraflari ata";
  form.append(dugme);

  form.addEventListener("submit", async (olay) => {
    olay.preventDefault();
    dugme.disabled = true;
    try {
      await gonder(UCLAR.borcAta(), {
        kaynak_gorunen_ad: aday.kaynak_gorunen_ad,
        deger_birimi: aday.doviz_birimi,
        aciklama: aciklama.value || null,
        ...alacakli.deger("alacakli"),
        ...borclu.deger("borclu"),
      });
      duyur(`${aday.kaynak_gorunen_ad} borcunun taraflari atandi.`);
      await kisiBorclariCiz(kap);
    } catch (hata) {
      dugme.disabled = false;
      const kutu = document.createElement("p");
      kutu.className = "kapsam-notu";
      kutu.textContent = `${hata.kod}: ${hata.message}`;
      form.append(kutu);
      duyur(kutu.textContent);
    }
  });
  return form;
}

/**
 * Borcun bir tarafi: ya bilinen bir kisi secilir ya da yeni kisi acilir.
 *
 * Yeni kisi alanlari yalniz "Yeni kisi" secildiginde ZORUNLUDUR; aksi
 * halde mevcut bir kisi secildiginde form bos ad yuzunden gonderilemez.
 */
function tarafAlani(form, onek, etiketMetni, kisiler) {
  const kutu = document.createElement("fieldset");
  const yazi = document.createElement("legend");
  yazi.textContent = etiketMetni;
  kutu.append(yazi);

  const secimEtiketi = document.createElement("label");
  secimEtiketi.htmlFor = `${onek}-kisi`;
  secimEtiketi.textContent = "Kisi";
  const secim = document.createElement("select");
  secim.id = `${onek}-kisi`;
  const yeniSecenek = document.createElement("option");
  yeniSecenek.value = "";
  yeniSecenek.textContent = "Yeni kisi";
  secim.append(yeniSecenek);
  for (const kisi of kisiler) {
    const secenek = document.createElement("option");
    secenek.value = kisi.uuid;
    secenek.textContent = kisi.gorunen_ad;
    secim.append(secenek);
  }
  kutu.append(secimEtiketi, secim);

  const yeniAlanlar = document.createElement("div");
  const ad = alanOlustur(yeniAlanlar, `${onek}-ad`, "Ad");
  const soyad = alanOlustur(yeniAlanlar, `${onek}-soyad`, "Soyad");
  kutu.append(yeniAlanlar);

  secim.addEventListener("change", () => {
    const yeniKisi = secim.value === "";
    yeniAlanlar.hidden = !yeniKisi;
    ad.required = yeniKisi;
    soyad.required = yeniKisi;
  });

  form.append(kutu);
  return {
    deger(anahtarOneki) {
      if (secim.value) {
        return { [`${anahtarOneki}_kisi_uuid`]: secim.value };
      }
      return {
        [`${anahtarOneki}_ad`]: ad.value,
        [`${anahtarOneki}_soyad`]: soyad.value,
      };
    },
  };
}

/** E-08: Butun form alanlarinin <label> bagi vardir. */
function alanOlustur(kapsayici, kimlik, etiketMetni, zorunlu = true) {
  const etiket = document.createElement("label");
  etiket.htmlFor = kimlik;
  etiket.textContent = etiketMetni;
  const alan = document.createElement("input");
  alan.id = kimlik;
  alan.type = "text";
  alan.required = zorunlu;
  kapsayici.append(etiket, alan);
  return alan;
}

function madde(metin) {
  const oge = document.createElement("li");
  oge.textContent = metin;
  return oge;
}

function hucre(baslik, metin) {
  const td = document.createElement("td");
  td.dataset.baslik = baslik;
  td.textContent = metin;
  return td;
}
