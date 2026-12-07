# Fitness-App: Sinnhaftigkeit, Teil 3 (Backend-Aktionslogik und Literatur-Check)

Stand: 2026-11-17. Fortsetzung von `docs/funktionen-sinnhaftigkeit.md` (gleiche Kriterien: fachliche Sinnhaftigkeit der Regeln und Randfälle, nicht Design oder Code-Stil). Geprüft wurde der echte Code in `/Users/lucasturz/Projects/fitness`; Zeilenangaben beziehen sich auf diesen Stand. Es wurde nichts im Projekt geändert, kein Server gestartet, nichts committet, die produktive `fitness.db` wurde nicht gelesen.

Kennzeichnung: **[Sim]** = in einer temporären DB (`FITNESS_DB` auf ein Temp-Verzeichnis, Skripte unter dem Scratchpad `sim1.py`, `sim2.py`, `sim5.py`, `sim6.py`, `sim7.py`, ein FastAPI-`TestClient` ohne Server) ausgeführt. **[Code]** = nur aus dem Code gelesen, nicht ausgeführt. Literatur: Urteilsskala bestätigt / teilweise / nicht belegt / widerlegt, mit URL; was ich nur aus Sekundärquellen oder gar nicht prüfen konnte, steht ausdrücklich dabei.

## Kurzfazit

1. **Absturz im Plan-Check:** `plan_structure._propose` überschreibt in einer Schleife die Liste `short` (`:326`) mit einer Zahl (`:376`) und iteriert danach darüber (`:427`). Ein Plan ohne passenden "Geschwistertag" (z. B. zwei reine Oberkörper-Tage) wirft `TypeError` **[Sim]**. Der Fehler sitzt in `analysis.analyze`, und die ruft `coach.context` (`coach.py:189`) auf. Damit fällt für dieses Profil auch der Coach-Chat aus, und `scripts/coach_daily.py` bricht ab, weil `coach.context` außerhalb des `try` steht (`:31` gegen `:35`): alle folgenden Profile bekommen keine Nachricht.
2. **Coach-Vorschläge werden nur auf "Übung existiert" geprüft** (`coach_chat.py:441-446`, `:391-396`): Bankdrücken → Laufband und Kniebeuge → Bizepscurls werden als Knopf angeboten; bei Knie-Beschwerden auch Beinstrecker (im Katalog als knie-belastend markiert) **[Sim]**. Beim Übernehmen ändert sich nur die `exercise_id`; Sätze, Wiederholungsbereich, Pause und Zielgewicht der alten Übung bleiben (4×6-8, 180 s, 80 kg bei Butterfly) **[Sim]**.
3. **Die Trainings-Auswertung bewertet alte Einheiten gegen den heutigen Block.** Eine Deload-Einheit aus einem früheren Block wird nach dem nächsten Blockstart als "Woche 1" mit vollen Soll-Sätzen gerechnet und bekommt "Weniger Sätze als geplant" **[Sim]**. Außerdem steht "alle 9 geplanten Sätze gemacht" im selben Ergebnis neben "Latzug 1/3" **[Sim]**.
4. **Coach-Kontext verliert die Pause nach > 6 Wochen:** `pause_vor_letzter_einheit_tage` ist dann `None` **[Sim]**, genau der Fall, den der Prompt würdigen soll.
5. **Datenqualität an den Rändern:** Körpergewicht 8,2 kg wird akzeptiert und hebt das Kalorienziel um +300 kcal **[Sim]**; Einheiten mit Zukunftsdatum oder Text als Zeitstempel werden gespeichert **[Sim]**; RPE-Reserve wird in der e1RM-Schätzung nicht gedeckelt (60×12 @ RPE 5 = 94 statt 84) **[Sim]**.
6. **Literatur:** Die Kernaussagen (Coleman 2024, Bosquet 2013, EFSA-Wasserwerte, Morton 2018, Helms 2014, Liu 2022/Lowe 2020, Steele 2017) sind belegbar. **Nicht belegt bzw. falsch zugeordnet:** "EFSA 30-35 ml/kg" (`nutrition.py:415`), die konkreten Wiedereinstiegs-Prozente (93/87 %) und die Mujika-&-Padilla-Zahlen; unsicher bleibt das Jahr bei "Remmert 2023" (`plan_structure.py:10`, Inhalt passt zu einer Remmert-Arbeit zum Volumen je Einheit, Jahr 2023 nicht bestätigt). "Maeo 2021" im Katalog passt dagegen vermutlich zur Beinbeuger-Studie. Eine **Korrektur zum ersten Bericht**: Anfänger schätzen die Reserve laut Steele 2017 eher zu **klein** ein, ihr gemeldetes RPE ist also eher zu hoch, nicht zu optimistisch; die dort genannte e1RM-Inflation durch Anfänger-RPE (Abschnitt 1.4) stimmt in dieser Richtung nicht. Die Richtung stützt sich auf **eine** Studie (spätere Arbeiten fanden keinen Trainingsalter-Effekt), und eine Inflation ist trotzdem möglich: der Kalibrier-Knopf der ersten Einheit schreibt für "leicht" RPE 6 als Satzdaten (`training.js:1021`), was den e1RM um 4 Wiederholungen anhebt (2.5).

Gesamteindruck: Die Prüfschichten (Fingerprint und Transaktion bei `plan_structure.apply`, strenge `validate_plan`, Plausibilitätsfilter bei der Körperanalyse, Anleitungstexte) sind sorgfältig. Die Schwächen liegen dort, wo **KI-Vorschläge oder gespeicherte Daten später gegen einen veränderten Zustand ausgewertet werden**, und bei einem Absturz-Pfad, der den ganzen Coach für ein Profil blockiert.

---

## Übersicht

| Bereich | Funktion/Regel | Urteil | Priorität |
|---|---|---|---|
| Plan-Check | `_propose`: Variablen-Überschreibung `short` → TypeError, legt Plan-Check, Chat und Tages-Coach lahm | Fehler | hoch |
| Tages-Coach | `coach_daily.py`: `coach.context` außerhalb `try`, ein Profil stoppt alle weiteren | Fehler | mittel |
| Coach-Chat | Vorschläge (`ersetzen`, `heute_tauschen`) prüfen nur Existenz, nicht Muster/Muskel/Beschwerden/Cardio | Fehler | mittel |
| Coach-Chat | Übernehmen ändert nur `exercise_id`, Sätze/Reps/Pause/Zielgewicht bleiben | mit Einschränkung | mittel |
| Coach-Chat | `saetze`-Vorschlag: Gewicht 0-500 kg, 1-10 Sätze, keine Rundung auf Geräteschritt, kein Bezug zum Ist | fragwürdig | mittel |
| Coach-Chat | `apply_action` bricht bei gemischten Vorschlägen mit `KeyError` ab, nachdem der Plan schon geändert ist | Fehler | niedrig |
| Coach-Chat | `validate_actions`: unhashbare `plan_id` → `TypeError`, Antwort geht verloren | Fehler (klein) | niedrig |
| Coach-Chat | Rückgängig (Prüfung auf unveränderten Stand), Vorschläge nur gegen aktiven Plan | sinnvoll | - |
| Coach-Chat | Sperren: Chat, Einheiten-Rückmeldung und Tagesskript teilen keine Sperre | mit Einschränkung | niedrig |
| Auswertung | Alte Einheiten werden gegen den aktuellen Block bewertet (Woche 1, volle Sätze) | Fehler | mittel |
| Auswertung | "alle N geplanten Sätze gemacht" trotz fehlender Sätze je Übung | Fehler | mittel |
| Auswertung | Vergleich mit letzter Einheit ohne Deload-/Wiedereinstiegs-/Zeitabstands-Kontext | mit Einschränkung | mittel |
| Auswertung | Dauer-Hinweis bei vergessenem Beenden: "Pausen ausgeufert" | Fehler (klein) | niedrig |
| Auswertung | e1RM: RPE-Reserve ungedeckelt, Kalibrier-RPE (6/8/10) ist synthetisch | mit Einschränkung | mittel |
| Auswertung | Warm-up-Hinweis, 3-%-Positionstoleranz, Satz-/Muskelbilanz | sinnvoll | - |
| Einheiten-Text | Claude-Text wird nur auf Länge/Struktur geprüft, nicht gegen die Fakten | mit Einschränkung | niedrig |
| Plan-Struktur | `apply`: Fingerprint + Transaktion + Wochentags-Check | sinnvoll | - |
| Plan-Struktur | `apply`: doppelte Übung im neuen Tag, `target_weight` als Text, Ops nicht an Vorschlag gebunden | mit Einschränkung | niedrig |
| Plan-Struktur | A/B-Split bei 3 Wochentagen: A 2×, B 1× pro Woche | mit Einschränkung | niedrig |
| Plan-Struktur | Tag ergänzen (Auslöser, Volumenverteilung, Wochentag) | sinnvoll (Rand: Begründungstext, Übungswahl) | niedrig |
| KI (`ai.py`) | `validate_plan` streng (Katalog, Struktur, Grenzen) | sinnvoll | - |
| KI (`ai.py`) | Beschwerden nicht in `validate_plan`, Grenzen 6/9/12 inkonsistent, HTTP-400-Text irreführend | mit Einschränkung | niedrig |
| Übungsbibliothek | Anleitungen weitgehend fachgerecht, Seitheben-Hinweis umstritten, Korrekturen erreichen Bestands-DBs nie | mit Einschränkung | niedrig |
| Übungsbilder | Nordic-Curl-Bild an Glute-Ham-Raise-Bank (ähnlich), Kniebeuge-Bild "full squat" tiefer als der Text | sinnvoll (kleine Abweichungen) | niedrig |
| Katalog/Beschwerden | `injuries_from` kennt keine Verneinung ("keine Knieprobleme" sperrt Knie) | Fehler | mittel |
| API | Einheit: Zeitstempel/Zukunft/Ende < Start ungeprüft; `reps` bis 1000; RPE ab 0 | fragwürdig | mittel |
| API | Körpergewicht: 0 < kg ≤ 500 gegen Plausibilitätsband 25-350 bei Messungen | Fehler | mittel |
| API | `PATCH /api/workouts` setzt fehlende Felder auf NULL; `reps=0` bleibt als Satz | mit Einschränkung | niedrig |
| API | Übungen sind global: Löschen/Ändern wirkt auf alle Profile und alte Sätze | mit Einschränkung | niedrig |
| DB | Migrationen additiv, Seeds einmalig, Backup lokal auf derselben SD-Karte | mit Einschränkung | niedrig |
| Coach-Muster | Tausch-Erkennung nach grober Muskelgruppe (Beinbeuger → Beinstrecker) | Fehler | niedrig |
| Coach-Kontext | Pause-Erkennung nur im 6-Wochen-Fenster | Fehler | mittel |
| Cardio | MET-Tabelle | sinnvoll (Rand: Seilspringen, Schwimmen) | - |

