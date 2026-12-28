/** Dauer einer Einheit. Reine Logik ohne DOM (training.js nutzt sie, Tests laufen unter Node).
 *
 *  Wer nach dem letzten Satz vergisst, auf „Einheit beenden“ zu tippen, und das erst abends
 *  nachholt, bekäme sonst eine Einheit von vier Stunden – die Auswertung meldet dann
 *  „Pausen ausgeufert“. Jeder abgehakte Satz merkt sich deshalb im Entwurf, wann er abgehakt
 *  wurde (done_at, bleibt auf dem Gerät). Liegt der letzte Haken lange zurück, schlägt die App
 *  beim Beenden den letzten Satz (plus ein paar Minuten) als Ende vor. Die Person entscheidet. */

// Ab so vielen Minuten seit dem letzten Haken fragt die App nach. Länger als jede Satzpause
// (höchstens 5 min) samt Gerätewechsel, aber kurz genug für „nach dem Training vergessen“.
export const STALE_MIN = 45;
// Nach dem letzten Satz: Gewichte wegräumen, kurz dehnen.
export const AFTER_LAST_SET_MIN = 3;

const MIN_MS = 60000;

/** „42 min“ bzw. „1 h 05 min“ – dieselbe Schreibweise wie die laufende Uhr im Kopf. */
export function durationText(minutes) {
  const min = Math.max(0, Math.floor(minutes));
  return min < 60 ? `${min} min` : `${Math.floor(min / 60)} h ${String(min % 60).padStart(2, "0")} min`;
}

/** Minuten zwischen zwei Zeitpunkten (ISO-Text oder ms). */
export const minutesBetween = (from, to) => (new Date(to).getTime() - new Date(from).getTime()) / MIN_MS;

/** Zeitpunkt (ms) des zuletzt abgehakten Satzes oder null – Entwürfe aus älteren Fassungen
 *  der App haben noch kein done_at. */
export function lastDoneAt(draft) {
  let last = null;
  for (const ex of draft?.exercises || []) {
    for (const s of ex.sets || []) {
      const at = s.done && s.done_at ? new Date(s.done_at).getTime() : NaN;
      if (Number.isFinite(at) && (last === null || at > last)) last = at;
    }
  }
  return last;
}

/** Vorschlag fürs Ende, wenn die Einheit offenbar weitergelaufen ist: {end, minutes, lastSet}
 *  (end als ISO-Text, minutes = Dauer bis dahin, lastSet in ms), sonst null. */
export function staleEnd(draft, now = Date.now()) {
  const last = lastDoneAt(draft);
  if (last === null || !draft?.started_at) return null;
  if (minutesBetween(last, now) < STALE_MIN) return null;
  const end = Math.min(now, last + AFTER_LAST_SET_MIN * MIN_MS);
  const minutes = minutesBetween(draft.started_at, end);
  if (!Number.isFinite(minutes) || minutes < 0) return null;
  return { end: new Date(end).toISOString(), minutes, lastSet: last };
}
