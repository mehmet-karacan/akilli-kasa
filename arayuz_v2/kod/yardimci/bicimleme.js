/**
 * Bicimleme yardimcilari.
 *
 * Kural F-06: Para bicimleme TEK YERDE yapilir. Dagitilirsa bir ekran
 * kurus gosterir digeri yuvarlar ve ayni sayi iki farkli yerde iki
 * farkli deger gibi gorunur.
 *
 * API para degerlerini STRING doner (kural A-04). Burada da `Number`'a
 * cevrilip geri bicimlenmez: cift duyarlikli kayan nokta, kurus
 * hesabini sessizce bozar. Bicimleme metin uzerinde yapilir.
 */

const BINLIK_AYIRACI = ".";
const ONDALIK_AYIRACI = ",";

/**
 * Para biriminin EKRANDA gorunen adi.
 *
 * Kod ile ad ayni sey degildir: ISO kodu TRY'dir ama para birimi
 * TL diye anilir ve ekranda oyle yazilmalidir. Diger birimler kendi
 * kodlariyla gosterilir.
 */
export function birimAdi(kod) {
  return kod === "TRY" ? "TL" : String(kod || "");
}

/** Para stringini Turkce bicimde goster. Girdi ORNEK: "1234.56". */
export function paraBicimle(deger, paraBirimi = "TRY") {
  if (deger === null || deger === undefined || deger === "") {
    return "-";
  }
  const metin = String(deger);
  const eksi = metin.startsWith("-");
  const mutlak = eksi ? metin.slice(1) : metin;
  const [tam, ondalik = "00"] = mutlak.split(".");
  const gruplu = tam.replace(/\B(?=(\d{3})+(?!\d))/g, BINLIK_AYIRACI);
  const isaret = eksi ? "-" : "";
  const simge = ` ${birimAdi(paraBirimi)}`;
  return `${isaret}${gruplu}${ONDALIK_AYIRACI}${ondalik}${simge}`;
}

/**
 * Oran/kur stringini Turkce ondalik ayiraciyla goster.
 *
 * Para DEGILDIR: birim eklenmez ve basamak SAYISI KISALTILMAZ. Bir kur
 * yuvarlanirsa "doviz x kur = TRY" kimligi ekranda saglanmiyor gibi
 * gorunur; oysa saglanan kimlik belgedeki tam kurla kurulmustur.
 */
export function oranBicimle(deger) {
  if (deger === null || deger === undefined || deger === "") {
    return "-";
  }
  return String(deger).replace(".", ONDALIK_AYIRACI);
}

/**
 * Para stringlerini KURUS TAMSAYISI uzerinden topla.
 *
 * Toplama arayuzde kacinilmaz oldugunda bile `Number`'a cevrilmez:
 * cift duyarlikli kayan nokta, yeterince kalem toplandiginda kurus
 * hesabini sessizce bozar. Sonuc yine string doner ve `paraBicimle`
 * ile gosterilir.
 */
export function paraTopla(degerler) {
  let kurus = 0n;
  for (const deger of degerler) {
    if (deger === null || deger === undefined || deger === "") {
      continue;
    }
    kurus += _kurusaCevir(String(deger));
  }
  const eksi = kurus < 0n;
  const mutlak = eksi ? -kurus : kurus;
  const kalan = String(mutlak % 100n).padStart(2, "0");
  return `${eksi ? "-" : ""}${mutlak / 100n}.${kalan}`;
}

function _kurusaCevir(metin) {
  const eksi = metin.startsWith("-");
  const mutlak = eksi ? metin.slice(1) : metin;
  const [tam, ondalik = ""] = mutlak.split(".");
  const iki = `${ondalik}00`.slice(0, 2);
  const deger = BigInt(tam || "0") * 100n + BigInt(iki);
  return eksi ? -deger : deger;
}

/** ISO tarihi gg.aa.yyyy olarak goster. */
export function tarihBicimle(iso) {
  if (!iso) {
    return "-";
  }
  const [yil, ay, gun] = String(iso).slice(0, 10).split("-");
  return `${gun}.${ay}.${yil}`;
}

/**
 * ISO zamani goster. Saat bilinmiyorsa UYDURULMAZ.
 *
 * API saati bilmediginde `olay_zamani` null doner (kural A-05); burada
 * "00:00" gostermek, bilinmeyen bir saati bilinir gibi sunmaktir.
 */
export function zamanBicimle(iso) {
  if (!iso) {
    return "";
  }
  const zaman = new Date(iso);
  if (Number.isNaN(zaman.getTime())) {
    return "";
  }
  const saat = String(zaman.getHours()).padStart(2, "0");
  const dakika = String(zaman.getMinutes()).padStart(2, "0");
  return `${saat}:${dakika}`;
}

/** Yon isaretini metne cevir. Anlam yalniz renkle tasinmaz (E-05). */
export function yonMetni(yon) {
  return yon === "+" ? "Giriş" : "Çıkış";
}
