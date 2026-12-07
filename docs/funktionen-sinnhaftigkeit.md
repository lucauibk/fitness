# Fitness-App: fachliche Sinnhaftigkeit der Funktionen und Regeln

Stand: 2026-11-17. Geprüft wurde der echte Code in `/Users/lucasturz/Projects/fitness` (Zeilenangaben beziehen sich auf diesen Stand). Nicht Design, nicht Code-Qualität, sondern: **Tut die Regel im jeweiligen Verlauf etwas Passendes?**
Aussagen, die ich durch Ausführen des Codes belegt habe (Testdaten in einer temporären DB, `fitness.db` unverändert), sind mit **[Sim]** markiert. Aussagen aus Fachwissen oder Literatur sind als solche gekennzeichnet, Unsicherheit steht dabei.

## Kurzfazit

1. **Deload ist an den Kalender gekoppelt, nicht an tatsächliches Training.** Blockwoche = Kalenderwoche seit Blockstart (`blocks.py:98-115`). Es gibt keine Prüfung, ob in den Wochen davor überhaupt trainiert wurde. Wer in 7 Wochen nur einmal pro Woche trainiert, bekommt in Woche 8 trotzdem die Entlastung (`autoregulate.py:62,180`) **[Sim C]**.
2. **Ohne Daten wird "alles in Ordnung" behauptet.** Fehlen Signale (weil nichts trainiert wurde), verlängert die App den Block mit dem Text "Leistung und Anstrengung passen noch" (`autoregulate.py:180-186`) **[Sim A/C]** und setzt nach einer Pause die Spitzenwoche (RIR 1) auf die Rückkehrwoche.
3. **Die Deload-Signale lösen auch bei gesundem Training aus.** "Leistung sinkt" (`autoregulate.py:108-110`) feuert nach jeder planmäßigen Gewichtssteigerung, weil Epley-e1RM ohne RPE sinkt, wenn die Wiederholungen auf den unteren Bereich zurückspringen. Zusammen mit "Stillstand" (`:112`, zählt auch "oberes Ende erreicht" als Stillstand) wird in **Woche 3** ein Deload vorgezogen **[Sim 2]**. Dieser Fehler hat nichts mit Pausen zu tun und betrifft jeden Nutzer.
4. **Nach der Rückkehr aus einer Pause ist "Leistung sinkt" ausgelöst**, weil die App selbst die Last um 7-13 % senkt (`progression.py:229-233`) **[Sim 4]**. Dazu kommt Muskelkater nach dem Comeback (Signal Nr. 2) und der Deload sitzt direkt nach der Rückkehr.
5. **Nach einem Deload baut die App von der Deload-Last aus auf** (`progression.py:218,252`): ≥ 3 Einheiten, bis die Last vor dem Deload wieder erreicht ist **[Sim 3]**.
6. **Ernährung:** Die automatische Kalorien-Nachsteuerung (`nutrition.py:134-153`, bis ±300 kcal) wirkt auf Basis von nur 3 Wägungen über 3 Wochen (`body.py:156-157`) und prüft nicht, ob überhaupt nach Ziel gegessen wurde. Ausgelassene Trainingstage bekommen weiter das Trainingstag-Ziel (`nutrition.py:241-249`).
7. **Readiness:** Schon "alles normal + leichter Muskelkater" (55) oder "Schlaf 2" (53) fällt auf "leichter" und streicht bei jeder Übung einen Satz (`readiness.py:75-102`); ein zusätzlicher Deload kann daraus 1 Satz machen. Die berichtete Satzbilanz der Einheit nennt das danach "weniger Sätze als geplant".
8. Weitere Inkonsistenzen mit Wirkung auf Motivation: Abzeichen "Bestleistungen" zählt jeden Satz (`activity.py:134-141`), Serien zählen Mobility als Training, Streak bricht bei einem um einen Tag verschobenen Termin.

Gesamteindruck: Die Einzelregeln (Doppelprogression, Wiedereinstieg-Faktoren, Volumen-Landmarken, Ernährungsrechnung) sind überwiegend fachlich vernünftig. Die Probleme entstehen dort, wo Regeln **ohne Blick auf Zeitabstände und Trainingsdichte** laufen.

---

## Übersicht

| Bereich | Funktion/Regel | Urteil | Priorität |
|---|---|---|---|
| Deload | Deload = letzte Kalenderwoche des Blocks, unabhängig von Trainingsdichte | Fehler | hoch |
| Deload | Verlängerung "Leistung und Anstrengung passen noch" ohne Datenlage; erzwungener Deload in Woche 8 | Fehler | hoch |
| Deload | Signal "Leistung sinkt" (e1RM-Trend über 3 Einheiten) | Fehler | hoch |
| Deload | Signal "Stillstand" zählt "oberes Ende erreicht" mit | Fehler | hoch |
| Deload | Signale ohne Zeitfenster (Muskelkater, Verlauf der letzten 3 Einheiten) | fragwürdig | hoch |
| Deload | Deload-Zweig überstimmt Wiedereinstieg-Logik in `recommend` | mit Einschränkung | mittel |
| Block | RIR-Rampe läuft kalendarisch weiter (Rückkehr in RIR-1-Woche) | Fehler | hoch |
| Block | Woche 1 beginnt am Montag der Erstellungswoche (Teilwoche) | mit Einschränkung | niedrig |
| Block | Blocklänge Einsteiger 6 Wochen, RIR-Rampe bis 1 für Anfänger | mit Einschränkung | niedrig |
| Progression | Nach Deload von Deload-Last aus weiter | Fehler | hoch |
| Progression | Wiedereinstieg 93 % / 87 % ab 14 / 28 Tagen | mit Einschränkung | mittel |
| Progression | "Mindestens ein Schritt leichter" ergibt bis 25 % statt 7-10 % | Fehler | mittel |
| Progression | Pausen-Erkennung nach letztem Training gesamt, nicht je Übung | mit Einschränkung | niedrig |
| Progression | Doppelprogression, Rücksetzen, Anfänger linear | sinnvoll | - |
| Erfahrung | `infer_experience` nur aufwärts, ohne Aktualität | mit Einschränkung | mittel |
| Startgewichte | Kaltstart 50 % / 60 % des Schätz-e1RM, Kalibrierung ±10 % | sinnvoll | niedrig |
| Readiness | Score-Schwellen: schon leichte Abweichung = "leichter" | fragwürdig | mittel |
| Readiness | -1 Satz je Übung, "erholung" wie "leichter", Stapelung mit Deload | mit Einschränkung | mittel |
| Readiness | -5 % Gewicht auf 0,5 kg gerundet, nicht auf Geräteschritt | Fehler (klein) | niedrig |
| Readiness | Satzbilanz der Auswertung ignoriert Readiness-Kürzung | Fehler | mittel |
| Statistik | `ready_to_raise` und Coach-Steigerungen ignorieren Deload | mit Einschränkung | niedrig |
| Statistik | Wochen-Serie `frequency` (≥ 1 Einheit) vs. Serie in `activity` | mit Einschränkung | niedrig |
| Aktivität | Tagesserie bricht bei um einen Tag verschobenem Termin | fragwürdig | mittel |
| Aktivität | Wochen-Serie zählt Mobility/Cardio als Training | mit Einschränkung | niedrig |
| Aktivität | "Bestleistungen" zählt jeden Satz, Abzeichen rechnen live neu | Fehler | mittel |
| Topf | Belohnung pro Einheit schon ab einem Arbeitssatz | mit Einschränkung | niedrig |
| Ernährung | Kalorienziel Mifflin/Katch × PAL + Sport, Zielzuschläge | sinnvoll | - |
| Ernährung | Trend-Nachsteuerung bis ±300 kcal aus 3 Wägungen / 21 Tage | fragwürdig | hoch |
| Ernährung | Trainingstag-Ziel für ausgelassene Termine | mit Einschränkung | mittel |
| Ernährung | Sport-kcal aus geplanten Einheiten, MET 5 | mit Einschränkung | niedrig |
| Ernährung | Cardio-kcal brutto 1:1 aufs Tagesbudget | mit Einschränkung | mittel |
| Ernährung | Eiweiß/Fett/Kohlenhydrate, Untergrenzen | sinnvoll (Rand: Adipositas) | niedrig |
| Ernährung | Wasserziel 33 ml/kg + Zuschlag | mit Einschränkung | niedrig |
| Ernährung | Tages-/Wochenrückmeldung | sinnvoll (Rand: Zeitpunkt) | niedrig |
| Körper | Trend-Urteil: 3 Messungen über 21 Tage, Korridore je Ziel | mit Einschränkung | mittel |
| Fasten | Sperren (Alter, BMI, Flags) | sinnvoll | - |
| Fasten | Aufstieg bei 5/7 Treffern springt direkt auf 16:8, ohne Zeitfenster | fragwürdig | mittel |
| Fasten | Eiweiß-Tipp 1,2-1,6 g/kg widerspricht Ernährungsziel | Fehler | mittel |
| Fasten | Fasten-Serie in Kalendertagen | mit Einschränkung | niedrig |
| Coach | Prompt-Regeln zu Entlastung widersprechen Code; Fallback-Tipps ohne Kontext | mit Einschränkung | mittel |
| Auswertung | RPE-Hinweise gelten auch für Anfänger | mit Einschränkung | niedrig |
| Mobility | Warm-up nach Muskelgruppen; "erholung" überstimmt Warm-up | mit Einschränkung | niedrig |
| Splits/Plan | Frequenz ≥ 2×, Empfehlung Einheiten pro Woche | sinnvoll | - |
| Frontend | Pausen-Timer-Standards, Kalibrierung | sinnvoll / mit Einschränkung | niedrig |
| Portionen | Richtwert-Regeln | sinnvoll | niedrig |

