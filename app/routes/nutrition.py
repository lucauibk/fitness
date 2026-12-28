"""Ernaehrung: Tagesbilanz, Ziele, Lebensmittel-Suche, Eintraege."""
import base64
import binascii
import json
import re
import sqlite3
from datetime import datetime, timezone
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from .. import claude_cli, db, fasting, fasting_advice, food_ai, food_catalog, nutrition, portions, recipes
from ..common import FIELD_NAMES, _found, current_profile, insert_once, owned
from ..stats import today
from .daily import _day

router = APIRouter(prefix="/api")
FIELD_NAMES.update({"grams": "Menge", "meal": "Mahlzeit", "food_id": "Lebensmittel",
                    "protein": "Eiweiß", "carbs": "Kohlenhydrate", "fat": "Fett",
                    "barcode": "Barcode", "brand": "Marke", "serving_g": "Portion",
                    "activity_level": "Aktivität", "kcal_goal": "Kalorienziel", "ml": "Menge",
                    "water_goal_ml": "Trinkziel", "started_at": "Startzeit",
                    "ended_at": "Endzeit", "fasting_kind": "Fastenart",
                    "fasting_hours": "Fastenstunden"})
Meal = Literal["fruehstueck", "mittag", "abend", "snack"]
Nutrient = Field(None, ge=0, le=100, allow_inf_nan=False)


def _profile(profile_id):
    return db.get_row("profiles", profile_id)


@router.get("/nutrition/goals")
def get_goals(profile_id: int = Depends(current_profile)):
    profile = _profile(profile_id)
    out = nutrition.goals(profile)
    out["water"] = nutrition.water_goals(profile)
    return out


@router.get("/nutrition/goals/preview")
def preview_goals(profile_id: int = Depends(current_profile),
                  goal: Optional[Literal["aufbau", "kraft", "abnehmen", "fitness"]] = None,
                  activity_level: Optional[Literal["niedrig", "mittel", "hoch"]] = None,
                  pace: Optional[Literal[nutrition.PACES]] = None):  # type: ignore[valid-type]
    """Ziele mit probeweise geaenderten Angaben, ohne zu speichern (Ernaehrungsziel-Assistent)."""
    return nutrition.preview(_profile(profile_id), goal, activity_level, pace)


@router.get("/nutrition/day")
def get_day(profile_id: int = Depends(current_profile), date: Optional[str] = None):
    profile = _profile(profile_id)
    day = _day(date)
    out = nutrition.day(profile_id, day)
    out["goals"] = nutrition.goals(profile, day)
    # "Einheit erledigt" nur fuer heute: an einem vergangenen Tag hilft "jetzt essen" nicht mehr
    trained = day == today().isoformat() and nutrition.trained_on(profile_id, day)
    out["feedback"] = nutrition.day_feedback(out["goals"], out["totals"], out["burned_kcal"], trained)
    out["water_goal"] = nutrition.water_goals(profile)["goal"]
    return out


@router.get("/nutrition/week")
def get_week(profile_id: int = Depends(current_profile), date: Optional[str] = None):
    """Wochenbilanz: die sieben Tage bis zum gewaehlten Tag."""
    return nutrition.week(_profile(profile_id), _day(date))


# ---------------------------------------------------------------- Wasser
class WaterIn(BaseModel):
    profile_id: int
    ml: int = Field(..., ge=-2000, le=2000)
    date: Optional[str] = None
    client_id: Optional[str] = Field(None, max_length=60)


@router.post("/water-log")
def add_water(body: WaterIn):
    profile_id = current_profile(body.profile_id)
    day = _day(body.date)
    ml = body.ml
    if ml < 0:      # Minus nur bis zur Tagessumme – sonst frisst es den naechsten Eintrag
        if body.client_id:
            have = db.one("SELECT id FROM water_log WHERE client_id=?", (body.client_id,))
            if have:    # Nachsenden aus dem Ausgang: vorhandenen Eintrag zurueckgeben, nichts neu rechnen
                return {"entry": db.get_row("water_log", have["id"]), "created": False}
        ml = max(ml, -nutrition.water_total(profile_id, day))
    row, created = insert_once("water_log", {
        "profile_id": profile_id, "date": day, "ml": ml,
        "client_id": body.client_id})
    return {"entry": row, "created": created}


