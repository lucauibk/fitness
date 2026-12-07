# Fitness-App: fachliche Sinnhaftigkeit, Teil 2 (Frontend und Daten-Backend)

Stand: 2026-11-17. Fortsetzung von `docs/funktionen-sinnhaftigkeit.md` (Teil 1). Geprüft wurde der echte Code in `/Users/lucasturz/Projects/fitness`; Zeilenangaben beziehen sich auf diesen Stand. Dieselben Kriterien wie in Teil 1: fachliche Sinnhaftigkeit von Regeln, Randfälle (lange Pausen, wenig Historie, fehlende Daten), nicht Design oder Code-Stil. Urteilsskala: **sinnvoll** / **mit Einschränkung** / **fragwürdig** / **Fehler**.

Gelesen wurden vollständig: `static/js/ernaehrung.js`, `plan.js`, `profil.js`, `koerper.js`, `verlauf.js`, `wizard.js`, `fortschritt.js`, `erfolge.js`, `heute.js`, `training.js`, `naechster.js`, `cardio.js` sowie `app/food_catalog.py`, `portions.py`, `recipes.py`, `food_ai.py`, `export.py` und die dort verwendeten Teile von `nutrition.py`, `stats.py`, `activity.py`, `body.py`, `planner/profile_model.py`. Alle Aussagen sind gekennzeichnet:

- **[Sim]**: durch Ausführen des Codes belegt (Testdaten in temporären Datenbanken im Scratchpad, `fitness.db` und der Pi unverändert, kein Server gestartet).
- **[Code]**: aus dem gelesenen Code abgeleitet, nicht ausgeführt.
- Fachliche Aussagen aus Wissen/Literatur sind als solche markiert und nicht nachgeschlagen.

## Kurzfazit

1. **Verletzungs-Stichwörter: Frontend und Backend widersprechen sich, mit Sicherheitsrelevanz.** Der Wizard (`wizard.js:30-35`) behauptet "gleiche Stichwörter wie der Server" und zeigt "Meniskus" als erkanntes Knie-Chip; der Server (`planner/profile_model.py:11-15`) kennt "Meniskus", "Ischias", "Ellenbogen", "Hüftgelenk" nicht, der Plan behält dann belastende Übungen. "Kreuzbandriss" (Knie) wird auf beiden Seiten als **unterer Rücken** gelesen **[Sim]**.
2. **"Ziel getroffen" ist an fünf Stellen unterschiedlich definiert.** Tagesansicht und Heute-Kachel rechnen Ziel plus Cardio, Wochenbilanz, Wochenband und Detail-Sheet rechnen ohne Cardio. Bei identischen Daten sagt die Tagesansicht an vier Tagen "Kalorien im Zielbereich", die Wochenbilanz "0 von 4 getroffen" und "deutlich über dem Ziel" **[Sim]**.
3. **Korrektur zu Teil 1 (Kapitel 10 "Portionen: sinnvoll"): Die Portionsregeln sind systematisch fehlerhaft.** Gegen alle 7.140 BLS-Lebensmittel gerechnet: 2.122 bekommen eine Einheit, bei 143 davon ist es ein Trocken-, Pulver-, Konserven- oder Instant-Produkt mit Frischgewicht, bei 39 hat schon die erste (Standard-)Einheit über 600 kcal, zum Beispiel "Mango getrocknet, 1 Stück = 300 g = 966 kcal" oder "Bierwurst, 1 Krügerl = 500 g = 1.375 kcal" **[Sim]**.
4. **Die Standardmenge kann eine ganze Packung bis 1 kg sein**, weil Server (`portions.py:114`, Packung ≤ 1000 g) und Frontend (`ernaehrung.js:967-974`, "große Packungen sind keine Portion", ≤ 250 g) zwei Schwellen für denselben Begriff haben **[Code]**.
5. **Wasser:** Die Minus-Taste kann eine Anzeige erzeugen, die der Server nicht bestätigt (Anzeige 250 ml, Server 0 ml) **[Sim]**; der Trainingszuschlag zum Trinkziel entfällt, sobald das Aktivitätsniveau gesetzt ist, was der Assistent immer tut **[Code]**.
6. **Training:** Die Plus/Minus-Tasten ändern das Gewicht immer um 2,5 kg, die Kalibrierung rechnet mit 1 oder 2,5 kg, der Server mit `step_for` (Kurzhantel 1-2 kg, Maschine 5 kg). Nach einem Aufwärmsatz läuft die volle Satzpause (120 s bei Grundübungen) **[Code]**.
7. **Fortschritt:** Das Zielband "10-20 Sätze" gilt für sechs grobe Gruppen, der Plan arbeitet mit zehn Gruppen und eigenen Landmarken; "Beine" 10-20 liegt unter der Summe der MEV-Werte (24), "Rumpf" 10-20 über dem MAV (8) **[Code]**. Bestleistungen mischen eine Kalman-Zahl (≤ 12 Wdh., mit RPE) mit Pfeil und Verlauf aus unbegrenztem Epley.
8. **Export Körper:** Jedes gemessene Gewicht steht doppelt in der CSV (einmal als "Gewicht", einmal als Messung) **[Sim]**.

Gesamteindruck: Die Rechnungen selbst (Kalorienziel, Makros, Fastenregeln, Plan-Assistent, Progression im Training) sind fachlich vernünftig. Die Probleme liegen an den **Nahtstellen**: dieselbe Größe wird an mehreren Stellen mit anderen Konstanten berechnet (Ziel, Schritte, Gruppen, Schwellen), und Daten- oder Regeltabellen (Portionen, Stichwörter) sind nie gegen die echten Daten getestet worden.

---

## Übersicht

| Bereich | Funktion/Regel | Urteil | Priorität |
|---|---|---|---|
| Wizard | Verletzungs-Stichwörter Frontend vs. Backend, "Kreuzband" → Rücken | Fehler | hoch |
| Ernährung | "Ziel getroffen": Tag, Ring, Woche, Wochenband, Detail-Sheet unterschiedlich | Fehler | hoch |
| Portionen | Regelwerk (Trocken/Pulver, Teilwort-Treffer, Reihenfolge, Riegel/Rippe) | Fehler | hoch |
| Mengen | Standardmenge = ganze Packung bis 1 kg, zwei Schwellen | fragwürdig | hoch |
| Ernährung | Wochenbilanz zählt jeden Tag mit irgendeinem Eintrag | mit Einschränkung | mittel |
| Ernährung | Cardio brutto, Kraft netto, Kalorienbudget 1:1 (Ergänzung zu 4.4 in Teil 1) | mit Einschränkung | mittel |
| Ernährung | Detail-Sheet: Eiweiß >105 % "über", Zucker gegen WHO-Freizucker | fragwürdig | mittel |
| Wasser | Trainingszuschlag entfällt bei gesetztem Aktivitätsniveau | Fehler | mittel |
| Wasser | Minus-Taste: Anzeige ≠ Server | Fehler | mittel |
| Wasser | Rundung Profil "2,45 L" vs. Ernährung "2,5 L" | mit Einschränkung | niedrig |
| Rezepte | Kochgewicht "optional", Gramm-Eintrag vom Teller verzerrt, keine Neuberechnung | mit Einschränkung | mittel |
| KI-Erkennung | Erster Treffer ungeprüft, Rückfall 1 kcal, Standard 100 g | mit Einschränkung | mittel |
| Mengeneingabe | Stepper, Rundung auf halbe Einheiten, 1.000-Anzeige | mit Einschränkung | niedrig |
| Fasten (Frontend) | Phasen-Texte, Essensfenster bei > 24 h, Pause-über-Nacht | sinnvoll (Rand) | niedrig |
| Texte | "Eiweiß am besten nach dem Training" | mit Einschränkung | niedrig |
| Profil | Tempo-Texte "etwa 0,5 %" / kg pro Woche bei Untergrenze | Fehler (klein) | mittel |
| Profil | Kein Altersschutz für Kaloriendefizit | fragwürdig | mittel |
| Profil | Ein Ziel für Plan und Kalorien, "Kraft" = immer +150 kcal | mit Einschränkung | niedrig |
| Wizard | Erfahrungsstufe nach Zeitangabe | mit Einschränkung | mittel |
| Wizard | Tage, Einheiten, Aufteilung | sinnvoll | - |
| Plan | Wiederholungsbereich, Hinweise, Volumen-Ist | sinnvoll (Rand) | niedrig |
| Training | Gewichtsschritte: ±2,5 / 1-2,5 / `step_for` | fragwürdig | mittel |
| Training | Pause nach Aufwärmsatz = volle Pause | Fehler | mittel |
| Training | Aufwärmsatz: ein Satz, 50 %, Arbeitswiederholungen | mit Einschränkung | niedrig |
| Training | Kalibrierung schreibt ein erfundenes RPE | fragwürdig | mittel |
| Training | Zusatz-/Tauschübung ohne Vorschlag und ohne Verlauf | mit Einschränkung | mittel |
| Training | "zuletzt"-Hinweis verrutscht nach Aufwärmsatz | Fehler (klein) | niedrig |
| Training | RPE-Skala 6-10, nur letzter Satz; Scheiben-Rechner | sinnvoll (Rand) | niedrig |
| Anzeige | `setsSummary` zeigt nur das höchste Gewicht | Fehler (klein) | niedrig |
| Verlauf | Kalender und Monate nach UTC-Datum; "kg bewegt" ohne Körpergewicht | Fehler (klein) | mittel |
| Fortschritt | Zielband 10-20 Sätze für sechs Gruppen | fragwürdig | mittel |
| Fortschritt | Trend-Ziellinie und "x von y Tagen aktiv" | Fehler (klein) | mittel |
| Fortschritt | Bestleistungen: Zahl (Kalman) vs. Pfeil/Verlauf (Epley ohne Grenze) | Fehler | mittel |
| Körper | Veränderung ohne Zeitbezug, BIA-Delta, Skalierung der Kurve | mit Einschränkung | niedrig |
| Körper | Urteil kennt die gewählte Tempo-Stufe nicht | mit Einschränkung | niedrig |
| Erfolge | Texte "Einen Monat lang", "Erste Körperanalyse" | mit Einschränkung | niedrig |
| Heute/Nächster | Check-in-Standard, nächster Satz, Meta-Zeile | sinnvoll | - |
| Cardio | WHO-Balken zählt alle Minuten gleich | mit Einschränkung | niedrig |
| Export | Körper-CSV doppelt; Ernährung ohne Details; Sätze ohne Uhrzeit | Fehler / mit Einschränkung | mittel |
| Lebensmittel | Synonyme AT/DE, Suche | sinnvoll (Stichprobe) | - |