---

## 0. Der Deload-Fall

### 0.1 Wie wird Deload heute ausgelöst?

**Der Mechanismus (alles Kalender, nichts Verlauf):**

- Blocklänge: Einsteiger 6, sonst 5 Wochen inkl. Deload (`volume_plan.py:12`), RIR-Rampe `[3,2,2,1]` bzw. `[3,3,2,2,1]`, Deload-RIR 4 (`:14-15,53-55`).
- `blocks.week_no` (`blocks.py:98-101`): `(Montag(heute) - Montag(start_date)) // 7 + 1`. `blocks.state` (`:104-115`): `deload = (min(n, weeks) == weeks)`. Die Woche läuft, ob trainiert wird oder nicht.
- Deload bedeutet: Sätze halbiert (`blocks.py:118-124`), Last ≈ -10 % mit hohen Wiederholungen (`progression.py:235-238`), RIR 4.
- Wochen-Check `autoregulate.review` (läuft einmal pro Woche beim Öffnen von "Heute", `daily_view.py:42-48`, `autoregulate.py:150-189`):
  - **Vorziehen:** `not deload and week >= 3 and len(signals) >= 2` → laufende Woche wird Deload (`:170`).
  - **Verschieben:** in der Deload-Woche und `len(signals) < 2` und `weeks < 8` → eine Trainingswoche mehr, Text "Weiter ohne Entlastung: Leistung und Anstrengung passen noch" (`:180-186`).
  - **Erzwingen:** bei `weeks == 8` (`MAX_BLOCK_WEEKS`, `:62`) gibt es keine Verlängerung mehr, der Deload läuft, was auch immer vorher war.
- Signale (`deload_signals`, `:99-122`), Deload bei ≥ 2:
  1. RPE-Drift bei ≥ 2 Übungen (`progression.py:188-201`)
  2. "Leistung sinkt": e1RM-Trend der letzten 3 Einheiten < -2 % bei ≥ 2 Übungen (`:108-110`)
  3. "Stillstand": `is_plateau` bei ≥ 2 Übungen (`:112`)
  4. Muskelkater ≥ 2 in den letzten 3 Check-ins (`:115-118`)
  5. Trainingslast ≥ 130 % der letzten 4 Wochen (`fatigue`, `:68-96`) - **nur dieses Signal ist pausenbewusst**: es liefert `None`, wenn eine der 4 Vorwochen ohne Training war (`:92-94`).

Müdigkeit/Leistungsabfall ist also nominell der Auslöser (gut, "Bedarf statt fester Rhythmus"), der Kalender ist aber der Rahmen und der Fallback. Das README sagt "sonst läuft der Block bis zu 8 Wochen weiter" - das stimmt, aber Woche 8 ist dann ein Muss.

### 0.2 Was passiert nach Pausen/ausgelassenen Einheiten? (alles in einer temporären DB nachgespielt)

| Szenario | Ergebnis | Bewertung |
|---|---|---|
| **A.** Woche 1-2 trainiert, Woche 3-4 Pause, Rückkehr Woche 5 (Deload-Woche) | Keine Signale, Block wird auf 6 Wochen verlängert, Woche 5 bleibt Trainingswoche mit **RIR 1**, Meldung "Leistung und Anstrengung passen noch" | Deload vermieden, aber aus dem falschen Grund. Nach 2-3 Wochen Pause ist die Rückkehrwoche die härteste des Blocks. Meldung ist ohne Datenlage falsch. |
| **A2/A3.** 35 Tage Pause, Deload aktiv vs. nicht aktiv | Deload: 45 kg, hi-Wiederholungen. Normal: 42,5 kg, lo-Wiederholungen (87 %, "Wiedereinstieg") | Der Deload-Zweig steht vor dem Wiedereinstieg-Zweig (`progression.py:229` vs. `:235`, Bedingung `not deload`). Zahlenmäßig fast harmlos, aber Text und Logik sind falsch. |
| **C.** 1 Einheit pro Woche über 7 Wochen (Plan: 2) | Wochen 5, 6, 7 jeweils "verlängert", **Woche 8 = Deload** (halbe Sätze), danach neuer Block. Wochen 4-7 laufen am Stück mit RIR 1. | Unsinn: Wer ohnehin wenig trainiert, braucht keine Entlastung. |
| **2 (gesundes Training).** Woche 1-3 mit normaler Doppelprogression (Bankdrücken 60×12 → 62,5×8 → 62,5×9, Latzug analog, zwei Kleinübungen 3× gleich) | Signale: "Leistung sinkt (Bankdrücken, Latzug)" + "Stillstand (Seitheben, Bizeps)" → **"Entlastungswoche vorgezogen" in Woche 3** | Falsch-positiv bei einem Nutzer, der alles richtig macht. |
| **4 (Rückkehr).** 1 Woche trainiert, 2 Wochen Pause, Rückkehr mit 47,5 statt 50 kg (RPE 9) | Signal "Leistung sinkt (3 Übungen)" in Woche 5. Ein zweites Signal (Muskelkater nach dem Comeback ist typisch, Signal 4) hätte den Deload direkt hinter die Rückkehr gelegt. | Die App löst Müdigkeits-Signale mit ihrer eigenen Wiedereinstiegs-Last aus. |
| Rückkehr nach so langer Pause, dass der Block vorbei ist (`n > weeks`) | `rollover`: neuer Block ab dem Montag der aktuellen Woche (`autoregulate.py:157-161,257-`) | Sinnvoll (faktisch Neustart), aber ohne Wiedereinstiegswoche; Woche 1 hat volle Sätze. |

