/**
 * Tema tercihi.
 *
 * Sistem tercihi tek secenek DEGILDIR: bir kullanici telefonu koyu
 * temada tutup bu paneli acik gormek isteyebilir. Secim uc durumludur
 * ve "sistem" varsayilandir; `prefers-color-scheme` ancak kullanici
 * acikca bir sey secmediyse gecerlidir.
 *
 * Tercih `localStorage`'a yazilir ve okuma/yazma HER ZAMAN korumali
 * yapilir: gizli sekmede ya da site verileri kapaliyken erisim
 * hata firlatir ve bu, arayuzun tamamini dusurmemelidir.
 */

const ANAHTAR = "akilli-kasa-v2-tema";
const GECERLI = ["sistem", "light", "dark"];

export function temayiBagla() {
  const secici = document.querySelector(".tema-secici");
  if (!secici) {
    return;
  }
  const dugmeler = [...secici.querySelectorAll(".tema-dugmesi")];
  uygula(oku(), dugmeler);
  for (const dugme of dugmeler) {
    dugme.addEventListener("click", () => {
      const tercih = dugme.dataset.tema;
      yaz(tercih);
      uygula(tercih, dugmeler);
    });
  }
}

function uygula(tercih, dugmeler) {
  const kok = document.documentElement;
  if (tercih === "light" || tercih === "dark") {
    kok.setAttribute("data-theme", tercih);
  } else {
    kok.removeAttribute("data-theme");
  }
  for (const dugme of dugmeler) {
    dugme.setAttribute("aria-pressed", String(dugme.dataset.tema === tercih));
  }
}

function oku() {
  try {
    const deger = localStorage.getItem(ANAHTAR);
    return GECERLI.includes(deger) ? deger : "sistem";
  } catch {
    return "sistem";
  }
}

function yaz(tercih) {
  try {
    localStorage.setItem(ANAHTAR, tercih);
  } catch {
    // Tercih kalici olmadi; arayuz calismaya devam eder.
  }
}