---

## 1. Ernährung

### 1.1 "Ziel getroffen" - fünf Definitionen (`ernaehrung.js`, `heute.js`, `nutrition.py`)
- **Heute:**
  - Tagesansicht, Text: `day_feedback` (`nutrition.py:341-363`) rechnet gegen **Ziel + verbrannte Cardio-kcal** (`allowance`, `:348`), "im Zielbereich" bei ±10 %.
  - Ring (`heroRing`, `ernaehrung.js:46-60`) und Heute-Kachel (`heute.js:208-222`): derselbe Budget-Wert, aber `over = eaten > budget`, also "kcal zu viel" und roter Ring ab **+1 kcal**. In `nutriCard` steht darunter gleichzeitig die Textzeile (`:758`), bei +5 % also "120 kcal zu viel" und "Kalorien im Zielbereich" auf demselben Bildschirm **[Code]**.
  - Wochenbilanz: `week()` (`nutrition.py:366-410`, `kcal_ok` `:398`) rechnet gegen `goal_kcal` **ohne** Cardio.
  - Wochenband: `weekCard()` (`ernaehrung.js:171-183`) rechnet den Treffer **im Browser noch einmal** (`WEEK_CORRIDOR = 0.10`, "spiegelt app/nutrition.py KCAL_CORRIDOR; der Server liefert pro Tag kein Flag"), ebenfalls ohne Cardio.
  - Detail-Sheet (`targets()`, `ernaehrung.js:89-94`; Zustand `:105-106`): Ziel ohne Cardio, "über" ab +5 %.
- **Problem [Sim]:** Mann, 80 kg, Abnehmen, an vier Tagen je 40 Minuten Laufen (400 kcal), gegessen genau Ziel + 400 kcal (also genau auf dem Budget). Tagesansicht: an allen vier Tagen "Kalorien im Zielbereich". Wochenbilanz: "Im Schnitt 2430 kcal bei 2030 kcal Ziel", "Das ist deutlich über dem Ziel", "Kalorienziel an 0 von 4 Tagen getroffen"; das Wochenband zeigt vier Mal "verfehlt". Wer Cardio macht und nach Budget isst, wird in der Woche als Überesser dargestellt.
- **Empfehlung:** Eine einzige Quelle: `nutrition.day_status(profile, day)` liefert pro Tag `budget`, `eaten`, `hit` (±Korridor), `over`. Tagesansicht, Ring-Text, Wochenbalken, `kcal_ok`, Detail-Sheet und Heute-Kachel lesen nur dieses Feld; der Browser rechnet nichts mehr nach. `week()` rechnet je Tag mit Budget (Ziel + Cardio dieses Tages). Ring: "zu viel" erst außerhalb des Korridors, sonst "im Ziel".
- **Aufwand:** klein-mittel (ein Server-Feld, Frontend entfällt an vier Stellen).

### 1.2 Wochenbilanz zählt Teiltage (`nutrition.py:366-410`)
- **Heute:** Ein Tag zählt, sobald `kcal > 0` (`logged`, `:385`) und er nicht heute ist. Ab drei solcher Tage (`MIN_WEEK_LOGGED`) gibt es Durchschnitt, "Ziel an x von n Tagen getroffen" und die Wochenband-Haken.
- **Problem [Code]:** Ein Tag mit nur einem eingetragenen Snack (150 kcal) ist ein "Tag mit Eintrag": er drückt den Durchschnitt, zählt als "verfehlt" und erscheint rot. Der Text relativiert nur den Durchschnitt ("oder es fehlen Einträge"), nicht das "an 1 von 4 Tagen getroffen".
- **Empfehlung:** Ein Tag zählt erst ab einer Mindestmenge (z. B. ≥ 50 % des Budgets oder ≥ 2 Mahlzeiten) oder wenn die Person ihn als vollständig markiert hat; Teiltage werden als "unvollständig" grau gezeigt und nicht gewertet.
- **Aufwand:** klein.

### 1.3 Cardio brutto, Kraft netto (`activity.py:8-27`, `nutrition.py:98-110`, `cardio.js`)
- **Heute:** Krafttraining geht netto in das Ziel ein ((MET 5 - 1) × kg × h, `nutrition.py:106`), Cardio dagegen **brutto** (MET × kg × h, `activity.py:25-27`) und wird 1:1 aufs Tagesbudget gerechnet (`nutrition.budget`, `:306-310`). Teil 1 (4.4) kritisiert das Zurückessen; hier kommt die Inkonsistenz dazu.
- **Problem [Code, Rechnung]:** Der Alltags-PAL enthält den Ruheumsatz (1 MET) schon. Brutto zu zählen überschätzt Gehen (3,5 MET) um rund 40 % (3,5 statt 2,5 netto), Laufen (9,8 MET) um rund 10 %; bei 60 Min und 75 kg Gehen sind das 75 kcal zu viel auf dem Budget. Der Eintrag "Wert der Pulsuhr" (`cardio.js` Hinweis) mischt je nach Uhr aktive und Gesamtkalorien.
- **WHO-Balken** (`cardio.js:6,45-52`): zählt alle Minuten gleich auf 150 min "moderate Bewegung". WHO rechnet intensive Minuten doppelt (75-150 min intensiv entsprechen 150-300 moderat; aus dem Gedächtnis, nicht nachgeschlagen), der Balken unterschätzt also Laufen/HIIT, und er blendet Krafttraining (WHO: ≥ 2 Tage) aus.
- **Empfehlung:** Cardio netto (MET - 1) rechnen und anteilig (50-75 %) aufs Budget geben, eine Einheit (netto) für Kraft und Cardio; Uhren-Wert als "aktive kcal" beschriften. WHO-Balken: intensive Minuten ×2.
- **Aufwand:** klein.

### 1.4 Detail-Sheet und Referenzwerte (`ernaehrung.js:89-114`, `nutrition.py:295-303`)
- **Heute:** Zustand "over" gilt für jedes Ziel mit `kind: "goal"` ab > 105 %, also auch für **Eiweiß** und Kohlenhydrate. Zucker "max." = 10 % der Kalorien / 4 (`nutrition.py:301`, 2.000 kcal → 50 g), verglichen mit dem **Gesamtzucker** laut BLS (Kommentar `:298` räumt das selbst ein: "Orientierung, keine Grenze").
- **Problem [Code]:** Mehr Eiweiß als das Ziel wird optisch als Überschreitung markiert, während die Tagesrückmeldung bei ≥ 90 % "Eiweißziel erreicht" sagt. Die WHO-Grenze von 10 % gilt für **freien** Zucker; Obst, Milch und Joghurt zählen im BLS-Gesamtzucker mit (ein Apfel plus 150 g Joghurt liegen schon bei ~25 g). Ein gesunder Tag mit Obst wird so rot.
- **Empfehlung:** Eiweiß und Makros ohne "über" (nur "erreicht" ab 90 %); Kalorien über das gemeinsame Tagesstatus-Feld (1.1). Zucker entweder ohne rote Markierung als reine Orientierung zeigen oder gegen freien Zucker rechnen, wenn das Datenfeld vorhanden ist; sonst Grenze auf ca. 90 g Gesamtzucker anheben (Setzung, keine Leitlinie).
- **Aufwand:** klein.