---

## 1. Coach-Chat: Aktionslogik (`app/coach_chat.py`)

Ablauf: Claude hängt einen `<aktionen>`-Block an, `split_actions` (`:349`) parst ihn, `validate_actions` (`:412`) filtert, `apply_action` (`:464`) setzt um. Der Plan wird nie ohne Tippen geändert, und die Prüfung gegen den aktuellen Plan beim Tippen (`:476-490`) ist gut gedacht. Die Lücken:

### 1.1 Vorschläge werden nur auf Existenz geprüft (`:437-457`, `:389-396`)
- **Heute:** "Ersetzen" verlangt: `plan_id` im aktiven Plan, Name im Katalog (`archived=0`), nicht dieselbe Übung, nicht schon am Tag. "Heute tauschen" verlangt dasselbe für die laufende Einheit. Muster, Muskelgruppe, Übungsart, Beschwerden fehlen. Der Prompt schickt den **ganzen Katalog** mit (`_catalog`, `:299-304`), einschließlich `Laufband` und `Rudergerät` (beide ohne Bewegungsmuster, `db.py:483-484`).
- **[Sim]:** `Bankdrücken → Laufband` und `Kniebeuge → Bizepscurls Kurzhantel` werden als Knopf angeboten. Mit `limitations="Knie"` wird `heute_tauschen → Beinstrecker` akzeptiert, obwohl `generate.usable(Beinstrecker, {"knee"})` falsch liefert. Die Alternativenlisten (`generate.alternatives`, `generate.py:501`) filtern Beschwerden, der Weg über den Katalog umgeht das.
- **Problem:** Die Person tippt auf einen Knopf, den die App selbst vorgeschlagen hat. Ein Tausch auf eine kontraindizierte, fachfremde oder cardio-Übung ist dann "von der App empfohlen". Direkt prüft nur der Plan-Check Beschwerden (`validate.py:75`, wirkt über den Befundvergleich auch beim KI-Wizard, siehe 4); `generate.alternatives` und die Plan-Erstellung filtern ebenfalls (`generate.usable`). Dieser Weg hat die Regel nicht.
- **Empfehlung:** In `validate_actions` und `_session_action` dieselbe Regel wie im Plan-Check anwenden: Ersatz hat `pattern` (Cardio fällt raus), gleiche Muskelgruppe (`session_review.group_of`) oder gleiches Muster, `generate.usable(neu, injuries)`. Für "heute tauschen" notfalls die Muskelgruppe lockern, Beschwerden nicht. Außerdem den Katalog im Prompt nach Muskelgruppe der Übung und Beschwerden vorfiltern, damit das Modell gar nicht erst Falsches nennt.
- **Aufwand:** klein. **Priorität:** mittel (Sicherheitsaspekt bei Beschwerden, aber nur mit Bestätigung durch die Person).

### 1.2 Übernehmen ändert nur die `exercise_id` (`:494`, `main.py:488-490`)
- **Heute:** `db.update_row("split_exercises", id, {"exercise_id": new, "generated": None})`. **[Sim]:** Bankdrücken (4×6-8, Pause 180 s, Zielgewicht 80 kg) → Butterfly lässt genau diese Werte stehen.
- **Problem:** Eine Grundübung wird durch eine Isolationsübung (oder umgekehrt) ersetzt, behält aber Satzzahl, Wiederholungsbereich (Kraftbereich 6-8 bei einer Fliegenden-Maschine), Pause und ein fest eingetragenes `target_weight`. Dasselbe gilt für `PATCH /api/split-exercises/{id}` mit neuer `exercise_id` (`main.py:488-490`): auch dort bleiben die Zielwerte. Der Plan-Check würde das später als Befund melden, aber die Progression startet mit dem falschen Bereich. Rückgängig (`:481-485`) stellt nur die Übung wieder her, was hier genügt, solange nichts anderes geändert wurde.
- **Empfehlung:** Bei Wechsel von `kind` (compound ↔ isolation) Reps/Pause über `volume_plan.reps_for/rest_for` neu setzen (die Funktionen gibt es, `plan_structure._entry` nutzt sie), `target_weight` bei Übungswechsel leeren. Dieselbe Funktion für Chat, PATCH und Plan-UI verwenden.
- **Aufwand:** klein bis mittel (ein gemeinsamer Helfer). **Priorität:** mittel.

### 1.3 `saetze`-Vorschlag für die laufende Einheit (`:397-409`, Prompt `:88-89`)
- **Heute:** Gewicht 0-500, Wdh. 1-50, Sätze 1-10, erledigte Sätze dürfen nicht unterschritten werden. Der Prompt verlangt "nur Vielfache von `schritt_kg`", erzwungen wird es nicht.
- **[Sim]:** `gewicht 62,3` (Schritt 2,5) und `saetze 10` bei 2 geplanten werden angenommen. Ein zweiter `saetze`-Vorschlag für dieselbe Übung wird als "doppelt" verworfen (`:426-428`), das ist gewollt.
- **Problem:** Ein Gewicht, das am Gerät nicht einstellbar ist, und 10 statt 3 Sätze (die App selbst deckelt Basis-Sätze bei 5, `analysis.MAX_BASE_SETS`, und die Plan-Eingabe bei 6) sind als Knopf möglich. Ein Sprung von 60 auf 400 kg wäre nur durch die Obergrenze 500 begrenzt; das habe ich nicht gesondert ausgeführt, folgt aber aus `_number(…, 0, 500)`.
- **Empfehlung:** Gewicht auf `schritt_kg` runden und auf ± 25 % des aktuellen Satzgewichts begrenzen (sonst verwerfen), Sätze auf `max(done, geplante Sätze + 1)` und ≤ 6, in der Entlastungswoche keine Erhöhung.
- **Aufwand:** klein. **Priorität:** mittel.

### 1.4 `apply_action` bricht bei gemischten Vorschlägen ab (`:497-499`)
- **Heute:** Nach `update_row` (`:494`) läuft eine Schleife über alle Vorschläge der Nachricht und liest `other["item_id"]`. In einer Trainings-Nachricht können `saetze` (kein `item_id`) und `ersetzen` zusammen vorkommen (der Prompt erlaubt "ersetzen" auch dort, `:99`).
- **[Sim]:** Vorschläge `[session_sets, swap]`, Tippen auf `swap` → `KeyError 'item_id'`, HTTP 500. Der Plan ist **bereits** auf die neue Übung umgestellt, der Zustand in der Nachricht bleibt `open`; ein zweiter Versuch scheitert mit "An der Stelle steht nicht mehr …".
- **Empfehlung:** In der Schleife auf `other.get("item_id")` prüfen (nur Typ `swap`), und die Zustandsänderung vor oder in derselben Transaktion wie `update_row` schreiben.
- **Aufwand:** klein. **Priorität:** niedrig (selten, aber der Plan ändert sich bei einem 500).

### 1.5 Weitere Randfälle
- **`TypeError` bei unhashbarer `plan_id`** (`:440`, `plan.get(a.get("plan_id"))`) **[Sim]**: ein Modell, das `"plan_id": [1]` liefert, lässt `validate_actions` abstürzen. Im Chat liegt das außerhalb von `except (RuntimeError, OSError)` (`:559`), die Frage ist gespeichert, die Antwort fehlt; im Tagesskript (`coach_daily.py:52`) bricht der Lauf ab. Fix: `isinstance(plan_id, int)` voranstellen. Niedrig.
- **Sperren:** `SYSTEM`-Kommentar (`:31-32`) und `workout_review.py:6-8` begründen die Sperren mit "nie zwei `claude`-Prozesse", aber Chat (`_busy`, `:33`), Einheiten-Rückmeldung (`LOCK`, `workout_review.py:33`) und das Tagesskript (eigener Prozess) haben getrennte Sperren; drei gleichzeitige Prozesse à ~250 MB sind möglich. Betrifft Speicher, nicht Fachlogik. Niedrig.
- **Katalog im Prompt:** Der Katalog (alle ~110 Namen) wird bei jeder Frage mitgeschickt (`:234`). Kostet Token, ist aber nach 1.1 ohnehin zu verkleinern.

---

## 2. Einheiten-Auswertung (`session_review.py`, `workout_review.py`)

