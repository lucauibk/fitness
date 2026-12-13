"""Ernaehrung: Tagesziele aus Profil und Gewicht, Lebensmittel aus Open Food Facts.

Open Food Facts ist eine freie Datenbank (openfoodfacts.org). Es werden nur der
Suchbegriff bzw. der Barcode uebertragen. Ein Produkt landet erst in der lokalen
Tabelle `foods`, wenn es ausgewaehlt wird – danach ist es auch offline verfuegbar."""
import json
import logging
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from difflib import SequenceMatcher

from . import body, db
from .activity import latest_weight, planned_weekdays
from .stats import _local_date, today as local_today

log = logging.getLogger(__name__)
OFF = "https://world.openfoodfacts.org"
UA = "FitnessPi/1.0 (private Homeserver-App)"
TIMEOUT = 12   # Open Food Facts ist bei Einzelprodukten manchmal langsam

MEALS = {"fruehstueck": "Frühstück", "mittag": "Mittagessen", "abend": "Abendessen",
         "snack": "Snacks"}
# Alltags-PAL OHNE Sport (DGE/WHO-Bereiche): sitzend 1,2-1,4, viel auf den Beinen 1,5-1,6,
# koerperliche Arbeit 1,7+. Sport kommt getrennt dazu (training_kcal), damit 1 oder 6 Einheiten
# pro Woche nicht denselben Faktor ergeben. Unbekannt: leicht aktiv.
ACTIVITY = {"niedrig": 1.3, "mittel": 1.5, "hoch": 1.7}
PAL_DEFAULT = 1.4
STRENGTH_MET = 5.0          # Krafttraining, kraeftig (Compendium of Physical Activities)
DEFAULT_SESSION_MIN = 60
DEFAULT_SESSIONS = 3
BODY_FAT_MAX_AGE_DAYS = 120  # aeltere Koerperfett-Messungen gelten nicht mehr als aktuell
KATCH_MAX_DEVIATION = 0.20   # weicht Katch-McArdle >20 % von Mifflin ab: Messung unplausibel
# Ziel-Anpassung (ESN: Fettabbau -300..-500 kcal, Muskelaufbau +200..+500 kcal)
CUT_PCT_BW_PER_WEEK = 0.5    # ~0,5 % Koerpergewicht pro Woche
KCAL_PER_KG_FAT = 7700
CUT_RANGE = (300, 500)
BULK_PCT, BULK_RANGE = 0.10, (200, 500)
GOAL_FIXED = {"kraft": 150, "fitness": 0}
# Tempo (profiles.nutrition_pace) fuer Abnehmen und Aufbau: Anteil am Koerpergewicht pro Woche bzw. am
# Verbrauch, dazu die Spanne in kcal. "standard" ist die Rechnung von oben und gilt ohne Auswahl.
PACES = ("sanft", "standard", "zuegig")
CUT_PACES = {"sanft": (0.25, (150, 300)), "standard": (CUT_PCT_BW_PER_WEEK, CUT_RANGE),
             "zuegig": (0.75, (500, 700))}
BULK_PACES = {"sanft": (0.05, (100, 250)), "standard": (BULK_PCT, BULK_RANGE), "zuegig": (0.15, (400, 600))}
# Untergrenze im Defizit: nie weniger als das, auch wenn Grundumsatz minus Abschlag darunter laege.
# Gaengige Mindestmengen fuer selbstgesteuertes Abnehmen (Frauen 1200, Maenner 1500 kcal); ohne Angabe
# oder bei "divers" gilt der niedrigere Wert, weil der hoehere Menschen mit kleinem Verbrauch ein
# Plus ueber dem Erhaltungsbedarf aufzwingen koennte. Setzung, keine Leitlinie.
KCAL_FLOOR = {"männlich": 1500}
KCAL_FLOOR_DEFAULT = 1200
# Eiweiss in g pro kg Koerpergewicht (ohne Koerperfett) bzw. kg fettfreier Masse (mit).
# Basis: ISSN 2017, Morton et al. 2018 (Plateau ~1,6 g/kg, im Defizit bis ~2,2), Helms 2014.
PROTEIN_PER_KG = {"abnehmen": 2.2, "aufbau": 1.9, "kraft": 1.9, "fitness": 1.6}
PROTEIN_PER_KG_LEAN = {"abnehmen": 2.6, "aufbau": 2.2, "kraft": 2.2, "fitness": 1.8}
PROTEIN_MAX_KCAL_SHARE = 0.35
FAT_MIN_G_PER_KG = 0.8
FAT_KCAL_SHARE = 0.25
MACROS = ("kcal", "protein", "carbs", "fat")
# Naehrwerte im Detail: nicht jedes Lebensmittel kennt sie (Open Food Facts oft ohne), daher
# bleibt ein unbekannter Wert NULL statt 0 – sonst waere die Tagessumme still zu niedrig.
DETAILS = ("fiber", "sugar", "sat_fat", "salt")
NUTRIENTS = MACROS + DETAILS


# ------------------------------------------------------------- Ziele
def bmr(weight, height, age, sex):
    """Mifflin-St Jeor (genauer als Harris-Benedict, die ueberschaetzt tendenziell).
    Ohne Geschlecht der Mittelwert beider Formeln."""
    base = 10 * weight + 6.25 * height - 5 * age
    if sex == "männlich":
        return base + 5
    if sex == "weiblich":
        return base - 161
    return base - 78


def katch_mcardle(weight, body_fat_pct):
    """Grundumsatz aus der fettfreien Masse – genauer, wenn der Koerperfettanteil bekannt ist."""
    return 370 + 21.6 * weight * (1 - body_fat_pct / 100)


def _body_fat(profile_id):
    """Letzter gemessener (nicht per Navy-Formel geschaetzter) Koerperfettanteil, sonst None."""
    row = db.one("SELECT body_fat_pct, date FROM body_measurements WHERE profile_id=?"
                 " AND body_fat_pct IS NOT NULL AND body_fat_estimated=0 ORDER BY date DESC, id DESC",
                 (profile_id,))
    if not row:
        return None
    age_days = (date.today() - date.fromisoformat(row["date"])).days
    return row["body_fat_pct"] if age_days <= BODY_FAT_MAX_AGE_DAYS else None