# --------------------------------------------------------------- Fasten
class FastStart(BaseModel):
    profile_id: int
    client_id: str = Field(..., min_length=1, max_length=60)
    started_at: Optional[str] = Field(None, max_length=40)


class FastStop(BaseModel):
    profile_id: int
    client_id: str = Field(..., min_length=1, max_length=60)   # client_id des Starts
    ended_at: Optional[str] = Field(None, max_length=40)


class FastPatch(BaseModel):
    started_at: Optional[str] = Field(None, max_length=40)
    ended_at: Optional[str] = Field(None, max_length=40)


def _ts(value, what):
    """Zeitstempel aus dem Client pruefen: lesbar und nicht in der Zukunft (falsche Geraeteuhr)."""
    try:
        dt = fasting.parse_ts(value)
    except (ValueError, TypeError):
        raise HTTPException(400, f"{what}: ungültige Zeit.") from None
    if dt > datetime.now(timezone.utc) + fasting.CLOCK_SKEW:
        raise HTTPException(400, f"{what} liegt in der Zukunft.")
    return dt


def _check_span(start, end):
    if end <= start:
        raise HTTPException(400, "Das Ende muss nach dem Start liegen.")
    if end - start > fasting.MAX_PAST:
        raise HTTPException(400, "Ein Fasten dauert höchstens 72 Stunden.")


@router.get("/fasting")
def get_fasting(profile_id: int = Depends(current_profile)):
    return fasting.overview(profile_id, _profile(profile_id))


@router.get("/fasting/recommendation")
def fasting_recommendation(profile_id: int = Depends(current_profile)):
    """Regelbasierte Empfehlung (ohne KI) plus Quote, gewaehlte Fastenart und alle Protokolle."""
    rec = fasting_advice.evaluate(profile_id)
    return {**rec, "quota": fasting_advice.quota(fasting.history(profile_id)),
            "current_kind": _profile(profile_id)["fasting_kind"],
            "protocols": fasting_advice.protocols(), "disclaimer": fasting_advice.DISCLAIMER}


@router.get("/fasting/tips")
def fasting_tips(kind: Optional[str] = Query(None, max_length=20)):
    """Feste Tipps je Fastenart (offline nutzbar, ohne KI). Unbekannte Art: nur allgemeine Tipps."""
    return fasting_advice.phase_tips(kind)


@router.post("/fasting/advice")
def fasting_advice_ai(profile_id: int = Depends(current_profile)):
    """Erklaerung und Tipps zur Regelentscheidung ueber Claude Code – nur auf Knopfdruck.
    Die KI aendert die Entscheidung nicht; bei einer Sperre wird sie nicht aufgerufen."""
    rec = fasting_advice.evaluate(profile_id)
    if not rec["allowed"]:
        return fasting_advice.blocked_answer(rec)
    if not claude_cli.available():
        raise HTTPException(400, "Für Tipps braucht es Claude Code auf dem Server (claude).")
    try:
        res = fasting_advice.advise(profile_id, rec)
    except fasting_advice.Busy as e:
        raise HTTPException(429, "Die Tipps werden gerade schon erstellt – einen Moment.") from e
    if "error" in res:
        raise HTTPException(422, res["error"])
    return res