### 2.1 Alte Einheiten gegen den aktuellen Block (`session_review.py:95-97, 268-271`, `blocks.py:72-73, 98-101`)
- **Heute:** `block_for_day` nimmt `blocks.for_split(split_id)`, den **jüngsten** Block des Splits. `week_no` liefert `max(1, …)`, liegt das Datum vor dem Blockstart, ist es Woche 1. Die Fakten werden bei jedem Aufruf neu gerechnet (`workout_review.for_api` → `facts`), nur der Claude-Text wird gespeichert.
- **[Sim]:** Eine Einheit aus Woche 5 (Deload, 2 von 3 Sätzen, wie geplant) eines älteren Blocks. Vor dem neuen Block: Hinweise ohne Satz-Befund. Nach dem Start eines neuen Blocks desselben Splits: Block "Woche 1, RIR 3, kein Deload", Hinweis **"Weniger Sätze als geplant: Bankdrücken 2/3, Latzug 2/3"**.
- **Problem:** Jede Einheit der Historie, die älter als der aktuelle Block ist, bekommt falsche Soll-Sätze, falsches Ziel-RIR (RPE-Hinweis `:232-244`) und fehlerhafte Deload-Flags. Dasselbe passiert bei `extend_block` (Woche 5 wird zur Trainingswoche, alte Deload-Einheiten werden neu bewertet). Der Docstring (`:20-22`) nennt nur die Plan-Verschiebung, nicht die Blockverschiebung.
- **Empfehlung:** Den Block per Datum der Einheit wählen (der Block, dessen `start_date` ≤ Tag und der den Tag abdeckt), oder die Zielsätze/Ziel-RIR **bei der Einheit speichern**. Letzteres löst auch die Kopplung mit Readiness-Kürzungen (Bericht 1, 2.2) und Deload.
- **Aufwand:** mittel. **Priorität:** mittel (betrifft nur die Ansicht alter Einheiten, aber jede davon).

### 2.2 "Alle geplanten Sätze gemacht" und "Weniger Sätze" gleichzeitig (`:329-333, 372-373`)
- **Heute:** `good` meldet "alle N geplanten Sätze" bei `len(work) >= planned_total` und leerem `skipped`. `short` (Hinweis "Weniger Sätze …") vergleicht je Übung.
- **[Sim]:** Plan 3×3 (9 Sätze). Gemacht: Bankdrücken 3, Latzug 1, Seitheben 3, Face Pulls 2 (nicht im Plan). Ausgabe: `good: ["alle 9 geplanten Sätze gemacht", …]`, `hints: ["Weniger Sätze als geplant: Latzug 1/3"]`. Ungeplante Zusatzübungen füllen die Gesamtzahl auf.
- **Problem:** Die Zahl wird als Beleg an Claude gegeben (`einheit.good`), der Text widerspricht sich dann oder lobt Unvollständiges. Dasselbe Muster gilt für `headline`: "9 von 9 Sätzen" (`:377`) zählt Fremdsätze mit.
- **Empfehlung:** Nur Sätze zählen, die einer geplanten Übung zugeordnet sind (`matched`), je Übung `min(gemacht, geplant)` summieren. "Alle gemacht" nur, wenn `short` leer ist.
- **Aufwand:** klein. **Priorität:** mittel.

### 2.3 Vergleich mit der letzten Einheit (`:100-134, 173-201`) [Code]
- **Heute:** `past[0]` ist die zuletzt gemachte Einheit mit der Übung, egal wann und unter welcher Bedingung. Verdikt `up/hold/down` ab ± 1 %, Positionstoleranz 3 % (`ORDER_TOLERANCE`, Setzung, im Code begründet).
- **Problem:** Nach einem Deload ist die nächste Einheit automatisch "up", nach einem Wiedereinstieg mit -7 bis -13 % Last ist die Rückkehr "down". Nach 3 Monaten Pause wird mit einer Einheit von damals verglichen. Weder `deload` noch Abstand in Tagen stehen im Eintrag, Claude kann es nicht einordnen. Bei RPE-gestützter e1RM (siehe 2.5) ist ein Wechsel von RPE 8 auf 9 bei gleicher Last schon -3 % und damit "down".
- **Empfehlung:** In `compare` `days_since` und `prev_deload`/`prev_reentry` mitgeben (Block-Zustand des Vergleichstags, nach 2.1 gespeichert) und bei Abstand > 28 Tage oder Deload-Vergleich kein `up/down` ausgeben, sondern "kein fairer Vergleich".
- **Aufwand:** klein. **Priorität:** mittel.

### 2.4 Dauer-Hinweis (`:205-229`)
- **[Sim]:** Einheit beginnt gestern 10:00 und wird erst heute 10:00 + 20 h beendet (44 h Differenz), also ein vergessenes Beenden: Headline "… · 2640 min" und Hinweis "2640 Minuten für 6 Sätze – rund 27 wären normal, die Pausen sind ausgeufert". Ursache ist ein vergessenes "Fertig", kein Pausenproblem, und die Zahl geht auch an Claude und in die Kopfzeile.
- **Empfehlung:** Dauer über 4 h (oder > 3× Erwartung bei < 6 Sätzen) als "nicht belastbar" behandeln und weglassen.
- **Aufwand:** klein. **Priorität:** niedrig.

### 2.5 e1RM mit RPE-Reserve ungedeckelt; synthetisches Kalibrier-RPE (`progression.py:133-143`, `training.js:1014-1031`)
- **Heute:** `session_e1rm` addiert `max(0, 10 - rpe)` Wiederholungen. Die 12-Wdh.-Grenze gilt nur für die tatsächlichen Wiederholungen, nicht für `reps + reserve`. Die API erlaubt RPE ab 0 (`main.py:242`; die Coach-Sitzung ab 1, `routes/coach.py:20`).
- **[Sim]:** 60×12: ohne RPE 84,0 · RPE 8: 88,0 · RPE 5: 94,0 · RPE 3: 98,0. Dazu schreibt der Kalibrier-Knopf der ersten Einheit RPE 6/8/10 als echte Satzdaten (`training.js:1021`), obwohl sie nur eine Tasten-Auswahl sind. Diese Werte gehen in e1RM-Vergleich, PR-Flag (`session_review.py:304-309`), Plateau- und RPE-Drift-Signale.
- **Problem:** Eine Epley-Schätzung jenseits von 12 Wiederholungen gilt als unzuverlässig (die App selbst deckelt `epley` bei 12). Über RPE wird die Grenze umgangen (`12 + 4 = 16`).
- **Empfehlung:** `reps + reserve` auf 12 deckeln, Reserve auf 0-5 begrenzen, Kalibrier-RPE nicht als RPE speichern (eigenes Feld oder `NULL`).
- **Aufwand:** klein. **Priorität:** mittel.
- **Korrektur zum ersten Bericht (1.4):** Dort steht, Anfänger-RPE inflationiere den e1RM. Steele et al. 2017 (Quelle im README) zeigt das Gegenteil: Wenig Erfahrene **unterschätzen** ihre Reserve um 4-5 Wiederholungen, melden also ein RPE, das zu hoch ist, und der RPE-basierte e1RM fällt dann eher **zu niedrig** aus. Die Empfehlung, RPE bei Anfängern nicht zu verwenden, bleibt trotzdem sinnvoll, die Begründung ändert sich (siehe Literatur-Check).

### 2.6 Hinweise und Claude-Text
- **RPE-Hinweis** (`:232-244`): ⌀ über alle Arbeitssätze der Einheit, nicht je Übung. Wer nur den letzten Satz je Übung mit RPE 9-10 einträgt (die App fragt nach dem letzten Satz), liegt im Schnitt über dem Ziel, obwohl die Arbeitssätze leichter waren. Mit Einschränkung, niedrig.
- **Reps-Hinweis** (`:289-297`): "alle Sätze über X Wdh." feuert auch bei einem einzigen Satz. Klein.
- **Warm-up-Hinweis** (`:347-358`), **Positionstoleranz**, **Satz-/Muskelbilanz** (`:312-327`): sinnvoll und gut begründet.
- **Claude-Text** (`workout_review.parse`, `:181-199`): kürzt und verwirft Struktur-Fehler, prüft aber nichts gegen die Fakten (z. B. "Bestleistung" ohne `pr`, "2,5 kg mehr" trotz Verbot im Prompt `:65-68`). Das Prompt-Verbot wird nicht erzwungen. Mit Einschränkung, niedrig: ein einfacher Filter für Zahlen-Steigerungsvorschläge oder ein `pr`-Abgleich wäre billig.
- **Zeitstempel-Vergleich** (`_history`, `:112-113`): ISO-Strings mit unterschiedlichen Formaten (`Z`, `+00:00`, mit/ohne Millisekunden) werden lexikografisch verglichen; bei gleicher Sekunde genügt die Id-Auflösung, über verschiedene Zeitzonen-Offsets hinweg wäre das falsch. Auf dem Pi bisher unkritisch, weil alles UTC geschrieben wird; nicht ausgeführt.

---

## 3. Plan-Struktur (`app/plan_structure.py`)

### 3.1 Absturz durch überschriebene Variable (`:326`, `:376`, `:426-427`)
- **Heute:** `_propose` bildet `short` als Liste von Muskelgruppen (`:326`). Im Zweig ohne Geschwistertag (`else:` ab `:350`) wird in der Schleife `short = ctx["target"][g] - m["week1"][g]` zugewiesen (`:376`), also eine Zahl. Bleibt `reasons` leer, steht später `', '.join(muscles.LABEL[g] for g in short)` (`:426-427`).
- **[Sim]** (`sim5.py`): Fortgeschritten, Ziel Aufbau, zwei Oberkörper-Tage ("OK A", "OK B", 5 Übungen je Tag) → `TypeError: 'int' object is not iterable` bei `plan_structure.py:427`. Ein OK/UK-Plan, ein Ganzkörper-Plan und ein Push/Pull/Beine-Plan laufen dagegen durch.
- **Folge:** `analysis.analyze` bricht ab. Aufrufer: `GET /api/plan/analyze` (Plan-Check), `coach.context` (`coach.py:189`) und damit der Coach-Chat (`coach_chat.context`) sowie das Tagesskript (`coach_daily.py:31`).
- **Wurzel:** Zwei verschiedene Dinge heißen `short`. Beheben: die Schleifenvariable umbenennen (z. B. `gap`).
- **Zweiter Fehler am selben Pfad:** `coach_daily.py:31` ruft `coach.context(pid)` außerhalb des `try` (`:35`). Ein Profil mit kaputtem Kontext beendet das Skript für alle weiteren Profile. Den Aufruf in den `try` ziehen und den Fehler wie die anderen zählen.
- **Test fehlt:** Es gibt keinen Test für einen Plan ohne Geschwistertag; ein Parametertest über typische Mini-Pläne (2 OK, 2 UK, Push/Pull ohne Beine) hätte das gefunden.
- **Aufwand:** klein. **Priorität:** hoch.

