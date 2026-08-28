/**
 * /api/v2 uc tanimlari.
 *
 * Uc yollari TEK YERDE durur; bir ekran kendi URL'sini elle kurarsa
 * sozlesme degistiginde hangi ekranlarin kirildigi bilinemez.
 */

export const TABAN = "/api/v2";

export const UCLAR = {
  dashboard: (sorgu) => yolKur("/dashboard", sorgu),
  aylikAkis: (sorgu) => yolKur("/aylik-akis", sorgu),
  urunDagilimi: (sorgu) => yolKur("/urun-dagilimi", sorgu),
  hareketler: (sorgu) => yolKur("/hareketler", sorgu),
  hareket: (uuid) => `${TABAN}/hareketler/${encodeURIComponent(uuid)}`,
  urunler: () => `${TABAN}/finansal-urunler`,
  urun: (uuid) => `${TABAN}/finansal-urunler/${encodeURIComponent(uuid)}`,
  kredi: (uuid) => `${TABAN}/krediler/${encodeURIComponent(uuid)}`,
  kaynak: (uuid) => `${TABAN}/kaynaklar/${encodeURIComponent(uuid)}`,
  importlar: (sorgu) => yolKur("/importlar", sorgu),
  yaklasanOdemeler: (sorgu) => yolKur("/yaklasan-odemeler", sorgu),
  takvim: (sorgu) => yolKur("/takvim", sorgu),
  mutabakatAdaylari: (sorgu) => yolKur("/mutabakat-adaylari", sorgu),
  adayKarari: (uuid) => `${TABAN}/mutabakat-adaylari/${encodeURIComponent(uuid)}/karar`,
  kartAdaylari: () => `${TABAN}/kart-adaylari`,
  kartAta: (uuid) => `${TABAN}/kart-hesaplari/${encodeURIComponent(uuid)}/kartlar`,
  kartlar: () => `${TABAN}/kartlar`,
  kartHareketleri: (uuid, sorgu) =>
    yolKur(`/kartlar/${encodeURIComponent(uuid)}/hareketler`, sorgu),
  kartHesabiHareketleri: (uuid, sorgu) =>
    yolKur(`/kart-hesaplari/${encodeURIComponent(uuid)}/hareketler`, sorgu),
  bordrolar: (sorgu) => yolKur("/bordrolar", sorgu),
  bordro: (uuid) => `${TABAN}/bordrolar/${encodeURIComponent(uuid)}`,
  yukumluluklar: (sorgu) => yolKur("/yukumluluklar", sorgu),
  kisiBorclari: () => `${TABAN}/kisi-borclari`,
  kisiBorcu: (uuid) => `${TABAN}/kisi-borclari/${encodeURIComponent(uuid)}`,
  kisiBorcuAdaylari: () => `${TABAN}/kisi-borcu-adaylari`,
  borcAta: () => `${TABAN}/kisi-borclari`,
};

function yolKur(yol, sorgu) {
  const parametreler = new URLSearchParams();
  for (const [anahtar, deger] of Object.entries(sorgu || {})) {
    if (deger !== undefined && deger !== null && deger !== "") {
      parametreler.set(anahtar, String(deger));
    }
  }
  const kuyruk = parametreler.toString();
  return kuyruk ? `${TABAN}${yol}?${kuyruk}` : `${TABAN}${yol}`;
}