@router.post("/fasting/start")
def start_fast(body: FastStart):
    profile_id = current_profile(body.profile_id)
    # Nachsenden aus dem Ausgang: gleicher Start = vorhandene Zeile, nie eine zweite
    have = db.one("SELECT * FROM fasts WHERE client_id=?", (body.client_id,))
    if have:
        if have["profile_id"] != profile_id:
            raise HTTPException(403, "Eintrag gehört zu einem anderen Profil.")
        return {"fast": have, "created": False}
    target = fasting.target_hours(_profile(profile_id))
    if not target:
        raise HTTPException(400, "Intervallfasten ist im Profil nicht eingeschaltet.")
    blocked = fasting_advice.start_blockers(profile_id)
    if blocked:      # Selbstauskunft, Alter, BMI: serverseitig, nicht nur im Formular
        raise HTTPException(409, "Intervallfasten wird für dich nicht empfohlen: "
                            + " ".join(b["text"] for b in blocked))
    now = datetime.now(timezone.utc)
    started = _ts(body.started_at, "Startzeit") if body.started_at else now
    if now - started > fasting.MAX_PAST:
        raise HTTPException(400, "Die Startzeit liegt mehr als 72 Stunden zurück.")
    if fasting.running(profile_id):
        raise HTTPException(409, "Es läuft schon ein Fasten.")
    kind = _profile(profile_id)["fasting_kind"]
    try:
        row = db.insert_row("fasts", {
            "profile_id": profile_id, "started_at": fasting.iso(started),
            "target_hours": target, "kind": kind, "client_id": body.client_id})
    except sqlite3.IntegrityError:      # zweites Geraet war schneller (idx_fasts_running)
        raise HTTPException(409, "Es läuft schon ein Fasten.") from None
    return {"fast": row, "created": True}


@router.post("/fasting/stop")
def stop_fast(body: FastStop):
    profile_id = current_profile(body.profile_id)
    row = db.one("SELECT * FROM fasts WHERE client_id=?", (body.client_id,))
    # 404 (kein 5xx): ein Stopp ohne Start darf den Ausgang nicht blockieren
    if not row or row["profile_id"] != profile_id:
        raise HTTPException(404, "Dieses Fasten gibt es nicht.")
    if row["ended_at"]:
        return {"fast": row, "created": False}
    ended = _ts(body.ended_at, "Endzeit") if body.ended_at else datetime.now(timezone.utc)
    _check_span(fasting.parse_ts(row["started_at"]), ended)
    return {"fast": db.update_row("fasts", row["id"], {"ended_at": fasting.iso(ended)}),
            "created": True}


@router.patch("/fasting/{fast_id}")
def patch_fast(fast_id: int, body: FastPatch, profile_id: int = Depends(current_profile)):
    row = owned("fasts", fast_id, profile_id, "Dieses Fasten")
    data = body.model_dump(exclude_unset=True)
    if data.get("started_at") is None and "started_at" in data:
        raise HTTPException(400, "Die Startzeit darf nicht leer sein.")
    start = _ts(data["started_at"], "Startzeit") if "started_at" in data \
        else fasting.parse_ts(row["started_at"])
    end_raw = data["ended_at"] if "ended_at" in data else row["ended_at"]
    end = _ts(end_raw, "Endzeit") if end_raw else None
    if end:
        _check_span(start, end)
    elif datetime.now(timezone.utc) - start > fasting.MAX_PAST:
        raise HTTPException(400, "Die Startzeit liegt mehr als 72 Stunden zurück.")
    return {"fast": db.update_row("fasts", fast_id, {
        "started_at": fasting.iso(start), "ended_at": fasting.iso(end) if end else None})}


@router.delete("/fasting/{fast_id}")
def delete_fast(fast_id: int, profile_id: int = Depends(current_profile)):
    owned("fasts", fast_id, profile_id, "Dieses Fasten")
    db.delete_row("fasts", fast_id)
    return {"ok": True}


