/** Körper: Gewicht, Körperfett, Muskelmasse, Umfänge – manuell oder aus einem
 *  Screenshot der Studio-Körperanalyse (ViCoach), den die KI ausliest. Der QR-Code am
 *  mescan-Gerät verknüpft die Messung (keine doppelten Importe, siehe vicoach.js). */
import { $, api, armDelete, closeSheet, deleteLater, esc, formData, formError, getProfile,
  icon, isPendingDelete, openSheet, patch, skeletonCards, submitOnce, toast, parseYmd, prefs } from "./util.js";
import * as outbox from "./outbox.js";
import { sparkline } from "./fortschritt.js";
import { scanQr } from "./scanner.js";
import { parseVicoachLink, vicoachClientId } from "./vicoach.js";

let root;
let data = null;

const UNITS = { weight_kg: "kg", body_fat_pct: "%", muscle_mass_kg: "kg", water_pct: "%",
  visceral_fat: "", bmr_kcal: "kcal", bio_age: "J.", waist_cm: "cm", hip_cm: "cm",
  chest_cm: "cm", arm_cm: "cm", thigh_cm: "cm", neck_cm: "cm" };
const MAIN = ["weight_kg", "body_fat_pct", "muscle_mass_kg", "water_pct", "visceral_fat",
  "bmr_kcal", "bio_age"];
// Auf der Seite: Gewicht gross (Hero), drei Körperanalyse-Werte als Reihe, der Rest hinter "Mehr Werte"
const COMPOSITION = ["body_fat_pct", "muscle_mass_kg", "water_pct"];
const MORE = ["visceral_fat", "bmr_kcal", "bio_age"];
const RANGES = [[4, "4 Wochen"], [12, "12 Wochen"], [0, "Alles"]];
let range = prefs.get("bodyRange", 12);
const GIRTHS = ["waist_cm", "hip_cm", "chest_cm", "arm_cm", "thigh_cm", "neck_cm"];
const fmt = (v, key) => `${Number(v).toLocaleString("de-AT", { maximumFractionDigits: 1 })}${UNITS[key] ? ` ${UNITS[key]}` : ""}`;
const todayIso = () => {
  const t = new Date();
  return `${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, "0")}-${String(t.getDate()).padStart(2, "0")}`;
};
const dm = (d) => parseYmd(d).toLocaleDateString("de-AT", { day: "numeric", month: "short" });

const signed = (v, key) => `${v > 0 ? "+" : "−"}${fmt(Math.abs(v), key)}`;

/** Veränderung seit der letzten Messung; unter der Anzeigegenauigkeit (0,1) gibt es keine Aussage. */
function sinceLast(key) {
  const d = data.trend?.metrics?.[key]?.since_last?.delta;
  return d === undefined || Math.abs(d) < 0.1 ? "" : ` · ${signed(d, key)}`;
}

// Einordnung: Urteil zum Gewichtstrend (Regel) plus KI-Tipps. Die Tipps entstehen nur auf Knopfdruck.
// Gemerkt wird mit einer Signatur der Messwerte: nach einer neuen Messung gelten sie als überholt
// und verschwinden, bis die Person sie neu anfordert.
const TIP_ICON = { gut: "check", schlecht: "warn", verbessern: "spark" };
const tipsKey = () => `bodytips.${getProfile()}`;
const tipsSignature = () => JSON.stringify(Object.entries(data.latest).map(([k, v]) => [k, v.date, v.value]));
let tipsBusy = false;

function currentTips() {
  const saved = prefs.get(tipsKey());
  return saved?.sig === tipsSignature() ? saved.tips : null;
}