Weitere Randfälle:
- **Muskelkater-Signal ohne Zeitfenster** (`:115`): "die letzten 3 Check-ins" können Wochen oder Monate alt sein. Wer selten einchecken, hat veraltete Signale.
- **"Verlauf der letzten 3 Einheiten"** (`sessions_by_exercise`, limit 6, `progression.py:29-52`) hat kein Zeitlimit: Nach einer Pause werden Einheiten von vor Monaten mit denen von heute verglichen.
- **Plateau-Signal** (`autoregulate.py:112`) nutzt `is_plateau` ohne den "oberes Ende erreicht"-Ausschluss, den `recommend` selbst hat (`progression.py:252,258`). Wer dreimal das obere Ende schafft, gilt als stecken geblieben (er sollte die Last erhöhen, nicht entlastet werden).
- **Block-RIR bei Anfängern:** Rampe bis RIR 1 (`volume_plan.py:14`) obwohl die App selbst sagt, Anfänger schätzen die Reserve 4-5 Wiederholungen daneben (`progression.py:204-207`). Für sie ist ein "Deload" fachlich kaum nötig (Fortschritt ohnehin linear, geringe Gesamtermüdung).
- **Block startet in Teilwoche** (`blocks.py:54-68`: `start = Montag(heute)`): Wird der Plan am Samstag erstellt, sind von "Woche 1" noch 1-2 Tage übrig.

### 0.3 Wurzel und Fachlage

**Wurzel (eine Zeile):** Nur `fatigue()` kennt Pausen. Blockuhr, e1RM-Trend, Plateau, RPE-Drift und Muskelkater lesen weder Zeitabstände noch Trainingsdichte; die Blockuhr zählt Kalenderwochen statt absolvierter Trainingswochen.

**Fachliche Einordnung (mit Unsicherheit):**
- Deload ist in der Praxis ein Mittel gegen **aufgelaufene** Ermüdung. Dafür braucht es vorher durchgehendes, ausreichend hartes Training. Eine Pause von ≥ 1-2 Wochen ist selbst schon eine Entlastung: Bei jüngeren Trainierten bleibt Kraft über etwa 3-4 Wochen Trainingspause weitgehend erhalten (Mujika & Padilla 2000, Bosquet et al. 2013; ich habe das nur über Sekundärquellen gegengeprüft, Originalzahlen bitte bei Bedarf nachlesen). Daraus folgt: nach einer Pause nicht entlasten, sondern **wieder einsteigen**.
- Die Evidenz für geplante Deloads ist dünn. Coleman et al. 2024 (PeerJ, trainierte Personen): eine Woche Deload in der Mitte von 9 Wochen brachte keinen Vorteil für Muskelwachstum, Kraft des Unterkörpers war eher etwas schlechter als bei durchgehendem Training. Die dort geprüfte Deload-Form war eine Woche **ohne** Training, nicht die hier verwendete mit halbem Volumen; Übertragbarkeit also eingeschränkt. Das spricht für die App-Idee "Deload nur bei Bedarf" und gegen den erzwungenen Deload in Woche 8. (Zur Bell-Delphi-Studie, auf die das README verlinkt: Details habe ich hier nicht verifiziert.)

### 0.4 Richtige Logik (Empfehlung)

Baustein `adherence(week)` aus bereits vorhandenen Funktionen: `autoregulate.actual_sets` und `planned_sets` liefern je Woche gemacht vs. geplant. Eine Woche gilt als **trainiert**, wenn gemachte Arbeitssätze ≥ ca. 60-70 % der geplanten sind (das ist eine Setzung, keine Leitlinie).

1. **Blockuhr nur auf trainierte Wochen schalten.** Nicht trainierte Wochen werden nicht gezählt (Block "pausiert"). RIR-Rampe und Deload folgen der Zählung, nicht dem Kalender. (Alternativ einfacher: eine Woche ohne Training verlängert `weeks` um 1, wie `extend_block` es schon kann.)
2. **Wiedereinstiegswoche statt Deload.** Lücke > 14 Tage (gleiche Schwelle wie `LAYOFF_DAYS`): nächste Woche mit RIR 3-4, etwa 2/3 der Sätze, Rückkehr-Lasten wie bisher (siehe 1.2 zur Staffelung), alle Deload-Signale 2 Wochen lang unterdrückt. Lücke > 4 Wochen oder Blockende überschritten: Neustart bei Woche 1.
3. **Deload nur, wenn** in den letzten 4 Wochen ≥ 3 trainierte Wochen waren **und** (≥ 2 Signale **oder** Blockende erreicht und mindestens ein Signal). Sonst ohne Deload in den nächsten Block (kein erzwungenes Woche-8-Ende, kein Satz "Leistung passt noch", wenn keine Daten da sind; stattdessen "zu wenig Trainingswochen, Block läuft weiter").
4. **Signale reparieren:**
   - "Leistung sinkt": e1RM mit RPE (`session_e1rm` gibt es schon, `progression.py:133-143`) und ohne Vergleich über eine Gewichtssteigerung hinweg; Fenster maximal 4 Wochen, nur Einheiten nach einem Wiedereinstieg zählen.
   - "Stillstand": `is_plateau and not at_top` (wie `recommend`).
   - Muskelkater: nur Check-ins der letzten 14 Tage, Mindestzahl 3.
   - Alle Signale: nur aus Wochen, die als trainiert gelten.
5. `recommend`: bei `deload and gap > 14` den Wiedereinstieg bevorzugen.
6. Text der Meldung ehrlich halten: "Zu wenig Training für eine Beurteilung" statt "Leistung und Anstrengung passen noch".

**Aufwand:** mittel (zentrale Änderung in `blocks.state`/`autoregulate._review`, plus Tests; `actual_sets`/`planned_sets` existieren).

---

## 1. Training / Planer

### 1.1 Progression nach Deload (`progression.py:204-282`)
- **Heute:** Die Deload-Einheit steht danach als `history[0]`. Folgeblock-Woche 1: `top` = Deload-Last, `at_top` verlangt `len(last) >= target_sets` (`:252`), die Deload-Einheit hatte aber halbe Sätze → kein Steigern. **[Sim 3]** 50×12 (3 Sätze) → Deload 45×12 (2 Sätze) → Woche 1: **45 kg×12** ("gleiches Gewicht, eine Wiederholung mehr", bei bereits 12 = Obergrenze), dann 47,5 kg, erst in der 3. Einheit wieder bei 50 kg.
- **Problem:** Das Gewicht vor dem Deload wird nicht wieder aufgenommen. Bei 2 Einheiten pro Woche gehen so rund 1,5 Wochen Fortschritt verloren, in einem 5-Wochen-Block ist das viel.
- **Empfehlung:** Deload-Einheiten (Status `deload`) für die Progression als "Nicht-Basis" behandeln: nach einem Deload an der letzten Einheit vor dem Deload anknüpfen (z. B. gleiche Last, Wiederholungen in die Mitte des Bereichs). Technisch: Deload-Einheiten in `sessions_by_exercise` mit Marker versehen oder die Empfehlung nach Deload auf `max(top_vor_deload)` setzen.
- **Aufwand:** klein bis mittel.