# ---------------------------------------------------------- Lebensmittel
def _local(q, profile_id):
    """Eigene und schon verwendete Lebensmittel, sortiert nach Relevanz und Haeufigkeit.
    Gefiltert wird in Python statt per LIKE, weil SQLite Umlaute und Gross/klein nur fuer
    ASCII vergleicht – die Tabelle bleibt auf dem Pi klein genug dafuer."""
    vs = food_catalog.variants(q)
    # Erst nur id + Suchform (7.000+ Zeilen), dann die Treffer vollstaendig – auf dem Pi
    # spart das den Grossteil der Zeit gegenueber SELECT * fuer alles.
    ids = [r["id"] for r in db.rows("SELECT id, search, name, brand FROM foods")
           if food_catalog.matches(r["search"] or food_catalog.search_text(r), q, vs)]
    found = list(db.rows_by_ids("foods", ids).values())
    uses = {r["food_id"]: r["n"] for r in db.rows(
        "SELECT food_id, COUNT(*) AS n FROM food_log WHERE profile_id=? GROUP BY food_id",
        (profile_id,))}
    last = {r["food_id"]: r["grams"] for r in db.rows(
        "SELECT food_id, grams FROM food_log WHERE id IN"
        " (SELECT MAX(id) FROM food_log WHERE profile_id=? GROUP BY food_id)", (profile_id,))}
    favs = _favorite_ids(profile_id)
    for f in found:
        f["uses"] = uses.get(f["id"], 0)
        f["last_grams"] = last.get(f["id"])
        f["favorite"] = f["id"] in favs
    # Favoriten zaehlen wie oft Gegessenes: weiter nach oben
    boost = {fid: uses.get(fid, 0) + (5 if fid in favs else 0) for fid in {f["id"] for f in found}}
    return portions.with_units(nutrition.rank(found, q, boost)[:25])


def _favorite_ids(profile_id):
    return {r["food_id"] for r in db.rows("SELECT food_id FROM food_favorites WHERE profile_id=?", (profile_id,))}


@router.get("/foods/favorites")
def favorites(profile_id: int = Depends(current_profile)):
    """Mit Stern markierte Lebensmittel – mit der zuletzt gegessenen Menge."""
    return portions.with_units([{**r, "favorite": True} for r in db.rows(
        "SELECT f.*, (SELECT grams FROM food_log x WHERE x.food_id=f.id AND x.profile_id=? AND x.grams > 0"
        " ORDER BY x.id DESC LIMIT 1) AS last_grams FROM food_favorites v JOIN foods f ON f.id = v.food_id"
        " WHERE v.profile_id=? ORDER BY v.created_at DESC", (profile_id, profile_id))])


@router.put("/foods/{food_id}/favorite")
def add_favorite(food_id: int, profile_id: int = Depends(current_profile)):
    _found(db.get_row("foods", food_id))
    with db.connect() as c:
        c.execute("INSERT OR IGNORE INTO food_favorites (profile_id, food_id, created_at) VALUES (?,?,?)",
                  (profile_id, food_id, db.now()))
    return {"favorite": True}


@router.delete("/foods/{food_id}/favorite")
def remove_favorite(food_id: int, profile_id: int = Depends(current_profile)):
    with db.connect() as c:
        c.execute("DELETE FROM food_favorites WHERE profile_id=? AND food_id=?", (profile_id, food_id))
    return {"favorite": False}


@router.get("/foods/search/local")
def search_local(q: str = Query(..., min_length=2, max_length=80),
                 profile_id: int = Depends(current_profile)):
    return {"local": _local(q.strip(), profile_id)}


@router.get("/foods/search")
def search(q: str = Query(..., min_length=2, max_length=80)):
    """Nur Open Food Facts – die gespeicherten Lebensmittel liefert /foods/search/local."""
    q = q.strip()
    online, error = [], None
    try:
        known = {r["barcode"] for r in db.rows("SELECT barcode FROM foods WHERE barcode IS NOT NULL")}
        online = [f for f in nutrition.search_off(q) if f.get("barcode") not in known]
    except nutrition.FoodError as e:
        error = str(e)
    return {"online": online, "error": error}


