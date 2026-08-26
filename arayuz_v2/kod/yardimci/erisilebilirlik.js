/**
 * Odak yonetimi ve ekran okuyucu duyurulari.
 *
 * E-03: Modal acildiginda odak tuzagi kurulur, Esc ile kapanir ve
 * kapaninca odak TETIKLEYEN ogeye doner. Odak geri donmezse klavye
 * kullanicisi sayfanin basina firlar ve yerini kaybeder.
 */

const ODAKLANABILIR =
  'a[href], button:not([disabled]), input, select, textarea, [tabindex]:not([tabindex="-1"])';

/** E-07: Dinamik guncellemeyi ekran okuyucuya duyur. */
export function duyur(mesaj) {
  const alan = document.getElementById("duyuru");
  if (alan) {
    alan.textContent = mesaj;
  }
}

/** Modali ac, odagi tuzakla ve kapaninca geri ver. */
export function modaliAc(modal, tetikleyen) {
  modal.showModal();
  const odaklanabilirler = modal.querySelectorAll(ODAKLANABILIR);
  if (odaklanabilirler.length > 0) {
    odaklanabilirler[0].focus();
  }

  function tuzak(olay) {
    if (olay.key !== "Tab" || odaklanabilirler.length === 0) {
      return;
    }
    const ilk = odaklanabilirler[0];
    const son = odaklanabilirler[odaklanabilirler.length - 1];
    if (olay.shiftKey && document.activeElement === ilk) {
      olay.preventDefault();
      son.focus();
    } else if (!olay.shiftKey && document.activeElement === son) {
      olay.preventDefault();
      ilk.focus();
    }
  }

  modal.addEventListener("keydown", tuzak);
  modal.addEventListener(
    "close",
    () => {
      modal.removeEventListener("keydown", tuzak);
      if (tetikleyen && typeof tetikleyen.focus === "function") {
        tetikleyen.focus();
      }
    },
    { once: true },
  );
}

/** Ana icerige odagi tasi (ekran degisiminde). */
export function anaIcerigeOdaklan() {
  const ana = document.getElementById("ana");
  if (ana) {
    ana.focus();
  }
}
