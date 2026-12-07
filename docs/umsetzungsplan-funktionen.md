# Umsetzungsplan: fachliche Korrekturen (Stand 2026-11-17)

Grundlage: drei Berichte in `docs/` (`funktionen-sinnhaftigkeit.md`, `…-teil2-frontend.md`, `…-teil3-backend-literatur.md`).
Alle Funde stammen aus Code und Simulationen in temporären Datenbanken, nicht aus echten Verläufen und nicht aus dem Browser.
Setzungen (z. B. 60–70 % geplante Sätze) sind Vorschläge, keine Leitlinie.

**Reihenfolge-Prinzip:** erst Abstürze und Sicherheit, dann falsche Zahlen, dann Trainingslogik (Deload), dann Feinschliff.
Jede Welle: Tests zuerst für den Fehlerfall, dann Fix, dann Tests grün, committen, deployen (`./deploy/pi-deploy.sh`).

---

## Welle 1 – Abstürze und Sicherheit (klein, sofort)

| # | Was | Wo | Aufwand |
|---|---|---|---|
| 1.1 | `plan_structure._propose`: Schleifenvariable `short` überschreibt die Liste → TypeError bei Plänen ohne Geschwistertag; Test mit zwei Oberkörper-Tagen. `coach_daily.py`: `coach.context` in den `try`, damit ein Profil nicht alle stoppt. | `app/plan_structure.py:326,376,427`, `scripts/coach_daily.py` | klein |
| 1.2 | Verletzungs-Stichwörter: **eine** Liste im Backend, der Wizard liest sie; „kreuzband“ vor „kreuz“; ergänzen: Meniskus, Ellenbogen, Ischias, Hüftgelenk; Test. | `planner/profile_model.py`, `static/js/wizard.js` | klein |
| 1.3 | Einheiten-API validieren (Zeitstempel nicht in der Zukunft/kein Text, `reps` ≤ 100, RPE 1–10); Körpergewicht 25–350 kg mit Rückfrage bei großem Sprung (8,2 kg hebt heute das Kalorienziel um +300). | `app/main.py`, `app/body.py`, `app/nutrition.py` | klein–mittel |
| 1.4 | Verneinung bei Beschwerden („keine Knieprobleme“ sperrt heute Knie-Übungen): Verneinung erkennen oder Chips statt Freitext. | `injuries_from` | klein–mittel |

## Welle 2 – Falsche Zahlen

| # | Was | Aufwand |
|---|---|---|
| 2.1 | **„Ziel getroffen“ an einer Stelle:** Server liefert je Tag Budget, gegessen, Treffer, über; `week()` rechnet mit Budget je Tag; Frontend verliert die eigene Rechnung; Ring „zu viel“ erst außerhalb des Korridors; Teiltage nicht werten. | klein–mittel |
| 2.2 | **Portionsregeln** (`portions.py`): Wortgrenzen, Zubereitungswörter (getrocknet, Pulver) ausnehmen, Reihenfolge (Knäcke/Toast vor „brot“), „Riegel“ bei Schokolade; **Regressionstest über alle BLS-Namen** (kcal der ersten Einheit plausibel). | mittel |
| 2.3 | Standardmenge nie eine ganze Packung; eine Schwelle serverseitig; `units` auch für Online-Treffer. | klein |
| 2.4 | Wasser: Minus nur bis zur Tagessumme, Trainingszuschlag auch bei gesetztem Aktivitätsniveau, gemeinsame Formatierung. | klein |
| 2.5 | Kalorien-Tempo: Text und `weekly_kg` aus dem tatsächlichen Defizit (Untergrenze greift: real 0,33 statt 0,45 kg/Woche); kein Defizit für Minderjährige. | klein |
| 2.6 | Verlauf-Kalender und Dot-Raster nach Ortstag statt UTC; Export Körper ohne doppelte Gewichte; Export-Details. | klein |
| 2.7 | e1RM: `reps + reserve` deckeln; Kalibrierung speichert kein erfundenes RPE; Bestleistungen zeigen Zahl und Pfeil aus **einer** Rechnung mit 12-Wiederholungen-Grenze. | klein |

## Welle 3 – Deload, Blockuhr, Wiedereinstieg (der Anlass)

Reihenfolge ist zwingend, 3.1 vor 3.2 vor 3.3.

| # | Was | Wo | Aufwand |
|---|---|---|---|
| 3.1 | **Signale reparieren:** e1RM mit RPE und nie über Gewichtssprünge hinweg; „Stillstand“ nur wenn nicht am oberen Ende der Wiederholungen; Muskelkater nur der letzten 14 Tage; nur Wochen mit tatsächlichem Training zählen. Beseitigt den Deload-Fehlalarm in Woche 3. | `planner/autoregulate.py:108-118`, `progression.py:176-201` | klein–mittel |
| 3.2 | **Deload-Gate und Blockuhr nach Trainingsdichte:** Eine Woche zählt nur bei ≥ 60–70 % der geplanten Sätze; kein Deload ohne ≥ 3 trainierte Wochen von 4; kein erzwungener Deload in Woche 8; ehrliche Meldung statt „Leistung passt noch“, wenn keine Daten vorliegen. | `blocks.py:98-115`, `autoregulate.py:62,180` | mittel |
| 3.3 | **Wiedereinstiegswoche** bei Lücke > 14 Tage: RIR 3–4, etwa zwei Drittel der Sätze, Signale 2 Wochen aus, Neustart des Blocks ab > 4 Wochen; `recommend` wählt bei Deload + Lücke den Wiedereinstieg. | `planner/` | mittel |
| 3.4 | Nach dem Deload von der Last **vor** dem Deload weitermachen; ehrliche Prozentangaben bei Deload/Wiedereinstieg (großer Geräte-Sprung). | `progression.py` | klein–mittel |
| 3.5 | Coach: Prompt und Kontext an den tatsächlichen Deload-/Rückkehr-Zustand koppeln; Abstand zur letzten Einheit auch jenseits von 6 Wochen nennen; Fallback-Tipps nach Blockstatus. | `coach*.py` | klein |
| 3.6 | Auswertung nach der Einheit: Block per Einheitsdatum (Deload-Einheit zeigt später nicht „Woche 1“ / „weniger Sätze“); Satzzählung nur für geplante Übungen. | `session_review.py` | mittel |