function assessmentCard() {
  const v = data.latest.weight_kg ? null : data.trend?.verdict;   // mit Gewicht steht das Urteil im Hero
  const showTips = data.tips_available && Object.keys(data.latest).length;
  if (!v && !showTips) return "";
  const tips = showTips ? currentTips() : null;
  const items = tips ? Object.keys(TIP_ICON).flatMap((k) => (tips[k] || []).map((t) => [k, t])) : [];
  return `<div class="callout assessment${v?.status === "gegenlaeufig" ? " warn" : ""}">
    <div>
      ${v ? `<p><b>Ziel ${esc(v.goal)}:</b> ${esc(v.text)}</p>` : ""}
      ${items.length ? `<ul class="tips-list">${items.map(([k, t]) => `<li>${icon(TIP_ICON[k])}<span>${esc(t)}</span></li>`).join("")}</ul>` : ""}
      ${showTips ? `<button type="button" class="link-btn" data-tips${tipsBusy ? " disabled" : ""}>${icon("spark")} ${
        tipsBusy ? "Wird eingeordnet …" : tips ? "Neu einordnen" : "Mit KI einordnen"}</button>${
        tips || tipsBusy ? "" : `<span class="hint"> Sendet Ziel, Größe und Trend-Zahlen, keinen Namen.</span>`}` : ""}
    </div></div>`;
}

async function fetchTips() {
  if (tipsBusy) return;
  const sig = tipsSignature();
  tipsBusy = true;
  render();
  try {
    const tips = await api("measurements/advice", { method: "POST", body: {}, timeout: 65000 });
    if (!prefs.set(tipsKey(), { sig, tips })) toast("Die Einordnung wird nicht gemerkt (Speicher voll oder privater Modus).");
  } catch (e) {
    toast(e.offline ? "Dafür braucht es eine Verbindung." : e.message, { error: true });
  } finally {
    tipsBusy = false;
    render();
  }
}

// Entwicklung: Veraenderung seit der letzten Messung und ueber 4 bzw. 12 Wochen. Die Zeitraeume
// stammen aus einer Ausgleichsgeraden durch alle Messungen (Server: body._period), nicht aus zwei
// Einzelwerten; was kleiner als die Messungenauigkeit ist, wird nicht bewertet.
const DEVELOPMENT = ["weight_kg", "body_fat_pct", "muscle_mass_kg", ...GIRTHS];
const FIT = { passt: ["good", "check", "passt zum Ziel"], gegenlaeufig: ["warn", "warn", "gegenläufig zum Ziel"] };

function change(delta, key, { noise, fit } = {}) {
  if (noise) return `<span class="dev muted">${Math.abs(delta) < 0.1 ? "unverändert" : `${signed(delta, key)} (Messschwankung)`}</span>`;
  const [cls, ic, label] = FIT[fit] || ["", "", ""];
  return `<span class="dev${cls ? ` ${cls}` : ""}">${signed(delta, key)}${ic ? ` ${icon(ic)}<span class="sr-only">${label}</span>` : ""}</span>`;
}

function developmentRow(key) {
  const latest = data.latest[key];
  // Ohne Trend-Kennzahlen (z. B. Hals: kein Trendwert) bleibt die Zeile mit dem letzten Wert
  const m = data.trend?.metrics?.[key] || {};
  if (!latest) return "";
  const parts = [];
  if (m.since_last) {
    const ago = m.since_last.days === 1 ? "gestern" : `vor ${m.since_last.days} Tagen`;
    parts.push(`<span>Seit der Messung ${ago} ${change(m.since_last.delta, key, { noise: m.since_last_noise })}</span>`);
  }
  for (const p of m.periods || []) {
    parts.push(`<span>${p.weeks} Wochen ${change(p.delta, key, { noise: p.within_noise, fit: p.fit })}</span>`);
  }
  if (!parts.length) parts.push(`<span>${m.since_last === null ? "Erste Messung" : "Gemessen"} am ${dm(latest.date)}</span>`);
  return `<div class="row-item"><div class="row-main">
      <div class="row-title">${esc(data.labels[key])}${m.noisy ? ` <span class="pill">BIA</span>` : ""}${m.stale ? ` <span class="pill">länger nicht gemessen</span>` : ""}</div>
      <div class="row-meta dev-meta">${parts.join("")}</div></div>
    <span class="row-aside"><b>${fmt(latest.value, key)}</b></span></div>`;
}