### 3.2 `apply` (`:563-655`)
- **Gut:** Fingerprint gegen Plan-Änderungen (`:568`), alles geprüft, dann in einer Transaktion geschrieben, Wochentags-Doppelbelegung mit Rücksicht auf Altlasten (`:625-627`), Profil-Wochentage nachgezogen (`:650-654`).
- **Randfälle [Sim, `sim2.py` S9]:** (1) Derselbe `exercise_id` zweimal im neuen Tag wird geschrieben ("Bankdrücken" doppelt am Tag X). (2) `target_weight` wird nicht geprüft (`:618`): Text `"abc"` landet in der Spalte, `GET /api/splits/…` antwortet trotzdem 200, die Plan-Seite würde den Text als Gewicht anzeigen. (3) Die Ops sind nicht an den Vorschlag gebunden: der Fingerprint deckt nur den Plan-Zustand ab, nicht den Inhalt der Ops. Weil der Server den Vorschlag nicht erneut berechnet, kann jede gültig geformte Op-Liste angewendet werden. Für eine Ein-Personen-App kein Risiko, wohl aber eine Lücke, wenn Ops je aus fremden Quellen kommen.
- **Empfehlung:** Doppelte Übung je Tag ablehnen, `target_weight` als Zahl 0-1000 prüfen (wie `SplitExerciseIn`), Ops optional per Hash an den Vorschlag binden.
- **Aufwand:** klein. **Priorität:** niedrig.

### 3.3 A/B-Split bei ungeraden Wochentagen (`:504-505`)
`wds[0::2]` / `wds[1::2]` ordnet drei Wochentage als A (Mo, Fr) und B (Mi). Das Wochenvolumen je Muskel bleibt gleich, aber Übungen, die nur in B stehen, kommen 1×/Woche statt 2×; ihre Progression verlangsamt sich. Der Vorschlagstext nennt das nicht. Niedrig, Hinweistext genügt.

### 3.4 Fachbasis
Der Docstring (`:9-11`) begründet "Wochenvolumen zählt, Häufigkeit kaum" mit "Pelland et al. 2026, Remmert et al. 2023" und dem Zusatz "solange die Sätze je Einheit nicht zu viele werden". Für Hypertrophie stimmt "Häufigkeit kaum", für **Kraft** zeigt Pelland (nach Zusammenfassungen) einen klaren Frequenzeffekt (siehe Literatur-Check); für Ziel "Kraft" sollte die Regel nicht gelten. Das Remmert-Zitat passt inhaltlich zu einer Remmert-Arbeit über das Volumen **je Einheit** (Preprint 2025 gefunden), nicht zu einer Frequenzstudie; das Jahr 2023 konnte ich nicht bestätigen. Ob die Arbeit die Obergrenze "nicht zu viele Sätze je Einheit" stützt, ist offen: die gefundene Zusammenfassung nennt eine positive Steigung des Volumens je Einheit für Kraft und Hypertrophie, das spricht nicht für eine harte Grenze. Das Zitatjahr bei Pelland (2026 hier, 2025 in `generate.py`) sollte vereinheitlicht werden.

### 3.5 Regeln: Tag ergänzen und Volumen verteilen (`_add_day`, `_rebalance`, `_place`) [Sim]
- **Ausgeführt** (`sim7.py`, zwei Tage OK Mo / UK Do, je 3 Sätze pro Übung, einmal Einsteiger, einmal Fortgeschrittener, einmal mit freien Tagen Mo/Di/Do/Fr): Der Auslöser "weniger Einheiten als empfohlen und große Muskeln unter Ziel" (`:262-265`) greift, die App schlägt als dritten Tag **OK B** vor. Wochentag Sa (ohne freie Tage) bzw. Fr (mit freien Tagen Mo/Di/Do/Fr, Di wird mit "Brust, Rücken" als Konflikt am Nachbartag des Montags markiert). Das ist fachlich sinnvoll (Abstand zu OK A, Erholung der großen Muskeln, `_place` `:58-75`), und der Vorschlag kann nur als ganzer angenommen werden.
- **Volumen:** Vorher/nachher je Woche: Brust 3 → 8 (Ziel 8), Rücken 3 → 8 (Ziel 9), Schultern 3 → 6, Bizeps 3 → 5, Trizeps 3 → 4. Die bestehenden Übungen werden nur gekürzt (Schulterdrücken 3 → 2 beim Einsteiger), der neue Tag bekommt das Fehlende. Die Verteilung folgt dem Block-Ziel (`want = max(Ist, Ziel)`, `:149`), nicht dem Ist: der Vorschlag **erhöht** das Volumen deutlich, wo der Plan unter dem Ziel lag.
- **Randfälle:** (1) Der Begründungstext (`:422-423`) lautet "verteilen sich auf mehr Einheiten – weniger Sätze am Stück", und der Haupttext "Das Volumen verteilt sich neu, statt sich zu verdoppeln" (`:452`); bei Brust 3 → 8 Sätzen ist das nicht, was passiert. Die tatsächliche Ursache, ein Plan unter dem Ziel, steht nur dann im Text, wenn keine andere Begründung greift (`:426`). (2) Die gewählte Variante für "Latzug" ist `Kabel-Pullover` mit **5** Sätzen: `_choose` (`:105-116`) nimmt nach SFR-Score mit Bonus für "gedehnte Position", obwohl die Übung als Hilfsübung (`ACCESSORIES`) abgewertet wird; sie ersetzt ein vertikales Ziehen durch eine Geraden-Arm-Bewegung. Das ist eine Setzung der Übungswahl, kein Fehler, aber 5 Sätze auf einer Hilfsübung sind der Deckel (`MAX_BASE_SETS`). (3) Nach `apply` steht der neue Wochentag auch in `profiles.train_weekdays` (`:650-654`): bewusst, aber der Nutzer wird im Text nicht darauf hingewiesen.
- **Nicht ausgeführt:** `_split_ab` mit echten Plänen, `_trim` bei überlangen Einheiten, Fälle mit `ctx["cycle"] != 1.0`, Frauen-/Fokus-Varianten.
- **Empfehlung:** Begründungstext aus der Volumenänderung ableiten ("Brust von 3 auf 8 Sätze pro Woche, bisher unter dem Ziel von 8"), Satzzahl neuer Hilfsübungen auf 3 begrenzen. **Aufwand:** klein. **Priorität:** niedrig.

---

## 4. KI-Anbindung (`app/ai.py`)

- **`validate_plan` (`:79-117`)**: streng und gut: Katalog-IDs, Tagezahl und Labels unverändert, 1-9 Übungen/Tag, keine Doppelten, Sätze 1-6, Wiederholungen 1-30 mit min ≤ max. Die Kontrolle in `api_wizard_refine` (`main.py:801-822`) vergleicht Plan-Check-Befunde vor/nach und wiederholt einmal. Das ist die richtige Architektur (KI schlägt vor, Regeln entscheiden).
- **Lücken:** (1) Beschwerden werden in `validate_plan` selbst nicht geprüft, sondern nur über den Befundvergleich im Plan-Check (`validate.py:75`); der Prompt sagt zwar "ersetze belastende Übungen", `catalog` (`generate.catalog()`, `main.py:806`) ist aber nicht nach Beschwerden gefiltert. (2) `rest_seconds` wird ungeprüft durchgereicht (`:108`; die API begrenzt sonst 30-300). (3) Grenzen sind uneinheitlich: 9 Übungen/Tag (`:20`) gegen 12 in `PlanDayIn` (`main.py:701`: ein manuell gebauter 10er-Tag wird bei `wizard/check` mit 400 "unpassende Zahl an Übungen" abgelehnt) und 6 Sätze gegen `MAX_BASE_SETS = 5` (`analysis.py:24`) und 10 in `plan_structure.apply`. (4) HTTP 400 wird als "eventuell ist das Guthaben aufgebraucht" gemeldet (`:58-59`), ein 400 kann jede ungültige Anfrage sein (z. B. zu großes Bild). (5) `max_tokens=2000` (`:186`) reicht für große Pläne knapp (6 Tage × 9 Übungen ≈ 1.600 Token plus Notizen, Schätzung, nicht gemessen); abgeschnittenes JSON wird als "nicht verwendbar" verworfen, der Regelplan bleibt, das ist sicher.
- **`read_measurement` (`:213-250`)**: sinnvoll: nur eindeutig lesbare Werte, `body.clean` filtert nach Bereich (`body.py:8-13`), Zukunftsdatum wird verworfen, nichts gespeichert. Hinweis: die Bereiche (Gewicht 25-350 kg) sind enger als die der manuellen Gewichtseingabe (siehe 7.2).
- **Priorität:** niedrig. **Aufwand:** klein je Punkt.

---

## 5. Übungsbibliothek und Bilder (`exercise_info.py`, `exercise_images.py`, `planner/catalog_data.py`)