### 1.2 Wiedereinstieg nach Pausen (`progression.py:55,229-233`)
- **Heute:** Lücke > 14 Tage → 93 %, > 28 Tage → 87 % der letzten Last, Wiederholungen am unteren Ende. Gemessen wird die Lücke seit dem letzten Training **insgesamt** (`context`, `:293-296`), nicht je Übung.
- **Problem (a):** Es gibt nur zwei Stufen. Nach 8 Wochen oder 6 Monaten sind 87 % zu viel. Fachlich: Kraftverlust wird nach etwa 3-4 Wochen merklich und nach 8-12 Wochen deutlich (Mujika & Padilla 2000, Bosquet 2013, Sekundärquellen, Zahlen nicht geprüft). Dazu kommt Technik- und Gewebeanpassung.
- **Problem (b):** Die Rückkehr hat keinen Satz-/Aufbauplan: Nur die erste Einheit ist reduziert, ab der zweiten gilt die normale Doppelprogression von der reduzierten Last aus. Das ist okay, aber der Rückweg zur alten Last dauert dann Wochen. Nach Pausen kommt Kraft schneller zurück, als sie aufgebaut wurde (Muskelgedächtnis; hier habe ich keine belastbare Quelle gefunden, daher nur Plausibilität): eine schnellere Rampe (z. B. +5 % je Einheit bis zur alten Last, bei RPE ≤ 8) wäre vertretbar.
- **Problem (c):** Die Rückkehr-Last ändert den e1RM-Verlauf und löst "Leistung sinkt" aus (siehe 0.2, Szenario 4).
- **Problem (d):** "Mindestens ein Schritt unter top" (`lighter`, `:97-100`) macht aus "93 %" bei großen Gerätesprüngen bis zu 25 % Reduktion **[Sim: Maschine 20 kg → 15 kg, Text sagt 93 %]**. Gilt auch für Deload ("ca. 10 % leichter") und Rücksetzen.
- **Empfehlung:** Staffel 15-28 Tage 93 %, 29-56 Tage 85 %, 57-112 Tage 75 %, > 112 Tage 65 % plus "erste Einheit kalibrieren" (die Setzungen müssen als solche markiert bleiben); Reduktion immer in Prozent, nie mehr als der Text sagt (bei großem Gerätesprung notfalls Satzzahl/Reserve statt Last variieren); Pause je Übung prüfen (Übung nach 8 Wochen Wiedereinbau); Rampe +5 %/Einheit.
- **Aufwand:** klein bis mittel.

### 1.3 Doppelprogression, Plateau, Rücksetzen
- **Heute:** Oberes Ende in allen Sätzen → +1 Schritt (bei leicht +2). Zweimal unter `lo` → -7 %. Plateau nach 3 Einheiten (Anfänger 2): -10 % und neu aufbauen (`:242-261`). "Hold" bei RPE ≥ 9,5 und RIR-Ziel ≥ 2 (`:264`).
- **Bewertung:** sinnvoll und gut dokumentiert. Einschränkungen: (1) Plateau-Reset -10 % nach 3 Einheiten ist für Fortgeschrittene mit 2 Einheiten/Woche (also 1,5 Wochen) früh, besonders in Woche 1-2 nach einer Pause, (2) Anfänger-Regel ignoriert RPE ganz, obwohl Anfänger-RPE tatsächlich unzuverlässig ist, (3) `at_top` fordert `len(last) >= target_sets`: nach einem Readiness-Tag mit gekürzten Sätzen oder Deload wird nie gesteigert, auch wenn das Obergrenzen-Ziel erreicht war.
- **Empfehlung:** (3) `at_top` mit der tatsächlich geplanten Satzzahl der Einheit vergleichen (Deload/Readiness-Kürzungen speichern), (1) Plateau nur zählen, wenn die drei Einheiten über ≥ 10 Tage liegen und nicht nach einer Pause.
- **Aufwand:** klein.

### 1.4 Erfahrungsstufe (`cold_start.py:112-152`, `autoregulate.py:132-146`)
- **Heute:** Wenn ≥ 10 Einheiten über ≥ 3 Wochen und ≥ 3 Grundübungen ≥ 1,4× (bzw. 2,0×) des Einsteiger-Priors, wird `experience` angehoben (nie gesenkt, nur wenn automatisch gesetzt). Der nächste Block bekommt mehr Volumen (`LEVEL`, `volume_plan.py:9`), 5 statt 6 Wochen, RPE-Progression statt linearer Steigerung.
- **Problem:** Keine Aktualität: Nach einer langen Pause läuft der nächste Block weiter mit der alten Stufe; und e1RM mit RPE-Reserve (`session_e1rm`) kann bei zu optimistischem RPE (typisch Anfänger) inflationiert sein: 5 Wdh. @ RPE 6 zählen als 9 Wdh. (≈ +11 %). Schwelle 1,4× einer Anfänger-Tabelle erreicht ein Neueinsteiger in wenigen Monaten.
- **Empfehlung:** RPE nur bei bereits bestätigter Stufe einrechnen; nach Pause > 8 Wochen erneut prüfen und Volumen des nächsten Blocks nicht erhöhen; Stufe nur beim Blockwechsel anheben (macht die App schon) und höchstens eine Stufe je Block.
- **Aufwand:** klein.

### 1.5 Kaltstart und Kalibrierung (`cold_start.py:14-81`, `training.js:1014-1031`)
- **Heute:** Start = 50 % (Anfänger) bzw. 60 % des geschätzten e1RM aus Körpergewicht × Muster-Faktor × Geschlecht (0,6 pauschal) × Alter × Gerät. Erste Einheit: Knopf "leicht / passt / zu schwer" ändert die restlichen Sätze um +10 % / 0 / -10 % (mindestens ein Schritt) und setzt RPE 6/8/10.
- **Bewertung:** vorsichtig und nachvollziehbar, bei ±25 % Unsicherheit ist 50-60 % sinnvoll. Einschränkung: ±10 % ist gegenüber der Unsicherheit klein; bei "leicht" auf 50 % des e1RM (RIR ~8+) wären +20-25 % angemessener. Der Faktor 0,6 für Frauen ist für den Unterkörper eher zu niedrig (konservativ, nicht gefährlich). Körpergewicht fehlt → Standardwerte 78/63/70 kg.
- **Empfehlung:** Kalibrierungsschritt bei "leicht" auf +15-20 %, "zu schwer" bei -15 %; danach normale Progression. Niedrige Priorität.
- **Aufwand:** klein.

### 1.6 Volumen/Block (`volume_plan.py`)
- **Heute:** Satzzahl bleibt jede Woche gleich (Entscheidung vom 2026-10-14), Start nahe MEV (`LEVEL` 0 / 0,6 / 1,0). Fortschritt über Last/Wiederholungen und sinkende RIR-Ziele.
- **Bewertung:** konservativ und alltagstauglich. Die Volumen-Landmarken (RP) sind Setzungen eines Coaches, keine Studienwerte (README nennt sie ebenfalls als Landmarken). Mit nur 1-2 Einheiten pro Woche (Mindestplan 2) liegt Wochenvolumen am MEV; sinnvoll.
- **Einschränkung:** Für Personen, die weniger trainieren als geplant, ist das tatsächliche Volumen darunter (siehe Deload). Die App zeigt Soll/Ist (`routes/planner.py:17-35`), nutzt es aber nirgends für Entscheidungen.
- **Empfehlung:** Ist-Volumen als Eingang für Deload-Gate und Blockuhr verwenden (siehe 0.4).