function developmentCard() {
  const rows = DEVELOPMENT.map(developmentRow).filter(Boolean);
  if (!rows.length) return "";
  const goal = data.trend?.verdict?.goal;
  const periods = DEVELOPMENT.flatMap((k) => data.trend?.metrics?.[k]?.periods || []);
  const legend = periods.some((p) => p.fit)
    ? ` ${icon("check")} bzw. ${icon("warn")}: Die Richtung passt zum Ziel${goal ? ` ${esc(goal)}` : ""} bzw. läuft ihm entgegen.` : "";
  return `<h3 class="section-title">Entwicklung</h3>
    <div class="list body-dev">${rows.join("")}</div>
    <p class="hint pad">${periods.length ? `Die Wochen-Werte sind ein geglätteter Trend über alle Messungen im Zeitraum, nicht der Abstand zweier Einzelmessungen.${legend} `
      : "Ab drei Messungen über mindestens drei Wochen gibt es hier einen Trend über 4 und 12 Wochen. "}Einzelne Messungen schwanken: Körperfett und Muskelmasse aus BIA-Waagen um etwa ±2 Prozentpunkte bzw. ±1 kg, Umfänge um etwa ±1 cm, das Gewicht mit Wasser und Mahlzeiten.</p>`;
}

function tile(key) {
  const latest = data.latest[key];
  if (!latest) return "";
  const series = data.series[key] || [];
  const delta = sinceLast(key).replace(" · ", "");
  return `<div class="stat body-tile">
    <span class="eyebrow">${esc(data.labels[key])}${latest.estimated ? " · geschätzt" : ""}</span>
    <b>${fmt(latest.value, key)}</b>
    <span class="tile-date">${dm(latest.date)}${latest.source === "vicoach" ? " · ViCoach" : ""}${delta ? ` · ${delta}` : ""}</span>
    ${series.length > 1 ? sparkline(series.map((p) => ({ value: p.value, date: p.date })), { height: 40 }) : ""}
  </div>`;
}

/** Gewicht als Hauptthema: grosse Zahl, Veränderung, Kurve mit Zeitraum. Quelle sind Messungen UND
 *  Gewichte aus dem Ernährungsziel (der Server führt beide zusammen). */
function weightHero() {
  const latest = data.latest.weight_kg;
  if (!latest) return "";
  const all = data.series.weight_kg || [];
  const since = range ? new Date(Date.now() - range * 7 * 86400000).toISOString().slice(0, 10) : "";
  const shown = all.filter((p) => p.date >= since);
  const delta = sinceLast("weight_kg").replace(" · ", "");
  return `<div class="card weight-hero">
    <div class="card-head"><span class="card-title">${esc(data.labels.weight_kg)}</span>
      <div class="chips" role="radiogroup" aria-label="Zeitraum">${RANGES.map(([w, l]) =>
        `<button type="button" role="radio" class="chip${w === range ? " active" : ""}" aria-checked="${w === range}" data-range="${w}">${l}</button>`).join("")}</div></div>
    <div class="big"><b>${fmt(latest.value, "weight_kg")}</b><span>${dm(latest.date)}${delta ? ` · ${delta} seit der letzten Messung` : ""}</span></div>
    ${shown.length > 1 ? sparkline(shown.map((p) => ({ value: p.value, date: p.date })), { height: 140, detail: true, format: (v) => fmt(v, "weight_kg") })
      : `<p class="hint">${all.length > 1 ? "Im gewählten Zeitraum gibt es nur einen Eintrag." : "Mit der zweiten Messung entsteht hier eine Kurve."}</p>`}
    ${data.trend?.verdict ? `<p class="hint"><b>Ziel ${esc(data.trend.verdict.goal)}:</b> ${esc(data.trend.verdict.text)}</p>` : ""}
  </div>`;
}