### 5.1 Anleitungen (`exercise_info.py:17-312`)
Gelesen wurde jede der ~40 Anleitungen mit Fehlerliste. Sie sind weitgehend fachgerecht und gut formuliert (Bankdrücken Ellbogen ~45°, Schulterblätter, Beinpresse Knie ~90° ohne Abheben des Pos, Rudergerät Beine-Rücken-Arme, Hyperextension nicht überstrecken). Befunde:
- **Seitheben:** "Kleiner Finger leicht höher als der Daumen" (`:208`) ist ein umstrittener Hinweis (Innenrotation, gilt in der Praxis als schulterbelastender als eine neutrale Handhaltung). Als "bewährt" würde ich ihn nicht stehen lassen; eine Literaturquelle habe ich dafür nicht geprüft, daher nur als Hinweis. Niedrig.
- **Kniebeuge:** "Oberschenkel mindestens waagrecht" (`:133`), das Bild (`exercise_images.py:25`) zeigt `barbell_full_squat`, also tiefer. Kein Fehler, aber Text und Bild widersprechen sich leicht.
- **Russian Twist:** Fehlerliste nennt Rundrücken, aber keinen Hinweis auf Rückenbeschwerden; im Katalog ist `lower_back` als Belastung gesetzt (`catalog_data.py:112`), die Anleitung nicht. Klein.
- **Muskelzuordnung** (`MUSKELN`, `:317-378`): plausibel; `Dips Maschine` hat Trizeps als Hauptmuskel, `Dips` Brust (Variante, nachvollziehbar).
- **Korrekturen erreichen Bestandsdaten nie:** `apply` schreibt nur in leere Felder (`COALESCE`, `:389-403`). Eine hier korrigierte Anleitung bleibt in jeder bereits befüllten DB (auch auf dem Pi) alt, und gelöschte Einträge kommen beim nächsten Start zurück. Das schützt Eigenes, macht Fachkorrekturen aber unwirksam. Empfehlung: Versionsmarker je Übung oder "unveränderte Altwerte überschreiben" (Hash des ausgelieferten Textes mit dem gespeicherten vergleichen).

### 5.2 Bilder (`exercise_images.py`)
Zuordnung über den Namen (richtig, IDs unterscheiden sich je DB), Dateien werden nur geliefert, wenn beide Bilder da sind (`:126`). Stichprobe der Bilder (angesehen): `Bulgarian Split Squat` (hinterer Fuß auf der Bank, passt), `Hackenschmidt-Kniebeuge` (Maschine, passt), `Nordic Curl` → `natural_glute_ham_raise` (`:99`) zeigt kniend die Beinrückseiten-Übung an einer Glute-Ham-Raise-Bank, eine ähnliche, aber nicht dieselbe Ausführung wie ein freier Nordic Curl (leichte Abweichung, kein Fehler); `Knieheben hängend` → `knee_hip_raise_on_parallel_bars` (`:114`) habe ich **nur am Dateinamen** gelesen (Stützvariante an Barren), das Bild nicht angesehen. Alle übrigen ~100 Zuordnungen habe ich nicht einzeln angesehen. Niedrig.

### 5.3 Katalogdaten für Beschwerden (`catalog_data.py`)
- **Kontraindikationen** sind sinnvoll gesetzt (Kniebeuge: Knie + unterer Rücken, Kreuzheben: unterer Rücken + Hüfte, Dips: Schulter + Ellbogen). Auffällig: `Beinpresse` und `Hip Thrust` ohne Eintrag; `Beinheben hängend` ohne Hüfte/Rücken; Bereiche für Nacken, Sprunggelenk, Rippen fehlen (`muscles.INJURY_AREAS`). Das sind Setzungen, keine Fehler.
- **Verneinung fehlt:** `injuries_from` (`profile_model.py:18-25`) sucht nur Stichworte im Freitext. **[Sim]:** `"keine Knieprobleme"` → `{'knee'}`, `"Schulter ist wieder gut"` → `{'shoulder'}`. Wer seine Beschwerden als Freitext beschreibt ("Knie früher mal, jetzt okay"), bekommt dauerhaft keine Knie-Übungen im Plan, in Alternativen und bei Coach-Vorschlägen, ohne es zu merken. Empfehlung: Beschwerden als Auswahl-Chips speichern (die gibt es im Wizard laut Kommentar `:10`) und den Freitext nur als Notiz an den Coach geben, oder Wörter wie "kein/keine/gut/okay/früher" in derselben Klausel als Verneinung behandeln. Aufwand klein bis mittel. **Priorität:** mittel (wirkt unsichtbar auf die ganze Übungsauswahl).

---

## 6. Coach-Kontext und Muster (`coach.py`, `coach_patterns.py`, `scripts/coach_daily.py`)

### 6.1 Pause nach langer Abwesenheit wird nicht erkannt (`coach.py:154-168, 192-193, 253-256`)
- **Heute:** `workouts` umfasst nur das Fenster `min(Blockstart, heute − 6 Wochen)`. `pause_vor_letzter_einheit_tage` rechnet den Abstand der **letzten zwei Trainingstage in diesem Fenster**.
- **[Sim]:** Einheit vor 8 Wochen, neue Einheit gestern: `pause_vor_letzter_einheit_tage: None`, `trainings` enthält nur gestern, `tage_seit_letzter_einheit: 1`. Der Prompt verlangt das Würdigen der Rückkehr bei Pause ≥ 5 Tage (`:81-86`), kann es aber genau nach langer Pause nicht.
- **Empfehlung:** Abstand zur letzten Einheit **vor** dem Fenster separat per SQL holen (`MAX(started_at) WHERE started_at < Fenster`), nicht aus der Liste ableiten.
- **Aufwand:** klein. **Priorität:** mittel.

### 6.2 Tausch-Erkennung nach grober Gruppe (`coach_patterns.py:31-40`)
- **Heute:** Ersatz wird zuerst über gleiches `pattern`, dann über die grobe `muscle_group` ("beine", "arme", "ruecken", "schultern") gepaart. Die Auswertung der Einheit (`session_review._match`) verwendet dagegen die feine Gruppe (`PATTERN_GROUP`).
- **[Sim]:** Plan: Kniebeuge + Beinbeuger (hinten). Drei Einheiten mit Kniebeuge + Beinstrecker (vorne, nicht im Plan), Beinbeuger fehlt: `substitutions` meldet "Beinbeuger → Beinstrecker, 3 von 3". Der Coach soll "prüfen, ob der Ersatz dieselben Muskeln trifft", ein Datenfehler in der Quelle belastet damit den Prompt unnötig (die Beinrückseite wird hier nicht ersetzt, sondern ausgelassen und ein Quadrizeps-Satz ergänzt). Dasselbe bei Bizeps/Trizeps ("arme") und Latzug/Rudern ("ruecken", aber `pattern` unterscheidet).
- **Empfehlung:** In der zweiten Runde `session_review.group_of` statt `muscle_group` verwenden.
- **Aufwand:** klein. **Priorität:** niedrig (der Coach filtert danach noch).

### 6.3 `coach_daily.py`
Fehlerzählung und `--dry-run` sind gut. Außer 3.1 (Kontext außerhalb `try`): Wird das Skript am selben Tag zweimal gestartet (Timer plus manuell), schreibt es eine zweite Nachricht (`add_message` ohne Prüfung, `:51`), obwohl der Prompt "höchstens eine Nachricht, nur bei Neuem" verlangt; der Impuls wird dagegen überschrieben (`INSERT OR REPLACE`). Niedrig; ein `source='daily'`-Check auf heute genügt.

---

## 7. API-Validierung und Datenbank (`main.py`, `db.py`)

### 7.1 Einheiten (`main.py:237-254, 543-579`, `db.py:748-770`)
- **[Sim]:** `POST /api/workouts` mit `started_at="2027-03-01T10:00:00Z"`, `finished_at="2020-01-01T10:00:00Z"` → 200. `started_at="gestern"` → 200, und `progression.sessions` liefert "gestern" als Datum der letzten Einheit (der String sortiert hinter allen ISO-Daten). Beide Felder sind unvalidierte `Optional[str]`, `save_workout` übernimmt sie (`or now()`).
- **Problem:** Ein falsch gestellter Gerätewächter (Datum in der Zukunft) macht diese Einheit zur "letzten" für Progression, Wiedereinstieg (Lücke negativ, kein Wiedereinstieg), Serien und Coach-Kontext. Die anderen Endpunkte prüfen das (`routes/daily.py:_day` lehnt Zukunft ab, `main.py:637` für Körpergewicht), Einheiten nicht.
- **Ebenso:** `SetIn.reps` bis 1000 (`:240`), `weight` bis 1000, `rpe` ab 0 (`:242`). Ein Tippfehler (120 statt 12 Wdh.) verzerrt Plateau, Volumen, PR-Rangliste (`stats.py:91`, ohne die 12-Wdh.-Grenze) und Topf.
- **Empfehlung:** `started_at`/`finished_at` als ISO-Zeitpunkt parsen, `finished ≥ started`, nicht mehr als ~1 Tag in der Zukunft; Wiederholungen ≤ 100, RPE 1-10 (wie in der Coach-Sitzung). Einheitliche Modelle für Sitzung und Speichern.
- **Aufwand:** klein. **Priorität:** mittel.

### 7.2 Körpergewicht (`main.py:257-260, 631-638`) und Kalorien-Nachsteuerung
- **Heute:** `kg > 0, ≤ 500`. Bei Messungen (`body.RANGES`, `:9`) gilt 25-350.
- **[Sim]** (`nutrition.trend_adjustment`, Ziel Fitness, 6 stabile Wochenwägungen um 80,3 kg): ohne Ausreißer 0 kcal; ein einzelner Wert 82,0 kg (Wasser/Salz) als letzte Messung → **-120 kcal**; Tippfehler 8,2 kg (API: 200) → Steigung -10,3 kg/Woche und **+300 kcal** (Deckel). Der Wert bleibt in der Regression, bis er älter als 84 Tage ist oder manuell korrigiert wird.
- **Empfehlung:** Gleiche Bereichsprüfung wie bei Messungen (25-350), Sprung > 5 % gegenüber dem letzten Wert nachfragen ("ist das richtig?"), in der Regression einen robusten Schätzer (Theil-Sen/Median der Paarsteigungen) oder Ausreißerfilter verwenden. Das ergänzt den Befund "Trend-Nachsteuerung aus 3 Wägungen" aus Bericht 1 (4.2).
- **Aufwand:** klein bis mittel. **Priorität:** mittel.