def training_kcal(weight, sessions, minutes):
    """Durchschnittlicher Mehrverbrauch pro Tag durch Krafttraining (netto: MET minus
    Ruhe, denn der Alltags-PAL enthaelt den Grundumsatz schon)."""
    return training_session_kcal(weight, minutes) * sessions / 7


def training_session_kcal(weight, minutes):
    """Mehrverbrauch einer einzelnen Krafteinheit (netto)."""
    return (STRENGTH_MET - 1) * weight * (minutes / 60)


def kcal_floor(sex):
    return KCAL_FLOOR.get(sex, KCAL_FLOOR_DEFAULT)


def goal_adjustment(goal, tdee, weight, pace=None):
    """Zu- oder Abschlag in kcal pro Tag. pace: sanft | standard | zuegig (None = standard); nur
    Abnehmen und Aufbau haben ein Tempo, Kraft und Fitness sind fest."""
    pace = pace if pace in PACES else "standard"
    if goal == "abnehmen":
        pct, (low, high) = CUT_PACES[pace]
        cut = pct / 100 * weight * KCAL_PER_KG_FAT / 7
        return -round(min(max(cut, low), high))
    if goal == "aufbau":
        pct, (low, high) = BULK_PACES[pace]
        return round(min(max(tdee * pct, low), high))
    return GOAL_FIXED.get(goal, 0)


# Nachsteuerung am Gewichtsverlauf: Formeln liegen je nach Person 10-15 % daneben. Passt die Gewichts-
# aenderung der letzten Wochen nicht zum Ziel, korrigiert die App das Ziel zur Haelfte der Luecke.
# Gilt, wenn du dich ans Ziel haeltst; ohne Eintraege im Essenstagebuch kann sie das nicht pruefen.
TREND_DAMPING = 0.5
TREND_MAX_KCAL = 300


def trend_adjustment(profile_id, goal, planned_adjust, today=None):
    """(Korrektur in kcal pro Tag, gemessene kg pro Woche). Korrektur 0, wenn der Verlauf zum Ziel
    passt oder zu wenig/zu alt ist (gleiche Schwellen wie body.trend). Quelle ist `bodyweight`."""
    today = today or local_today()
    daily = [(date.fromisoformat(r["date"]), r["kg"]) for r in db.rows(
        "SELECT date, kg FROM bodyweight WHERE profile_id=? ORDER BY date", (profile_id,))]
    win = body._window(daily)
    if not body._enough(win) or (today - win[-1][0]).days > body.STALE_DAYS:
        return 0, None
    slope, end = body._fit(win)
    rate = slope * 7
    lo, hi = body.GOAL_RATE.get(goal, body.GOAL_RATE["fitness"])
    if lo <= rate / end * 100 <= hi:
        return 0, round(rate, 2)
    if goal in ("abnehmen", "aufbau"):
        target = planned_adjust * 7 / KCAL_PER_KG_FAT        # kg pro Woche, das die Tempo-Wahl meint
    else:
        target = (lo + hi) / 2 * end / 100
    wanted = (target - rate) * KCAL_PER_KG_FAT / 7 * TREND_DAMPING
    return round(max(-TREND_MAX_KCAL, min(TREND_MAX_KCAL, wanted)) / 10) * 10, round(rate, 2)


def _protein_basis(weight, goal, body_fat):
    """Eiweiss-Faktor (g je kg) und Bezugsmasse (kg): Koerpergewicht, mit gemessenem Koerperfett die
    fettfreie Masse."""
    per_kg = PROTEIN_PER_KG_LEAN if body_fat is not None else PROTEIN_PER_KG
    ref = weight * (1 - body_fat / 100) if body_fat is not None else weight
    return per_kg.get(goal, per_kg["fitness"]), ref


def computed_goals(profile):
    """Berechnete Ziele oder None, wenn Angaben fehlen (was genau, steht in missing).
    Aufbau wie bei ESN: Grundumsatz x Alltags-PAL + Sport, dann Ziel-Zu-/Abschlag."""
    weight = latest_weight(profile["id"])
    missing = []
    if not weight:
        missing.append("Körpergewicht")
    if not profile.get("height_cm"):
        missing.append("Größe")
    if not profile.get("birth_year"):
        missing.append("Geburtsjahr")
    if missing:
        return None, missing
    age = date.today().year - int(profile["birth_year"])
    sex = profile.get("sex")
    base = bmr(weight, profile["height_cm"], age, sex)
    formula, body_fat = "Mifflin-St Jeor", _body_fat(profile["id"])
    if body_fat is not None and 2 <= body_fat <= 60:
        lean = katch_mcardle(weight, body_fat)
        if abs(lean / base - 1) <= KATCH_MAX_DEVIATION:
            base, formula = lean, "Katch-McArdle"
        else:
            body_fat = None
    else:
        body_fat = None
    pal = ACTIVITY.get(profile.get("activity_level") or "", PAL_DEFAULT)
    sessions = len(db.parse_weekdays(profile.get("train_weekdays"))) or profile.get("days_per_week") \
        or DEFAULT_SESSIONS
    minutes = profile.get("session_minutes") or DEFAULT_SESSION_MIN
    sport = training_kcal(weight, sessions, minutes)
    tdee = base * pal + sport
    goal = profile.get("goal") or "fitness"
    pace = profile.get("nutrition_pace")
    base_adjust = goal_adjustment(goal, tdee, weight, pace)
    trend_adjust, trend_rate = trend_adjustment(profile["id"], goal, base_adjust)
    adjust = base_adjust + trend_adjust
    floor = round(base / 10) * 10                                         # nie unter den Grundumsatz
    if adjust < 0:                                                        # im Defizit zusaetzlich KCAL_FLOOR
        floor = max(floor, kcal_floor(sex))
    daily = base * pal
    session = training_session_kcal(weight, minutes)
    wanted = round((tdee + adjust) / 10) * 10
    kcal = max(wanted, floor)
    by_day = {   # Trainingstag mit dem vollen Mehrverbrauch, Ruhetag ohne: im Wochenmittel wie `kcal`
        "training": _macros(max(round((daily + session + adjust) / 10) * 10, floor), weight, goal, body_fat),
        "rest": _macros(max(round((daily + adjust) / 10) * 10, floor), weight, goal, body_fat)}
    per_kg, ref = _protein_basis(weight, goal, body_fat)
    return {**_macros(kcal, weight, goal, body_fat), "by_day": by_day,
            "tdee": round(tdee), "weight": weight,
            "breakdown": {"bmr": round(base), "formula": formula, "pal": pal,
                          "daily_kcal": round(base * pal), "training_kcal": round(sport),
                          "session_kcal": round(session),
                          "sessions": sessions, "adjustment": adjust, "trend_adjust": trend_adjust,
                          "trend_rate": trend_rate, "body_fat": body_fat,
                          "pace": pace if pace in PACES else "standard",
                          "floor": floor, "floor_applied": wanted < floor,
                          "protein_per_kg": per_kg, "protein_basis_kg": round(ref, 1),
                          "protein_capped": ref * per_kg > kcal * PROTEIN_MAX_KCAL_SHARE / 4}}, []