@router.get("/foods/barcode/{code}")
def barcode(code: str):
    if not re.fullmatch(r"\d{6,14}", code):
        raise HTTPException(400, "Barcode: ungültige Eingabe.")
    have = db.one("SELECT * FROM foods WHERE barcode=?", (code,))
    if have:
        return {"food": portions.with_units([have])[0]}
    try:
        food = nutrition.product_off(code)
    except nutrition.FoodError as e:
        raise HTTPException(503, str(e)) from e
    if not food:
        raise HTTPException(404, "Produkt nicht gefunden – du kannst es als eigenes Lebensmittel anlegen.")
    return {"food": portions.with_units([nutrition.remember(food)])[0]}


@router.get("/foods/portion/{code}")
def portion(code: str):
    """Portion eines Suchtreffers nachladen, wenn er angetippt wird."""
    if not re.fullmatch(r"\d{6,14}", code):
        raise HTTPException(400, "Barcode: ungültige Eingabe.")
    try:
        found = nutrition.portion_off(code)
    except nutrition.FoodError as e:
        raise HTTPException(503, str(e)) from e
    # Frueher uebernommene Produkte hatten nie eine Portion – bei der Gelegenheit ergaenzen.
    # Selbst angelegte Lebensmittel bleiben, wie sie eingetragen wurden.
    with db.connect() as c:
        c.execute("UPDATE foods SET serving_g=COALESCE(serving_g, ?),"
                  " serving_label=COALESCE(serving_label, ?), pack_g=COALESCE(pack_g, ?)"
                  " WHERE barcode=? AND source='off'",
                  (found["serving_g"], found["serving_label"], found["pack_g"], code))
    return found


@router.get("/foods/recent")
def recent(profile_id: int = Depends(current_profile)):
    """Zuletzt und oft gegessene Lebensmittel – auch offline aus dem Vorrat nutzbar."""
    return portions.with_units(db.rows(
        "SELECT f.*, COUNT(l.id) AS uses, MAX(l.date) AS last_date,"
        " (SELECT grams FROM food_log x WHERE x.food_id=f.id AND x.profile_id=? ORDER BY x.id DESC LIMIT 1) AS last_grams"
        " FROM food_log l JOIN foods f ON f.id = l.food_id"
        " WHERE l.profile_id=? GROUP BY f.id ORDER BY MAX(l.id) DESC LIMIT 30",
        (profile_id, profile_id)))


class FoodIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    brand: Optional[str] = Field(None, max_length=60)
    barcode: Optional[str] = Field(None, pattern=r"^\d{6,14}$")
    kcal: float = Field(..., ge=0, le=950, allow_inf_nan=False)
    protein: Optional[float] = Nutrient
    carbs: Optional[float] = Nutrient
    fat: Optional[float] = Nutrient
    fiber: Optional[float] = Nutrient
    sugar: Optional[float] = Nutrient
    sat_fat: Optional[float] = Nutrient
    salt: Optional[float] = Nutrient
    serving_g: Optional[float] = Field(None, gt=0, le=2000, allow_inf_nan=False)
    serving_label: Optional[str] = Field(None, max_length=60)
    pack_g: Optional[float] = Field(None, gt=0, le=5000, allow_inf_nan=False)
    # Online gefundenes Produkt uebernehmen statt eigenes anlegen
    source: Literal["eigen", "off"] = "eigen"


@router.post("/foods")
def add_food(body: FoodIn):
    data = body.model_dump()
    data["name"] = data["name"].strip()
    data["serving_label"] = (data["serving_label"] or "").strip() or None
    return nutrition.remember(data)


def _own_food(food_id, sources=("eigen",)):
    """Nur selbst angelegte Lebensmittel sind aenderbar – Open-Food-Facts-Produkte gehoeren
    der Datenbank dort, und beide Profile teilen sich den Vorrat."""
    food = _found(db.get_row("foods", food_id))
    if food.get("source") not in sources:
        raise HTTPException(403, "Nur selbst angelegte Lebensmittel lassen sich ändern.")
    return food