### 7.3 `PATCH /api/workouts` (`:593-613`)
`UPDATE sets SET reps=?, weight=?` setzt **beide** Felder; ein Aufruf mit nur `reps` macht `weight` zu `NULL` **[Sim]** (`(8, None)`), `reps: 0` bleibt als Satz mit 0 Wiederholungen in der Einheit **[Sim]**. Die Oberfläche (`verlauf.js:166-171`) sendet immer beide Felder, der Fehler ist also nur über die API erreichbar; das leere Wiederholungsfeld wird zu `NULL` und der Satz bleibt stehen, statt zu verschwinden. RPE ist über diesen Weg nicht änderbar. Empfehlung: nur gesendete Felder ändern (`exclude_unset`), `reps ≥ 1` verlangen oder den Satz löschen. Niedrig.

### 7.4 Übungen sind global (`main.py:331-361`)
`PATCH`/`DELETE /api/exercises/{id}` prüfen kein Profil. Löschen einer Übung ohne Sätze entfernt sie aus **allen** Plänen aller Profile (`:359`); Ändern von `unit` oder `pattern` einer Übung mit Verlauf wertet alte Sätze neu (Zusatzgewicht gegen absolutes Gewicht, Muskelgruppe der Statistik). Bei zwei Profilen und einem gemeinsamen Katalog relevant; nicht ausgeführt. Empfehlung: `unit` und `pattern` sperren, sobald Sätze existieren; Löschen nur, wenn die Übung in keinem Plan steht (sonst archivieren). Niedrig.

### 7.5 Datenbank (`db.py`)
- **Migrationen** (`:361-374`): additive `ALTER TABLE`, idempotent, Defaults in SCHEMA und MIGRATIONS gespiegelt. Sinnvoll. `nutrition_auto INTEGER DEFAULT 1` (`:292`) schaltet für **bestehende** Profile die automatische Kalorienberechnung ein; bewusst oder nicht, steht nicht dabei.
- **Standardwerte:** `target_sets 3`, `8-12 Wdh.` (`:49-51`, `main.py:470-472`) für jede neue Übung unabhängig von Art/Muster, siehe 1.2. Seed `STARTER_SPLIT` (`:488-498`) gibt Anfängern "Klimmzüge 4×5-8" und "Bankdrücken 4×6-8" vor (Setzung für den ersten Start, nur beim ersten Anlegen).
- **Idempotenz:** `client_id` je Einheit; nach `DELETE` (`delete_row`, `:735-737`) ist die `client_id` weg, ein verspätet nachgesendeter Entwurf desselben Geräts legt die Einheit **neu** an. Randfall nach Offline-Betrieb; nicht ausgeführt.
- **Backup** (`:12, 613-632`): täglich `VACUUM INTO`, 14 Tage Aufbewahrung, Ziel `backups/` neben der DB, vom Deploy ausgenommen (`deploy/pi-deploy.sh:17`). Die Doku (`main.py:38-39`) begründet das Backup mit "einzelne SD-Karte", die Kopie liegt aber auf derselben Karte; ein Kartendefekt nimmt beides mit. Ich habe in `deploy/` keine Kopie auf ein anderes Gerät gefunden (nur die ausgeschlossenen Pfade gesehen, nicht die Pi-Konfiguration). Empfehlung: wöchentlicher Abzug auf den Mac (`rsync` über Tailscale) oder `/api/export`-CSV regelmäßig ziehen. Aufwand klein.
- **Katalog-/Info-Seeds** (`_catalog_v2`, `catalog.apply`, `exercise_info.apply`): Eigenes bleibt (gut), aber Korrekturen an Seeds greifen nie (5.1), und ein vom Nutzer gelöschtes Muster wird beim nächsten Start neu gesetzt (`pattern IS NULL`, `:548`).
- **Topf** (`rewards.py`): Der Stand wird aus Einheiten gerechnet; wird eine bereits bezahlte Einheit gelöscht, sinkt `earned` unter `spent`, und der Saldo kann negativ werden (nicht ausgeführt, aus `balance` `:36-38` abgeleitet). Niedrig.
- **Export** (`export.py:12-20`): Spalte "Datum" ist der UTC-Zeitstempel (`COALESCE(started_at, finished_at)`), nicht das Ortsdatum; eine Einheit um 00:30 erscheint mit dem Vortag. Niedrig.

---

## 8. Cardio-Tabelle (`activity.py:7-17`)
Die MET-Werte stimmen größtenteils mit dem Compendium 2011 überein (Details im Literatur-Check). `cardio_kcal` ist brutto (MET × kg × h), siehe Bericht 1 (4.4). Standardgewicht 75 kg ohne Eintrag (`:18`). Sinnvoll.

---

## Literatur-Check

Gesucht und gelesen am 2026-11-17. "Quelle gelesen" bedeutet: Seite oder Abstract abgerufen; "Sekundär" bedeutet nur über eine Zusammenfassung belegt; "nicht geprüft" ist ausdrücklich so gemeint.