def _macros(kcal, weight, goal, body_fat):
    """Eiweiss, Fett und Kohlenhydrate zu einem Kalorienziel."""
    per_kg, ref = _protein_basis(weight, goal, body_fat)
    protein = round(min(ref * per_kg, kcal * PROTEIN_MAX_KCAL_SHARE / 4))
    fat = round(max(weight * FAT_MIN_G_PER_KG, kcal * FAT_KCAL_SHARE / 9))
    carbs = max(0, round((kcal - protein * 4 - fat * 9) / 4))
    return {"kcal": kcal, "protein": protein, "carbs": carbs, "fat": fat}


def trained_on(profile_id, day_iso):
    """Gab es an diesem (lokalen) Tag eine Krafteinheit?"""
    d = date.fromisoformat(day_iso)
    rows = db.rows("SELECT started_at FROM workouts WHERE profile_id=? AND started_at>=? AND started_at<?",
                   (profile_id, (d - timedelta(days=1)).isoformat(), (d + timedelta(days=2)).isoformat()))
    return any(_local_date(r["started_at"]) == d for r in rows)


def is_training_day(profile, day_iso):
    """True: Einheit geplant oder gemacht. False: geplanter Ruhetag. None: unbekannt (kein Plan,
    keine Einheit) – dann gilt das Wochenmittel statt eines geschaetzten Ruhetags."""
    if trained_on(profile["id"], day_iso):
        return True
    planned = planned_weekdays(profile["id"])
    if not planned:
        return None
    return date.fromisoformat(day_iso).weekday() in planned


def goals(profile, day_iso=None):
    """Ziele. Mit `day_iso` und automatischer Berechnung die des Tages: Trainingstag oder Ruhetag
    (`day_type`), sonst das Wochenmittel. Eigene Ziele gelten an jedem Tag gleich."""
    calc, missing = computed_goals(profile)
    auto = profile.get("nutrition_auto") in (None, 1)
    day_type = None
    if auto and calc:
        active = {k: calc[k] for k in MACROS}
        if day_iso:
            training = is_training_day(profile, day_iso)
            if training is not None:
                day_type = "training" if training else "rest"
                active = dict(calc["by_day"][day_type])
    else:
        active = {"kcal": profile.get("kcal_goal"), "protein": profile.get("protein_goal"),
                  "carbs": profile.get("carbs_goal"), "fat": profile.get("fat_goal")}
        if not active["kcal"] and calc:
            active = {k: calc[k] for k in MACROS}
    return {"auto": auto, "goals": active, "computed": calc, "missing": missing, "day_type": day_type,
            "activity_level": profile.get("activity_level"), "reference": reference(active.get("kcal"))}


def preview(profile, goal=None, activity_level=None, pace=None):
    """Ziele mit probeweise geaenderten Angaben – nichts wird gespeichert. Die Rechnung ist
    computed_goals; zusaetzlich je Tempo das Ergebnis, damit der Assistent sie vergleichen kann
    (nur bei Abnehmen und Aufbau), und das berechnete Trinkziel zur Aktivitaet."""
    trial = dict(profile)
    for key, value in (("goal", goal), ("activity_level", activity_level), ("nutrition_pace", pace)):
        if value is not None:
            trial[key] = value
    calc, missing = computed_goals(trial)
    paces = {}
    if calc and (trial.get("goal") or "fitness") in ("abnehmen", "aufbau"):
        for name in PACES:
            one, _ = computed_goals({**trial, "nutrition_pace": name})
            adjust = one["breakdown"]["adjustment"]
            paces[name] = {"kcal": one["kcal"], "adjustment": adjust,
                           "floor_applied": one["breakdown"]["floor_applied"],
                           # 7700 kcal je kg Fett; bei Muskelaufbau gibt es keine solche Umrechnung
                           "weekly_kg": round(-adjust * 7 / KCAL_PER_KG_FAT, 2) if adjust < 0 else None}
    return {"computed": calc, "missing": missing, "paces": paces, "water_ml": _water_goal_computed(trial)}


def reference(kcal):
    """Richtwerte fuer die Detail-Naehrwerte. "min": mindestens so viel ist gut, "max": darunter
    bleiben. Ballaststoffe 30 g (DGE); freier Zucker und gesaettigte Fette je hoechstens 10 % der
    Energie (WHO); Salz 6 g (DGE). Zucker im BLS ist Gesamtzucker inkl. Obst – Orientierung, keine Grenze."""
    out = {"fiber": {"value": 30, "kind": "min"}, "salt": {"value": 6, "kind": "max"}}
    if kcal:
        out["sugar"] = {"value": round(kcal * 0.10 / 4), "kind": "max"}
        out["sat_fat"] = {"value": round(kcal * 0.10 / 9), "kind": "max"}
    return out