### 1.7 Wochenplan-Warteschlange (`stats.py:266-336`)
- **Heute:** Ausgelassene Tage rücken nach (nur innerhalb der Woche), Erholungs-Sperre 1 Tag / 2 Tage nach ≥ 15 Sätzen.
- **Bewertung:** sinnvoll, vermeidet Aufstauen (neue Woche = neuer Plan). Randfall: Nach einer langen Pause beginnt der "Nachhol-Tag" mit dem frühesten offenen Tag der aktuellen Woche (z. B. Donnerstag, Rückkehr mit Montags-Einheit). Unkritisch.

---

## 2. Readiness (`readiness.py`)

### 2.1 Score-Schwellen (`:7-28`)
- **Heute:** `0,2 + 0,8×(0,35 Schlaf + 0,35 Energie + 0,30 (1-Stress)) - Muskelkater-Abzug (0/0,05/0,15/0,25)`, ×100. ≥ 60 voll, 40-59 leicht, < 40 Erholung. Ein ganz normaler Tag (alles 3) = 60 **[Sim]**.
- **Problem:** Genau am Rand: "alles 3 + leichter Muskelkater" = **55**, "Schlaf 2, sonst 3" = **53**, "Energie 2" = 53. Alle fallen in "heute etwas leichter". Das ist die Hälfte aller realen Tage. Die Skala hat keine Basis in einer validierten Fragebogenstruktur (Setzung der Autoren); für Autoregulation per Wellbeing-Score ist die Evidenz moderat bis dünn (nicht geprüft).
- **Empfehlung:** Schwelle auf 50 (leichter) und 30 (Erholung) setzen oder mindestens zwei Faktoren unter normal verlangen; Muskelkater Stufe 1 nicht abziehen (0 statt 0,05).
- **Aufwand:** klein.

### 2.2 Anpassung (`:75-102`)
- **Heute:** "leichter" **und** "erholung": je Übung -1 Satz, Last × 0,95 (`_round_half`, auf 0,5 kg gerundet); Muskelkater ≥ 2 in der Gruppe: noch -1 Satz. `max(1, ...)`. Auf Deload-Wochen gestapelt.
- **Probleme:** (1) -1 Satz trifft Übungen mit 2 Sätzen mit -50 %, mit 4 Sätzen mit -25 %. Die Hauptübung verliert ebenso wie die Isolation. (2) "erholung" macht dasselbe wie "leichter", obwohl der Text Mobility empfiehlt - als Trainingsempfehlung konsistent, als Anpassung nicht. (3) Deload (3→2) + leichter (-1) + Muskelkater (-1) = **1 Satz**, ein Trainingstag ohne Reiz. (4) 0,95 nach einer gerade empfohlenen Steigerung (z. B. 62,5 → 59,4 kg) ergibt Gewichte, die an Hantel/Maschine nicht einstellbar sind, und hebt die Progression sofort wieder auf. (5) Nachträglich meldet `session_review` die Einheit als "weniger Sätze als geplant" (`session_review.py:271,329-332`), weil `blocks.sets_for` die Readiness-Kürzung nicht kennt; der Trainingsentwurf nimmt aber die angepassten Sätze (`training.js:42-57` aus `/api/today`) **[Code geprüft, nicht ausgeführt]**.
- **Empfehlung:** Anpassung stufenweise: "leichter" = Isolationsübungen -1 Satz bzw. Reserve +1 (RIR-Ziel +1) und Last gleich lassen; "erholung" = Volumen halbieren oder Einheit nur optional anbieten; Deload und Readiness nicht stapeln (Untergrenze 2 Sätze bei Grundübungen); Last-Rundung auf `step_for`; `session_review` soll die in der Einheit gespeicherten Zielsätze (oder `adjusted`) verwenden.
- **Aufwand:** mittel.

### 2.3 Kein Check-in
- Keine Anpassung (`:78`), sinnvoll. Der Check-in-Hinweis ("gilt ab dem nächsten Training" bei laufender Einheit) ist ebenfalls sinnvoll.

---

## 3. Statistik, Aktivität, Abzeichen, Topf

### 3.1 Steigerungs-Hinweise (`stats.py:237-256`, `coach.py:219`)
- `ready_to_raise` ruft `suggest` ohne Deload/RIR-Kontext auf. In der Entlastungswoche zeigt "Fortschritt" "Gewicht fällig", während die Einheit leichter vorgeschlagen wird; der Coach bekommt dieselbe Liste als `faellige_steigerungen`. Niedrige Priorität, aber leicht widersprüchlich. Empfehlung: Deload-Status berücksichtigen.

### 3.2 Serien (`stats.py:172-199`, `activity.py:58-94`)
- **Wochen-Serie:** `stats.frequency` zählt Wochen mit ≥ 1 Einheit, `activity._week_runs` zusätzlich Wochen mit Cardio **oder Mobility-Check** (`active_days`, `:31-44`). Auf "Heute" und für die Abzeichen "4 Wochen am Stück" / "Ein Vierteljahr ohne Pause" zählt die großzügige Variante. Bei 4 geplanten Einheiten reicht 1 Mobility-Haken. Fachlich bedeutungslos für Kontinuität des Krafttrainings.
- **Tages-Serie** (`_runs`): Nur ein **geplanter Ruhetag** bricht nicht. Wird der Termin einen Tag später gemacht (die App selbst nennt das "nachgeholt", `stats.py:334`), ist der geplante Tag leer → `cur = 0`. Zwei Funktionen widersprechen sich. Außerdem wird die aktuelle Plan-Konstellation auf die gesamte Vergangenheit angewandt (`planned_weekdays` aus dem Profil, `:47-55`): ändert man die Trainingstage, ändern sich auch alte Serien.
- **Krankheit/Urlaub:** Eine leere Woche setzt die Wochen-Serie auf 0, es gibt keine Karenz. Das passt nicht zum Coach-Prinzip "nach vorne schauen, nicht abrechnen" (`coach.py:79-86`).
- **Empfehlung:** Serie in "geplante Einheiten der Woche erfüllt" (Quote) oder "Wochen mit ≥ 50 % der geplanten Einheiten" messen, eine Karenzwoche pro 8 Wochen (Joker), Mobility/Cardio getrennt zählen, verschobene Termine (innerhalb der Woche) nicht bestrafen.
- **Aufwand:** mittel.

### 3.3 Abzeichen (`activity.py:98-155`)
- **Bestleistungen:** `prs` erhöht sich für jeden Satz, dessen e1RM den bisherigen Bestwert der Übung übertrifft (`:134-141`). In einer Einheit mit aufsteigenden Sätzen zählt jeder Satz, und der zweite Satz der allerersten Einheit einer Übung zählt auch. Außerdem gilt `stats.epley` ohne die ≤ 12-Wdh.-Grenze (`progression.epley` hat sie, `:18-22`), 20 Wdh. liefern eine "Fantasie"-e1RM. "10 Bestleistungen" ist in einer Woche erreicht.
- **Live-Berechnung:** `reached_keys` ist eine Funktion des heutigen Zustands. Wer die Trainingstage im Profil ändert, kann "30 Tage Serie" verlieren oder gewinnen (`best_daily` hängt am Plan).
- **Empfehlung:** PR = bester e1RM **je Einheit** (nur ≤ 12 Wdh., erst ab 2. Einheit der Übung), `best_daily` nicht vom aktuellen Plan abhängig machen oder Abzeichen speichern, sobald erreicht.
- **Aufwand:** klein bis mittel.

