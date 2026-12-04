"""Lesehelfer ohne N+1: Einheiten-Liste und Split-Detail laden ihre Kinder in einer
Abfrage. Ergebnis muss Zeile fuer Zeile dem frueheren Laden je Eltern-Zeile entsprechen."""
import os
import sqlite3
from datetime import date, timedelta

import pytest

from app import db


def _exercise(c):
    return c.execute("INSERT INTO exercises (name, muscle_group, unit, kind) VALUES (?,?,?,?)",
                     (f"Test-{os.urandom(4).hex()}", "brust", "kg", "compound")).lastrowid


@pytest.fixture
def zaehler(monkeypatch):
    """Zaehlt geoeffnete Verbindungen und SELECT-Abfragen waehrend des Tests."""
    stand = {"verbindungen": 0, "selects": 0}
    echt = sqlite3.connect

    def connect(*a, **kw):
        conn = echt(*a, **kw)
        stand["verbindungen"] += 1
        conn.set_trace_callback(
            lambda sql: stand.__setitem__("selects", stand["selects"] + sql.lstrip().upper().startswith("SELECT")))
        return conn

    monkeypatch.setattr(db.sqlite3, "connect", connect)
    stand["reset"] = lambda: stand.update(verbindungen=0, selects=0)
    return stand


def _split_mit_tagen(profile_id, tage=5, je_tag=6):
    with db.connect() as c:
        split = c.execute("INSERT INTO splits (profile_id, name, active, created_at) VALUES (?,?,1,?)",
                          (profile_id, "Test", db.now())).lastrowid
        exs = [_exercise(c) for _ in range(je_tag)]
        for t in range(tage):
            # Position absichtlich rueckwaerts, damit die Sortierung geprueft wird
            day = c.execute("INSERT INTO split_days (split_id, position, label) VALUES (?,?,?)",
                            (split, tage - t, f"Tag {t}")).lastrowid
            for i, ex in enumerate(exs):
                c.execute("INSERT INTO split_exercises (split_day_id, exercise_id, position)"
                          " VALUES (?,?,?)", (day, ex, je_tag - i))
    # Ein leerer Tag darf nicht fehlen und bekommt eine leere Liste
    with db.connect() as c:
        c.execute("INSERT INTO split_days (split_id, position, label) VALUES (?,99,'Leer')", (split,))
    return split


def _einheiten(profile_id, anzahl=40, saetze=5):
    with db.connect() as c:
        ex = _exercise(c)
    for i in range(anzahl):
        db.save_workout({"profile_id": profile_id, "title": f"E{i}",
                         "started_at": f"2026-01-{1 + i % 28:02d}T10:00:00+00:00",
                         "sets": [{"exercise_id": ex, "set_no": n + 1, "reps": 8, "weight": 50 + n}
                                  for n in range(saetze)] if i % 7 else []})


def _alt_split_detail(split_id):
    """Fruehere Umsetzung (eine Abfrage je Tag) als Referenz."""
    split = db.get_row("splits", split_id)
    split["days"] = [db.day_out(d) for d in db.list_rows_where("split_days", "split_id", split_id, "position, id")]
    for day in split["days"]:
        day["exercises"] = db.rows(
            "SELECT se.*, e.name, e.muscle_group, e.unit, e.kind, e.pattern FROM split_exercises se"
            " JOIN exercises e ON e.id = se.exercise_id"
            " WHERE se.split_day_id=? ORDER BY se.position, se.id", (day["id"],))
    return split


def _alt_list_workouts(profile_id, limit):
    """Fruehere Umsetzung (eine Abfrage je Einheit) als Referenz."""
    out = db.rows("SELECT w.*, d.label AS day_label FROM workouts w"
                  " LEFT JOIN split_days d ON d.id = w.split_day_id WHERE w.profile_id=?"
                  " ORDER BY COALESCE(w.started_at, w.finished_at) DESC, w.id DESC LIMIT ?",
                  (profile_id, limit))
    for w in out:
        w["sets"] = db.rows("SELECT s.*, e.name AS exercise, e.unit FROM sets s"
                            " JOIN exercises e ON e.id = s.exercise_id"
                            " WHERE s.workout_id=? ORDER BY s.id", (w["id"],))
        if not w["day_label"]:
            w["day_label"] = w.get("title")
    return out


