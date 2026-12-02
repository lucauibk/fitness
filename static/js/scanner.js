/** Barcode- und QR-Scanner über die Handykamera.
 *  Nutzt BarcodeDetector, wo der Browser ihn hat (Android Chrome), sonst die mitgelieferte
 *  ZXing-Bibliothek (iPhone/Safari). Einen Barcode kann man immer auch von Hand eintippen.
 *  Liefert den Code oder null (abgebrochen). */
import { icon } from "./util.js";

let zxingLoading = null;

function loadZxing() {
  if (window.ZXing) return Promise.resolve(window.ZXing);
  zxingLoading ||= new Promise((resolve, reject) => {
    const s = document.createElement("script");
    s.src = "/vendor/zxing.min.js";
    s.onload = () => resolve(window.ZXing);
    s.onerror = () => { zxingLoading = null; reject(new Error("Scanner konnte nicht geladen werden.")); };
    document.head.appendChild(s);
  });
  return zxingLoading;
}

const BARCODE = {
  formats: ["ean_13", "ean_8", "upc_a", "upc_e"],
  zxing: ["EAN_13", "EAN_8", "UPC_A", "UPC_E"],
  label: "Barcode", manual: true,
};
const QR = { formats: ["qr_code"], zxing: ["QR_CODE"], label: "QR-Code", manual: false };

export const scanBarcode = () => scan(BARCODE);
export const scanQr = () => scan(QR);

/** Formate des Modus, die der eingebaute BarcodeDetector kann. Leer, wenn es ihn nicht gibt
 *  oder er keines davon kennt (Desktop-Chrome ohne Erkennung, Android ohne Play-Dienste):
 *  dann übernimmt ZXing, statt mit leerer Formatliste an einem TypeError zu scheitern. */
async function nativeFormats(mode) {
  if (!("BarcodeDetector" in window)) return [];
  try {
    const supported = await window.BarcodeDetector.getSupportedFormats?.();
    return supported ? mode.formats.filter((f) => supported.includes(f)) : mode.formats;
  } catch {
    return [];
  }
}

function scan(mode) {
  return new Promise((resolve) => {
    const overlay = document.createElement("div");
    overlay.className = "scanner";
    overlay.setAttribute("role", "dialog");
    overlay.setAttribute("aria-modal", "true");
    overlay.setAttribute("aria-label", `${mode.label} scannen`);
    const lastFocus = document.activeElement;
    overlay.innerHTML = `<video playsinline muted></video>
      <div class="scanner-frame${mode.manual ? "" : " square"}" aria-hidden="true"></div>
      <div class="scanner-bar">
        <p data-msg>Kamera wird gestartet …</p>
        ${mode.manual ? `<form class="scanner-manual">
          <input inputmode="numeric" pattern="[0-9]{6,14}" placeholder="Barcode eintippen" aria-label="Barcode eintippen">
          <button type="submit" class="btn small">OK</button>
        </form>` : ""}
        <button type="button" class="btn ghost" data-cancel>${icon("x")} Abbrechen</button>
      </div>`;
    document.body.appendChild(overlay);
    const video = overlay.querySelector("video");
    const msg = overlay.querySelector("[data-msg]");
    let stream = null;
    let reader = null;
    let raf = null;
    let done = false;

    function finish(code) {
      if (done) return;
      done = true;
      cancelAnimationFrame(raf);
      try { reader?.reset(); } catch { /* egal */ }
      stream?.getTracks().forEach((t) => t.stop());
      overlay.remove();
      document.removeEventListener("keydown", onKey, true);
      if (lastFocus?.isConnected) lastFocus.focus({ preventScroll: true });
      if (code) navigator.vibrate?.(80);
      resolve(code || null);
    }

    // Esc schliesst den Scanner, Tab bleibt in ihm (das Sheet darunter haelt still, util.js).
    function onKey(e) {
      // stopPropagation: sonst sieht der Sheet-Handler (util.js) den Scanner schon nicht
      // mehr und schliesst das Sheet darunter gleich mit.
      if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); finish(null); return; }
      if (e.key !== "Tab") return;
      const items = [...overlay.querySelectorAll("button, input")];
      const [first, last] = [items[0], items[items.length - 1]];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    }
    document.addEventListener("keydown", onKey, true);
    overlay.addEventListener("scanner-close", () => finish(null));
    // Fokus auf Abbrechen, nicht ins Eingabefeld – die Tastatur wuerde die Kamera verdecken.
    overlay.querySelector("[data-cancel]").focus({ preventScroll: true });

    overlay.querySelector("[data-cancel]").addEventListener("click", () => finish(null));
    overlay.querySelector("form")?.addEventListener("submit", (ev) => {
      ev.preventDefault();
      const v = ev.target.querySelector("input").value.trim();
      if (/^\d{6,14}$/.test(v)) finish(v);
      else msg.textContent = "Bitte 6 bis 14 Ziffern eingeben.";
    });

    const typeIt = mode.manual ? " – bitte den Code eintippen" : "";
    (async () => {
      if (!navigator.mediaDevices?.getUserMedia) {
        msg.textContent = `Kamera ist hier nicht verfügbar${typeIt}.`;
        return;
      }
      try {
        const formats = await nativeFormats(mode);
        if (formats.length) {
          const detector = new window.BarcodeDetector({ formats });
          stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } });
          // Abgebrochen, waehrend die Kamera noch startete: sofort wieder aus (Kamera-LED).
          if (done) { stream.getTracks().forEach((t) => t.stop()); return; }
          video.srcObject = stream;
          await video.play();
          msg.textContent = `${mode.label} in den Rahmen halten.`;
          const loop = async () => {
            if (done) return;
            try {
              const codes = await detector.detect(video);
              if (codes.length) return finish(codes[0].rawValue);
            } catch { /* nächster Versuch */ }
            raf = requestAnimationFrame(loop);
          };
          loop();
        } else {
          const ZXing = await loadZxing();
          if (done) return;
          const hints = new Map([[ZXing.DecodeHintType.POSSIBLE_FORMATS,
            mode.zxing.map((f) => ZXing.BarcodeFormat[f])]]);
          reader = new ZXing.BrowserMultiFormatReader(hints);
          msg.textContent = `${mode.label} in den Rahmen halten.`;
          await reader.decodeFromConstraints({ video: { facingMode: "environment" } }, video, (result) => {
            if (result) finish(result.getText());
          });
        }
      } catch (e) {
        msg.textContent = e?.name === "NotAllowedError"
          ? `Kein Zugriff auf die Kamera – bitte erlauben${mode.manual ? " oder den Code eintippen" : ""}.`
          : `Kamera-Fehler: ${e?.message || e}${typeIt}.`;
      }
    })();
  });
}