### 1.5 Wasser (`nutrition.py:414-426`, `ernaehrung.js:1882-1898`, `heute.js:487-503`, `profil.js:37`)
- **Trainingszuschlag entfällt [Code]:** `_water_goal_computed` (`:419-424`) nutzt die Trainingstage nur, wenn **kein** `activity_level` gesetzt ist. Der Ernährungs-Assistent setzt das Niveau immer und definiert es ausdrücklich "ohne Krafttraining" (`profil.js:149`). Wer 5× pro Woche trainiert und "Bürojob" wählt, bekommt 33 ml/kg + 0 ml; wer das Niveau nie gesetzt hat, bekommt +700 ml. Beim Kalorienziel wird Sport dagegen getrennt addiert. Zwei Regeln für dasselbe Training.
- **Minus-Taste [Sim]:** Server erlaubt `ml` von -2000 bis +2000 pro Eintrag (`routes/nutrition.py:70`) und summiert; `day()` schneidet nur die **Summe** bei 0 (`nutrition.py:329`). Frontend schneidet ebenfalls lokal (`Math.max(0, …)`, `ernaehrung.js:1891`). Ablauf: leerer Tag, "-250" (Anzeige 0), "+250" (Anzeige 250). Server-Summe: 0. Nach dem Neuladen steht 0, obwohl man 250 ml getrunken hat.
- **Rundung [Code]:** Profil rundet auf 50 ml und kürzt (`liters`, `profil.js:37` → "2,45 L"), Ernährung und Heute zeigen eine Nachkommastelle ("2,5 L") für dieselben 2.450 ml.
- **Fachlich:** 33 ml/kg (Teil 1, 4.6) bleibt ein Richtwert für Gesamtwasser inkl. Nahrung; für ein "Getränke-Ziel zum Abhaken" eher hoch.
- **Empfehlung:** Zuschlag aus Trainingstagen immer addieren (wie beim Kalorienziel); Minus nur bis zur aktuellen Tagessumme zulassen (Server begrenzt `ml ≥ -Tagessumme`); eine gemeinsame Format-Funktion.
- **Aufwand:** klein.

### 1.6 Mengen und Einheiten (`ernaehrung.js:965-1115`, `portions.py:107-123`)
- **Standardmenge = ganze Packung [Code]:** Der Server hängt jeder Einheitenliste eine "Packung" bis **1000 g** an (`portions.py:114`); `amountBox` startet bei "Einheit 0, Menge 1" (`ernaehrung.js:1041-1046`), die Zeile in der Liste zeigt als Hauptzahl "kcal pro <erste Einheit>" (`foodRow`, `:1028`). Hat ein Produkt keine Portion, ist die Standardmenge die Packung (500 g Nudeln = 1.750 kcal, 1 kg Mehl = 3.500 kcal) und wird mit einem Tipp eingetragen. Das Frontend kennt für Produkte **ohne** Serverliste (Online-Treffer, `servingOf`) nur Packungen ≤ 250 g mit dem Kommentar "große Packungen sind keine Portion". Dasselbe Produkt hat also je nach Weg (online gefunden / lokal gespeichert / gescannt) eine andere Standardmenge. Die Online-Suche (`routes/nutrition.py:/foods/search`) liefert keine `units`, lokale Suche und Barcode-Treffer schon.
- **Stepper [Code]:** Eingabefeld erlaubt `min=0.25 step=0.25` (`:1061`), die Tasten rechnen in halben Schritten mit Untergrenze 0,5 (`:1086`): Von 0,25 springt "+" auf 1, "-" auf 0,5. Beim Wechsel der Einheit wird auf halbe Einheiten gerundet (`:1081`), 0,3 Portionen werden 0,5.
- **`asUnits` [Code]:** Einträge mit 0,25 oder 1,3 Einheiten werden in Gramm angezeigt (nur ganze und halbe Vielfache gelten als "glatt", Toleranz 1 % einer halben Einheit); harmlos, aber 0,25 Scheiben sind im Eingabefeld erlaubt.
- **Anzeige [Code]:** `num(it.grams)` in der KI-Prüfmaske (`:1591`) setzt formatierte Zahlen in ein Zahlenfeld: bei ≥ 1000 g steht "1.000" im Feld, ein Zahlenfeld nimmt das nicht an (leer); Dezimalwerte werden auf ganze Gramm gerundet angezeigt, intern bleibt der Wert.
- **Empfehlung:** Packung nie als vorbelegte Standardmenge; Standard = Portion, sonst 100 g (bzw. letzte Menge). Eine Schwelle, serverseitig, und `units` auch für Online-Treffer. Stepper in Schritten der Eingabe (0,25) oder Eingabe auf 0,5 begrenzen.
- **Aufwand:** klein.

### 1.7 Portionsregeln `portions.py` (Korrektur zu Teil 1, Kapitel 10) **[Sim über alle BLS-Namen]**
- **Heute:** 71 Regeln mit regulären Ausdrücken (`:14-94`), "die erste passende Regel gewinnt, also stehen spezielle Muster vor allgemeinen" (`:8-9`); 2.122 von 7.140 BLS-Lebensmitteln bekommen Einheiten, die erste ist die Standardeinheit.
- **Probleme (jeweils an echten BLS-Namen):**
  - **Zubereitungszustand wird ignoriert.** "Mango getrocknet": Stück 300 g (966 kcal), "Apfel getrocknet": Stück (mittel) 150 g (363 kcal; ein Apfelring wiegt 5-10 g), "Aprikose/Pflaume/Ananas/Birne/Pfirsich getrocknet" mit Frischgewichten (`:16-31`). `nutrition.PREPARED` kennt die Wörter bereits, wird hier nicht benutzt. Zusammen 143 Namen mit "getrocknet/Pulver/Konserve/Instant/Trockenprodukt".
  - **Pulver bekommt Getränkemaße.** `^(kaffee|…)` (`:84`): "Kaffeeersatzpulver" Tasse 150 g (419 kcal), "Cappuccino Instantpulver, gesüßt" Tasse 150 g (605 kcal), "Kaffeesahne" Tasse 150 g (186 kcal). `suppe|eintopf` (`:91`): "Pilzcremesuppe Instantpulver" Teller 300 g (1.014 kcal), Brühwürfel "Teller 300 g", "Suppenhuhn Schenkel roh" Teller 300 g (771 kcal).
  - **Teilwort statt Wort.** `ol( |$)` (`:75`, Öl) trifft "Rum 80 % vol" (aus "… vol"), "Hefeweizen 0,0 % vol", "Endivie/Escariol" (jeweils "TL 4 g"); `kuchen|torte|strudel` (`:88`) trifft "Tortellini/Tortelloni getrocknet" (Stück 120 g = 443 kcal pro Nudel), "Lebkuchen" (Stück 120 g), "Rotkohlgemüse (küchenfertig)"; `^(bier|…)` (`:82`) "Bierwurst" Krügerl 500 g (1.375 kcal); `^(wein|…)` (`:83`) "Weinbrand/Brandy" Achtel 125 ml (276 kcal statt 2-4 cl); `^(lachs|…)` (`:73`) "Lachsschinken/Lachsrogen" Filet; `^(mandel|…)` (`:78`) "Mandeldrink/Walnusseis" Handvoll 30 g; `^quark( |$)` (`:61`) "Quark-Plunder" Becher 250 g (995 kcal).
  - **Reihenfolge:** `brot( |$)` (`:48`) steht vor `^toastbrot` und `^knackebrot` (`:49-50`) und fängt "Weizentoastbrot" (Scheibe 50 g statt 25-30 g) sowie "Dinkelvollkornknäckebrot mit Ölsamen und Hartkäse" (Scheibe 50 g = 212 kcal statt ~45 kcal) ab. Die Toast-Regel trifft damit praktisch nur noch fertige "Toast mit Schinken…"-Gerichte.
  - **Mehrdeutige Einheit:** "Riegel/Rippe" 5 g (`:86`) ist bei Schokolade die Standardeinheit: "1 Riegel" Milchschokolade wird als 5 g = 27 kcal eingetragen (ein Riegel wiegt 20-50 g, eine Rippe 5 g).
  - **Hühnerei** (`:56`) kennt nur "roh" und "gekocht"; "Hühnerei gebacken/gebraten/pochiert", Spiegelei, Rührei haben keine Einheit. Das Stückgewicht 58 g (M) gilt mit Schale; BLS-Werte beziehen sich auf den essbaren Teil (~50 g) - Abweichung etwa 10 %, nach meiner Erinnerung, nicht nachgeschlagen.
  - **Öl** TL 4 g / EL 10 g (`:75`) liegt unter den üblichen 4,6 / 13-14 g (Dichte 0,92); bei 900 kcal/100 g macht das etwa 30 kcal je Esslöffel.
- **Empfehlung:** (1) Regeln nur auf **Wortgrenzen** und auf **Namensanfang** (`^`), (2) Namen mit Zubereitungswörtern (`PREPARED`, "Pulver", "Instant", "Trockenprodukt", "getrocknet", "Konserve") von Frischregeln ausnehmen, (3) spezielle Regeln (Knäcke, Toast, Lachsschinken, Bierwurst) vor allgemeinen, (4) Schokolade: Rippe (5 g), Riegel (40 g), Tafel (100 g) getrennt benennen, Standard "Tafel" oder 20 g.
  **Regressionstest:** Skript über `bls_foods.csv`, das für jede Regel die kcal der ersten Einheit prüft (Plausibilitätsgrenze, z. B. > 600 kcal = Fehler, plus "Pulver/getrocknet" ohne eigene Regel = Fehler). Das Prüfskript dieses Berichts ist bereits fast dieser Test.
- **Aufwand:** mittel (Regeln überarbeiten, Test).