def test_split_detail_gleiches_ergebnis_mit_drei_abfragen(profile_id, zaehler):
    split = _split_mit_tagen(profile_id)
    zaehler["reset"]()
    neu = db.split_detail(split)
    assert zaehler["verbindungen"] == 1
    assert zaehler["selects"] == 3
    assert neu == _alt_split_detail(split)
    assert [d["label"] for d in neu["days"]][-1] == "Leer"
    assert neu["days"][-1]["exercises"] == []


def test_split_detail_unbekannt():
    assert db.split_detail(10 ** 9) is None


def test_list_workouts_gleiches_ergebnis_mit_zwei_abfragen(profile_id, zaehler):
    _einheiten(profile_id)
    for limit in (1, 30, 200):
        zaehler["reset"]()
        neu = db.list_workouts(profile_id, limit)
        assert zaehler["verbindungen"] == 1
        assert zaehler["selects"] == 2
        assert neu == _alt_list_workouts(profile_id, limit)
    assert any(w["sets"] == [] for w in neu)


def test_list_workouts_ohne_einheiten(profile_id, zaehler):
    zaehler["reset"]()
    assert db.list_workouts(profile_id) == []
    assert zaehler["selects"] == 1


# ------------------------------------------------------- Progression gebuendelt laden

def _alt_sessions(profile_id, exercise_id, limit=6):
    """Fruehere Umsetzung (eine Abfrage je Uebung) als Referenz."""
    from app import stats
    rows = db.rows(
        "SELECT w.id AS wid, COALESCE(w.started_at, w.finished_at) AS at, s.reps, s.weight, s.rpe"
        " FROM sets s JOIN workouts w ON w.id = s.workout_id"
        " WHERE w.profile_id=? AND s.exercise_id=? AND s.warmup=0"
        " ORDER BY at DESC, w.id DESC, s.set_no, s.id", (profile_id, exercise_id))
    out, index = [], {}
    for r in rows:
        if r["wid"] not in index:
            if len(out) >= limit:
                break
            local = stats._local_date(r["at"])
            index[r["wid"]] = {"date": local.isoformat() if local else (r["at"] or "")[:10], "sets": []}
            out.append(index[r["wid"]])
        index[r["wid"]]["sets"].append({"reps": r["reps"] or 0, "weight": r["weight"], "rpe": r["rpe"]})
    return out


def _plan_mit_verlauf(profile_id, uebungen=12, einheiten=10):
    """Aktiver Split mit `uebungen` verschiedenen Uebungen auf zwei Tagen; alle bis auf die
    letzte haben Verlauf (mit Aufwaermsaetzen, zwei Einheiten am selben Tag)."""
    with db.connect() as c:
        exs = [_exercise(c) for _ in range(uebungen)]
        split = c.execute("INSERT INTO splits (profile_id, name, active, created_at) VALUES (?,?,1,?)",
                          (profile_id, "Test", db.now())).lastrowid
        for t in range(2):
            day = c.execute("INSERT INTO split_days (split_id, position, label) VALUES (?,?,?)",
                            (split, t, f"Tag {t}")).lastrowid
            for i, ex in enumerate(exs[t::2]):
                c.execute("INSERT INTO split_exercises (split_day_id, exercise_id, position,"
                          " target_reps_min, target_reps_max) VALUES (?,?,?,8,10)", (day, ex, i))
    for i in range(einheiten):
        sets = []
        for k, ex in enumerate(exs[:-1]):
            sets.append({"exercise_id": ex, "set_no": 0, "reps": 10, "weight": 20, "warmup": True})
            # gerade Uebungen: oberes Ende erreicht (Steigerung faellig), ungerade: nicht
            sets += [{"exercise_id": ex, "set_no": n + 1, "reps": 10 if k % 2 == 0 else 8,
                      "weight": 40 + k, "rpe": 8} for n in range(3)]
        db.save_workout({"profile_id": profile_id, "title": f"E{i}",
                         # zeitnah, sonst greift die Wiedereinstiegsregel nach der Pause
                         "started_at": f"{date.today() - timedelta(days=einheiten - i // 2)}"
                                       f"T{8 + i % 2:02d}:00:00+00:00",
                         "sets": sets})
    return exs