### 3.4 Shopping-Topf (`rewards.py:14-18,25-28`)
- **Heute:** Jede Einheit mit ≥ 1 Arbeitssatz mit Wdh. > 0 zahlt den Betrag. Mehrere Einheiten pro Tag zahlen mehrfach.
- **Problem:** Ein Satz "bringt Geld". Das belohnt Anwesenheit, nicht Training; mit Eigenbetrug (nur Satz loggen). Das Konzept "Training, nicht Waage" ist gut (`:1-3`), aber die Messlatte ist die niedrigste mögliche.
- **Empfehlung:** Mindestanteil der geplanten Sätze (z. B. 50 %), höchstens 1 Zahlung pro Tag. Das ist die Entscheidung des Nutzers, daher niedrige Priorität.
- **Aufwand:** klein.

---

## 4. Ernährung (`nutrition.py`)

### 4.1 Kalorienziel (`:164-221`)
- **Heute:** Grundumsatz Mifflin-St-Jeor (Katch-McArdle bei gemessenem Körperfett ≤ 120 Tage, ±20 % plausibel) × PAL (1,3/1,5/1,7, unbekannt 1,4) + Sport (MET 5 netto, geplante Einheiten × Dauer). Ziel: Abnehmen 0,25/0,5/0,75 % KG/Woche (150-700 kcal), Aufbau +5/10/15 % (100-600), Kraft +150. Untergrenze: Grundumsatz, im Defizit zusätzlich 1500 (Männer) / 1200 kcal.
- **Bewertung:** gängige und plausible Rechnung, Tempo wählbar, Rechenweg sichtbar. Kritisch: kein Schutz bei niedrigem BMI/Körperfett für "Abnehmen": Das Ziel kann bei BMI 19 ein Defizit liefern (BMI-Prüfung gibt es nur beim Fasten, `fasting_advice.py:28,109`). Bei Adipositas wird Eiweiß auf Gesamtgewicht gerechnet (2,2 g/kg bei 120 kg = 264 g, begrenzt durch 35 % der kcal, `:60,227`) - üblich ist dort Magermasse oder Zielgewicht; Fett min. 0,8 g/kg Gesamtgewicht ist entsprechend hoch.
- **MET 5** (`:33`) ist vermutlich eher oberes Ende für Gewichtetraining mit üblichen Pausen (nach meiner Erinnerung an das Compendium liegen "light/moderate" bei ≈ 3,5, "vigorous" bei ≈ 6; nicht erneut nachgeschlagen). Sport-kcal werden zudem aus **geplanten** Einheiten statt aus tatsächlichen gerechnet (`:190-193`); bei 1-2 statt 4 Einheiten ist der Sportposten um ~100 kcal/Tag zu hoch (kleiner Effekt, die Trend-Nachsteuerung soll das ausgleichen).
- **Empfehlung:** BMI-Warnung/Deckel ab BMI < 20 für "Abnehmen" (Defizit nur "sanft" oder Hinweis), Eiweiß-Bezug bei BMI ≥ 30 auf Referenzgewicht, Sport-kcal aus den letzten 4 Wochen tatsächlicher Einheiten (Mittel, mit Mindestwert Plan) statt nur Plan. 
- **Aufwand:** klein bis mittel.

### 4.2 Trend-Nachsteuerung (`:127-153`, `body.py:152-163`)
- **Heute:** Aus den Gewichtseinträgen der letzten 84 Tage (mindestens **3 Messtage über ≥ 21 Tage**, `body.py:156-157`) wird die Steigung per Regression bestimmt. Liegt sie außerhalb des Korridors (Abnehmen -1,0 bis -0,25 %/Woche, Aufbau +0,1 bis +0,5, Kraft 0 bis +0,5, Fitness ±0,25), wird das Ziel um die **halbe Lücke**, höchstens ±300 kcal, korrigiert (7700 kcal/kg).
- **Problem:** Gewicht schwankt täglich um 0,5-1 kg (Wasser, Salz, Zyklus). Mit 3 Punkten über 3 Wochen liegt die Unsicherheit der Steigung bei etwa ±0,3 kg/Woche (eigene Überschlagsrechnung mit 0,7 kg Rauschen), das entspricht ±360 kcal/Tag; nach Dämpfung ≈ ±180 kcal. Der Korridor für "Fitness" (±0,25 %/Woche ≈ ±0,2 kg) ist enger als das Rauschen. Dazu: Die Korrektur nimmt an, dass nach Ziel gegessen wird (`:128-129`), prüft es aber nicht: Wird nicht eingetragen oder mehr gegessen, sinkt das Ziel weiter (bis zur Untergrenze), obwohl die Ursache im Verhalten liegt. Die Änderung gilt rückwirkend für Wochenbilanz (`week()` ruft `goals()` je Tag mit dem heutigen Trend auf, `:366-410`).
- **Empfehlung:** Mindestens 5 Messtage über ≥ 28 Tage, Nachsteuern nur, wenn in dem Zeitraum an ≥ 60 % der Tage gegessen wurde (Eintragungs-Quote), Korrektur höchstens ±150 kcal je 2 Wochen, rückwirkend fixieren (Ziel je Tag speichern) oder Wochenbilanz mit dem damals gültigen Ziel.
- **Aufwand:** mittel.

### 4.3 Trainingstag/Ruhetag (`:233-249`, `:207-209`)
- **Heute:** Trainingstag-Ziel = Alltag + volle Einheit; `is_training_day`: gemacht **oder** geplanter Wochentag.
- **Problem:** Ein ausgelassener geplanter Tag bleibt "Trainingstag" (+ ca. 260 kcal bei 80 kg, 60 min), und der nachgeholte Tag zählt ebenfalls (gemacht). Die Wochenbilanz ("deutlich unter dem Ziel - oder es fehlen Einträge", `:403-404`) liegt dann systematisch zu niedrig. Wer oft Einheiten auslässt, hat dauerhaft zu hohe Ziele (und mit Aufbau-Ziel zu viel Überschuss).
- **Empfehlung:** Für vergangene Tage nur `trained_on` zählen; für heute (noch nicht trainiert) das geplante Ziel zeigen. Dem Wochenmittel die tatsächlich trainierten Tage zugrunde legen.
- **Aufwand:** klein.

### 4.4 Cardio-Budget (`activity.py:25-27`, `nutrition.py:306-310`)
- **Heute:** Cardio-kcal = MET × KG × Stunden (brutto) und werden 1:1 aufs Tagesbudget gerechnet ("Ziel plus verbrannte kcal").
- **Problem:** MET-Brutto enthält den Ruhe-Umsatz (≈ 1 MET) und ist bei Geräte-/Schätzwerten ungenau; vollständiges "Zurückessen" verlangsamt das Defizit, besonders bei Abnehmen. Der Alltags-PAL enthält für aktive Personen bereits Bewegung.
- **Empfehlung:** (MET-1) und nur 50-75 % zurück, Hinweis im Tooltip.
- **Aufwand:** klein.

### 4.5 Rückmeldung (`:341-410`)
- **Heute:** Tag: ±10 % = getroffen, Eiweiß ab 90 %; Woche: Bilanz ab 3 abgeschlossenen Tagen mit Eintrag, < 85 % / > 115 % "deutlich".
- **Bewertung:** sinnvoll, vorsichtig formuliert ("oder es fehlen Einträge"). Randfall: Zwischenstand am Vormittag zeigt "Noch 1.700 kcal frei" und ab dem ersten Eintrag ein 90-%-Eiweiß-Ziel; ohne Tageszeit wirkt das neutral. Gut, dass leere Tage nicht als 0 kcal zählen.