def budget(goals, burned_kcal):
    """Tagesbudget in kcal: Ziel plus verbrannte kcal (Cardio). 0, wenn es kein Kalorienziel gibt –
    ohne Ziel gibt es nichts zu verrechnen. Heute und Ernaehrung zeigen genau diese Zahl."""
    goal = (goals or {}).get("kcal")
    return goal + (burned_kcal or 0) if goal else 0


def water_total(profile_id, day_iso):
    """Getrunken an diesem Tag: Eintraege in Reihenfolge, die Summe faellt nie unter 0 – wie die Anzeige.
    Ein Minus auf leerem Tag (vor der Begrenzung beim Speichern moeglich) frisst so spaetere Eintraege nicht."""
    total = 0
    for r in db.rows("SELECT ml FROM water_log WHERE profile_id=? AND date=? ORDER BY id", (profile_id, day_iso)):
        total = max(0, total + (r["ml"] or 0))
    return total


def day(profile_id, day_iso):
    # Portion des Lebensmittels mitliefern, damit ein Eintrag in Portionen bearbeitet werden kann
    from .portions import units
    entries = db.rows("SELECT l.*, f.serving_g, f.serving_label, f.pack_g, f.source FROM food_log l"
                      " LEFT JOIN foods f ON f.id = l.food_id"
                      " WHERE l.profile_id=? AND l.date=? ORDER BY l.id", (profile_id, day_iso))
    for e in entries:   # natuerliche Einheiten, damit "2 Stück · 300 g" statt nur Gramm erscheint
        e["units"] = units(e) if e["food_id"] else []
    meals = {k: {"label": v, "entries": [e for e in entries if e["meal"] == k],
                 "kcal": round(sum(e["kcal"] or 0 for e in entries if e["meal"] == k)),
                 "totals": sums([e for e in entries if e["meal"] == k])}
             for k, v in MEALS.items()}
    water = water_total(profile_id, day_iso)
    burned = db.one("SELECT COALESCE(SUM(kcal), 0) AS kcal FROM cardio WHERE profile_id=? AND date=?",
                    (profile_id, day_iso))["kcal"]
    return {"date": day_iso, "meals": meals, "totals": sums(entries), "water_ml": water,
            "burned_kcal": round(burned or 0)}


# ------------------------------------------------------ Rueckmeldung
KCAL_CORRIDOR = 0.10          # +-10 % um das Kalorienziel gelten als getroffen
PROTEIN_HIT = 0.90            # ab 90 % des Eiweissziels gilt es als erreicht
WEEK_DAYS = 7
MIN_WEEK_LOGGED = 3           # ab so vielen Tagen mit Eintraegen gibt es eine Bilanz
LOW_AVG, HIGH_AVG = 0.85, 1.15


POST_WORKOUT_PROTEIN = "20–40 g"   # je Mahlzeit nach dem Training (ISSN Position Stand 2017)


def day_feedback(info, totals, burned=0, trained=False):
    """Rueckmeldung zum Tag, hoechstens zwei kurze Saetze: Kalorien und Eiweiss.
    [{"tone": "good"|"info"|"warn", "text": ...}]. Ohne Eintraege oder Ziel kommt nichts.
    `trained`: die Einheit des Tages ist schon erledigt (nur fuer heute sinnvoll) – dann zielt
    der Eiweiss-Hinweis auf die naechste Mahlzeit statt auf "nach dem Training"."""
    g = info["goals"]
    if not g.get("kcal") or not totals["kcal"]:
        return []
    out = []
    allowance = g["kcal"] + (burned or 0)
    left = round(allowance - totals["kcal"])
    if left > allowance * KCAL_CORRIDOR:
        out.append({"tone": "info", "text": f"Noch {left} kcal frei."})
    elif left < -allowance * KCAL_CORRIDOR:
        out.append({"tone": "warn", "text": f"{-left} kcal über dem Ziel."})
    else:
        out.append({"tone": "good", "text": "Kalorien im Zielbereich."})
    if g.get("protein"):
        missing = round(g["protein"] - totals["protein"])
        if missing > g["protein"] * (1 - PROTEIN_HIT):
            after = ""
            if info.get("day_type") == "training":
                after = (f" – nach der Einheit jetzt eine eiweißreiche Mahlzeit ({POST_WORKOUT_PROTEIN})"
                         if trained else " – am besten nach dem Training")
            out.append({"tone": "info", "text": f"Noch {missing} g Eiweiß{after}."})
        else:
            out.append({"tone": "good", "text": "Eiweißziel erreicht."})
    return out


def _signed(v, unit):
    return f"{'+' if v > 0 else '−'}{abs(v)} {unit}"


def _previous_week(profile_id, start):
    """Mittelwerte der sieben Tage vor `start` (alle abgeschlossen), nur Tage mit Eintraegen.
    Eine Abfrage, ohne Tagesziele: fuer den Vergleich reichen die gegessenen Mengen."""
    rows = [r for r in db.rows(
        "SELECT date, SUM(kcal) AS kcal, SUM(protein) AS protein FROM food_log"
        " WHERE profile_id=? AND date BETWEEN ? AND ? GROUP BY date",
        (profile_id, (start - timedelta(days=WEEK_DAYS)).isoformat(), (start - timedelta(days=1)).isoformat()))
        if r["kcal"]]
    if len(rows) < MIN_WEEK_LOGGED:
        return None
    n = len(rows)
    return {"avg_kcal": round(sum(r["kcal"] for r in rows) / n),
            "avg_protein": round(sum(r["protein"] or 0 for r in rows) / n), "counted": n}