def test_sessions_by_exercise_wie_einzeln(profile_id):
    from app.planner import progression
    exs = _plan_mit_verlauf(profile_id, uebungen=5)
    for limit in (1, 4, 6, 50):
        alle = progression.sessions_by_exercise(profile_id, exs + exs[:2], limit)
        assert list(alle) == exs
        for ex in exs:
            assert alle[ex] == _alt_sessions(profile_id, ex, limit)
            assert progression.sessions(profile_id, ex, limit) == alle[ex]
    assert alle[exs[-1]] == []
    assert progression.sessions_by_exercise(profile_id, []) == {}


def test_ready_to_raise_feste_abfragezahl(profile_id, zaehler):
    """Fortschritt-Fenster: Vorschlaege fuer alle Planuebungen ohne Abfragen je Uebung,
    mit demselben Ergebnis wie das Rechnen Uebung fuer Uebung."""
    from app import stats
    from app.planner import progression
    _plan_mit_verlauf(profile_id, uebungen=12)
    zaehler["reset"]()
    neu = stats.ready_to_raise(profile_id)
    selects = zaehler["selects"]

    split = db.active_split(profile_id)
    einzeln = []
    for day in split["days"]:
        for item in day["exercises"]:
            s = progression.for_exercise(profile_id, item["exercise_id"], item["target_reps_min"],
                                         item["target_reps_max"], item["target_sets"])
            if s["raise_weight"]:
                einzeln.append((item["name"], s["weight"]))
    assert [(r["exercise"], r["to"]) for r in neu] == einzeln
    assert neu, "Testdaten sollen mindestens eine faellige Steigerung enthalten"
    # Split + Kontext + Kaltstart der einen Uebung ohne Verlauf – frueher 4 Abfragen je Uebung (48+)
    assert selects <= 12, selects


def test_for_exercise_kontext_ohne_uebung_laedt_nach(profile_id):
    from app.planner import progression
    exs = _plan_mit_verlauf(profile_id, uebungen=3, einheiten=3)
    ctx = progression.context(profile_id, exs[:1])
    assert (progression.for_exercise(profile_id, exs[1], 8, 10, ctx=ctx)
            == progression.for_exercise(profile_id, exs[1], 8, 10))


# ------------------------------------------- Lebensmittel nach id gebuendelt laden

def _foods(anzahl):
    return [db.insert_row("foods", {"name": f"Zutat {i}", "kcal": 100 + i, "protein": 5, "carbs": 10,
                                    "fat": 2, "source": "eigen"}) for i in range(anzahl)]


def test_rows_by_ids_eine_verbindung_auch_ueber_blockgrenze(zaehler):
    foods = _foods(7)
    ids = [f["id"] for f in foods]
    zaehler["reset"]()
    got = db.rows_by_ids("foods", ids + [ids[0], 10 ** 9], chunk=3)   # doppelt + unbekannt
    assert zaehler["verbindungen"] == 1
    assert zaehler["selects"] == 3            # 7 ids in Bloecken zu 3
    assert got == {f["id"]: f for f in foods}
    assert db.rows_by_ids("foods", []) == {}