function render() {
  const pend = outbox.pending("measurements");
  const hasAny = Object.keys(data.latest).length;
  patch(root, `<div class="page-actions">
      <button type="button" class="btn primary" data-new>${icon("plus")} Messung eintragen</button>
      <button type="button" class="link-btn" data-qr>${icon("camera")} Studio-QR scannen</button>
      ${data.ai_available ? `<button type="button" class="link-btn" data-scan>${icon("camera")} Aus ViCoach-Screenshot einlesen</button>` : ""}
    </div>
    ${openQr() ? `<p class="callout">Studio-Messung vom ${dm(openQr().date)} gescannt, die Werte fehlen noch.
      <button type="button" class="link-btn" data-qr-continue>Weiter</button></p>` : ""}
    ${pend.length ? `<p class="callout">${pend.length} Messung(en) warten auf Verbindung.</p>` : ""}
    ${hasAny ? `${weightHero()}
      ${COMPOSITION.some((k) => data.latest[k]) ? `<div class="body-grid three">${COMPOSITION.map(tile).join("")}</div>` : ""}
      ${MORE.some((k) => data.latest[k]) ? `<details class="group-details"><summary class="section-title">Mehr Werte${icon("down", "chev")}</summary>
        <div class="body-grid two">${MORE.map(tile).join("")}</div></details>` : ""}
      ${assessmentCard()}` : `<div class="card quiet"><p>
      Noch keine Messung. Trag Gewicht und Umfänge ein – oder lies das Ergebnis deiner
      Körperanalyse im Studio per Screenshot ein.</p></div>`}
    ${hasAny ? developmentCard() : ""}
    ${data.entries.filter((e) => !isPendingDelete(`measurements/${e.id}`)).length ? `<details class="group-details"><summary class="section-title">Alle Messungen
        <span class="count-muted">${data.entries.filter((e) => !isPendingDelete(`measurements/${e.id}`)).length}</span>${icon("down", "chev")}</summary>
      <div class="list">${data.entries.filter((e) => !isPendingDelete(`measurements/${e.id}`)).map((e) => `<div class="row-item" role="button" tabindex="0" data-entry="${e.id}">
        <div class="row-main"><div class="row-title">${dm(e.date)}${e.source === "vicoach" ? " · ViCoach" : ""}</div>
          <div class="row-meta">${[...MAIN, ...GIRTHS].filter((k) => e[k] != null).slice(0, 4)
            .map((k) => `<span>${esc(data.labels[k])} ${fmt(e[k], k)}</span>`).join("")}</div></div>
        ${icon("right", "chev")}</div>`).join("")}</div></details>` : ""}
    <p class="hint pad">Körperfett aus Umfängen ist eine grobe Schätzung (US-Navy-Formel, braucht
      Größe und Geschlecht im Profil). Genauer ist eine Messung im Studio.</p>`);
}

export async function load() {
  if (!data) root.innerHTML = skeletonCards([260, 110, 110]);
  data = await api("measurements");
  render();
}

// ------------------------------------------------------------- Formular
function field(key, value) {
  return `<label class="field">${esc(data.labels[key])}${UNITS[key] ? ` (${UNITS[key]})` : ""}
    <input name="${key}" type="number" inputmode="decimal" step="0.1" min="0" value="${value ?? ""}"></label>`;
}

function openForm({ values = {}, date = null, source = "manuell", dropped = [], clientId = null, byHand = false } = {}) {
  const iso = todayIso();
  const scanned = source === "vicoach" && !byHand;
  const pairs = (keys) => keys.reduce((out, k, i) => (i % 2 ? out : [...out, keys.slice(i, i + 2)]), [])
    .map((pair) => `<div class="field-row">${pair.map((k) => field(k, values[k])).join("")}</div>`).join("");
  const sheet = openSheet({
    title: scanned ? "Messwerte prüfen" : "Messung eintragen",
    body: `<form id="measureForm" class="form">
      ${scanned ? `<p class="callout">${icon("check")} Aus dem Screenshot gelesen – bitte mit dem Original vergleichen.
        ${dropped.length ? `Unplausibel und weggelassen: ${esc(dropped.join(", "))}.` : ""}</p>` : ""}
      <label class="field">Datum<input name="date" type="date" required value="${date || iso}" max="${iso}"></label>
      <h3 class="form-section">Körperanalyse</h3>
      ${pairs(MAIN)}
      <details class="field-more" ${GIRTHS.some((k) => values[k] != null) || !scanned ? "open" : ""}>
        <summary>Umfänge</summary>
        ${pairs(GIRTHS)}
        <p class="hint">Taille auf Nabelhöhe, Hals unter dem Kehlkopf, Hüfte an der breitesten Stelle.</p>
      </details>
      <input type="hidden" name="source" value="${esc(source)}">
    </form>`,
    footer: `<span class="grow"></span>
      <button type="button" class="btn ghost" data-close>Abbrechen</button>
      <button type="submit" class="btn primary" form="measureForm">Speichern</button>`,
  });
  const form = $("#measureForm", sheet);
  submitOnce(form, async () => {
    try {
      const body = { ...formData(form), profile_id: getProfile(), client_id: clientId || outbox.uuid() };
      const res = await outbox.send({ path: "measurements", body });
      if (clientId && openQr() && vicoachClientId(openQr().measurementId) === clientId) prefs.set("vicoachQr", null);
      closeSheet();
      // created=false: dieselbe Studio-Messung lag schon auf dem Server (z. B. von einem anderen Gerät)
      toast(res.queued ? "Gespeichert – wird gesendet, sobald wieder Verbindung da ist"
        : res.data?.created === false ? "Diese Messung war schon gespeichert." : "Messung gespeichert");
      window.dispatchEvent(new CustomEvent("data-changed"));
    } catch (e) { formError(form, e); }
  });
}

