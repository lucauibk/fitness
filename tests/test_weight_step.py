"""Schrittweite der Plus/Minus-Tasten in der Einheit: der Server liefert je Uebung den kleinsten
sinnvollen Gewichtssprung (progression.step_for) – Kurzhantel 1 kg statt pauschal 2,5 kg."""
from fastapi.testclient import TestClient

from app import db, stats
from app.main import app
from app.planner import progression

client = TestClient(app)


def test_weight_step_nach_geraet_und_last():
    kh = {"equipment_type": "dumbbell", "pattern": "curl"}
    assert stats.weight_step(kh, [{"weight": 10}], 11) == 1.0
    # Bezug ist das schwerste Gewicht vom letzten Mal, nicht der Vorschlag
    assert stats.weight_step(kh, [{"weight": 14}, {"weight": 16}], 10) == 2.0
    # Ohne Verlauf zaehlt der Vorschlag, ohne beides die leichte Stufe
    assert stats.weight_step(kh, [], 18) == 2.0
    assert stats.weight_step(kh) == 1.0
    assert stats.weight_step({"equipment_type": "barbell", "pattern": "squat"}) == 5.0
    assert stats.weight_step({"equipment_type": "machine", "pattern": "squat"}) == 5.0
    assert stats.weight_step({"equipment_type": "cable", "pattern": "fly"}) == 2.5
    # Eigene Uebung ohne Geraet: wie bisher 2,5 kg
    assert stats.weight_step({}) == 2.5
    # Leere Saetze (Koerpergewicht, None) stoeren nicht
    assert stats.weight_step(kh, [{"weight": None}, {"weight": 0}]) == 1.0


def test_tagesplan_liefert_schrittweite_wie_progression(profile_id):
    assert client.post("/api/planner/create", params={"profile": profile_id}, json={"days": 3}).status_code == 200
    day = db.active_split(profile_id)["days"][0]
    data = client.get(f"/api/day/{day['id']}", params={"profile": profile_id}).json()
    info = {r["id"]: r for r in db.rows("SELECT id, equipment_type, pattern FROM exercises")}
    assert data["exercises"]
    for e in data["exercises"]:
        ex = info[e["exercise_id"]]
        assert e["weight_step"] == progression.step_for(ex["equipment_type"], ex["pattern"], e["suggest"]["weight"])


def test_uebungsliste_und_alternativen_mit_schrittweite(profile_id):
    alle = client.get("/api/exercises").json()
    assert alle and all(e["weight_step"] > 0 for e in alle)
    kh = next(e for e in alle if e["equipment_type"] == "dumbbell")
    assert kh["weight_step"] == 1.0
    alts = client.get("/api/wizard/alternatives", params={"profile": profile_id, "pattern": "squat"}).json()
    assert alts and all(a["weight_step"] == stats.weight_step(a) for a in alts)