def week(profile, end_iso):
    """Die sieben Tage bis einschliesslich `end_iso`. Mittelwerte zaehlen nur abgeschlossene
    Tage mit Eintraegen: heute ist noch offen, ein Tag ohne Eintrag ist nicht 0 kcal."""
    end = date.fromisoformat(end_iso)
    start = end - timedelta(days=WEEK_DAYS - 1)
    eaten = {r["date"]: r for r in db.rows(
        "SELECT date, SUM(kcal) AS kcal, SUM(protein) AS protein FROM food_log"
        " WHERE profile_id=? AND date BETWEEN ? AND ? GROUP BY date",
        (profile["id"], start.isoformat(), end.isoformat()))}
    today = local_today()
    days = []
    for i in range(WEEK_DAYS):
        d = (start + timedelta(days=i)).isoformat()
        g = goals(profile, d)
        row = eaten.get(d)
        days.append({"date": d, "kcal": round(row["kcal"] or 0) if row else 0,
                     "protein": round(row["protein"] or 0) if row else 0,
                     "goal_kcal": g["goals"].get("kcal"), "goal_protein": g["goals"].get("protein"),
                     "training": g["day_type"] == "training",
                     "logged": bool(row and row["kcal"]), "open": d >= today.isoformat()})
    counted = [d for d in days if d["logged"] and not d["open"] and d["goal_kcal"]]
    out = {"from": start.isoformat(), "to": end.isoformat(), "days": days, "counted": len(counted),
           "avg_kcal": None, "avg_protein": None, "goal_kcal": None, "goal_protein": None,
           "kcal_ok": 0, "protein_ok": 0, "previous": None, "text": []}
    if len(counted) < MIN_WEEK_LOGGED:
        out["text"] = [f"Für eine Wochenbilanz fehlen noch Einträge: {len(counted)} von {WEEK_DAYS} Tagen "
                       f"sind abgeschlossen und eingetragen (mindestens {MIN_WEEK_LOGGED})."]
        return out
    n = len(counted)
    out["avg_kcal"] = round(sum(d["kcal"] for d in counted) / n)
    out["avg_protein"] = round(sum(d["protein"] for d in counted) / n)
    out["goal_kcal"] = round(sum(d["goal_kcal"] for d in counted) / n)
    out["kcal_ok"] = sum(1 for d in counted if abs(d["kcal"] - d["goal_kcal"]) <= d["goal_kcal"] * KCAL_CORRIDOR)
    with_protein = [d for d in counted if d["goal_protein"]]
    out["protein_ok"] = sum(1 for d in with_protein if d["protein"] >= d["goal_protein"] * PROTEIN_HIT)
    ratio = out["avg_kcal"] / out["goal_kcal"]
    texts = [f"Im Schnitt {out['avg_kcal']} kcal bei {out['goal_kcal']} kcal Ziel ({n} Tage mit Einträgen)."]
    if ratio < LOW_AVG:
        texts.append("Das ist deutlich unter dem Ziel – oder es fehlen Einträge.")
    elif ratio > HIGH_AVG:
        texts.append("Das ist deutlich über dem Ziel.")
    if with_protein:
        out["goal_protein"] = round(sum(d["goal_protein"] for d in with_protein) / len(with_protein))
        avg_p = round(sum(d["protein"] for d in with_protein) / len(with_protein))
        texts.append(f"Eiweiß im Schnitt {avg_p} g bei {out['goal_protein']} g Ziel.")
    texts.append(f"Kalorienziel an {out['kcal_ok']} von {n} Tagen getroffen"
                 + (f", Eiweißziel an {out['protein_ok']} von {len(with_protein)}." if with_protein else "."))
    prev = out["previous"] = _previous_week(profile["id"], start)
    if prev:
        dk, dp = out["avg_kcal"] - prev["avg_kcal"], out["avg_protein"] - prev["avg_protein"]
        # Unterschiede innerhalb des Ziel-Korridors sind Alltagsschwankung, kein Trend
        if abs(dk) <= out["goal_kcal"] * KCAL_CORRIDOR:
            texts.append(f"Kalorien etwa wie in den 7 Tagen davor (Ø {prev['avg_kcal']} kcal), "
                         f"Eiweiß {_signed(dp, 'g') if dp else '±0 g'}.")
        else:
            texts.append(f"Gegenüber den 7 Tagen davor: {_signed(dk, 'kcal')} und "
                         f"{_signed(dp, 'g') if dp else '±0 g'} Eiweiß im Schnitt.")
    out["text"] = texts
    return out


def recent_meals(profile_id, before_iso, limit=6, days=30):
    """Zuletzt gegessene Mahlzeiten (mindestens zwei Lebensmittel) aus dem Tagebuch, zum
    Wiedereintragen mit einem Tipp – mit den damals gegessenen Mengen. Neueste zuerst; gleiche
    Zusammenstellungen (Lebensmittel + Menge) nur einmal. Schnelleintraege bleiben draussen:
    sie haben kein Lebensmittel, aus dem sich die Werte neu rechnen liessen. Gezaehlt wird nur
    vor `before_iso`, denn heutige Mahlzeiten stehen ohnehin auf der Seite."""
    start = (date.fromisoformat(before_iso) - timedelta(days=days)).isoformat()
    rows = db.rows("SELECT id, date, meal, food_id, grams FROM food_log WHERE profile_id=? AND date>=? AND date<?"
                   " AND food_id IS NOT NULL AND grams>0 ORDER BY date DESC, id", (profile_id, start, before_iso))
    groups = {}
    for r in rows:
        groups.setdefault((r["date"], r["meal"]), []).append(r)
    foods = db.rows_by_ids("foods", [r["food_id"] for r in rows])
    out, seen = [], set()
    for (day_iso, meal), entries in groups.items():   # dict behaelt die Reihenfolge: neueste Tage zuerst
        items = [{"food_id": e["food_id"], "grams": e["grams"], "name": foods[e["food_id"]]["name"],
                  **portion(foods[e["food_id"]], e["grams"])} for e in entries if e["food_id"] in foods]
        key = tuple(sorted((i["food_id"], i["grams"]) for i in items))
        if len(items) < 2 or key in seen:
            continue
        seen.add(key)
        out.append({"date": day_iso, "meal": meal, "label": MEALS.get(meal, meal), "items": items,
                    "kcal": round(sum(i["kcal"] for i in items)),
                    "protein": round(sum(i["protein"] for i in items))})
        if len(out) >= limit:
            break
    return out