### 1.8 Rezepte (`recipes.py`, `ernaehrung.js:1653-1726`)
- **Heute:** Werte je 100 g = Summe der Zutaten / Gesamtgewicht, Gesamtgewicht = Summe der rohen Zutaten, außer "Gewicht nach dem Kochen" ist angegeben (`recipes.py:39`); Portion = Gesamtgewicht / Portionen (`:46`). Das Feld heißt im Editor "optional" (`ernaehrung.js:1671`).
- **Problem [Code]:** Ohne Kochgewicht stimmen **kcal je Portion** (Summe / Portionen), aber nicht die **Gramm**: ein Reisgericht aus 300 g Reis roh wird gekocht 750 g schwer. Wer das Gericht auf dem Teller abwiegt (400 g) und in Gramm einträgt, bucht mit der Dichte des Rohgemischs (bei Nudeln/Reis/Hülsenfrüchten etwa das Zwei- bis Dreifache). Die App kennt den Rohzustand der Zutaten ("roh" im BLS-Namen), weist aber nicht darauf hin. Zusätzlich: Ändert sich eine Zutat oder ein verschachteltes Rezept, wird das Rezept nicht neu gerechnet (nur beim Speichern, `save`, `:51-61`); nur direkte Selbstreferenz ist ausgeschlossen.
- **Empfehlung:** Hinweis am Feld ("Ohne Kochgewicht passen Portionen, nicht Gramm vom Teller"), bei Zutaten mit "roh" und Getreide/Hülsenfrüchten das Feld hervorheben; Portion als Standardmenge für Rezepte (ist bereits `serving_label`); beim Speichern eines Lebensmittels abhängige Rezepte markieren.
- **Aufwand:** klein.

### 1.9 KI-Erkennung (`food_ai.py`, `ernaehrung.js:1532-1646`)
- **Heute:** Claude liefert Name, Suchbegriff, Gramm und eigene kcal-Schätzung. Der Server holt je Teil bis zu 4 Treffer aus BLS/Produkten (`food_ai.py:66-79`), das Frontend wählt den **ersten** vor (`pick: 0`, `:1578`); `kcal_found` wird berechnet (`food_ai.py:102`) und nirgends verwendet.
- **Probleme [Code]:**
  - Kein Plausibilitätsabgleich zwischen Treffer und Claude-Schätzung. "Reis" mit Suchbegriff "Reis" kann auf "Reis poliert, roh" (351 kcal/100 g) fallen (`_generic_bonus` bevorzugt "roh", `nutrition.py:586-596`) bei 200 g gekochter Menge: 702 statt 234 kcal. Der Prompt nennt nur bei Nudeln ausdrücklich "gekocht" (`:25`), und dort 250 g (Portionsregel `portions.py:53`: 200 g).
  - Gibt es keinen Treffer und Claude keine Schätzung (`_num` außerhalb 0-5000 → `None`), zeigt die Maske "0 kcal", der Haken ist gesetzt und der Eintrag wird mit **1 kcal** gespeichert (`Math.max(1, …)`, `ernaehrung.js:1633`).
  - Fehlt oder ist die Gramm-Angabe ungültig, setzt der Server stillschweigend 100 g (`food_ai.py:97`).
- **Empfehlung:** Abweichung `kcal_found` vs. Schätzung > 40 % als Warnhinweis an der Zeile ("Treffer weicht stark von der Schätzung ab") und Treffer nicht vorwählen; Prompt: "bei Reis/Nudeln/Hülsenfrüchten immer gekocht oder roh angeben"; ohne Treffer und ohne Schätzung den Eintrag abwählen statt 1 kcal buchen.
- **Aufwand:** klein.

### 1.10 Fasten im Frontend (`ernaehrung.js:192-349, 531-725`)
- **Phasen-Texte [Code]:** Feste Texte ohne Stundenversprechen, Übergänge bei 15/40/75/100 % des Ziels, ab Ziel + 6 h der Hinweis "iss etwas" (`:203-223`). Inhaltlich vorsichtig und richtig; Randfall: bei einem Ziel von 24 h und mehr (eigene Art bis 48 h) kippt "geschafft" nach 6 h in "iss etwas" - beabsichtigt, aber die Texte unterscheiden nicht, ob es sich um ein bewusst langes Fasten handelt; der Zusatz zu Schwindel erscheint ab Ziel ≥ 18 h in jeder Phase.
- **Essensfenster [Code]:** Anzeige `Ende des letzten Fastens + (24 - Ziel)` (`:335-338`). Bei eigener Art über 24 h wird `24 - Ziel` negativ, das Fenster ist dann immer "vorbei - Zeit zum Fasten", direkt nach dem Ende eines 36-h-Fastens. Auch bei Standardarten sagt die Zeile nach Tagen Pause weiterhin "Fenster vorbei".
- **Pause über Nacht** (`:587`): Mitte der Bereiche (17/19/21/23 Uhr und 6/8/10/12 Uhr) → "rund 7-19 Stunden", Genauigkeit ±2 h; ausreichend als Ausgangspunkt für "kleiner Schritt weiter".
- **Wochenband** (`weekBand`, `:227-238`): Tag im Ziel = Tag des Fastenendes; Standard "x von 7". Serie und Aufstieg siehe Teil 1, Kapitel 6.
- **Empfehlung:** Essensfenster nur für Ziele ≤ 24 h und nur bis zu einer Obergrenze (z. B. 12 h nach dem Ende) anzeigen; sonst Zeile ausblenden. Texte belassen.
- **Aufwand:** klein.

### 1.11 Behauptende Texte
- **"Noch X g Eiweiß - am besten nach dem Training"** (`nutrition.py:359`): behauptet eine Zeitpräferenz. Nach meiner Erinnerung an die Literatur (Schoenfeld und Aragon 2013, nicht nachgeschlagen) ist die Tagesmenge für Muskelaufbau wichtiger als der Zeitpunkt; "am besten" ist zu stark. Empfehlung: "Noch X g Eiweiß - gern über den Tag verteilt".
- **Rückmeldungen "Kalorien im Zielbereich"** hängen an 1.1.
- **Aufwand:** klein.

---

## 2. Profil und Ernährungsziel-Assistent (`profil.js`, `nutrition.py`)

### 2.1 Tempo-Texte und "kg pro Woche" [Sim]
- **Heute:** `PACE_TEXT` (`profil.js:99-104`): "Etwa 0,5 % des Körpergewichts pro Woche - der übliche Richtwert" (Standard-Abnehmen) und "Etwa 10 % über deinem Verbrauch" (Aufbau). Die Karte nennt dazu `weekly_kg` (`nutrition.py:291`: `-adjust * 7 / 7700`).
- **Problem [Sim]:**
  - Die Tempo-Rechnung ist auf Spannen begrenzt (Standard 300-500 kcal, `nutrition.py:41`). Bei ≥ 100 kg Gewicht ergibt "Standard" 0,45 % (100 kg), 0,38 % (120 kg) pro Woche - der Text "etwa 0,5 %" stimmt nur bei 60-90 kg. "Zügig" (500-700 kcal) ergibt bei 50 kg 0,91 %/Woche.
  - Wenn die Untergrenze (`floor`, Teil 1, 4.1) greift, wird `weekly_kg` aus dem **geplanten** Defizit berechnet, nicht aus dem tatsächlichen: 50 kg, 160 cm, weiblich, "zügig": Gesamtumsatz 1.564 kcal, Ziel 1.200 kcal (Untergrenze); die Karte zeigt "etwa 0,45 kg pro Woche (Untergrenze)", das tatsächliche Defizit von 364 kcal entspricht 0,33 kg/Woche.
- **Empfehlung:** `weekly_kg` aus `tdee - kcal` (tatsächliches Defizit) berechnen; Texte ohne feste Prozentangabe oder mit der echten Zahl ("etwa 0,4 % bei deinem Gewicht").
- **Aufwand:** klein.

### 2.2 Altersgrenzen (`profil.js:137`, `nutrition.py:177`)
- **Heute:** Geburtsjahr bis `Jahr - 6` erlaubt; Mifflin-St-Jeor, Defizit-/Aufbau-Zuschläge und Eiweiß 2,2 g/kg gelten für alle Profile. Das Fasten sperrt unter 18 (`fasting_advice.py`), die Kalorienrechnung nicht.
- **Problem [Code]:** Es gibt mehrere Profile auf einem Gerät (Profilwechsel). Ein 14-jähriges Profil mit Ziel "Abnehmen" bekommt ein Kaloriendefizit und eine Erwachsenenformel (Mifflin ist für Erwachsene entwickelt; aus dem Gedächtnis). Fachlich ist Gewichtsreduktion bei Kindern und Jugendlichen eine ärztliche Entscheidung.
- **Empfehlung:** Unter 18 kein Defizit-Tempo und keine automatische Kalorienrechnung für "Abnehmen"; Text "für Jugendliche nicht berechnet". Dasselbe Prinzip wie die BMI-Sperre beim Fasten.
- **Aufwand:** klein.

### 2.3 Ein Ziel für Plan und Kalorien (`profil.js:152-156`, `nutrition.py:43`)
- **Heute:** Der Ernährungs-Assistent schreibt `goal` ins Profil (dasselbe Feld wie im Plan-Assistenten) und setzt `nutrition_auto = true` (`:271-272`, ohne Nachfrage außer einem Hinweis, wenn eigene Werte da waren).
- **Problem [Code]:** "Kraft" bedeutet immer +150 kcal (`GOAL_FIXED`), auch bei hohem Körperfett; "Allgemeine Fitness" ±0. Es gibt keine Kombination "Kraft trainieren, Gewicht halten oder leicht abnehmen". Wer abnehmen will, muss "Abnehmen / Straffen" wählen, und der Plan folgt ("Viel Bewegung, Muskeln erhalten", `wizard.js:10`).
- **Empfehlung:** Tempo "Halten" auch für Kraft anbieten (±0) und die Ernährungsrichtung (Defizit/Halten/Überschuss) vom Trainingsziel entkoppeln. Das ist eine Produktentscheidung, daher niedrige Priorität.
- **Aufwand:** mittel.

