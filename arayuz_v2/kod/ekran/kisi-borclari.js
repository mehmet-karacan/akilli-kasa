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
import { oranBicimle, paraBicimle, paraTopla, tarihBicimle } from "../yardimci/bicimleme.js";
import { duyur } from "../yardimci/erisilebilirlik.js";
import {
  degerSatiri,
  girisBlogu,
  kartListesi,
  olcuIzgarasi,
  olcuKarti,
  paraOlcusu,
  veriKarti,
} from "../bilesen/olcu.js";

export async function kisiBorclariCiz(kap) {
  const [borclar, adayVerisi] = await Promise.all([
    getir(UCLAR.kisiBorclari()),
    getir(UCLAR.kisiBorcuAdaylari()),
  ]);
  kap.textContent = "";

  kap.append(girisBlogu("KAPI", "Kişi Borçları", adayVerisi.kapi_notu));
  kap.append(olculer(borclar, adayVerisi));
  kap.append(borcBolumu(borclar), adayBolumu(adayVerisi, bilinenKisiler(borclar), kap));
}

/**
 * Ekranin olculeri.
 *
 * TRY toplami YALNIZ kurulmus borclardan gelir; taraflari atanmamis
 * kanit bir borc DEGILDIR ve toplama girmemelidir.
 */
function olculer(borclar, adayVerisi) {
  const tryToplam = paraTopla(borclar.map((borc) => borc.toplam_try));
  const olayToplam = borclar.reduce((birikim, borc) => birikim + borc.kullandirimlar.length, 0);
  return olcuIzgarasi([
    olcuKarti("Kurulmuş borç", String(borclar.length), "transfer", null),
    olcuKarti("Bekleyen kanıt", String(adayVerisi.atanmamis_borc), "search", "olumsuz"),
    olcuKarti("Borç olayı", String(olayToplam), "count", null),
    paraOlcusu(
      "Kurulmuş borçların TRY karşılığı",
      borclar.length === 0 ? null : tryToplam,
      "TRY",
      "finance",
      null,
    ),
  ]);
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
  baslik.textContent = "Kurulmuş borçlar";
  bolum.append(baslik);

  if (borclar.length === 0) {
    const bos = document.createElement("p");
    bos.className = "bos-durum";
    bos.textContent = "Tarafları atanmış borç yok; aşağıdaki kanıt kullanıcı kararını bekliyor.";
    bolum.append(bos);
    return bolum;
  }
  const liste = kartListesi();
  for (const borc of borclar) {
    liste.append(borcKarti(borc));
  }
  bolum.append(liste);
  return bolum;
}

