"""Shopping-Topf: Geld gibt es pro Einheit mit echten Saetzen, Betragsaenderungen gelten
nicht rueckwirkend, und gekauft wird nur, was im Topf auch drin ist."""
import os

import pytest
from fastapi import HTTPException

from app import db, rewards
from app.routes import rewards as routes

JPEG = "data:image/jpeg;base64," + "A" * 40


def _exercise():
    with db.connect() as c:
        return c.execute("INSERT INTO exercises (name, muscle_group, unit) VALUES (?,?,?)",
                         (f"Test-{os.urandom(4).hex()}", "beine", "kg")).lastrowid


def _workout(profile_id, sets=((10, 0),)):
    ex = _exercise()
    db.save_workout({"profile_id": profile_id, "sets": [
        {"exercise_id": ex, "set_no": i + 1, "reps": reps, "weight": 40.0, "warmup": warm}
        for i, (reps, warm) in enumerate(sets)]})


def _item(profile_id, name="Jeans", price=20.0, **extra):
    return routes.add_item(routes.ItemIn(name=name, price=price, **extra), profile_id)


def test_topf_ist_aus_bis_ein_betrag_steht(profile_id):
    _workout(profile_id)
    assert rewards.card(profile_id) is None
    assert rewards.status(profile_id)["enabled"] is False


def test_nur_einheiten_ab_dem_einschalten_zaehlen(profile_id):
    _workout(profile_id)                      # vor dem Einschalten
    rewards.set_rate(profile_id, 5)
    _workout(profile_id)
    _workout(profile_id)
    s = rewards.status(profile_id)
    assert s["balance"] == 10
    assert s["earned_today"] == 10


def test_leere_oder_nur_aufwaermsaetze_bringen_nichts(profile_id):
    rewards.set_rate(profile_id, 5)
    _workout(profile_id, sets=((0, 0),))
    _workout(profile_id, sets=((10, 1),))
    assert rewards.status(profile_id)["balance"] == 0


def test_betragsaenderung_gilt_nicht_rueckwirkend(profile_id):
    rewards.set_rate(profile_id, 5)
    _workout(profile_id)
    _workout(profile_id)
    rewards.set_rate(profile_id, 2)
    _workout(profile_id)
    assert rewards.status(profile_id)["balance"] == 12
    rewards.set_rate(profile_id, None)        # ausschalten behaelt das Verdiente
    assert rewards.status(profile_id)["balance"] == 12


def test_ziel_zeigt_fehlende_trainings(profile_id):
    rewards.set_rate(profile_id, 5)
    _workout(profile_id)
    s = _item(profile_id, price=22)
    goal = s["goal"]
    assert goal["missing"] == 17 and goal["workouts_left"] == 4 and goal["affordable"] is False


def test_kaufen_nur_mit_genug_im_topf_und_rueckgaengig(profile_id):
    rewards.set_rate(profile_id, 10)
    item_id = _item(profile_id, price=20)["goal"]["id"]
    _workout(profile_id)
    with pytest.raises(HTTPException) as e:
        routes.buy_item(item_id, profile_id)
    assert e.value.status_code == 400 and "10,00 €" in e.value.detail
    _workout(profile_id)
    s = routes.buy_item(item_id, profile_id)
    assert s["balance"] == 0 and s["goal"] is None and s["bought"][0]["id"] == item_id
    s = routes.unbuy_item(item_id, profile_id)
    assert s["balance"] == 20 and s["goal"]["affordable"] is True


def test_fremdes_profil_darf_nicht_kaufen(profile_id):
    item_id = _item(profile_id)["goal"]["id"]
    with db.connect() as c:
        other = c.execute("INSERT INTO profiles (name, created_at) VALUES (?, ?)",
                          (f"Test-{os.urandom(4).hex()}", db.now())).lastrowid
    with pytest.raises(HTTPException) as e:
        routes.buy_item(item_id, other)
    assert e.value.status_code == 403


@pytest.mark.parametrize("link", ["javascript:alert(1)", "data:text/html,x", "www.zara.com"])
def test_nur_weblinks(profile_id, link):
    with pytest.raises(HTTPException):
        _item(profile_id, link=link)


