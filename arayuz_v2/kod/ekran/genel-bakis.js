/**
 * Genel bakis ekrani.
 *
 * Bu ekranin en onemli ozelligi HESAPLANAMAYANI GOSTERMESIDIR. API bir
 * degeri hesaplayamadiginda `null` doner ve gerekcesini `kapsam`
 * blogunda yazar; ekran o gerekceyi gizlemez. Bos bir kutu gostermek,
 * sifir gostermekten cok daha durusttur.
 */

import { getir } from "../api/istemci.js";
import { UCLAR } from "../api/uclar.js";
import { paraBicimle, tarihBicimle } from "../yardimci/bicimleme.js";
import { tazelikCubuguCiz } from "../bilesen/tazelik-cubugu.js";
import { degerSatiri, girisBlogu, olcuIzgarasi, paraOlcusu } from "../bilesen/olcu.js";
import { donemAraligi } from "../durum/magaza.js";
import { hareketTablosuCiz } from "../bilesen/hareket-tablosu.js";
import { kanitPaneliniAc } from "../bilesen/kanit-paneli.js";
import { akisGrafigiCiz } from "../bilesen/akis-grafigi.js";

export async function genelBakisCiz(kap) {
  const aralik = donemAraligi();
  const veri = await getir(
    UCLAR.dashboard({ donem_baslangici: aralik.baslangic, donem_bitisi: aralik.bitis }),
  );
  tazelikCubuguCiz(veri.veri_tazeligi);

  kap.textContent = "";
  const bas = tarihBicimle(veri.donem.baslangic);
  const bit = tarihBicimle(veri.donem.bitis);
  kap.append(
    girisBlogu(
      "PANO",
      "Genel Bakış",
      `${bas} – ${bit} dönemi. Hesaplanamayan değerler gerekçesiyle ` +
        "birlikte gösterilir; boş bırakılmaz.",
    ),
  );

  const varlik = veri.varlik_ozeti;
  const donem = veri.donem_ozeti;
  kap.append(
    olcuIzgarasi([
      paraOlcusu("Toplam Varlık", varlik.toplam_varlik, varlik.para_birimi, "bank", null),
      paraOlcusu("Toplam Borç", varlik.toplam_borc, varlik.para_birimi, "card", "olumsuz"),
      paraOlcusu("Net Varlık", varlik.net_varlik, varlik.para_birimi, "finance", null),
      paraOlcusu("Dönem Geliri", donem.donem_geliri, donem.para_birimi, "income", "olumlu"),
      paraOlcusu("Dönem Gideri", donem.donem_gideri, donem.para_birimi, "expense", "olumsuz"),
    ]),
  );

  kap.append(await icgoruIzgarasi(veri, aralik));
  kap.append(await sonHareketler(aralik));

  if (donem.transfer_adayi_sayisi > 0) {
    kap.append(
      kapsamNotu(
        `Dönem gideri, mutabakatı onaylanmamış ${donem.transfer_adayi_sayisi} transfer ` +
          `adayını içeriyor (${paraBicimle(donem.transfer_adayi_tutari, donem.para_birimi)}). ` +
          "Kart borcu ödemesi bir gider değil transferdir; iki ayağı birleştirilene kadar " +
          "tek yönlü çıkış olarak görünür.",
      ),
    );
  }

  for (const not of veri.kapsam || []) {
    kap.append(kapsamNotu(`${not.alan}: ${not.neden}`));
  }
}



/**
 * Iki sutunlu icgoru izgarasi: solda son hareketler, sagda kapsam.
 *
 * V1'de bu alanda kategori dagilimi ve nakit akis grafigi vardi; ikisi
 * de V2 API'sinde KARSILIGI OLMAYAN veriye dayanir (kategori kirilimi
 * ve aylik seri ucu yok). Bos bir grafik cizmek yerine, var olan
 * kanittan cikan iki sey gosteriliyor.
 */
async function icgoruIzgarasi(veri, aralik) {
  const izgara = document.createElement("div");
  izgara.className = "icgoru-izgarasi";

  const sol = document.createElement("section");
  sol.className = "kart";
  const solBaslik = document.createElement("h3");
  solBaslik.textContent = "Aylık akış";
  sol.append(solBaslik);

  try {
    const akis = await getir(
      UCLAR.aylikAkis({ baslangic: aralik.baslangic, bitis: aralik.bitis }),
    );
    sol.append(akisGrafigiCiz(akis));
    const not = document.createElement("p");
    not.className = "kapsam-notu";
    not.textContent = akis.kapsam_notu;
    sol.append(not);
  } catch {
    const uyari = document.createElement("p");
    uyari.className = "bos-durum";
    uyari.textContent = "Aylık akış yüklenemedi; panonun geri kalanı geçerlidir.";
    sol.append(uyari);
  }

  const sag = document.createElement("section");
  sag.className = "kart";
  const sagBaslik = document.createElement("h3");
  sagBaslik.textContent = "Veri kapsamı";
  sag.append(sagBaslik);

  const tazelik = veri.veri_tazeligi || {};
  sag.append(
    degerSatiri("Son içe aktarma", tarihBicimle(tazelik.son_import_zamani)),
    degerSatiri("En eski kanıt", tarihBicimle(tazelik.en_eski_kanit_tarihi)),
    degerSatiri("En yeni kanıt", tarihBicimle(tazelik.en_yeni_kanit_tarihi)),
    degerSatiri("Açık mutabakat adayı", String(tazelik.acik_mutabakat_adayi ?? "—")),
    degerSatiri("Kartı belirsiz satır", String(tazelik.kart_belirsiz_satir ?? "—")),
  );

  izgara.append(sol, sag);
  return izgara;
}

/** Son hareketler: V1'de panonun altindaki liste paneli. */
async function sonHareketler(aralik) {
  const bolum = document.createElement("section");
  bolum.className = "kart";
  const baslik = document.createElement("h3");
  baslik.textContent = "Son hareketler";
  bolum.append(baslik);

  try {
    const veri = await getir(
      UCLAR.hareketler({ baslangic: aralik.baslangic, bitis: aralik.bitis, limit: 8 }),
    );
    if (veri.hareketler.length === 0) {
      const bos = document.createElement("p");
      bos.className = "bos-durum";
      bos.textContent = "Bu dönemde hareket yok.";
      bolum.append(bos);
      return bolum;
    }
    bolum.append(
      hareketTablosuCiz(veri.hareketler, {
        baslik: "Dönemin son hareketleri",
        kanitAcildi: async (uuid, tetikleyen) => {
          const detay = await getir(UCLAR.hareket(uuid));
          kanitPaneliniAc(detay, tetikleyen);
        },
      }),
    );
  } catch {
    const uyari = document.createElement("p");
    uyari.className = "bos-durum";
    uyari.textContent = "Hareketler yüklenemedi; panonun geri kalanı geçerlidir.";
    bolum.append(uyari);
  }
  return bolum;
}

function kapsamNotu(metin) {
  const not = document.createElement("p");
  not.className = "kapsam-notu";
  not.textContent = metin;
  return not;
}