@router.patch("/foods/{food_id}")
def patch_food(food_id: int, body: FoodIn):
    _own_food(food_id)
    data = body.model_dump(exclude={"source", "barcode"})
    data["name"] = data["name"].strip()
    data["serving_label"] = (data["serving_label"] or "").strip() or None
    data["search"] = food_catalog.search_text(data)
    # Eingetragene Mahlzeiten behalten ihre Werte (food_log friert sie ein).
    return db.update_row("foods", food_id, data)


@router.delete("/foods/{food_id}")
def delete_food(food_id: int):
    _own_food(food_id, ("eigen", "rezept"))
    with db.connect() as c:
        # Alte Eintraege bleiben mit Name und Werten erhalten, nur der Verweis faellt weg.
        c.execute("UPDATE food_log SET food_id=NULL WHERE food_id=?", (food_id,))
        c.execute("DELETE FROM food_favorites WHERE food_id=?", (food_id,))
    db.delete_row("foods", food_id)
    return {"deleted": food_id}


# ------------------------------------------------------------ KI-Erkennung
AI_IMAGE_PREFIX = re.compile(r"^data:(image/(?:jpeg|png|webp));base64,")
MAX_AI_IMAGE = 3_000_000


class AiIn(BaseModel):
    text: Optional[str] = Field(None, max_length=500)
    image: Optional[str] = Field(None, max_length=MAX_AI_IMAGE)


@router.post("/nutrition/ai")
def recognize(body: AiIn, profile_id: int = Depends(current_profile)):
    """Mahlzeit aus Text oder Foto erkennen (claude -p, Claude-Abo). Liefert nur Vorschlaege –
    eingetragen wird erst nach der Bestaetigung in der App."""
    if not (body.text or "").strip() and not body.image:
        raise HTTPException(400, "Bitte beschreiben oder ein Foto wählen.")
    image = None
    if body.image:
        m = AI_IMAGE_PREFIX.match(body.image)
        data = body.image[m.end():] if m else ""
        try:
            if not m or len(base64.b64decode(data, validate=True)) < 1000:
                raise ValueError
        except (binascii.Error, ValueError) as e:
            raise HTTPException(400, "Foto: ungültiges Bild.") from e
        image = (m.group(1), data)
    try:
        return food_ai.recognize(profile_id, body.text, image, _local)
    except food_ai.Busy as e:
        raise HTTPException(429, "Es wird gerade schon eine Mahlzeit erkannt – einen Moment.") from e
    except (RuntimeError, ValueError) as e:
        low = str(e).lower()
        msg = ("Das Claude-Abo hat gerade sein Nutzungslimit erreicht." if "limit" in low or "usage" in low
               else "Die Erkennung hat nicht geklappt – bitte nochmal oder genauer beschreiben.")
        raise HTTPException(502, msg) from e


# ------------------------------------------------------------ Rezepte
class RecipeItem(BaseModel):
    food_id: int
    grams: float = Field(..., gt=0, le=5000, allow_inf_nan=False)


class RecipeIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    portions: int = Field(..., ge=1, le=50)
    cooked_g: Optional[float] = Field(None, gt=0, le=20000, allow_inf_nan=False)
    items: list[RecipeItem] = Field(..., min_length=1, max_length=40)


def _recipe_call(fn, *args, **kw):
    try:
        return fn(*args, **kw)
    except recipes.RecipeError as e:
        raise HTTPException(400, str(e)) from e


@router.post("/recipes")
def add_recipe(body: RecipeIn):
    return _recipe_call(recipes.save, body.name, [i.model_dump() for i in body.items], body.portions, body.cooked_g)


@router.get("/recipes/{recipe_id}")
def get_recipe(recipe_id: int):
    return recipes.out(_own_food(recipe_id, ("rezept",)))