---

## 3. Plan-Assistent und Plan (`wizard.js`, `plan.js`)

### 3.1 Verletzungs-Stichwörter [Sim]
- **Heute:** Der Wizard erkennt Freitext mit `AREA_WORDS` (`wizard.js:30-35`: Knie "knie/knee/meniskus", Rücken "…/ischias", Ellbogen "…/ellenbogen", Hüfte "hüfte/huefte/hüftgelenk" …) und kommentiert "Gleiche Stichwörter wie der Server". Der Server (`planner/profile_model.py:11-15`) hat eine **andere** Liste: Knie nur "knie", Rücken "rücken/ruecken/bandscheibe/lws/kreuz", Ellbogen "ellbogen/tennisarm/golfer", Hüfte "hüfte/huefte".
- **Ergebnis der Server-Funktion `injuries_from` [Sim]:**

  | Eingabe | Server erkennt |
  |---|---|
  | "Kreuzbandriss links" | `lower_back` (unterer Rücken) |
  | "Meniskus" | nichts |
  | "Ellenbogen" | nichts (gängige Schreibweise; nur "Ellbogen") |
  | "Ischias" | nichts |
  | "Hüftgelenk", "Nacken", "Sprunggelenk" | nichts |
  | "Knie", "Tennisarm", "Kreuzschmerzen" | `knee`, `elbow`, `lower_back` |

- **Problem:** Wer im Profil "Meniskus" oder "Ellenbogen" schreibt, sieht im Wizard den Knie- bzw. Ellbogen-Chip als aktiv (es gibt keinen "kann die App keinem Bereich zuordnen"-Hinweis), beim Erstellen wird aber der Originaltext an den Server geschickt (`wizard.js:136`), der ihn nicht versteht. Der Plan enthält dann belastende Übungen, obwohl die Oberfläche "Belastende Übungen werden weggelassen" verspricht. Zusätzlich fängt "kreuz" (Rücken) das Wort "Kreuzband" (Knie) ab, in Wizard und Server gleichermaßen: Eine Kreuzbandverletzung wird als Rückenproblem behandelt, die Knie-Belastung bleibt im Plan. Das ist ein Sicherheitsthema, nicht nur Komfort.
- **Empfehlung:** Eine einzige Stichwortliste, vom Backend geliefert (`GET /planner/injury-words`) und im Wizard nur verwendet; "kreuzband" vor "kreuz" prüfen (Knie), Wörter ergänzen (Meniskus, Ellenbogen, Ischias, Hüftgelenk, Nacken, Sprunggelenk/Knöchel mit Hinweis "nicht abgedeckt"); Test, der beide Listen vergleicht. Ungeklärte Angaben bleiben als "nicht zugeordnet" sichtbar (macht das Frontend schon richtig, solange es die Liste kennt).
- **Aufwand:** klein.

### 3.2 Erfahrungsstufe nach Zeitangabe (`wizard.js:13-17`)
- **Heute:** "Einsteiger: weniger als 6 Monate regelmäßig trainiert", "Fortgeschritten: 6 Monate bis 2 Jahre", "Erfahren: mehr als 2 Jahre, Technik sitzt". Die Stufe steuert Volumen (`LEVEL` 0/0,6/1,0), Blocklänge und RPE- statt linearer Progression (Teil 1, 1.4).
- **Problem [Code]:** Selbsteinschätzung nach Dauer, ohne Frage nach Trainingspause oder Regelmäßigkeit. Wer vor drei Jahren zwei Jahre trainiert hat und ein Jahr pausiert hat, wählt "Erfahren" und startet mit voller Volumenstufe. Die App rechnet sonst später stärkebasiert hoch (`infer_experience`) und nie herunter. Die Zeitgrenzen (6 Monate/2 Jahre) sind übliche Setzungen.
- **Empfehlung:** Zusatzfrage "Wann zuletzt regelmäßig trainiert?"; bei > 3 Monaten Pause eine Stufe tiefer vorschlagen (mit Hinweis). Praxisregel, keine Leitlinie.
- **Aufwand:** klein.

### 3.3 Tage, Einheiten, Aufteilung (`wizard.js:61-81, 109-125`)
- **Heute:** Freie Tage (mind. 2 oder keine Auswahl), Einheiten pro Woche 2-6, Empfehlung vom Server, Aufteilung wählbar, Fokus bis 3 Muskeln.
- **Bewertung:** sinnvoll. Randfälle sind abgedeckt: nur 1 freier Tag deaktiviert "Plan erstellen", Einheiten werden auf die freien Tage begrenzt, die Reserve-Tage werden erklärt. Der Fokus-Cap 3 ist eine vernünftige Setzung.

### 3.4 `plan.js`
- **Heute:** Wiederholungsbereich (Standard 8-12, 1-100), Sätze 1-20, Pause 30-300 s mit Platzhalter "Standard: 120 Grundübung, 75 sonst" (`plan.js:287-289`), Volumenansicht "Sätze pro Woche (Ist / Richtwert)" (`:428-438`).
- **Bewertung:** sinnvoll. Ein Bereich mit gleichen Grenzen (z. B. 5-5) funktioniert als lineare Progression (sobald alle Sätze erreicht sind, steigt das Gewicht). Der Platzhalter beschreibt die Rückfallwerte des Trainingsbildschirms (120/75 s), der Generator setzt 150/180/90/60 s (`volume_plan.py:125-131`); das ist konsistent, solange das Feld leer bleibt.
- **Einschränkung:** "Ist" heißt im Volumenblatt "im Plan vorgesehen" (`stats`/`analysis`), im Blockkopf (`plan.js:94-97`) "diese Woche tatsächlich geschafft" (`done/planned`). Zwei Bedeutungen desselben Wortes im selben Bildschirm.
- **Aufwand:** klein (Beschriftung "im Plan" vs. "geschafft").

---

## 4. Training (`training.js`, `naechster.js`)

### 4.1 Gewichtsschritte: drei Regeln (`training.js:190-200, 1017-1028`; `progression.py:65-76`)
- **Heute:**
  - Plus/Minus-Tasten: Gewicht **±2,5 kg**, Wiederholungen ±1 (`stepsHtml`, `:198`).
  - Kalibrierung: Rundung auf 1 kg (unter 20 kg) bzw. 2,5 kg, "mindestens ein Schritt" (`:1024`).
  - Server `step_for(equipment, pattern, top)`: Langhantel 2,5 (Beine 5), Maschine 5 oder 2,5, Kurzhantel 1 kg unter 15 kg, sonst 2 kg, Kabel/Smith 2,5.
- **Problem [Code]:** Die Tasten kennen das Gerät nicht. Seitheben mit 5-kg-Kurzhanteln: Minus ergibt 2,5 kg (-50 %), Plus 7,5 kg (+50 %); an Maschinen mit 5-kg-Stufen existiert 2,5 kg oft nicht; für Kurzhanteln mit 2-kg-Sprüngen gibt es 12,5 kg meist nicht. Die Eingabe erlaubt `step=0.5` (`:103`), der Vorschlag der App selbst springt dagegen in Geräteschritten. Das Körpergewicht-Extra (Unit `koerper`) hat denselben Schritt.
- **Empfehlung:** Die Schrittweite je Übung aus dem Server (`step_for`) mitliefern (`e.step`) und in Tasten, Kalibrierung und Aufwärmrundung verwenden; eine Funktion statt dreier Regeln.
- **Aufwand:** klein.

### 4.2 Pausen-Timer (`training.js:781-905, 975-980`)
- **Heute:** Nach jedem abgehakten Satz (nicht nach dem letzten der Einheit) startet die Pause mit `rest_seconds` der Übung, sonst 120 s (Grundübung) / 75 s (Isolation). Der Timer überlebt Neuladen, ±15 s sind möglich.
- **Problem [Code]:** Der Aufwärmsatz wird wie ein Arbeitssatz behandelt: `startRest(rest, i)` prüft `s.warmup` nicht. Nach 50 % des Arbeitsgewichts folgen 120-180 s Pause (Plan-Wert bei Grundübungen). Üblich sind für Aufwärmsätze 30-60 s (Praxisregel). Bei zwei Aufwärmsätzen kostet das 4-6 Minuten pro Übung.
- **Empfehlung:** Nach Aufwärmsätzen 45 s (oder keine Pause bei Isolationsübungen). Die Pause nach dem letzten Satz einer Übung kann bleiben (Gerätewechsel).
- **Aufwand:** klein (eine Bedingung).