/** Bild verkleinern (max. 1600 px, JPEG) – spart Datenvolumen und bleibt gut lesbar. */
function shrink(file) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    const url = URL.createObjectURL(file);
    img.onload = () => {
      const scale = Math.min(1, 1600 / Math.max(img.width, img.height));
      const canvas = document.createElement("canvas");
      canvas.width = Math.round(img.width * scale);
      canvas.height = Math.round(img.height * scale);
      canvas.getContext("2d").drawImage(img, 0, 0, canvas.width, canvas.height);
      URL.revokeObjectURL(url);
      resolve(canvas.toDataURL("image/jpeg", 0.85).split(",")[1]);
    };
    img.onerror = () => { URL.revokeObjectURL(url); reject(new Error("Bild konnte nicht gelesen werden.")); };
    img.src = url;
  });
}

function openScan(qr = null) {
  const sheet = openSheet({
    title: "ViCoach-Screenshot einlesen",
    body: `<p class="hint">Mach in der ViCoach-App einen Screenshot vom Messergebnis (mescan/bodyscan)
        und wähle ihn hier aus. Die KI liest die Werte, du prüfst sie vor dem Speichern.</p>
      <label class="btn primary file-btn">${icon("camera")} Bild auswählen
        <input type="file" accept="image/*" data-file hidden></label>
      <p class="hint" data-status role="status"></p>
      <p class="hint">Das Bild wird zum Auslesen an die KI (Anthropic) geschickt und nicht gespeichert.</p>`,
  });
  const input = $("[data-file]", sheet);
  const status = $("[data-status]", sheet);
  input.addEventListener("change", async () => {
    const file = input.files?.[0];
    if (!file) return;
    const label = input.closest("label");
    label.classList.add("disabled");
    status.textContent = "Werte werden gelesen … (dauert ein paar Sekunden)";
    try {
      const image = await shrink(file);
      const res = await api("measurements/scan", { method: "POST", body: { image, media_type: "image/jpeg" }, timeout: 65000 });
      closeSheet(false, { replacing: true });
      openForm({ values: res.values, date: res.date || qr?.date, source: "vicoach", dropped: res.dropped,
        clientId: qr ? vicoachClientId(qr.measurementId) : null });
    } catch (e) {
      status.textContent = e.offline ? "Zum Einlesen braucht es eine Verbindung." : e.message;
      label.classList.remove("disabled");
      input.value = "";
    }
  });
}

// ------------------------------------------------------------- Studio-QR (mescan)
/** Gescannte, noch nicht gespeicherte Studio-Messung des aktuellen Profils. Bleibt über einen
 *  Abstecher in die ViCoach-App (oder einen Neustart der App) erhalten. */
function openQr() {
  const qr = prefs.get("vicoachQr");
  if (!qr || qr.profile !== getProfile()) return null;
  const cid = vicoachClientId(qr.measurementId);
  if (data?.entries.some((e) => e.client_id === cid)) return null;
  return qr;
}

function alreadySaved(cid) {
  return data.entries.some((e) => e.client_id === cid)
    || outbox.pending("measurements").some((e) => e.client_id === cid);
}

async function scanStudioQr() {
  const code = await scanQr();
  if (!code) return;
  const link = parseVicoachLink(code);
  if (!link) return toast("Das ist kein QR-Code vom mescan/ViCoach.", { error: true });
  if (alreadySaved(vicoachClientId(link.measurementId))) return toast("Diese Messung ist schon gespeichert.");
  const prev = prefs.get("vicoachQr");
  const qr = prev?.measurementId === link.measurementId && prev.profile === getProfile() ? prev
    : { measurementId: link.measurementId, url: link.url, date: todayIso(), profile: getProfile() };
  prefs.set("vicoachQr", qr);
  render();
  openQrSheet(qr);
}

