/**
 * Fetch sarmalayici ve hata sozlesmesi.
 *
 * Kural F-04: Bilesen dosyalari DOGRUDAN fetch YAPMAZ; hepsi buradan
 * gecer. Boylece hata sozlesmesi (kural A-10) tek yerde uygulanir ve
 * bir ekranin hatayi sessizce yutmasi mumkun olmaz.
 */

/** API hata sozlesmesine uyan hata. */
export class ApiHatasi extends Error {
  constructor(kod, mesaj, detay, durum) {
    super(mesaj);
    this.name = "ApiHatasi";
    this.kod = kod;
    this.detay = detay || {};
    this.durum = durum;
  }
}

/**
 * Veriyi getir.
 *
 * Hata govdesi sozlesmeye uymuyorsa BILINMEYEN_HATA uretilir; ham
 * govdeyi kullaniciya gostermek, sunucu ic detayini sizdirabilir.
 */
export async function getir(url) {
  let cevap;
  try {
    cevap = await fetch(url, { headers: { Accept: "application/json" } });
  } catch (hata) {
    throw new ApiHatasi("AG_HATASI", "Sunucuya ulaşılamadı.", {}, 0);
  }

  const govde = await cevapGovdesi(cevap);
  if (cevap.ok) {
    return govde;
  }
  const hata = govde && govde.hata;
  if (hata && hata.kod) {
    throw new ApiHatasi(hata.kod, hata.mesaj, hata.detay, cevap.status);
  }
  throw new ApiHatasi("BILINMEYEN_HATA", "Beklenmeyen bir hata oluştu.", {}, cevap.status);
}

/**
 * Veri gonder.
 *
 * Yazan uclar ayri bir fonksiyondan gecer; boylece arayuz kodunda
 * "burasi yaziyor" gorunur olur ve bir okuma ekranina yanlislikla
 * yazma eklenmesi gozden kacan bir ayrinti olmaz.
 */
export async function gonder(url, govde) {
  let cevap;
  try {
    cevap = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(govde),
    });
  } catch {
    throw new ApiHatasi("AG_HATASI", "Sunucuya ulaşılamadı.", {}, 0);
  }

  const cevapGovde = await cevapGovdesi(cevap);
  if (cevap.ok) {
    return cevapGovde;
  }
  const hata = cevapGovde && cevapGovde.hata;
  if (hata && hata.kod) {
    throw new ApiHatasi(hata.kod, hata.mesaj, hata.detay, cevap.status);
  }
  throw new ApiHatasi("BILINMEYEN_HATA", "Beklenmeyen bir hata oluştu.", {}, cevap.status);
}

async function cevapGovdesi(cevap) {
  try {
    return await cevap.json();
  } catch {
    return null;
  }
}
