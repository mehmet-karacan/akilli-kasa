/**
 * Kanit paneli.
 *
 * Mimarinin temel iddiasi "her finansal sonuc bir kaynaga baglidir"
 * ise, bu panel o iddianin kullaniciya gorunen yuzudur. Hangi belgeden,
 * hangi sayfadan, hangi ham satirdan ve HANGI PARSER SURUMUNDEN
 * geldigini gosterir; surum, ayni belgenin farkli okumalar uretebildigi
 * durumlarda tek ayirt edicidir.
 */

import { modaliAc } from "../yardimci/erisilebilirlik.js";

export function kanitPaneliniAc(detay, tetikleyen) {
  const modal = document.getElementById("kanit-modali");
  const govde = document.getElementById("kanit-govde");
  govde.textContent = "";

  if (!detay.kanitlar || detay.kanitlar.length === 0) {
    const bos = document.createElement("p");
    bos.className = "bos-durum";
    bos.textContent = "Bu hareket için kanıt kaydı bulunamadı.";
    govde.append(bos);
  }

  for (const kanit of detay.kanitlar || []) {
    govde.append(kanitBlogu(kanit));
  }

  modaliAc(modal, tetikleyen);
}

function kanitBlogu(kanit) {
  const blok = document.createElement("section");
  blok.className = "kart";

  const baslik = document.createElement("h3");
  baslik.textContent = kanit.kayit_turu || kanit.kanit_turu;
  blok.append(baslik);

  const liste = document.createElement("dl");
  ekle(liste, "Parser", `${kanit.isleyici_adi || "-"} v${kanit.isleyici_surumu || "-"}`);
  ekle(liste, "Sayfa", kanit.sayfa_no === null ? "-" : String(kanit.sayfa_no));
  blok.append(liste);

  if (kanit.ham_metin) {
    const ham = document.createElement("p");
    ham.className = "ham-metin";
    ham.textContent = kanit.ham_metin;
    blok.append(ham);
  }
  return blok;
}

function ekle(liste, etiket, deger) {
  const dt = document.createElement("dt");
  dt.textContent = etiket;
  const dd = document.createElement("dd");
  dd.textContent = deger;
  liste.append(dt, dd);
}