@router.put("/recipes/{recipe_id}")
def update_recipe(recipe_id: int, body: RecipeIn):
    _own_food(recipe_id, ("rezept",))
    return _recipe_call(recipes.save, body.name, [i.model_dump() for i in body.items], body.portions,
                        body.cooked_g, recipe_id)


# ------------------------------------------------------------ Eintraege
Macro = Field(None, ge=0, le=500, allow_inf_nan=False)
QUICK_NAME = "Schnelleintrag"


class LogIn(BaseModel):
    """Lebensmittel mit Menge – oder ein Schnelleintrag ohne Lebensmittel: nur kcal (und
    optional Makros), z. B. fuers Restaurant. Beides ueber denselben Weg, damit der Ausgang
    (offline) beide gleich behandelt."""
    profile_id: int
    food_id: Optional[int] = None
    grams: Optional[float] = Field(None, gt=0, le=5000, allow_inf_nan=False)
    name: Optional[str] = Field(None, max_length=80)
    kcal: Optional[float] = Field(None, gt=0, le=5000, allow_inf_nan=False)
    protein: Optional[float] = Macro
    carbs: Optional[float] = Macro
    fat: Optional[float] = Macro
    meal: Meal
    date: Optional[str] = None
    client_id: Optional[str] = Field(None, max_length=60)


class LogPatch(BaseModel):
    grams: Optional[float] = Field(None, gt=0, le=5000, allow_inf_nan=False)
    meal: Optional[Meal] = None
    # nur fuer Schnelleintraege
    name: Optional[str] = Field(None, max_length=80)
    kcal: Optional[float] = Field(None, gt=0, le=5000, allow_inf_nan=False)
    protein: Optional[float] = Macro
    carbs: Optional[float] = Macro
    fat: Optional[float] = Macro


def _quick(entry):
    return entry["food_id"] is None and not entry["grams"]


@router.post("/food-log")
def add_log(body: LogIn):
    profile_id = current_profile(body.profile_id)
    base = {"profile_id": profile_id, "date": _day(body.date), "meal": body.meal,
            "client_id": body.client_id}
    if body.food_id is None:
        if not body.kcal:
            raise HTTPException(400, "Bitte Kalorien eintragen.")
        row, created = insert_once("food_log", {
            **base, "food_id": None, "grams": 0, "name": (body.name or "").strip() or QUICK_NAME,
            "kcal": round(body.kcal), "protein": body.protein, "carbs": body.carbs, "fat": body.fat})
        return {"entry": row, "created": created}
    food = db.get_row("foods", body.food_id)
    if not food:
        raise HTTPException(400, "Dieses Lebensmittel gibt es nicht (mehr).")
    if not body.grams:
        raise HTTPException(400, "Bitte eine Menge eintragen.")
    row, created = insert_once("food_log", {
        **base, "food_id": food["id"], "name": food["name"], "grams": body.grams,
        **nutrition.portion(food, body.grams)})
    return {"entry": row, "created": created}


@router.patch("/food-log/{entry_id}")
def patch_log(entry_id: int, body: LogPatch, profile_id: int = Depends(current_profile)):
    entry = owned("food_log", entry_id, profile_id, "Dieser Eintrag")
    data = body.model_dump(exclude_unset=True)
    quick_fields = {"name", "kcal", "protein", "carbs", "fat"} & set(data)
    if _quick(entry):
        if data.pop("grams", None):
            raise HTTPException(400, "Ein Schnelleintrag hat keine Grammzahl.")
        if "name" in data:
            data["name"] = (data["name"] or "").strip() or QUICK_NAME
        if "kcal" in data and data["kcal"] is not None:
            data["kcal"] = round(data["kcal"])
    elif quick_fields:
        raise HTTPException(400, "Kalorien lassen sich nur bei Schnelleinträgen direkt ändern.")
    if data.get("grams"):
        food = db.get_row("foods", entry["food_id"]) if entry["food_id"] else None
        if food:
            data.update(nutrition.portion(food, data["grams"]))
        else:   # Lebensmittel geloescht: anteilig aus dem alten Eintrag rechnen
            f = data["grams"] / entry["grams"]
            data.update({k: None if entry[k] is None else round(entry[k] * f, 2 if k == "salt" else 1)
                         for k in nutrition.NUTRIENTS})
    # Makros eines Schnelleintrags duerfen geleert werden (None), alles andere nicht
    data = {k: v for k, v in data.items() if v is not None or (_quick(entry) and k in ("protein", "carbs", "fat"))}
    with db.connect() as c:
        if data:
            c.execute(f"UPDATE food_log SET {', '.join(f'{k}=?' for k in data)} WHERE id=?",
                      [*data.values(), entry_id])
    return _found(db.get_row("food_log", entry_id))