# --------------------------------------------------------------- Wasser
def _water_goal_computed(profile):
    """Trinkmenge in ml: Faustregel ~33 ml/kg Koerpergewicht (EFSA/ACSM-Bereich 30-35 ml/kg),
    plus Zuschlag je nach Aktivitaet – Schwitzen durch Training erhoeht den Bedarf spuerbar.
    Ohne Gewicht ein allgemeiner Richtwert nach Geschlecht (EFSA: ~2,5 l Maenner, ~2,0 l Frauen)."""
    weight = latest_weight(profile["id"])
    days = len(db.parse_weekdays(profile.get("train_weekdays"))) or profile.get("days_per_week") or 0
    level = profile.get("activity_level")
    if level:
        bonus = {"niedrig": 0, "mittel": 350, "hoch": 700}.get(level, 350)
    else:
        bonus = 700 if days >= 5 else 350 if days >= 3 else 0
    base = weight * 33 if weight else {"männlich": 2500, "weiblich": 2000}.get(profile.get("sex"), 2200)
    return int(round((base + bonus) / 50) * 50)


def water_goals(profile):
    """Trinkziel: wie bei den Kalorienzielen berechnet, solange kein eigener Wert gesetzt ist."""
    computed = _water_goal_computed(profile)
    manual = profile.get("water_goal_ml")
    auto = manual is None
    return {"auto": auto, "goal": manual if manual is not None else computed, "computed": computed,
            "from_weight": latest_weight(profile["id"]) is not None}


def sums(entries):
    """Summen aller Naehrwerte. "missing": je Detail-Wert, wie viele Eintraege ihn nicht kennen –
    dann ist die Summe eine Untergrenze und die Anzeige sagt das."""
    out = {k: round(sum(e.get(k) or 0 for e in entries), 2 if k == "salt" else 1) for k in NUTRIENTS}
    out["missing"] = {k: sum(1 for e in entries if e.get(k) is None) for k in DETAILS}
    return out


def portion(food, grams):
    """Werte fuer eine Menge. Makros fehlend = 0 (wie bisher), Detail-Werte fehlend = None."""
    f = grams / 100
    out = {k: round((food.get(k) or 0) * f, 1) for k in MACROS}
    out.update({k: None if food.get(k) is None else round(food[k] * f, 2 if k == "salt" else 1)
                for k in DETAILS})
    return out


# ------------------------------------------------------ Open Food Facts
class FoodError(Exception):
    pass


def _get(url, timeout=TIMEOUT):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            return json.load(res)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        if e.code == 429:
            raise FoodError("Open Food Facts bremst gerade (zu viele Anfragen) – "
                            "in einer Minute noch einmal versuchen.") from e
        raise FoodError(f"Lebensmittel-Datenbank antwortet nicht (HTTP {e.code}).") from e
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
        log.warning("Open Food Facts nicht erreichbar: %s", e)
        raise FoodError(_unreachable_message("Lebensmittel-Datenbank")) from e


INTERNET_PROBE = "https://search.openfoodfacts.org/"  # anderer OFF-Server, eigene IP


def _internet_ok(timeout=3):
    """Kurzer Gegencheck, ob der Pi ueberhaupt ins Internet kommt.

    Faellt world.openfoodfacts.org aus (z. B. 2026-11-17: Timeout von ueberall),
    soll die App nicht "kein Internet" behaupten, wenn nur OFF gestoert ist.
    """
    req = urllib.request.Request(INTERNET_PROBE, method="HEAD", headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout):
            return True
    except urllib.error.HTTPError:
        return True   # Server hat geantwortet -> Verbindung steht
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def _unreachable_message(what):
    if _internet_ok():
        return f"{what} hat gerade eine Störung (Open Food Facts antwortet nicht) – später noch einmal versuchen."
    return f"{what} nicht erreichbar – der Pi hat gerade kein Internet."


def _num(v):
    try:
        v = float(v)
        return v if v >= 0 else None
    except (TypeError, ValueError):
        return None


def _brand(value, name=""):
    """Marke aus Open Food Facts. Die Liste enthaelt oft auch Produktnamen – der erste
    Eintrag, der nicht den Produktnamen enthaelt, ist meist die eigentliche Marke."""
    items = value if isinstance(value, list) else (value or "").split(",")
    items = [i.strip() for i in items if i and i.strip()]
    low = (name or "").lower()
    pick = next((i for i in items if not low or low not in i.lower()), items[0] if items else "")
    return pick[:60] or None


def _grams(text):
    """Grammangabe aus einem Freitext wie "400 g", "0,5 l" oder "1 Riegel (40 g)"."""
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(kg|g|ml|cl|l)\b", (text or "").lower())
    if not m:
        return None
    value = float(m.group(1).replace(",", "."))
    return round(value * {"kg": 1000, "g": 1, "ml": 1, "cl": 10, "l": 1000}[m.group(2)], 1) or None


def _serving_label(text):
    """Portions-Text aus Open Food Facts, sofern er mehr sagt als nur die Grammzahl."""
    text = " ".join((text or "").split())[:60]
    return text if re.search(r"[^\d\s.,gml()]", text.lower()) else None


def _from_off(p):
    n = p.get("nutriments") or {}
    kcal = _num(n.get("energy-kcal_100g"))
    kj = _num(n.get("energy-kj_100g"))
    if kj is None:
        kj = _num(n.get("energy_100g"))   # "energy" ist in Open Food Facts immer kJ
    if kcal is None and kj is not None:
        kcal = round(kj / 4.184, 1)
    name = (p.get("product_name_de") or p.get("product_name") or "").strip()
    if kcal is None or not name or kcal > 950:
        return None
    return {
        "barcode": str(p.get("code") or "").strip() or None,
        "name": name[:120],
        "brand": _brand(p.get("brands"), name),
        "kcal": kcal,
        "protein": _num(n.get("proteins_100g")),
        "carbs": _num(n.get("carbohydrates_100g")),
        "fat": _num(n.get("fat_100g")),
        "fiber": _num(n.get("fiber_100g")),
        "sugar": _num(n.get("sugars_100g")),
        "sat_fat": _num(n.get("saturated-fat_100g")),
        "salt": _num(n.get("salt_100g")),
        "serving_g": _num(p.get("serving_quantity")) or None,
        "serving_label": _serving_label(p.get("serving_size")),
        "pack_g": _num(p.get("product_quantity")) or _grams(p.get("quantity")),
        "source": "off",
        # nur fuer die Reihenfolge der Treffer, wird nicht gespeichert
        "dach": bool(DACH & set(p.get("countries_tags") or [])),
        "at": "en:austria" in (p.get("countries_tags") or []),
    }