def test_foto_nur_als_jpeg_data_url(profile_id):
    assert _item(profile_id, image=JPEG)["goal"]["image"] == JPEG
    with pytest.raises(HTTPException):
        _item(profile_id, image="data:image/svg+xml;base64,PHN2Zz4=")
    with pytest.raises(HTTPException):
        _item(profile_id, image="data:image/jpeg;base64,***")


def test_reihenfolge_bestimmt_das_ziel(profile_id):
    _item(profile_id, name="Jeans")
    s = _item(profile_id, name="Kleid")
    kleid = next(i for i in s["open"] if i["name"] == "Kleid")
    s = routes.update_item(kleid["id"], routes.ItemIn(position=0), profile_id)
    jeans = next(i for i in s["open"] if i["name"] == "Jeans")
    s = routes.update_item(jeans["id"], routes.ItemIn(position=1), profile_id)
    assert s["goal"]["name"] == "Kleid"


def test_heute_karte_ohne_foto(profile_id):
    """Das Base64-Foto reist nicht mit jeder Heute-Antwort; das Sheet (status) hat es weiterhin."""
    rewards.set_rate(profile_id, 5.0)
    _item(profile_id, image=JPEG)
    card = rewards.card(profile_id)
    assert card["goal"]["name"] == "Jeans"
    assert "image" not in card["goal"]
    assert rewards.status(profile_id)["goal"]["image"] == JPEG


def _alte_karte(profile_id):
    """Fruehere Umsetzung: volle Liste samt Fotos laden, Foto danach wegwerfen."""
    full = rewards.status(profile_id)
    goal = {k: v for k, v in full["goal"].items() if k != "image"} if full["goal"] else None
    return {k: full[k] for k in ("rate", "balance", "earned_today")} | {"goal": goal, "count": len(full["open"])}


def test_heute_karte_gleich_wie_vorher(profile_id):
    rewards.set_rate(profile_id, 5.0)
    assert rewards.card(profile_id) == _alte_karte(profile_id)           # leere Wunschliste: Ziel None
    _workout(profile_id)
    _item(profile_id, name="Jeans", price=3.0, image=JPEG, link="https://example.org/jeans")
    _item(profile_id, name="Kleid", price=80.0, image=JPEG)
    assert rewards.card(profile_id) == _alte_karte(profile_id)
    jeans = next(i for i in rewards.status(profile_id)["open"] if i["name"] == "Jeans")
    routes.buy_item(jeans["id"], profile_id)                              # gekauft: faellt aus dem Ziel
    assert rewards.card(profile_id) == _alte_karte(profile_id)


def test_heute_karte_liest_keine_fotos_und_profil_nur_einmal(profile_id, monkeypatch):
    """Vorher las jede Heute-Antwort alle Fotos der Wunschliste (auch gekaufte) aus der DB
    und das Profil doppelt. Jetzt: keine Foto-Spalte, ein Profil-Lesen."""
    import sqlite3
    rewards.set_rate(profile_id, 5.0)
    gross = "data:image/jpeg;base64," + "A" * (routes.MAX_IMAGE - 100)   # so gross, wie ein Foto sein darf
    for n in range(4):
        _item(profile_id, name=f"Teil {n}", price=50.0 + n, image=gross)

    abfragen, gelesen = [], {"bytes": 0}
    echt_connect, echt_rows = sqlite3.connect, db.rows

    def connect(*a, **kw):
        conn = echt_connect(*a, **kw)
        conn.set_trace_callback(abfragen.append)
        return conn

    def rows(sql, params=()):
        out = echt_rows(sql, params)
        gelesen["bytes"] += sum(len(str(v)) for r in out for v in r.values())
        return out

    monkeypatch.setattr(db.sqlite3, "connect", connect)
    monkeypatch.setattr(db, "rows", rows)
    card = rewards.card(profile_id)
    assert card["goal"]["name"] == "Teil 0" and "image" not in card["goal"]
    wunsch = [q for q in abfragen if "FROM wishlist WHERE profile_id=" in q and "ORDER BY" in q]
    assert wunsch and all("SELECT *" not in q and "image" not in q for q in wunsch)
    assert sum(q.lstrip().startswith("SELECT * FROM profiles") for q in abfragen) == 1   # vorher 2
    assert gelesen["bytes"] < 10_000                                  # vorher 4 Fotos, zusammen > 4 × MAX_IMAGE