### 4.6 Wasser (`:414-426`)
- **Heute:** 33 ml/kg + 0/350/700 ml je nach Aktivität (`:422-425`).
- **Problem:** 33 ml/kg beschreibt eher die Gesamtwasseraufnahme inkl. Nahrung; die EFSA nennt etwa 2,0 l (Frauen) / 2,5 l (Männer) **inklusive Lebensmittel** (Wert aus dem Gedächtnis, nicht erneut geprüft). Das Ziel für reine Getränke ist damit bei 80 kg + Training (~3 l) eher hoch; als Ziel zum Abhaken ist es motivierend, aber es wird auch bei kühlem Wetter/Ruhetag nicht gesenkt. Niedrige Priorität.

---

## 5. Körper (`body.py`)

- **Heute:** Urteil nur mit ≥ 3 Messtagen über ≥ 21 Tage (84-Tage-Fenster), veraltet nach 56 Tagen, Korridore je Ziel (`:152-163,196-236`); BIA-Werte als "Tendenz".
- **Bewertung:** vorsichtig und ehrlich formuliert (Unsicherheit steht im Text). Einschränkung wie in 4.2: Bei seltenen Wägungen (wöchentlich ist laut `body.py:148-150` der Normalfall) sagt eine Steigung aus 3 Punkten wenig; die Aussage "das Gewicht steigt etwas" für Fitness ist oft Rauschen. Das KI-Tipp-Prompt (`body_advice.py:20-39`) schützt selbst gut (Mindestmessungen, ±1 kg/±2 Prozentpunkte).
- **Empfehlung:** Für das Urteil ≥ 4 Messtage und Spanne ≥ 28 Tage; bei < 6 Punkten ein Unsicherheitsband angeben ("± 0,3 kg/Woche").
- **Aufwand:** klein.

---

## 6. Fasten (`fasting.py`, `fasting_advice.py`)

- **Sperren** (`:134-146`): < 18 Jahre, BMI < 18,5, Schwangerschaft/Stillzeit, Essstörung, Diabetes mit Medikamenten. Fehlende Angaben sperren nicht, sondern deckeln auf 14:10 (`:263-267`). Sinnvoll und vorsichtig. Nicht abgedeckt: höheres Alter (> 65, Sarkopenie-Risiko), Training im Defizit mit sehr kurzem Essensfenster; für Aufbau ist 16:8 gedeckelt (`:286-290`), für Kraft nicht.
- **Aufstieg** (`:269-278`): ≥ 5 von 7 Fasten im Ziel → **16:8**, egal von welcher Stufe (12:12 → 16:8 = +4 h, überspringt 14:10), und ohne Zeitfenster: Die letzten 7 beendeten Fasten können Monate alt sein. Nach Pause/Krankheit würde die App sofort 16:8 empfehlen. Die Einstiegslogik (`start_kind`) steigert dagegen nur um 2 h. Empfehlung: höchstens eine Stufe (12→14→16), nur auf Basis der letzten 14-21 Tage.
- **Eiweiß-Tipp** (`:81`, KI-Prompt `:356`): "1,2-1,6 g/kg" - der Ernährungsrechner empfiehlt 1,6-2,2 g/kg (`nutrition.py:58-59`). Zwei Zahlen für dieselbe Person. Empfehlung: Tipp aus dem Profilziel berechnen.
- **Serie** (`fasting.py:62-72`): aufeinanderfolgende **Kalendertage**. Wer 5 Tage die Woche fastet (üblich), hat nie mehr als 5; ein Ruhetag setzt zurück. Empfehlung wie bei Training: Wochenquote statt Tageskette.
- **Check-in-Warnungen** (`:176-188`): ≥ 3 Check-ins in 7 Tagen, Schlaf ≤ 2,5 bzw. Stress ≥ 3,5 senken die Stufe. Sinnvoll. Aufwand je Punkt: klein.

---

## 7. Coach und Auswertung

- **Morgen-Coach** (`coach.py`): Der Prompt ist inhaltlich sehr gut (kein Abrechnen, Lob nur mit Beleg, Pausen-Rückkehr würdigen). Widersprüche zum Code: "Entlastung nur bei zwei Ermüdungssignalen, sonst am Blockende" (`:73`) und "keine Entlastung ohne Signale" (`:101`) stimmen nicht, wenn Woche 8 erzwungen wird. `block.entlastung` (`:204-207`) ist kalendarisch, der Coach würde in einer Rückkehrwoche "vor der Entlastung auf Erholung achten" sagen. Außerdem sieht der Coach `einheiten_seit_start` kalendarisch, aber ohne Trainingsdichte-Maß. Empfehlung: Ist/Soll der letzten 4 Wochen und Wiedereinstieg-Flag mitliefern (nach Umsetzung von 0.4).
- **Fallback-Tipps** (`coach_chat.py:154-165`): "Steigern schlägt Abwechslung ... ist das Ziel jeder Einheit" erscheint auch in der Entlastungs- oder Rückkehrwoche; "Trag RPE ein - nur so weiß die App, wann sie steigern darf" gilt für Anfänger nicht (ihre Progression ignoriert RPE, `progression.py:204-207`); "8.000-10.000 Schritte verbrennen mehr als die meisten Cardio-Einheiten" und "2 % Flüssigkeitsverlust kosten messbar Kraft" sind pauschal und nicht belegt (die Evidenz zu Kraftverlust durch Dehydration ist gemischt; nicht geprüft). Empfehlung: Tipps nach Blockstatus filtern (Deload/Rückkehr), die beiden Behauptungen entschärfen.
- **Training-Auswertung** (`session_review.py`): Vergleich nach Übung/Muster/Gruppe, Positions-Toleranz 3 % (`:33`), "Weniger Sätze als geplant" (Fehler siehe 2.2), RPE-Hinweise (`:232-244`): "da lag noch Reserve auf der Hantel", wenn der Durchschnitt > 1,5 unter dem Ziel liegt. Für Anfänger, deren RPE-Angabe laut App-eigener Annahme um 4-5 Wiederholungen daneben liegt, ist dieser Hinweis wenig belastbar (nur für Erfahrene sinnvoll). In einer Rückkehrwoche wirkt "Zu leicht" falsch, weil die Last gezielt gesenkt wurde. Dauer-Hinweis ab 1,8× der Schätzung (`:226`) ist gutmütig, zählt aber Telefonpausen mit.
- **Wiederholte Einheiten ohne Plan** (`coach_patterns.py`): zweimal Ersatz → Vorschlag, 21 Tage Ruhe. Sinnvoll.

---

## 8. Mobility, Splits, Plan

- **Mobility** (`mobility.py:84-99`): "erholung" bei Readiness < 40 überstimmt das Warm-up für einen Trainingstag - wer trotzdem trainiert (die App sagt "Trainieren geht"), bekommt kein Warm-up, sondern die 12-Min-Erholungs-Routine. Empfehlung: an Trainingstagen immer Warm-up zuerst, Erholung als Zusatz. Klein.
- **Splits** (`splits.py`, `generate.py:31-39`): Frequenz ≥ 2×/Woche (Schoenfeld 2016, Pelland 2025 laut Quelle im Code), Empfehlung 3 Einheiten für Anfänger, 4 für Fortgeschrittene mit Aufbau-Ziel. Sinnvoll. Bei 2 Einheiten Ganzkörper ist 2×/Woche pro Muskel gegeben. Einschränkung: Die Empfehlung berücksichtigt Alltag/Pausen nicht, Plan wird am Erstellungstag als Wochenmuster fixiert (der Plan-Assistent fragt freie Tage, gut).
- **Plan-Check** (`validate.py`, `analysis.py`): Landmarken MV/MEV/MAV/MRV je Muskel, Push/Pull ≤ 1,6, Einheitslänge ≤ 26 Sätze; alles Setzungen der Coaching-Praxis (RP, Schoenfeld-Dosis-Wirkung), transparent kommentiert. Sinnvoll. Hinweis: Vorschläge werden nicht auf tatsächlich geschaffte Sätze abgestimmt (Soll/Ist-Abweichung wird nicht erkannt).