### 4.3 Aufwärmsatz (`training.js:228-235, 82-110`)
- **Heute:** Menüpunkt "Aufwärmsatz vorne einfügen": **ein** Satz mit der Hälfte des ersten Arbeitsgewichts, auf 2,5 kg gerundet, mit denselben Wiederholungen wie der Arbeitssatz. Tippen auf die Satznummer macht aus jedem Satz einen Aufwärmsatz.
- **Randfälle [Code, Rechnung]:** 140 kg → 70 kg (kein Zwischenschritt), 62,5 kg → 32,5 kg, 8 kg (Kurzhantel) → 5 kg (62 %), 5 kg → 2,5 kg, 2 kg → **0 kg** (`Math.round(2/2/2.5)*2.5 = 0`). Bei 12 Arbeitswiederholungen werden 12 Aufwärmwiederholungen vorbelegt (relevante Ermüdung).
- **Bewertung:** als Notbehelf brauchbar, fachlich dünn. Üblich ist eine Rampe für schwere Grundübungen (z. B. 50 % × 8-10, 70 % × 3-5, 85 % × 1-3), bei Isolationsübungen genügt der erste Arbeitssatz. Das Teil-1-Kapitel 8 (Mobility "Warm-up") deckt das nicht ab.
- **Empfehlung:** Wiederholungen des Aufwärmsatzes auf 5 (bzw. 8-10 bei < 40 % Last) begrenzen, bei schweren Grundübungen (> 60 kg) zwei Sätze (50 % und 75 %), Rundung auf den Geräteschritt (4.1), kein Vorschlag bei Gewichten < 10 kg.
- **Aufwand:** klein.

### 4.4 Kalibrierung und Vorschlagsgewichte (`training.js:36-69, 118-126, 1014-1032`)
- **Heute:** Ohne Verlauf ist das Startgewicht eine Schätzung (`e.suggest.estimate`, Teil 1, 1.5). Nach dem ersten Satz wählt die Person "leicht / passt / zu schwer": Gewichte der noch offenen Sätze ×1,1 / ×1 / ×0,9; **zusätzlich wird dem zuletzt abgehakten Arbeitssatz ein RPE von 6 / 8 / 10 zugewiesen** (`:1021`).
- **Problem [Code]:**
  - Dieses RPE ist eine Annahme, keine Eingabe. Es wird gespeichert und in `session_e1rm` als Reserve gerechnet (`progression.py:133-143`: `10 - RPE` zusätzliche Wiederholungen). "leicht" (RPE 6) addiert 4 Wiederholungen, das hebt das geschätzte Einer-Maximum um bis zu 13 %; "passt" (RPE 8) um 7 %. Diese Zahl wird zur Basis (Kalman-Start) für alle folgenden Vorschläge. Der Zusammenhang Kalibrierung → erfundenes RPE → nächster Vorschlag ist unsichtbar. Überschreibt die Person das RPE später in der RPE-Zeile, gilt ihr Wert.
  - Der erste, bereits gemachte Satz bleibt auf dem alten Gewicht; die Reihe ist dann uneinheitlich.
  - Die zweite Abweichung zu Teil 1 (1.5, ±10 % zu klein): hier kommt die Rundung in 1/2,5-kg-Schritten dazu (4.1).
- **Empfehlung:** Kalibrierung speichert ein gekennzeichnetes Feld (`calibration: easy|ok|hard`) statt RPE; die e1RM-Schätzung nutzt es nur als Prior mit großer Unsicherheit; Prozentschritte wie in Teil 1 (±15-20 %).
- **Aufwand:** klein-mittel.

### 4.5 Zusätzliche und getauschte Übungen (`training.js:503-533, 592-598`)
- **Heute:** Eine während der Einheit hinzugefügte Übung bekommt 1 leeren Satz, Wiederholungsbereich 8-12, `last: []`, **kein Gewichtsvorschlag**, auch wenn sie schon oft trainiert wurde. Tauschen leert die Sätze ("das alte Gewicht passt nicht"), ebenfalls ohne Verlaufsabfrage.
- **Problem [Code]:** Wer die Übung kennt, bekommt keinen Vorschlag und keine "zuletzt"-Zeile; die Progression (RIR, Deload, Wiedereinstieg) greift nicht. Kein Fehler im engeren Sinn, aber eine Lücke: dieselbe Übung hat im Plan einen Vorschlag, in der freien Einheit nicht. Ob es einen Endpunkt dafür gibt, habe ich nicht geprüft (`/api/day/{id}` liefert Vorschläge nur für Planübungen).
- **Empfehlung:** Beim Hinzufügen/Tauschen den Vorschlag der Übung (`suggest`) vom Server holen und `last` füllen.
- **Aufwand:** klein-mittel.

### 4.6 "zuletzt"-Hinweis verrutscht (`training.js:87-92`)
- **Heute:** Das Feld "zuletzt X" je Satz vergleicht `ex.last[i]` mit Satz `i` des Entwurfs.
- **Problem [Code]:** Nach "Aufwärmsatz vorne einfügen" (oder wenn ein Satz zum Aufwärmsatz wird) verschiebt sich der Index: Arbeitssatz 1 wird mit dem zweiten Satz des letzten Mals verglichen. Zeigt nur dort Wirkung, wo die Vorwoche nicht gleichförmig war (`uniform`).
- **Empfehlung:** Vergleich über die Nummer der Arbeitssätze (`no`), nicht den Listenindex.
- **Aufwand:** klein.

### 4.7 RPE-Abfrage (`training.js:128-137`)
- **Heute:** Ein RPE je Übung am **letzten Arbeitssatz**, ganzzahlig 6-10; "10 - nichts mehr drin".
- **Bewertung:** sinnvoll und einfach. Randfälle: Werte unter 6 (RIR ≥ 5, typisch im Deload oder bei zu leichtem Startgewicht) gibt es nicht; die Hold-Regel "RPE ≥ 9,5" (Teil 1, `progression.py:264`) wirkt deshalb nur bei RPE 10. Der letzte Satz ist der schwerste, der Mittelwert über alle Sätze wäre niedriger; die Regeln sind auf den letzten Satz geeicht, das ist stimmig.

### 4.8 Scheiben-Rechner (`training.js:253-293`)
- **Heute:** Gierige Aufteilung mit Scheiben 25, 20, 15, 10, 5, 2,5, 1,25, 0,5 kg, Stange 20 kg (einstellbar), angeboten bei jeder Übung mit Gewicht (`ex.unit === "kg"`).
- **Randfälle [Code]:** Kurzhantel- und Maschinenübungen bekommen den Menüpunkt ebenfalls; ein nicht darstellbarer Rest (z. B. 40,3 kg) wird nicht ausgewiesen; Scheibensatz des Studios nicht konfigurierbar (nicht jedes Studio hat 1,25 und 0,5 kg).
- **Empfehlung:** Menüpunkt nur bei Langhantelübungen (`equipment === "barbell"`), Rest anzeigen.
- **Aufwand:** klein.

### 4.9 `setsSummary` (`util.js:236-245`)
- **Heute:** "4×8 @ 60 kg" oder "8/8/7 @ 60 kg"; bei unterschiedlichen Gewichten nur das **höchste** (`Math.max`, `:243`).
- **Problem [Code]:** 8 × 60 kg, 8 × 55 kg, 6 × 50 kg erscheint als "8/8/6 @ 60 kg". Back-off-Sätze und Rampen sehen wie Arbeitssätze am Höchstgewicht aus; im Verlauf, in "zuletzt" und in der Fortschrittsliste. Das verzerrt den Eindruck von der Vorwoche.
- **Empfehlung:** Bei verschiedenen Gewichten "60/55/50 kg" oder Bereich anzeigen.
- **Aufwand:** klein.

### 4.10 `naechster.js`
- **Bewertung:** reine Anzeigelogik; `nextSet` zählt Aufwärmsätze nicht mit, `nextTraining` fasst Sätze aus den (laut Server schon angepassten) Zielsätzen zusammen (`:45`). Nicht geprüft habe ich, ob die Readiness-/Deload-Kürzung in `target_sets` des Endpunkts `/api/today` schon enthalten ist (Teil 1, 2.2 sagt ja für den Entwurf).

---

## 5. Körper, Verlauf, Fortschritt, Erfolge, Heute

### 5.1 Körper (`koerper.js`, `body.py`)
- **Veränderung ohne Zeitbezug [Code]:** `sinceLast` (`koerper.js:28-31`) zeigt "−0,6 kg seit der letzten Messung" ohne die Zahl der Tage, obwohl der Server `since_last.days` liefert (`body.py:253-254`). Die Differenz zwischen zwei Wägungen am Vortag ist Rauschen (Wasser, Salz: 0,5-1 kg), über drei Monate ist sie ein Trend; beides sieht gleich aus.
- **BIA-Werte:** Körperfett und Muskelmasse (`NOISY_KEYS`) zeigen dieselbe Differenz ohne Hinweis "Tendenz"; der Hinweis steht nur im Fließtext des Urteils. Die Kachel "Grundumsatz" der Körperanalyse (BIA) zeigt eine zweite, andere Zahl neben dem Grundumsatz in der Ernährung (Mifflin/Katch); die App führt beide nicht zusammen.
- **Kurve [Code]:** `sparkline` skaliert auf [min, max] der angezeigten Punkte (`fortschritt.js:19-39`); eine Spanne von 0,4 kg füllt dieselbe Höhe wie 4 kg. Mit Beschriftung von Höchst-/Tiefstwert (`detail`) ist das erkennbar, ohne sie wirkt Rauschen wie ein Trend. Der Server rechnet einen gleitenden Mittelwert über **7 Einträge** (`stats.bodyweight`, `:207`), nicht über 7 Tage; wöchentliche Wägungen ergeben 7 Wochen.
- **Urteil und Tempo-Wahl [Sim]:** `body._classify` kennt die gewählte Tempo-Stufe nicht und vergleicht mit fixen Korridoren (`GOAL_RATE`). Die Standard-Stufen liegen für 60-100 kg im Korridor (Test über sanft/standard/zügig, Abnehmen und Aufbau). Ausnahmen: "zügig" Aufbau bei 50-60 kg (+400 kcal = 0,6-0,7 %/Woche) wird als "schneller als nötig, der Fettanteil kann mitwachsen" bewertet, "sanft" Abnehmen bei 120 kg (0,23 %/Woche) als "langsamer als üblich". Die Anpassung des Kalorienziels (`nutrition.trend_adjustment`) berücksichtigt die Tempo-Wahl dagegen (`:149`).
- **Label:** Ziel "Allgemeine Fitness" erscheint im Körper-Urteil als "Ziel Halten" (`GOAL_LABELS`, `body.py:163`).
- **Empfehlung:** Tage in die Anzeige ("seit 9 Tagen") und BIA-Delta als "Tendenz" kennzeichnen; Urteil mit den Tempo-Grenzen des Profils (Zielkorridor = Tempo ± Toleranz); Kurve mit Trendlinie (Ausgleichsgerade) statt Rohlinie.
- **Aufwand:** klein.