FIELDS = ("code,product_name,product_name_de,brands,nutriments,serving_quantity,serving_size,"
          "quantity,product_quantity,countries_tags")
SERVING_FIELDS = "code,serving_quantity,serving_size,product_quantity"
DACH = {"en:germany", "en:austria", "en:switzerland"}
SEARCH = "https://search.openfoodfacts.org/search"
DETAIL_TIMEOUT = 4   # Portionen nachladen darf die Suche nicht lange aufhalten
_servings = {}       # Barcode -> Portionsangaben, damit gleiche Suchen nichts nachladen


# ------------------------------------------------------------ Relevanz
def norm(text):
    """Vergleichsform: klein, ohne Akzente/Umlaute, ohne Apostrophe und Satzzeichen.
    "Müller" und "Mueller" ergeben beide "muller", "McDonald's" wird zu "mcdonalds"."""
    text = (text or "").lower().replace("ß", "ss")
    text = re.sub(r"(?<=[aou])e", "", text)   # ae/oe/ue wie ä/ö/ü – auf beiden Seiten gleich
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"['’`´]", "", text)
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text).split())


def compact(text):
    return norm(text).replace(" ", "")


def _similar(a, b):
    return bool(a and b) and (a == b or SequenceMatcher(None, a, b).ratio() >= 0.8)


def matches(food, query):
    """Kommen alle Suchwoerter in Name oder Marke vor (als Wortanfang oder Teil)?"""
    hay = norm(f"{food.get('name') or ''} {food.get('brand') or ''}")
    return all(w in hay for w in norm(query).split())


# Zubereitungen, die bei einer allgemeinen Suche nicht oben stehen sollen ("Apfel" -> "Apfel roh",
# nicht "Apfel getrocknet"). Steht das Wort in der Suche, zaehlt es nicht.
PREPARED = ("gedunstet", "getrocknet", "tiefgefroren", "pulver", "konserve", "trockenprodukt",
            "angereichert", "gegrillt", "geschmort", "frittiert", "gebraten", "gegart", "kandiert",
            "eingelegt", "gesusst", "zubereitet", "instant", "reduziert", "babynahrung", "glutenfrei",
            "laktosefrei", "angereichert")


def _generic_bonus(food, query):
    """Allgemeine Lebensmittel (BLS) vor Zubereitungen: "roh" vorne, Zubereitungswoerter hinten."""
    if food.get("source") != "bls":
        return 0
    name = norm(food.get("name"))
    q = norm(query)
    s = 15 if name.endswith(" roh") or " roh " in name else 0
    s -= 25 * sum(1 for w in PREPARED if w in name and w not in q)
    if " mit " in f" {name} " and "mit" not in q.split():
        s -= 20   # "Quark mit Konfitüre" ist ein Gericht, nicht der Quark
    return s


def score(food, query, uses=0, vs=None):
    """Beste Relevanz ueber die Suchanfrage und ihre AT/DE-Uebersetzungen.
    vs: vorberechnete food_catalog.variants(query) – bei tausenden Zeilen nicht je Zeile rechnen."""
    from .food_catalog import canonical, variants
    s = max(_score(food, v, uses) for v in (vs or variants(query))) + _generic_bonus(food, query)
    c = canonical(query)
    if c and all(w in norm(f"{food.get('name') or ''} {food.get('brand') or ''}") for w in c.split()):
        s += 15
    return s


def _score(food, query, uses=0):
    """Relevanz eines Treffers: Name vor Marke, exakt vor Wortanfang vor Teilwort.
    Marken werden ohne Leer- und Satzzeichen und etwas unscharf verglichen, damit
    "macdonalds" auch "McDonald's" findet."""
    q = norm(query)
    words = q.split()
    if not words:
        return 0
    name, brand = norm(food.get("name")), compact(food.get("brand"))
    tokens = f"{name} {norm(food.get('brand'))}".split()
    s = 0.0
    # Als ganzes Wort: "Joghurt mild" vor "Joghurteis" und "Joghurt-Dip" (Bindestrich = Gericht)
    plain = norm((food.get("name") or "").replace("-", " zzbind "))
    if re.search(rf"(^| ){re.escape(q)}( (?!zzbind)|$)", plain):
        s += 30
        if plain.startswith(q + " ") or plain == q:
            s += 20
    if name == q:
        s += 100
    elif name.startswith(q):
        # "Schinken" ganz vorne schlaegt "Schinkenwurst" (nur Wortanfang einer Zusammensetzung)
        s += 60 if name[len(q):len(q) + 1] in ("", " ") else 35
    elif re.search(rf"\b{re.escape(q)}", name):
        s += 40
    elif q in name:
        s += 20
    hits = 0
    for w in words:
        if any(t.startswith(w) for t in tokens):
            hits += 1
        elif any(w in t or _similar(w, t) for t in tokens if len(w) >= 4):
            hits += 0.6
    s += 40 * hits / len(words)
    long_words = [w for w in words if len(w) >= 4]
    if brand and len(brand) >= 4 and (brand in compact(query) or _similar(brand, compact(query))
                                      or any(_similar(brand, w) for w in long_words)):
        s += 45
    if food.get("dach"):
        s += 25
    if food.get("at"):   # in Oesterreich verkauft (Spar, Billa, Hofer, ...) – die App wird dort benutzt
        s += 15
    if food.get("serving_g"):
        s += 5
    s += min(uses, 10) * 4   # oft gegessen -> weiter oben
    return s - len(name) / 40   # bei Gleichstand das kuerzere, allgemeinere Produkt zuerst