## Welle 4 – Ernährung, Readiness, Fasten

| # | Was | Aufwand |
|---|---|---|
| 4.1 | **Kalorien-Nachsteuerung härten:** ≥ 5 Messtage in 28 Tagen, Eintragsquote prüfen, kleinere Schritte (statt bis ±300), Ziel je Tag fixieren. | mittel |
| 4.2 | Trainingstag-Kalorienziel nur für tatsächlich absolvierte Einheiten (vergangene Tage); Cardio netto und anteilig; Sport-kcal aus Ist-Einheiten. | klein–mittel |
| 4.3 | **Readiness:** Schwellen (50/30), Muskelkater „leicht“ ohne Abzug, Anpassung je Übung differenzieren, nicht mit Deload stapeln, Last auf Geräteschritt runden, `session_review` an die angepassten Sätze koppeln. | mittel |
| 4.4 | Fasten-Aufstieg: nur eine Stufe, nur die letzten 14–21 Tage; Eiweiß-Tipp mit dem Ernährungsziel abgleichen; Essensfenster bei > 24 h ausblenden. | klein |
| 4.5 | Körper-Urteil: ≥ 4 Messtage in 28 Tagen, Unsicherheitsband; BMI-Schutz für Abnehmen-Ziele. | klein |

## Welle 5 – Coach-Vorschläge, Training, Fortschrittsanzeige

| # | Was | Aufwand |
|---|---|---|
| 5.1 | **Coach-Vorschläge prüfen:** Bewegungsmuster/Muskelgruppe, Beschwerden, keine Cardio-Übungen (heute: Bankdrücken → Laufband); Katalog im Prompt vorfiltern. | klein |
| 5.2 | Übungstausch setzt Wiederholungen/Pause neu und leert `target_weight`, einheitlich für Chat, PATCH und Plan-UI; `apply_action` robust gegen gemischte Vorschläge und falsche `plan_id`; Sätze-Vorschläge begrenzen und runden. | klein–mittel |
| 5.3 | Training (Frontend): Schrittweite je Übung vom Server für Tasten, Kalibrierung und Aufwärmsatz; kurze Pause nach Aufwärmsatz; „zuletzt“-Index nach Arbeitssätzen. | klein–mittel |
| 5.4 | Fortschritt: Zielband je Gruppe aus `muscles.GROUPS` statt 10–20 für sechs grobe Gruppen; Ziellinie mit festem geplanten Nenner. | klein–mittel |
| 5.5 | Abzeichen: „Bestleistungen“ je Einheit statt je Satz; Serie über Trainingsquote mit Karenz. | mittel |

## Welle 6 – Niedrig / Aufräumen

Rezept-Hinweis zum Kochgewicht; KI-Erkennung gegen Schätzung prüfen; Wizard-Frage nach letzter Trainingszeit; Zusatz-/Tauschübung mit Vorschlag und „zuletzt“; Detail-Sheet ohne „über“ bei Eiweiß; Mengen-Stepper; Literatur-Zitate vereinheitlichen (Remmert-/Pelland-Jahr, EFSA-Kommentar in `nutrition.py:415`, Fallback-Wasserziel nur Getränkeanteil); Übungsbibliothek (Seitheben-Hinweis, Bild Nordic Curl, Versionsmarker für Seed-Texte); Backup auf ein zweites Gerät (liegt heute auf derselben SD-Karte); Tagesskript gegen Doppelstart; Dauer-Hinweis bei vergessenem Beenden.

---

## Entscheidungen für dich

1. **Shopping-Topf** (Mindestanteil Sätze, 1 Zahlung/Tag): bewusst weglassen? Das Feature ist deine Entscheidung für Tina (Motivation), die Regel würde Mogeln erschweren, aber auch Belohnung nehmen.
2. **Ernährungsrichtung vom Trainingsziel entkoppeln** (Produktentscheidung, Teil 2, 2.3).
3. **Deload-Schwelle 60–70 % der Sätze:** Setzung, du kannst strenger oder lockerer wählen.
4. **Backup-Ziel:** wohin (zweites Gerät, Cloud)? Braucht eine Entscheidung, bevor ich es baue.

## Nicht abgedeckt (ehrlich)

Nichts im Browser geprüft; reale Verläufe auf dem Pi nicht gelesen (alle Randfälle synthetisch); ungelesen blieben `scanner.js`, `outbox.js`, `main.js`, `coach.js`, `topf.js`, `uebungen.js` und `food_ai` (nicht ausgeführt). Literatur teils nur über Zusammenfassungen belegt; Details in Teil 3, Abschnitt „Literatur-Check“.