### 5.2 Verlauf (`verlauf.js`)
- **Kalender und Monate nach UTC-Datum [Code]:** `started_at` wird als `new Date().toISOString()` gespeichert (UTC, `training.js:43`), der Kalender nimmt `String(started_at).slice(0, 10)` (`verlauf.js:64`), die Monatsüberschriften `slice(0, 7)` (`:99`). Der Server rechnet dagegen mit dem Ortstag (`stats._local_date`, `:45-54`; Europe/Vienna). Eine Einheit zwischen 00:00 und 01:00 (Winter) bzw. 02:00 (Sommer) liegt im Kalender auf dem Vortag, und am Monatsende im falschen Monat. Die Zeile in der Liste (`dateLabel`, voller Zeitstempel) zeigt dagegen den Ortstag, so dass Kalender und Liste unterschiedliche Tage nennen.
- **"kg bewegt" [Code]:** `Σ Gewicht × Wiederholungen` über Arbeitssätze (`:24`), ohne Aufwärmsätze, **ohne Körpergewicht**: Klimmzüge, Liegestütze, Dips zählen mit dem Zusatzgewicht (oft 0). Bei Plänen mit viel Körpergewichtsarbeit wird die Zahl unrealistisch niedrig; ihre Bedeutung ("Tonnage") ist für Kraftübungen üblich, für andere nicht.
- **Dauer:** `finished - started` bis unter 600 Minuten (`:16-20`). Eine vergessene, spät beendete Einheit (z. B. 5 h) zeigt 300 min; Teil 1 (Kapitel 7) nennt den Dauer-Hinweis der Auswertung dazu.
- **Empfehlung:** Ortstag über eine gemeinsame Hilfsfunktion (Zeitzone des Geräts) statt `slice`; "kg bewegt" nur bei Kraftübungen zeigen oder Körpergewicht (Anteil) mitzählen; Dauer > 3 h als "ungewöhnlich" markieren.
- **Aufwand:** klein.

### 5.3 Fortschritt (`fortschritt.js`, `stats.py`, `activity.py`)
- **Zielband 10-20 Sätze [Code]:** `BAND = [10, 20]` (`fortschritt.js:106`) für alle Gruppen, Text: "das übliche Wochenziel je Muskelgruppe". Die Daten (`stats.weekly_volume`, `:142-169`) sind nach den **sechs alten Gruppen** (`exercises.muscle_group`: Brust, Rücken, Beine, Schultern, Arme, Rumpf) gebündelt; der Plan-Check arbeitet mit **zehn Gruppen** und eigenen Landmarken (`planner/muscles.py:10-21`, MEV-MAV): Brust 8-14, Rücken 10-16, Schultern 6-14, Bizeps 5-12 plus Trizeps 5-10 (Arme 10-22), Quads 8-14 plus Beinbeuger 6-10 plus Po 4-8 plus Waden 6-12 (Beine 24-44), Rumpf 4-8. Folgen: "Beine" gilt bei 10 Sätzen als im Band, obwohl das unter der Summe der MEV-Werte (24) liegt; "Rumpf" 10-20 liegt über dem MAV (8) und nahe MRV (16); der Anfänger-Plan beginnt bewusst an MEV (`LEVEL 0`) und wirkt in der Übersicht "unter dem Band". Außerdem ist "diese Woche" eine angebrochene Woche: am Montag steht jede Gruppe weit unter dem Band, am Sonntag ist der Vergleich fair.
- **Trend-Ziellinie und "x von y Tagen aktiv" [Code]:** `goal` = Anzahl der Tage mit `planned || active` in **dieser** Woche (`:88`, `:46`); `active` zählt auch Cardio- und Mobility-Tage (`activity.py:31-44`). Die Linie heißt "geplante Tage pro Woche", wird als konstante Linie über zwölf Wochen gezogen und steigt, wenn man an einem ungeplanten Tag Cardio macht (Plan: 3 Tage, Cardio am vierten Tag: "4 geplante Tage"). Die Balken zeigen **Trainingstage mit Krafteinheit** (`frequency`, `stats.py:179`: pro Tag eine Zählung, nicht pro Einheit), also eine andere Größe. "x von y Tagen aktiv" (`:46-52`): der Nenner wächst mit der Aktivität (3 geplant, zwei davon gemacht, plus ein ungeplanter: "3 von 4").
- **Bestleistungen: zwei Rechnungen [Code]:** Die große Zahl ist `one_rm_now` (Kalman über die letzten Einheiten, mit RPE, nur ≤ 12 Wdh., `stats.py:109-115`); der **Pfeil** und die Mini-Kurve kommen aus `trend`, dem pro Tag besten **Epley ohne Wiederholungsgrenze** (`:95`, `epley` `:38-42`, obwohl `ONE_RM_MAX_REPS = 12` definiert ist `:35`). Gerankt wird ebenfalls mit dem uneingeschränkten Wert (`score`, `:91`): 20 × 40 kg (66,7) schlägt 8 × 50 kg (63,3). Der Verlauf in "Verlauf pro Übung" (`history`, `:121-135`) ebenso: "≈ 83 kg" aus 20 Wiederholungen, im Kommentar `:101-102` selbst als "Fantasie" bezeichnet. Zahl und Pfeil können damit in verschiedene Richtungen zeigen (Zahl steigt durch RPE-Reserve, Pfeil fällt, weil in einer Einheit viele Wiederholungen gemacht wurden).
- **Empfehlung:** Zielband aus `muscles.GROUPS` je Gruppe (MEV-MAV; für gebündelte Gruppen die Summe), Beschriftung "Plan" statt "übliches Wochenziel"; angebrochene Woche mit Hinweis ("Woche läuft noch") oder anteilig vergleichen. Ziellinie = Anzahl **geplanter Krafttage**, Nenner "x von y" fix (geplant), Cardio/Mobility getrennt ausweisen. Bestleistungen: `epley` mit der 12-Wiederholungen-Grenze für Rang, Trend und Verlauf, dieselbe Quelle für Zahl und Pfeil.
- **Aufwand:** klein-mittel.

### 5.4 Erfolge (`erfolge.js`, `activity.py:98-155`)
- **Heute:** Serien und Meilensteine; die Details der Zählweise sind in Teil 1 (3.2, 3.3).
- **Neu [Code]:**
  - "30 Check-ins": Text "Einen Monat lang auf den Körper gehört" (`activity.py:116`), gezählt wird `COUNT(*)` aller Check-ins, egal über welchen Zeitraum.
  - "Erste Körperanalyse": Text "Körperfett zum ersten Mal erfasst" (`:117`), gezählt wird jede Zeile mit `body_fat_pct`, **auch** der per Umfang geschätzte Navy-Wert (`:152-153`, `body_fat_estimated` nicht berücksichtigt).
  - "4 Wochen am Stück: Vier Wochen in Folge trainiert" zählt Wochen mit Cardio oder Mobility (Teil 1, 3.2).
  - "100 Tonnen: Ein Blauwal": Scherzvergleich, kein fachliches Problem.
- **Empfehlung:** Texte an die Zählweise anpassen ("30 Check-ins") oder die Zählweise an den Text; `bf1` nur mit gemessenem Körperfett.
- **Aufwand:** klein.

### 5.5 Heute (`heute.js`)
- **Check-in:** Skalen 1-5, Vorschlag 3 (umrandet statt gefüllt, damit sie nicht wie gespeichert wirkt, `:31-33`); "Speichern" ohne Änderung speichert 3/3/3, was nach Teil 1 (2.1) genau die Schwelle "voll" (60 Punkte) ergibt. Das ist stimmig, bei einer Schwellenänderung (Teil 1) mitprüfen.
- **Kacheln:** Kalorien, Wasser, Fasten lesen dieselben Server-Zahlen wie die Ernährungsansicht (Budget vom Server, `:213`); die Wasserkachel hat keine Minus-Taste, der Fehler aus 1.5 tritt dort nicht auf.
- **Mobility:** Der Timer schaltet bei 0 automatisch zur nächsten Bewegung, startet aber nicht neu; je zeitgesteuerter Übung ein Tipp auf "Start". Abschluss schreibt `mobility/log`, was als aktiver Tag zählt (Teil 1, 3.2).
- **Bewertung:** sinnvoll.

---

## 6. Export (`export.py`)