| Aussage (App / Bericht 1) | Urteil | Befund und Beleg |
|---|---|---|
| **Coleman 2024:** eine Woche Deload bringt keinen Vorteil für Muskelwachstum, Unterkörperkraft eher schlechter | **bestätigt**, mit Präzisierung | PeerJ 12:e16777, 39 junge Erwachsene (überwiegend Männer), 9 Wochen hochvolumig; Gruppe mit einer Woche **vollständiger Trainingspause** nach Woche 4 gegen Dauertraining. Dauertraining: mehr isometrische und dynamische Unterkörperkraft; Muskelgröße, Ausdauer, Leistung ohne relevanten Unterschied. Autoren warnen vor Übertragung auf Deloads mit reduziertem Volumen oder Intensität; der Deload war nach vier Wochen fix, nicht bedarfsgesteuert. Ableitung "erzwungener Deload in Woche 8 ist unnötig": **teilweise** (ein RCT, kurz, Pause statt Volumenreduktion). https://pubmed.ncbi.nlm.nih.gov/38274324/ · https://peerj.com/articles/16777 |
| **Bell et al.** Deloading-Delphi (README) | **teilweise** | Existenz und Design bestätigt: Delphi-Konsens mit 34/29/21 Trainern in drei Runden, Sports Med Open 2023, doi 10.1186/s40798-023-00633-0 (Konsens-Definition: Phase reduzierter Belastung zur Erholung und Vorbereitung). Das README verlinkt aber ein **anderes** Dokument (`shura.shu.ac.uk/35313`, "A Practical Approach"), das ich nicht geöffnet habe. https://pmc.ncbi.nlm.nih.gov/articles/PMC10511399/ |
| **Detraining, Bosquet 2013:** Kraft bleibt bei jungen Trainierten etwa 3-4 Wochen weitgehend erhalten | **bestätigt** (sekundär) | Meta-Analyse, 103 Studien. Laut Stronger by Science: bis 28 Tage "mostly unaffected" (g < 0,2), danach beschleunigt; Ältere (≥ 65) etwa doppelt so große Verluste (g 0,76 gegen 0,31), Verlust vermutlich ab ~2 Wochen. Abstract: max. Kraft SMD -0,46, Dosis-Wirkung mit der Dauer. Das Original-PDF habe ich nicht gelesen. https://www.strongerbyscience.com/detraining/ · https://pesquisa.bvsalud.org/bvsms/resource/pt/mdl-23347054 |
| **Mujika & Padilla 2000** (Bericht 1, 1.2) | **nicht belegt** (nicht prüfbar) | Nur als Literaturverweis auf der Stronger-by-Science-Seite gefunden, dort für Ausdauer-/Teamsport-Detraining zitiert; Zahlen konnte ich nicht bestätigen. Ich nehme die Zuordnung "Kraft nach 3-4 Wochen erhalten" aus Bericht 1 für diese Arbeit zurück, sie trägt Bosquet. |
| **Wiedereinstieg 93 % ab 15 Tage / 87 % ab 29 Tage** (`progression.py`) | **nicht belegt** (Setzung) / **teilweise** plausibel | Keine Quelle nennt diese Prozente. Bosquet: bei Jüngeren unter ~4 Wochen kaum Kraftverlust, der 7-%-Abschlag ab Tag 15 ist also eher vorsichtig. Stronger by Science schätzt die Wiederholungs-Rückgewinnung auf etwa die Hälfte der Pausendauer (Spanne 1/3-2/3), was für eine schnellere Rampe (Bericht 1, 1.2) spricht; das ist eine Schätzung des Autors. |
| **Volumenlandmarken** (MV/MEV/MAV/MRV je Muskel, `muscles.py:10-21`) | **teilweise** | Rahmen stammt von Renaissance Periodization (Israetel). Der RP-Artikel nennt selbst keine Muskel-Tabelle: MV "typisch ~6 Sätze je Muskel/Woche" bei ≥ 2×/Woche, MRV Trizeps 18 (nur direkte Sätze), "not gospel", individuell verschieden. Die im README verlinkte Seite (thestrengthequation.com) nennt allgemein MV 4-8, MEV 8-12 und MAV je Muskel (Brust 12-20, Rücken 14-22, Schultern 14-22, Bizeps/Trizeps 10-18, Quads 12-18, Hamstrings/Glutes 10-16, Waden 8-16), keine MRV. Die App-MAV liegen darin; die App-MEV für Schultern 6, Arme 5, Beinrückseite 6, Po 4, Waden 6 liegen **unter** 8-12 (mit Verweis auf indirekte Sätze begründet, Setzung). Ergebnis: plausibel, aber Setzungen, keine Studienwerte. https://rpstrength.com/training-volume-landmarks-muscle-growth/ · https://thestrengthequation.com/post/volume-landmarks.html |
| **"10-20 Sätze/Woche"** (`volume_plan.py:5`, "Schoenfeld, abnehmender Nutzen ab 12-20") | **teilweise** | Existenz der Meta-Analyse (Schoenfeld, Ogborn, Krieger 2017, J Sports Sci) bestätigt, die Zahlen je Satzklasse konnte ich nicht lesen (PubMed-Abstract blockiert). Pelland et al. (Sports Med, online Dezember 2025): Volumen mit graduell abnehmendem Ertrag (Sekundärzusammenfassungen). |
| **Frequenz ≥ 2×/Woche** (`splits.py:8`, `generate.py:26`) | **teilweise** | Das README verlinkt Schoenfeld, Grgic, Krieger 2019 (PubMed 30558493): bei gleichem Volumen **kein** bedeutsamer Frequenzeffekt auf Hypertrophie (nach Zusammenfassung). Pelland: Frequenz für Hypertrophie vernachlässigbar, für **Kraft** klarer Vorteil (Sekundärzusammenfassung). Die Regel "mindestens 2×" ist damit für Kraftziele gut belegt, für Hypertrophie eine Verteilungsfrage. https://pubmed.ncbi.nlm.nih.gov/30558493/ |
| **Zitat "Remmert et al. 2023"** (`plan_structure.py:9-11`: Volumen zählt, Sätze je Einheit nicht zu viele) | **teilweise** (Inhalt passt, Jahr unbestätigt) | Der Docstring stützt mit Remmert die Aussage zu Sätzen **je Einheit**, nicht zur Frequenz. Gefunden: ein Remmert-Preprint "Is There Too Much of a Good Thing? Meta-Regressions of the Effect of Per-Session Volume on Hypertrophy and Strength" (2025, Zusammenfassung: positive Steigung für Volumen je Einheit, das stützt eine Obergrenze nicht eindeutig) sowie Remmert, Lauersen & Zourdos 2023 (Perceptual and Motor Skills) zur **RIR-Genauigkeit**. Ob "2023" eine andere Fassung meint, konnte ich nicht klären. "Pelland 2026" (`plan_structure.py:10`) und "Pelland 2025" (`generate.py:26,32`): online im Dezember 2025, das Heft kann 2026 sein, die Schreibweise sollte einheitlich sein. Keine gesicherte URL: der Preprint-Treffer stammt aus einer Suchzusammenfassung, nicht aus einer geöffneten Seite. |
| **MET-Werte Cardio** (`activity.py:7-17`) | **bestätigt** (mit Ausnahmen) | Verglichen mit dem Compendium 2011 (PDF-Text ausgewertet): Laufen 9,8 (6 mph) ✓, Laufband 9,0 (5,2 mph) ✓, Gehen 3,5 ✓, Wandern 6,0 ✓, Radfahren 7,5 ("general") ✓, Spinning 8,5 (RPM-Klasse) ✓, Rudergerät 7,0 (100 W) ✓, Crosstrainer 5,0 ✓, Stepper 9,0 ✓, Fußball 7,0 (casual) ✓, Tanzen 5,0 (Low-Impact-Aerobic) ✓. **Abweichend/ohne exakten Code:** Schwimmen 7,0 (Compendium: 5,8 langsam, 9,8 schnell, Mittelwert), HIIT 8,0 (entspricht "calisthenics/circuit, vigorous" 8,0), Seilspringen 11,0 (Compendium 8,8 langsam / 11,8 mittel / 12,3 schnell). **Krafttraining MET 5** (`nutrition.py:33`, Kommentar dort: "kräftig" nach Compendium; kräftig wäre 6,0): Compendium 02054 (mehrere Übungen, 8-15 Wdh.) **3,5**, 02052 (Kniebeugen) 5,0, 02050 (vigorous) 6,0: 5 ist also eher die Obergrenze für übliche Einheiten (bestätigt den Verdacht aus Bericht 1, 4.1). Die Tabelle von 2011 wurde geprüft, die 2024-Aktualisierung nicht. https://fitmum.ku.dk/2011_Compendium_of_Physical_Activities.pdf |
| **EFSA-Trinkmengen** (`nutrition.py:416-417`: ~2,5 l Männer, ~2,0 l Frauen) | **bestätigt**, mit Zuordnungsfehler | EFSA 2010: AI 2,0 l (Frauen) / 2,5 l (Männer) **Gesamtwasser inkl. Nahrung**, gültig bei moderatem Klima und PAL 1,6. Der Getränkeanteil liegt laut einer Sekundärtabelle bei ~80 % (Männer 2,0 l, Frauen 1,6 l). Die App nutzt die Gesamtwerte als Fallback-**Trinkziel** (Fehler um rund 20 %). Der Kommentar "EFSA/ACSM-Bereich 30-35 ml/kg" (`:415`) ist **nicht belegt**: EFSA nennt absolute Werte, keinen ml/kg-Bereich; die ACSM-Angabe habe ich nicht geprüft. https://doi.org/10.2903/j.efsa.2010.1459 · https://core.ac.uk/download/13780775.pdf |
| **Eiweiß 1,6-2,2 g/kg** (App, `nutrition.py:57-59`) | **bestätigt** | Morton 2018 (BJSM, 49 Studien): Plateau bei ~1,6 g/kg/Tag bei Gesunden **ohne** Kaloriendefizit. ISSN 2017: 1,4-2,0 g/kg; im Defizit bei Trainierten 2,3-3,1 g/kg **fettfreie Masse** (Helms 2014). Die App-Werte (Fitness 1,6, Aufbau/Kraft 1,9, Abnehmen 2,2 pro kg Körpergewicht) liegen im belegten Bereich; die Bezugsgröße unterscheidet sich (Gewicht gegen fettfreie Masse). https://pubmed.ncbi.nlm.nih.gov/28698222/ (Morton) · https://doaj.org/article/fcc34534a75d466aa37abda0042df7a7 (ISSN 2017) · https://jissn.biomedcentral.com/track/pdf/10.1186/1550-2783-11-20 (Helms 2014) |
| **Fasten-Eiweiß-Tipp 1,2-1,6 g/kg** (`fasting_advice.py:81`) | **teilweise** | Obergrenze entspricht dem Morton-Plateau; die Untergrenze 1,2 liegt unter dem, was für Trainierende belegt ist (1,4-2,0 ISSN). Widerspricht dem Ernährungsrechner (Bericht 1, Abschnitt 6). |
| **Defizit 0,25 / 0,5 / 0,75 % KG/Woche**, Korridor -1,0 bis -0,25 % (`nutrition.py:41-44`, `body.py` `GOAL_RATE`) | **bestätigt** (Athleten) / **teilweise** (Allgemeinbevölkerung) | Helms 2014: 0,5-1 % KG/Woche, Diäten > 2-4 Monate schonen Magermasse eher als kurze, aggressive; Garthe 2011: 0,7 % gegen 1,4 %/Woche, langsamer besser für Magermasse, aber mit weniger Trainingsvolumen in der schnellen Gruppe (Störfaktor). Beides für trainierte Sportler; nur über Zusammenfassungen gelesen. Der App-Standard (0,5 %) liegt am unteren Rand der Spanne, "zügig" (0,75 %) mittendrin. 7700 kcal/kg Fett: Setzung, nicht geprüft. https://pmc.ncbi.nlm.nih.gov/articles/PMC4033492 |
| **Fasten/TRE: Nutzen** (Bericht 1, 6) | **teilweise** | Liu 2022 (NEJM, 139 Erwachsene mit Adipositas, 12 Monate): TRE plus Kalorienrestriktion nicht besser als Kalorienrestriktion allein (-8,0 gegen -6,3 kg, nicht signifikant). Lowe 2020 (JAMA Intern Med, 116 Erwachsene, 12 Wochen): kein Gewichtsvorteil gegen feste Mahlzeitenzeiten; im Metabolik-Teilkollektiv **Abnahme der appendikulären Magermasse** unter TRE (Autoren mahnen zur Vorsicht). Meta-Analysen uneinheitlich: Nutr Rev 2026: -0,86 kg Magermasse; Frontiers Nutr 2025 und Diabetes Metab Syndr 2024: keine signifikante Magermassenänderung. Fazit: kein belegter Vorteil gegenüber Kalorienzählen; Wirkung auf Muskelmasse unklar. Die vorsichtigen Deckel der App (Aufbau max. 16:8, 14:10 bei fehlenden Angaben) passen dazu. https://mdedge.com/clinicalendocrinologynews/article/253923/obesity/study-fasting-plus-calorie-counting-offered-no (Liu, Zusammenfassung) · https://cm.healio.com/news/primary-care/20200928/study-results-challenge-effectiveness-of-intermittent-fasting-protocol (Lowe, Zusammenfassung) · https://www.frontiersin.org/journals/nutrition/articles/10.3389/fnut.2025.1664412/pdf (Meta-Analyse 2025); die Meta-Analysen von 2024 und 2026 habe ich nur als Suchzusammenfassung gesehen, ohne gesicherte URL |
| **RIR-Genauigkeit: Anfänger schätzen 4-5 Wdh. daneben** (`progression.py:204-207`, README) | **teilweise** | Steele et al. 2017 (PeerJ 5:e4105, im README verlinkt): wenig Erfahrene (< 1,5 Monate) **unterschätzen** die möglichen Wiederholungen um ~4-5, Erfahrene (> 36 Monate) um ~1-2; Standardfehler 2,6-3,4 Wdh. Spätere Arbeiten (Zourdos 2021, Remmert/Lauersen/Zourdos 2023) fanden Trainingsalter **nicht** als Vorhersagefaktor, wichtiger sind Nähe zum Muskelversagen und Satzlänge (Sekundärzusammenfassung). Richtung: zu groß geschätzte Anstrengung (siehe Korrektur in 2.5). https://pmc.ncbi.nlm.nih.gov/articles/PMC5712461/ |
| **Gedehnte Position** (`catalog_data.py:149`: "Maeo 2021, Kassiano 2023") | **teilweise bis bestätigt** | Kassiano 2023 (J Strength Cond Res; 42 Frauen, 8 Wochen): Wadenheben mit Teilbewegung in der gedehnten Anfangsposition mehr Gastrocnemius-Wachstum (+15,2 %) als volle Bewegung (+6,7 %). "Maeo 2021" passt vermutlich zur Beinbeuger-Studie (nach Sekundärquellen: Maeo 2021, Beinbeuger-Training in gedehnter gegen verkürzte Länge; `Beinbeuger sitzend` steht in `LENGTHENED`), das Original habe ich nicht geöffnet. Zusätzlich gibt es die Trizeps-Studie (Überkopf gegen neutral, der Überkopfarm wuchs trotz 34-39 % weniger Gewicht mehr), die Sekundärquellen als Maeo **2023** führen; sie stützt `Trizeps über Kopf` in derselben Liste. https://pubmed.ncbi.nlm.nih.gov/37015016/ |

