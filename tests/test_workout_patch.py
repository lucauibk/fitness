"""Einheit nachträglich korrigieren (PATCH /api/workouts/{id}): ein Satz ohne Wiederholungen
ist nicht absolviert. POST verwirft solche Sätze schon; beim Korrigieren darf auch keiner
entstehen, sonst zählt die Progression ihn als Fehlschlag."""
import os

import pytest
from fastapi import BackgroundTasks, HTTPException

from app import db, main
from app.planner import progression


def _exercise():
    with db.connect() as c:
        return c.execute("INSERT INTO exercises (name, muscle_group, unit, kind, equipment_type, pattern)"
                         " VALUES (?,?,?,?,?,?)",
                         (f"Test-{os.urandom(4).hex()}", "brust", "kg", "compound", "barbell", "h_push")).lastrowid


def _workout(profile_id, ex):
    body = main.WorkoutIn(profile_id=profile_id, client_id=os.urandom(8).hex(), sets=[
        {"exercise_id": ex, "set_no": n, "reps": 10, "weight": 60.0} for n in (1, 2, 3)])
    w, _ = db.save_workout(body.model_dump())
    return w


def _patch(profile_id, w, **values):
    first = w["sets"][0]
    body = main.WorkoutPatch(sets=[{"id": first["id"], "reps": first["reps"], "weight": first["weight"],
                                    **values}])
    return main.api_patch_workout(w["id"], body, BackgroundTasks(), profile_id)


@pytest.mark.parametrize("reps", [None, 0])
def test_korrektur_ohne_wiederholungen_wird_abgelehnt(profile_id, reps):
    ex = _exercise()
    w = _workout(profile_id, ex)
    with pytest.raises(HTTPException) as err:
        _patch(profile_id, w, reps=reps)
    assert err.value.status_code == 400
    # nichts geändert: alle drei Sätze weiter mit 10 Wiederholungen
    assert [s["reps"] for s in db.get_workout(w["id"])["sets"]] == [10, 10, 10]
    # und die Progression sieht weiterhin das ausgereizte obere Ende
    rec = progression.recommend(progression.sessions(profile_id, ex), 8, 10, target_sets=3,
                                equipment="barbell", pattern="h_push", experience="fortgeschritten")
    assert rec["raise_weight"] is True


def test_korrektur_mit_wiederholungen_wird_gespeichert(profile_id):
    ex = _exercise()
    w = _workout(profile_id, ex)
    out = _patch(profile_id, w, reps=8, weight=62.5)
    assert (out["sets"][0]["reps"], out["sets"][0]["weight"]) == (8, 62.5)