def rank(foods, query, uses=None):
    from .food_catalog import variants
    uses = uses or {}
    vs = variants(query)
    return sorted(foods, key=lambda f: -score(f, query, uses.get(f.get("id"), 0), vs))


# --------------------------------------------------------------- Suche
def brand_slugs(query):
    """Moegliche Marken-Kuerzel von Open Food Facts ("McDonald's" heisst dort mcdonald-s)."""
    words = norm(query).split()
    if not words or len(words) > 2 or len("".join(words)) < 3:
        return []
    base = "-".join(words)
    slugs = [base, "".join(words)]
    if base.endswith("s") and len(base) > 4:
        slugs.append(base[:-1] + "-s")   # Apostroph-s: mcdonalds -> mcdonald-s
    if base.startswith("mac"):
        slugs += [f"mc{x[3:]}" for x in list(slugs)]
    return list(dict.fromkeys(slugs))


def _search_hits(q, limit):
    data = _get(f"{SEARCH}?" + urllib.parse.urlencode({
        "q": q, "page_size": limit, "langs": "de", "fields": FIELDS})) or {}
    return data.get("hits", [])


def _main_search(query, limit):
    """Volltextsuche. Zuerst der neue Such-Dienst (schnell, kaum Limits), bei Problemen
    die klassische Suche als Rueckfall."""
    try:
        return _search_hits(query, limit)
    except FoodError:
        data = _get(f"{OFF}/cgi/search.pl?" + urllib.parse.urlencode({
            "search_terms": query, "search_simple": 1, "action": "process", "json": 1,
            "page_size": limit, "fields": FIELDS, "lc": "de", "cc": "de"})) or {}
        return data.get("products", [])


def _brand_search(query):
    """Alle Produkte einer Marke aus DE/AT/CH – die Volltextsuche findet Marken nur mit
    exakter Schreibweise. Fehler hier sind egal, die Hauptsuche liefert trotzdem."""
    slugs = brand_slugs(query)
    if not slugs:
        return []
    tags = " OR ".join(f'"{s}"' for s in slugs)
    countries = " OR ".join(f'"{c}"' for c in sorted(DACH))
    try:
        return _search_hits(f"brands_tags:({tags}) AND countries_tags:({countries})", 50)
    except FoodError:
        return []


def _serving(barcode):
    """Portion aus der Produktseite – der Such-Index kennt sie nicht."""
    if barcode not in _servings:   # FoodError (z. B. HTTP 429) wird nicht gemerkt
        if len(_servings) > 5000:
            _servings.clear()
        data = _get(f"{OFF}/api/v2/product/{urllib.parse.quote(barcode)}.json?fields={SERVING_FIELDS}",
                    timeout=DETAIL_TIMEOUT) or {}
        p = data.get("product") or {}
        _servings[barcode] = {"serving_g": _num(p.get("serving_quantity")) or None,
                              "serving_label": _serving_label(p.get("serving_size")),
                              "pack_g": _num(p.get("product_quantity")) or None}
    return _servings[barcode]


def _add_servings(foods):
    def one(food):
        try:
            extra = _serving(food["barcode"])
        except FoodError:
            return
        for k, v in extra.items():
            if v and not food.get(k):
                food[k] = v
    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(one, [f for f in foods if f.get("barcode") and not f.get("serving_g")]))


def search_off(query, limit=25, details=5):
    """Treffer aus Open Food Facts, nach Relevanz sortiert, die ersten mit Portion.
    Portionen nur fuer wenige Treffer nachladen: Open Food Facts begrenzt Produktabrufe
    (HTTP 429), die restlichen holt die App erst beim Antippen (portion_off)."""
    with ThreadPoolExecutor(max_workers=2) as pool:
        main = pool.submit(_main_search, query, 50)
        brand = pool.submit(_brand_search, query)
        products = brand.result() + main.result()   # main.result() wirft FoodError weiter
    out, seen = [], set()
    for p in products:
        food = _from_off(p)
        if not food:
            continue
        key = food["barcode"] or compact(f"{food['name']} {food['brand'] or ''}")
        alt = compact(f"{food['name']} {food['brand'] or ''}")
        if key in seen or alt in seen:
            continue
        seen.update((key, alt))
        out.append(food)
    out = rank(out, query)[:limit]
    _add_servings(out[:details])
    return rank(out, query)   # mit Portion zaehlt ein Treffer etwas mehr


def portion_off(barcode):
    """Portionsangaben eines einzelnen Produkts, ohne es lokal zu speichern."""
    return _serving(barcode)


def product_off(barcode):
    data = _get(f"{OFF}/api/v2/product/{urllib.parse.quote(barcode)}.json?fields={FIELDS}")
    if not data or data.get("status") != 1:
        return None
    return _from_off(data.get("product") or {})


def remember(food):
    """Produkt lokal ablegen (einmal pro Barcode) und die gespeicherte Zeile liefern."""
    from .food_catalog import search_text
    food = {k: v for k, v in food.items() if k not in ("dach", "at")}
    food["search"] = search_text(food)
    if food.get("barcode"):
        have = db.one("SELECT * FROM foods WHERE barcode=?", (food["barcode"],))
        if have:
            # Frueher uebernommene Produkte kannten Zucker, Salz usw. nicht: fehlende Werte ergaenzen
            fill = {k: food[k] for k in DETAILS if have.get(k) is None and food.get(k) is not None}
            return db.update_row("foods", have["id"], fill) if fill else have
    elif food.get("source", "eigen") == "eigen":
        # Ohne Barcode entstand frueher bei jedem Anlegen eine Dublette. Gleicher Name und
        # gleiche Marke = dasselbe Lebensmittel: die neuen Werte uebernehmen.
        have = next((f for f in db.rows("SELECT * FROM foods WHERE source='eigen' AND barcode IS NULL")
                     if f["name"].casefold() == food["name"].casefold()
                     and (f["brand"] or "").casefold() == (food.get("brand") or "").casefold()), None)
        if have:
            return db.update_row("foods", have["id"], {k: v for k, v in food.items()
                                                       if k not in ("source", "barcode")})
    return db.insert_row("foods", {**food, "created_at": db.now()})