function openQrSheet(qr) {
  const sheet = openSheet({
    title: "Studio-Messung",
    body: `<p class="callout">${icon("check")} Messung vom ${dm(qr.date)} erkannt.</p>
      <ol class="hint">
        <li>In ViCoach übernehmen, damit die Messung in deinem ViCoach-Konto landet.</li>
        <li>Dort das Ergebnis öffnen, einen Screenshot machen und hier einlesen.</li>
      </ol>
      ${qr.url ? `<a class="btn ghost" href="${esc(qr.url)}" target="_blank" rel="noopener noreferrer">In ViCoach öffnen</a>` : ""}
      <p class="hint">ViCoach hat keine Schnittstelle, darum kommen die Werte über den Screenshot
        (braucht Verbindung), oder du tippst sie selbst ab – das geht auch offline.
        Der QR-Code sorgt dafür, dass dieselbe Messung nicht doppelt gespeichert wird.</p>`,
    footer: `<button type="button" class="btn danger ghost" data-qr-drop>Verwerfen</button>
      <span class="grow"></span>
      ${data.ai_available ? `<button type="button" class="btn ghost" data-qr-hand>Werte eintragen</button>
        <button type="button" class="btn primary" data-qr-scan>${icon("camera")} Screenshot einlesen</button>`
        : `<button type="button" class="btn primary" data-qr-hand>Werte eintragen</button>`}`,
  });
  $("[data-qr-scan]", sheet)?.addEventListener("click", () => { closeSheet(false, { replacing: true }); openScan(qr); });
  $("[data-qr-hand]", sheet)?.addEventListener("click", () => {
    closeSheet(false, { replacing: true });
    openForm({ date: qr.date, source: "vicoach", byHand: true, clientId: vicoachClientId(qr.measurementId) });
  });
  $("[data-qr-drop]", sheet).addEventListener("click", () => { prefs.set("vicoachQr", null); closeSheet(); render(); });
}

function openEntry(id) {
  const e = data.entries.find((x) => x.id === id);
  if (!e) return;
  const rows = [...MAIN, ...GIRTHS].filter((k) => e[k] != null);
  const sheet = openSheet({
    title: `Messung vom ${dm(e.date)}`,
    body: `<div class="list">${rows.map((k) => `<div class="row-item"><div class="row-main">
      <div class="row-title">${esc(data.labels[k])}</div></div>
      <span class="row-aside">${fmt(e[k], k)}${k === "body_fat_pct" && e.body_fat_estimated ? " (geschätzt)" : ""}</span></div>`).join("")}</div>
      <p class="hint">Quelle: ${e.source === "vicoach" ? "ViCoach" : "manuell"}</p>`,
    footer: `<button type="button" class="btn danger ghost" data-delete>${icon("trash")} Löschen</button>
      <span class="grow"></span><button type="button" class="btn ghost" data-close>Schließen</button>`,
  });
  armDelete($("[data-delete]", sheet), () => {
    closeSheet();
    deleteLater(`measurements/${id}`, "Messung gelöscht");
  }, "Löschen", "Messung löschen? (Ihr Gewicht verschwindet dann auch aus dem Gewichtsverlauf.)");
}

export async function mount(el) {
  root = el;
  el.addEventListener("click", (ev) => {
    if (ev.target.closest("[data-new]")) return openForm();
    if (ev.target.closest("[data-scan]")) return openScan();
    if (ev.target.closest("[data-qr]")) return scanStudioQr();
    if (ev.target.closest("[data-qr-continue]")) { const qr = openQr(); return qr && openQrSheet(qr); }
    if (ev.target.closest("[data-tips]")) return fetchTips();
    const r = ev.target.closest("[data-range]");
    if (r) { range = Number(r.dataset.range); prefs.set("bodyRange", range); return render(); }
    const row = ev.target.closest("[data-entry]");
    if (row) openEntry(Number(row.dataset.entry));
  });
}