def test_gespeicherte_mahlzeiten_ohne_abfrage_je_zutat(profile_id, zaehler):
    from app.routes import nutrition as routes

    foods = _foods(6)
    for n in range(5):
        routes.save_meal(routes.SavedMealIn(profile_id=profile_id, name=f"Mahlzeit {n}", items=[
            routes.MealItem(food_id=f["id"], grams=50 + 10 * n) for f in foods]))
    weg = db.insert_row("foods", {"name": "Geloescht", "kcal": 1, "source": "eigen"})
    routes.save_meal(routes.SavedMealIn(profile_id=profile_id, name="Nur Geloeschtes",
                                        items=[routes.MealItem(food_id=weg["id"], grams=10)]))
    db.delete_row("foods", weg["id"])
    zaehler["reset"]()
    meals = routes.list_meals(profile_id)
    # vorher: 1 + 5 Mahlzeiten x 6 Zutaten + 1 = 32 Verbindungen
    assert zaehler["verbindungen"] == 2
    assert [m["name"] for m in meals] == [f"Mahlzeit {n}" for n in range(5)]   # leere faellt heraus
    m0 = meals[0]["items"][0]
    assert m0["name"] == "Zutat 0" and m0["grams"] == 50 and m0["kcal"] == 50
    assert meals[4]["kcal"] == round(sum((100 + i) * 0.9 for i in range(6)))


def test_rezept_zutaten_in_einer_abfrage(zaehler):
    from app import recipes

    foods = _foods(8)
    zaehler["reset"]()
    out = recipes.compute([{"food_id": f["id"], "grams": 100} for f in foods], portions=2)
    assert zaehler["verbindungen"] == 1
    assert out["kcal"] == round(sum(100 + i for i in range(8)) / 8, 1)
    with pytest.raises(recipes.RecipeError):
        recipes.compute([{"food_id": 10 ** 9, "grams": 100}], portions=1)


# ------------------------------------------------------- Split-Liste gebuendelt laden

def _alt_list_splits(profile_id):
    """Fruehere Umsetzung in /api/splits (eine Abfrage je Split) als Referenz."""
    out = db.list_rows_where("splits", "profile_id", profile_id, "id")
    for s in out:
        s["days"] = [db.day_out(d) for d in
                     db.list_rows_where("split_days", "split_id", s["id"], "position, id")]
    return out


def test_list_splits_gleiches_ergebnis_mit_zwei_abfragen(profile_id, zaehler):
    # Jeder neue Plan legt einen Split an – hier zwoelf, einer davon ganz ohne Tage
    for n in range(11):
        _split_mit_tagen(profile_id, tage=1 + n % 6, je_tag=2)
    with db.connect() as c:
        c.execute("INSERT INTO splits (profile_id, name, active, created_at) VALUES (?,?,0,?)",
                  (profile_id, "Ohne Tage", db.now()))
    zaehler["reset"]()
    neu = db.list_splits(profile_id)
    assert zaehler["verbindungen"] == 1
    assert zaehler["selects"] == 2          # vorher 1 + 12 Abfragen auf 13 Verbindungen
    assert neu == _alt_list_splits(profile_id)
    assert len(neu) == 12 and neu[-1]["days"] == []
    assert all(isinstance(d["weekdays"], list) and "weekday" not in d for s in neu for d in s["days"])


def test_list_splits_nur_eigenes_profil(profile_id, zaehler):
    _split_mit_tagen(profile_id, tage=2, je_tag=1)
    with db.connect() as c:
        fremd = c.execute("INSERT INTO profiles (name, created_at) VALUES (?, ?)",
                          (f"Test-{os.urandom(4).hex()}", db.now())).lastrowid
    _split_mit_tagen(fremd, tage=3, je_tag=1)
    assert [len(s["days"]) for s in db.list_splits(profile_id)] == [3]   # 2 Tage + der leere
    zaehler["reset"]()
    assert db.list_splits(10 ** 9) == []
    assert zaehler["selects"] == 1


def test_api_splits_liefert_liste(profile_id):
    from fastapi.testclient import TestClient
    from app.main import app
    split = _split_mit_tagen(profile_id, tage=2, je_tag=1)
    res = TestClient(app).get("/api/splits", params={"profile": profile_id})
    assert res.status_code == 200
    assert res.json() == _alt_list_splits(profile_id)
    assert res.json()[0]["id"] == split