Zusätzlich aus Bericht 1: Die beiden Aussagen "Dehydration kostet messbar Kraft ab 2 %" und "8.000-10.000 Schritte verbrennen mehr als die meisten Cardio-Einheiten" (`coach_chat.py:159,163`) habe ich nicht erneut geprüft, sie bleiben "nicht belegt".

---

## Nicht geprüft

- **Reale Daten:** Es wurden keine Live-Daten gelesen (`fitness.db` im Projekt blieb unberührt; sie hat laut Bericht 1 ein älteres Schema, die Live-Daten liegen auf dem Pi). Alle **[Sim]**-Aussagen stammen aus synthetischen Daten in einer temporären DB (Skripte `sim1.py`, `sim2.py`, `sim5.py`, `sim6.py`, `sim7.py` im Scratchpad); die Häufigkeit der Fehler im echten Betrieb ist damit unbekannt, vor allem, wie oft ein Plan ohne Geschwistertag (3.1) real vorkommt.
- **Nicht ausgeführt, nur aus dem Code gelesen [Code]:** Vergleich mit Deload-Vorgängern (2.3), RPE-⌀ je Übung (2.6), Zeitstempel-Vergleich über Zeitzonen (2.6), Löschen/Ändern globaler Übungen (7.4), negativer Topf-Saldo (7.5), `client_id`-Wiederkehr nach Löschen (7.5), 3-Wochentage-A/B-Split (3.3), drei gleichzeitige `claude`-Prozesse (1.5).
- **Gar nicht oder nur oberflächlich gelesen:** `food_ai.py`, `food_catalog.py`, `recipes.py`, `portions.py` (in Bericht 1 überflogen), `export.py` (nur die ersten 30 Zeilen), `routes/nutrition.py` (nur Feldgrenzen), `routes/body.py`, `routes/rewards.py` (nur Feldgrenzen), `routes/planner.py`, `analysis.py`, `splits.py`, `validate.py` (nur die Beschwerden-Zeile). Frontend-Dateien aus Bericht 1 unverändert ungeprüft. Bilder: nur 3 von ~100 angesehen.
- **Einzelne Zahlen nicht nachgerechnet:** Token-Schätzung für `max_tokens=2000` (4), Dauer-Erwartung 27 Minuten (`volume_plan.py:17-18`, nur der Hinweistext), Mifflin-St-Jeor und Katch-McArdle (Formeln und Genauigkeitsbehauptung im Docstring `nutrition.py:72`), Epley-Formel, 7700 kcal/kg.
- **Literatur:** Primärquellen gelesen nur teilweise. Von den Zahlen oben habe ich **Coleman 2024** (Zusammenfassung der Suchtreffer), **Steele 2017** (Seite gelesen), das **Compendium 2011** (PDF-Text) und die **RP-/Strength-Equation-Seiten** direkt, alles andere über Abstracts oder Sekundärzusammenfassungen (Stronger by Science, Presse, Blogs), und die Zusammenfassung von Pelland et al. stammt aus Sekundärquellen (Springer-Seite war nicht abrufbar). **Nicht geprüft:** Schoenfeld et al. 2016 (Frequenz, Satzpausen 3 gegen 1 Minute), Schoenfeld/Ogborn/Krieger 2017 (Zahlen je Satzklasse), Simão et al. 2012 (Reihenfolge), ACSM 2009, Mujika & Padilla 2000 (Inhalt), die Bell-"Practical Approach"-PDF des READMEs, die 2024er Compendium-Aktualisierung, und alle Wertaussagen im Fasten-Berater (`fasting_advice.py`), die über Eiweiß und TRE-Nutzen hinausgehen.
- **Vorschläge, die meine eigenen Setzungen sind** (keine Leitlinien): Rundung auf `schritt_kg` und ± 25 %-Fenster für `saetze`-Vorschläge (1.3), Dauer-Grenze 4 h (2.4), Deckel der RPE-Reserve auf 5 (2.5), Plausibilitätsband 25-350 kg und 5-%-Sprung (7.2), 1 Backup-Kopie wöchentlich (7.5).

Quellen: https://pubmed.ncbi.nlm.nih.gov/38274324/ · https://peerj.com/articles/16777 · https://pmc.ncbi.nlm.nih.gov/articles/PMC10511399/ · https://www.strongerbyscience.com/detraining/ · https://pesquisa.bvsalud.org/bvsms/resource/pt/mdl-23347054 · https://rpstrength.com/training-volume-landmarks-muscle-growth/ · https://thestrengthequation.com/post/volume-landmarks.html · https://pubmed.ncbi.nlm.nih.gov/30558493/ · https://fitmum.ku.dk/2011_Compendium_of_Physical_Activities.pdf · https://doi.org/10.2903/j.efsa.2010.1459 · https://core.ac.uk/download/13780775.pdf · https://pubmed.ncbi.nlm.nih.gov/28698222/ · https://doaj.org/article/fcc34534a75d466aa37abda0042df7a7 · https://jissn.biomedcentral.com/track/pdf/10.1186/1550-2783-11-20 · https://pmc.ncbi.nlm.nih.gov/articles/PMC4033492 · https://mdedge.com/clinicalendocrinologynews/article/253923/obesity/study-fasting-plus-calorie-counting-offered-no · https://cm.healio.com/news/primary-care/20200928/study-results-challenge-effectiveness-of-intermittent-fasting-protocol · https://www.frontiersin.org/journals/nutrition/articles/10.3389/fnut.2025.1664412/pdf · https://pmc.ncbi.nlm.nih.gov/articles/PMC5712461/ · https://pubmed.ncbi.nlm.nih.gov/37015016/

---

## Umsetzungsliste (nach Priorität)

**Hoch**
1. `plan_structure._propose`: Schleifenvariable `short` (`:376`) umbenennen; Test für Mini-Pläne ohne Geschwistertag; `coach_daily.py`: `coach.context` in den `try`. *Klein.* Behebt den Ausfall von Plan-Check, Chat und Tages-Coach (3.1).

**Mittel**
2. Coach-Vorschläge prüfen: Muster/Muskelgruppe, Beschwerden (`generate.usable`), keine Cardio-Übungen; Katalog im Prompt vorfiltern (1.1). *Klein.*
3. Übungswechsel setzt Reps/Pause neu und leert `target_weight`, einheitlich für Chat, PATCH und Plan-UI (1.2). *Klein bis mittel.*
4. Auswertung: Block per Einheitsdatum (oder Zielwerte bei der Einheit speichern), Satzzählung nur für geplante Übungen, Vergleichskontext (Deload/Abstand) (2.1-2.3). *Mittel.*
5. `injuries_from`: Verneinung berücksichtigen oder Chips statt Freitext (5.3). *Klein bis mittel.*
6. Einheiten-API validieren (Zeitstempel, `reps` ≤ 100, RPE 1-10), Körpergewicht 25-350 mit Sprung-Rückfrage, robuster Trend (7.1, 7.2). *Klein bis mittel.*
7. e1RM: `reps + reserve` deckeln, Kalibrier-RPE nicht als RPE speichern (2.5). *Klein.*
8. Coach-Kontext: Abstand zur letzten Einheit außerhalb des 6-Wochen-Fensters (6.1); `saetze`-Vorschläge begrenzen und runden (1.3). *Klein.*

**Niedrig**
9. `apply_action` robust gegen gemischte Vorschläge, `plan_id`-Typprüfung (1.4, 1.5); `apply`: doppelte Übung und `target_weight` prüfen (3.2). *Klein.*
10. Coach-Tausch-Erkennung auf feine Muskelgruppe (6.2); Tagesskript-Doppelstart (6.3); Dauer-Hinweis bei vergessenem Beenden (2.4). *Klein.*
11. Literatur-Zitate prüfen/vereinheitlichen: Remmert-Jahr, "Pelland 2026" gegen "2025", EFSA-Kommentar `nutrition.py:415`, Fallback-Wasserziel nur Getränkeanteil; Frequenz-Regel für Ziel Kraft getrennt begründen (Literatur-Check). *Klein.*
12. Übungsbibliothek: Seitheben-Hinweis überdenken, Bild für Nordic Curl, Versionsmarker für Seed-Texte (5). *Klein.*
13. Backup auf ein zweites Gerät, globale Übungen schützen (7.4, 7.5). *Klein.*