- **Körper doppelt [Sim]:** `body.save` schreibt jedes gemessene Gewicht zusätzlich in `bodyweight` (`body.py:84-85`); die Körper-CSV verbindet `bodyweight` und `body_measurements` mit `UNION ALL` (`export.py:22-30`). Ergebnis nach einer Messung mit 71,2 kg: Zeile "2026-11-10;Gewicht;71,2" **und** Zeile "2026-11-10;manuell;71,2;22;…". Das Gewicht erscheint je Messung zweimal, Mittelwerte in Excel sind verzerrt. Sicher nur für Gewichte, die separat ohne Messung eingetragen wurden.
- **Ernährung [Code]:** Nur Kalorien und Makros (`:31-34`); Ballaststoffe, Zucker, gesättigte Fette, Salz und Wasser fehlen, obwohl sie gespeichert werden. Schnelleinträge haben Name und kcal, aber keine Gramm.
- **Sätze [Code]:** Nur das Datum (Ortstag), keine Uhrzeit; zwei Einheiten am selben Tag sind nur über die Spalte "Einheit" trennbar. Aufwärmsätze sind markiert ("ja"), das ist richtig.
- **Zellen [Code]:** `_cell` formatiert Zahlen mit `:g` (6 signifikante Stellen, Dezimalkomma) und ergänzt keine Absicherung gegen Formeln: ein Produkt- oder Lebensmittelname, der mit `=`, `+`, `-` oder `@` beginnt (Namen aus Open Food Facts und eigene), wird von Excel als Formel interpretiert. Die Wirkung ist gering (einzelner Nutzer, eigene Daten), aber Standardmaßnahme: Präfix mit Apostroph.
- **Empfehlung:** Körper-CSV: `bodyweight`-Zeilen weglassen, wenn am selben Datum eine Messung mit Gewicht existiert; Ernährung um die vier Detailspalten und eine Wasser-CSV erweitern; Uhrzeit (Ortszeit) bei Sätzen.
- **Aufwand:** klein.

---

## 7. Lebensmittel und Suche (`food_catalog.py`)

- **Bewertung:** sinnvoll (Stichprobe, nicht systematisch). Die österreichisch-deutschen Synonyme (Topfen→Quark, Paradeiser→Tomate, Faschiertes→Hackfleisch, Marille→Aprikose, Krapfen→Berliner, Palatschinke→Pfannkuchen) und die Alltagswörter (Nudeln→Teigwaren, Haferflocken→Hafer Flocken) sind richtig; die Ersetzung läuft in beide Richtungen und ist gegen Doppelersetzung abgesichert (`variants`). Die Ganzwort-Zuordnungen ("Schinken" → Kochschinken, "Milch" → Vollmilch, "Quark" → Speisequark) entscheiden bewusst für den üblichen Fall; "Milch" und "Quark" legen sich dabei auf eine Fettstufe fest, die nicht angezeigt wird (Vollmilch 3,5 % / Speisequark ohne Stufe). Nicht geprüft: Reihenfolge der Treffer gegen echte Suchanfragen.

---

## Umsetzungsliste (nach Priorität)

**Hoch**
1. **Eine Stichwortliste für Verletzungen** (Backend liefert, Wizard liest), "kreuzband" vor "kreuz", fehlende Wörter ergänzen (Meniskus, Ellenbogen, Ischias, Hüftgelenk), Test. 3.1. *Klein.*
2. **"Ziel getroffen" an einer Stelle:** Server-Feld je Tag (Budget, gegessen, Treffer, über), `week()` mit Budget je Tag, Frontend entfernt die eigene Rechnung, Ring "zu viel" erst außerhalb des Korridors. 1.1. *Klein-mittel.*
3. **Portionsregeln überarbeiten** (Wortgrenzen, Zubereitungswörter ausnehmen, Reihenfolge, Riegel/Rippe) plus **Regressionstest über den BLS** (kcal der ersten Einheit plausibel). 1.7. *Mittel.*
4. **Standardmenge nie die Packung**, eine Schwelle serverseitig, `units` auch für Online-Treffer. 1.6. *Klein.*

**Mittel**
5. Wasser: Trainingszuschlag immer, Minus nur bis zur Tagessumme, gemeinsame Formatierung. 1.5. *Klein.*
6. Training: Schrittweite je Übung vom Server (`step_for`) für Tasten, Kalibrierung und Aufwärmsatz; Pause nach Aufwärmsatz kurz; Kalibrierung speichert kein erfundenes RPE; "zuletzt"-Index nach Arbeitssätzen. 4.1-4.4, 4.6. *Klein-mittel.*
7. Fortschritt: Zielband je Gruppe aus `muscles.GROUPS`, Ziellinie und "x von y" mit festem geplanten Nenner, Bestleistungen mit einer Quelle und 12-Wiederholungen-Grenze für Zahl, Pfeil, Verlauf. 5.3. *Klein-mittel.*
8. Verlauf: Ortstag statt UTC-`slice`. 5.2. *Klein.*
9. Tempo-Texte und `weekly_kg` aus dem tatsächlichen Defizit; kein Defizit für Minderjährige. 2.1, 2.2. *Klein.*
10. Wochenbilanz: Teiltage nicht werten. 1.2. *Klein.*
11. Rezepte: Hinweis zum Kochgewicht; KI-Erkennung: Treffer gegen Schätzung prüfen, keine 1-kcal-Einträge. 1.8, 1.9. *Klein.*
12. Export Körper ohne doppelte Gewichte. 6. *Klein.*
13. Cardio netto und anteilig, WHO-Balken mit Intensität. 1.3. *Klein.*
14. Detail-Sheet: kein "über" bei Eiweiß; Zucker als Orientierung. 1.4. *Klein.*
15. Wizard: Erfahrungsstufe mit Frage nach der letzten Trainingszeit. 3.2. *Klein.*
16. Zusatz-/Tauschübung mit Vorschlag und "zuletzt". 4.5. *Klein-mittel.*

**Niedrig**
17. Körper-Anzeige (Tage in der Veränderung, BIA als Tendenz, Trendlinie, Urteil mit Tempo-Korridor). 5.1.
18. `setsSummary` mit Gewichtsbereich; Scheiben-Rechner nur für Langhantel. 4.8, 4.9.
19. Essensfenster bei > 24 h ausblenden, Eiweiß-Text ohne Zeitpunkt, Texte der Meilensteine. 1.10, 1.11, 5.4.
20. Mengen-Stepper (0,25) und Anzeige ≥ 1000 g. 1.6.
21. Ernährungsrichtung vom Trainingsziel entkoppeln (Produktentscheidung). 2.3.
22. Export-Details (Spalten, Uhrzeit, Formelschutz). 6.

---

## Nicht geprüft

- **Nichts im Browser.** Alle Frontend-Aussagen stammen aus dem Quelltext; das Verhalten von Eingabefeldern (Zahlenfeld mit "1.000"), Timern, Wake-Lock und Benachrichtigungen habe ich nicht ausprobiert.
- **Nicht ausgeführt:** `food_ai.py` (kein Aufruf von Claude), die Suchrangfolge gegen echte Anfragen (`nutrition.rank`/`score` mit der gefüllten Datenbank), die Online-Pfade zu Open Food Facts (`search_off`, `product_off`), der Scanner (`scanner.js`), `outbox.js`, `main.js`, `coach.js`, `topf.js`, `uebungen.js`.
- **Nur gelesen, nicht ausgeführt:** alle Trainingsbildschirm-Regeln (Pause, Aufwärmsatz, Kalibrierung, Schritte, "zuletzt"). Die Rechenbeispiele (Aufwärmgewichte, Kalibrierrundung) sind von Hand gerechnet.
- **Ausgeführt [Sim] (temporäre Datenbanken, `fitness.db` unverändert):** `injuries_from` mit zehn Eingaben; `rule_units` über alle 7.140 BLS-Namen; Tempo-/Urteilsvergleich über fünf Gewichtsklassen; Vergleich Tagesrückmeldung gegen Wochenbilanz (Mann, 80 kg, vier Tage); Tempo-Karte der 50-kg-Frau mit Untergrenze; Wasser -250/+250; Körper-CSV nach einer Messung.
- **Reale Nutzerdaten:** nicht verwendet (die Live-Daten liegen auf dem Pi). Randfälle entstanden mit synthetischen Daten.
- **Teil-1-Themen**, die hier nur ergänzt, nicht neu geprüft wurden: Deload, Readiness, Wiedereinstieg, Trend-Nachsteuerung der Kalorien, Fasten-Aufstieg, Coach-Prompts.
- **Literatur und Zahlen aus dem Gedächtnis, nicht nachgeschlagen:** WHO-Aktivitätsempfehlung (intensive Minuten zählen doppelt, Krafttraining ≥ 2 Tage), Aufwärmschemata, Eiweiß-Zeitfenster (Schoenfeld und Aragon 2013), Mifflin-St-Jeor-Gültigkeit für Jugendliche, Dichte von Öl, Stückgewicht und essbarer Anteil von Eiern, typische Gewichte von Schokoladenriegel, Rippe, Toast- und Knäckebrotscheibe.
- **Meine Setzungen** (keine Leitlinien): Mindestmenge für einen gewerteten Tag (≥ 50 % Budget), Abweichungsgrenze 40 % bei der KI-Erkennung, Pause nach Aufwärmsätzen 45 s, Schwelle 600 kcal im Portionstest, Obergrenze für die Essensfenster-Anzeige.