@router.delete("/food-log/{entry_id}")
def delete_log(entry_id: int, profile_id: int = Depends(current_profile)):
    owned("food_log", entry_id, profile_id, "Dieser Eintrag")
    db.delete_row("food_log", entry_id)
    return {"ok": True}


# ------------------------------------------------- Gespeicherte Mahlzeiten
class MealItem(BaseModel):
    food_id: int
    grams: float = Field(..., gt=0, le=5000, allow_inf_nan=False)


class SavedMealIn(BaseModel):
    profile_id: int
    name: str = Field(..., min_length=1, max_length=60)
    items: list[MealItem] = Field(..., min_length=1, max_length=40)


def _saved_out(row, foods=None):
    """foods: {id: Lebensmittel} schon geladen (Liste aller Mahlzeiten), sonst hier in einer Abfrage."""
    raw = json.loads(row["items"])
    if foods is None:
        foods = db.rows_by_ids("foods", [it["food_id"] for it in raw])
    items = []
    for it in raw:
        food = foods.get(it["food_id"])
        if food:   # geloeschte Lebensmittel fallen still heraus
            items.append({**it, "name": food["name"], **nutrition.portion(food, it["grams"])})
    return {"id": row["id"], "name": row["name"], "items": items,
            "kcal": round(sum(i["kcal"] or 0 for i in items))}


@router.get("/meals")
def list_meals(profile_id: int = Depends(current_profile)):
    rows = db.rows("SELECT * FROM saved_meals WHERE profile_id=? ORDER BY name COLLATE NOCASE", (profile_id,))
    # Alle Zutaten aller Mahlzeiten auf einmal statt einer Abfrage je Zutat
    foods = db.rows_by_ids("foods", [it["food_id"] for r in rows for it in json.loads(r["items"])])
    return [m for m in (_saved_out(r, foods) for r in rows) if m["items"]]


@router.get("/meals/recent")
def recent_meals(profile_id: int = Depends(current_profile)):
    """Zuletzt gegessene Mahlzeiten vor heute – ohne Datums-Parameter, damit die Antwort wie
    /foods/recent vorab fuer offline geladen werden kann (static/js/main.js)."""
    return nutrition.recent_meals(profile_id, today().isoformat())


@router.post("/meals")
def save_meal(body: SavedMealIn):
    profile_id = current_profile(body.profile_id)
    known = db.rows_by_ids("foods", [it.food_id for it in body.items])
    if any(it.food_id not in known for it in body.items):
        raise HTTPException(400, "Ein Lebensmittel gibt es nicht (mehr).")
    row = db.insert_row("saved_meals", {"profile_id": profile_id, "name": body.name.strip(),
                                        "items": json.dumps([i.model_dump() for i in body.items])})
    return _saved_out(row)


@router.delete("/meals/{meal_id}")
def delete_meal(meal_id: int, profile_id: int = Depends(current_profile)):
    owned("saved_meals", meal_id, profile_id, "Diese Mahlzeit")
    db.delete_row("saved_meals", meal_id)
    return {"ok": True}