function borcKarti(borc) {
  const kart = veriKarti({
    baslik: `${borc.alacakli.gorunen_ad} alacaklı — ${borc.borclu.gorunen_ad} borçlu`,
    altBaslik: borc.durum.replace(/_/g, " "),
    ikon: "transfer",
    vurguEtiketi: "Toplam",
    vurguDegeri: paraBicimle(borc.toplam_asil_miktar, borc.deger_birimi),
    vurguTonu: null,
  });

  kart.append(
    degerSatiri("TRY karşılığı", paraBicimle(borc.toplam_try)),
    degerSatiri("Başlangıç", tarihBicimle(borc.baslangic_tarihi)),
    degerSatiri("Olay sayısı", String(borc.kullandirimlar.length)),
  );
  if (borc.aciklama) {
    kart.append(degerSatiri("Açıklama", borc.aciklama));
  }

  if (borc.deger_birimi !== "TRY") {
    const not = document.createElement("p");
    not.className = "kapsam-notu";
    not.textContent =
      "TRY karşılığı her olayın KENDİ TARİHİNDEKİ kuruyla toplanmıştır; " +
      "borcun bugünkü TRY karşılığı değildir.";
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
  yazi.textContent = `${borc.borclu.gorunen_ad} borç olayları`;
  tablo.append(yazi);

  const ust = document.createElement("thead");
  const baslikSatiri = document.createElement("tr");
  for (const ad of ["Tarih", "Miktar", "Kur", "TRY karşılığı", "Açıklama"]) {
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
  const karsilik = hucre("TRY karşılığı", paraBicimle(kullandirim.try_karsiligi));
  karsilik.className = "sayi";
  tr.append(karsilik);
  tr.append(hucre("Açıklama", kullandirim.aciklama || "—"));
  return tr;
}

function adayBolumu(veri, kisiler, kap) {
  const bolum = document.createElement("section");
  const baslik = document.createElement("h3");
  baslik.textContent = "Atanmayı bekleyen kanıt";
  bolum.append(baslik);

  if (veri.adaylar.length === 0) {
    const bos = document.createElement("p");
    bos.className = "bos-durum";
    bos.textContent = "Kanıtta kişi borcu bulunamadı.";
    bolum.append(bos);
    return bolum;
  }

  const liste = kartListesi();
  veri.adaylar.forEach((aday, sira) => {
    liste.append(adayKarti(aday, sira, kisiler, kap));
  });
  bolum.append(liste);
  return bolum;
}

function adayKarti(aday, sira, kisiler, kap) {
  const kart = veriKarti({
    baslik: aday.kaynak_gorunen_ad,
    altBaslik:
      `${aday.olay_sayisi} olay • ` +
      `${tarihBicimle(aday.ilk_olay)} – ${tarihBicimle(aday.son_olay)}`,
    ikon: "search",
    vurguEtiketi: "Toplam",
    vurguDegeri: paraBicimle(aday.toplam_asil_miktar, aday.doviz_birimi),
    vurguTonu: null,
  });

  const durum = degerSatiri("Durum", "");
  durum.lastChild.append(
    rozetOlustur(
      aday.atanmis_mi ? "Atanmış" : "Tarafları bekliyor",
      aday.atanmis_mi ? "bilgi" : "uyari",
    ),
  );
  kart.append(durum, degerSatiri("TRY karşılığı", paraBicimle(aday.toplam_try)));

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
    "Kişi zaten listede varsa SEÇİN; aynı insan için ikinci bir kayıt açmak " +
    "onun mali geçmişini ikiye böler.";
  form.append(uyari);

  const alacakli = tarafAlani(form, `${onek}-alacakli`, "Alacaklı — parayı VEREN taraf", kisiler);
  const borclu = tarafAlani(form, `${onek}-borclu`, "Borçlu — parayı ALAN taraf", kisiler);

  const birim = document.createElement("p");
  birim.textContent = `Değer birimi: ${aday.doviz_birimi} (kanıttan)`;
  form.append(birim);

  const aciklama = alanOlustur(form, `${onek}-aciklama`, "Açıklama (isteğe bağlı)", false);

  const dugme = document.createElement("button");
  dugme.type = "submit";
  dugme.className = "dugme";
  dugme.textContent = "Tarafları ata";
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
      duyur(`${aday.kaynak_gorunen_ad} borcunun tarafları atandı.`);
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
 * Yeni kisi alanlari yalniz "Yeni kişi" secildiginde ZORUNLUDUR; aksi
 * halde mevcut bir kisi secildiginde form bos ad yuzunden gonderilemez.
 */
function tarafAlani(form, onek, etiketMetni, kisiler) {
  const kutu = document.createElement("fieldset");
  const yazi = document.createElement("legend");
  yazi.textContent = etiketMetni;
  kutu.append(yazi);

  const secimEtiketi = document.createElement("label");
  secimEtiketi.htmlFor = `${onek}-kisi`;
  secimEtiketi.textContent = "Kişi";
  const secim = document.createElement("select");
  secim.id = `${onek}-kisi`;
  const yeniSecenek = document.createElement("option");
  yeniSecenek.value = "";
  yeniSecenek.textContent = "Yeni kişi";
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

function hucre(baslik, metin) {
  const td = document.createElement("td");
  td.dataset.baslik = baslik;
  td.textContent = metin;
  return td;
}