---

## 9. Frontend-Logik

- **Pausen-Timer** (`training.js:781,976`): Standard 120 s (Grund) / 75 s (Isolation), sonst `rest_seconds` des Plans (150/180 s Grund, 90 s Isolation, 60 s Core/Waden, `volume_plan.py:125-131`). Sinnvoll (≥ 2 min für Grundübungen, Schoenfeld 2016). Einschränkung: Dieselben langen Pausen gelten für Ziel "Abnehmen/Fitness", während die Dauerschätzung nur 2,8 Min/Satz ansetzt (`volume_plan.py:17`); Einheiten dauern dann länger als angezeigt. Niedrig.
- **Kalibrierung:** siehe 1.5.
- **Nächster-Satz-Anzeige** (`naechster.js`): reine Logik, keine fachliche Frage.

---

## 10. Portionen, Lebensmittel

- `portions.py`: Richtwerte (Apfel 150 g, Scheibe Brot 50 g, EL Öl 10 g) sind gängige Haushaltsmaße und für österreichische Kost plausibel. Reguläre Ausdrücke können falsche Treffer liefern (z. B. `kase( |$)` → "Scheibe 20 g" auch für Frischkäse/Topfen-Varianten; stichprobenartig geprüft, nicht systematisch). Die KI-Erkennung (`food_ai.py`) nimmt Nährwerte aus BLS/OFF, Schätzung nur als Rückfall; das ist die richtige Reihenfolge. Niedrige Priorität.

---

## Umsetzungsliste (nach Priorität)

**Hoch**
1. **Signale reparieren** (Deload, `autoregulate.py:108-118`, `progression.py:176-201`): e1RM mit RPE, nie über Gewichtssprünge hinweg; Plateau nur mit `not at_top`; Muskelkater nur letzte 14 Tage; nur Wochen mit tatsächlichem Training. *Klein-mittel.* Beseitigt den Falsch-Alarm in Woche 3.
2. **Deload-Gate und Blockuhr nach Trainingsdichte** (0.4): Woche zählt nur bei ≥ 60-70 % der Sätze; kein Deload ohne ≥ 3 trainierte Wochen von 4; kein erzwungener Deload in Woche 8; ehrliche Meldung statt "Leistung passt noch". *Mittel.*
3. **Wiedereinstiegswoche** (Lücke > 14 Tage): RIR 3-4, ~2/3 Sätze, Signale 2 Wochen aus, Neustart bei > 4 Wochen; `recommend` wählt bei `deload and gap` den Wiedereinstieg. *Mittel.*
4. **Progression nach Deload** von der Last vor dem Deload fortsetzen (1.1). *Klein-mittel.*
5. **Trend-Nachsteuerung der Kalorien härten** (4.2): ≥ 5 Messtage/28 Tage, Eintragsquote, kleinere Schritte, Ziel je Tag fixieren. *Mittel.*

**Mittel**
6. Staffelung und ehrliche Prozentangaben beim Wiedereinstieg und Deload (`lighter` mit großem Gerätesprung) (1.2). *Klein-mittel.*
7. Readiness: Schwellen (50/30), Muskelkater 1 ohne Abzug, Anpassung differenzieren, nicht mit Deload stapeln, Last auf Geräteschritt runden, `session_review` an angepasste Sätze koppeln (2.1, 2.2). *Mittel.*
8. Trainingstag-Ziel nur für tatsächliche Einheiten in der Vergangenheit (4.3). *Klein.*
9. Aufstieg beim Fasten: eine Stufe, nur letzte 14-21 Tage; Eiweiß-Tipp mit Ernährungsziel abgleichen (6). *Klein.*
10. Abzeichen "Bestleistungen"/Serien: PR je Einheit, `best_daily` planunabhängig oder gespeichert, Serie über Trainingsquote mit Karenz (3.2, 3.3). *Mittel.*
11. Cardio-Budget netto und anteilig (4.4); Erfahrungsstufe: RPE-Inflation und Aktualität (1.4). *Klein.*
12. Coach: Prompt und Kontext an den tatsächlichen Deload-/Rückkehr-Zustand koppeln; Fallback-Tipps nach Blockstatus (7). *Klein.*

**Niedrig**
13. Körper-Urteil: ≥ 4 Messtage/28 Tage, Unsicherheitsband (5). *Klein.*
14. BMI-Schutz für Abnehmen-Ziele, Eiweiß-Basis bei Adipositas, Sport-kcal aus Ist-Einheiten (4.1). *Klein-mittel.*
15. Topf: Mindestanteil Sätze, 1 Zahlung/Tag (3.4). *Klein.* (Entscheidung des Nutzers.)
16. Kalibrierung ±15-20 % (1.5), Mobility-Warm-up an Trainingstagen (8), Wasserziel für Getränke (4.6), `ready_to_raise` im Deload (3.1), Block-Start in Teilwoche (0.2). *Klein.*

---

## Nicht geprüft

- Frontend-Dateien `ernaehrung.js`, `plan.js`, `profil.js`, `koerper.js`, `verlauf.js`, `wizard.js`, `fortschritt.js` (nur auf Zahlenwerte überflogen, keine Fachlogik gelesen).
- `workout_review.py` (nur Prompt-Anfang), `coach_chat.py` (Prompts und Tipps, nicht die Aktionslogik), `plan_structure.apply`, `ai.py`, `food_*`/`recipes`/`exercise_info`/`exercise_images`, `export.py`, großer Teil von `main.py`, `db.py`.
- **Reale Nutzerdaten:** `fitness.db` im Projektordner hat ein älteres Schema (Abfrage scheiterte an `nutrition_pace`), die Live-Daten liegen auf dem Pi. Alle Randfälle wurden mit synthetischen Daten in einer temporären DB nachgespielt, nicht gegen echte Verläufe geprüft.
- Nicht ausgeführt: die Readiness-/Session-Review-Kopplung (aus Code abgeleitet, `training.js:42-57` und `session_review.py:271`), Nutzenwirkung der Fasten-Aufstiegslogik.
- **Literatur:** Aussagen zu Detraining (Mujika & Padilla 2000; Bosquet et al. 2013) beruhen auf Sekundärzusammenfassungen; Coleman et al. 2024 (PeerJ, Deload) über die Zusammenfassung der Studie; die Bell-Delphi-Arbeit habe ich nicht verifiziert. MET-Werte, EFSA-Wassermengen und Dehydrations-Aussagen aus dem Gedächtnis, nicht nachgeschlagen. Die Schwellen "60-70 % geplante Sätze", "5-%-Rampe" und die Staffelung 93/85/75/65 % sind meine Vorschläge, keine Leitlinie.

Quellen (Web-Suche, Zusammenfassungen): Coleman et al. 2024, PeerJ 12:e16777 (https://peerj.com/articles/16777); Mujika & Padilla 2000 / Bosquet et al. 2013 laut https://www.strongerbyscience.com/detraining/.
