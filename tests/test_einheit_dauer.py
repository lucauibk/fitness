"""Vergessen zu beenden (static/js/dauer.js): liegt der letzte abgehakte Satz lange zurueck,
schlaegt "Einheit beenden" den letzten Satz (plus ein paar Minuten) als Ende vor. Laeuft unter
Node; ohne Node wird der Test uebersprungen."""
import json
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")

RUN = """
import * as d from "./dauer.js";
const [kind, ...args] = JSON.parse(process.argv[2]);
console.log(JSON.stringify(d[kind](...args) ?? null));
"""

START = "2026-12-09T16:00:00.000Z"


def MS(iso):
    """ISO-Zeit -> Millisekunden wie Date.getTime()."""
    return int(datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp() * 1000)


def draft(*done_at, extra_open=True):
    """Entwurf mit abgehakten Saetzen zu den angegebenen Zeiten (None = abgehakt ohne Zeit,
    wie bei Entwuerfen aus aelteren App-Fassungen)."""
    sets = [{"done": True, "reps": 8, **({"done_at": t} if t else {})} for t in done_at]
    if extra_open:
        sets.append({"done": False, "reps": 8, "done_at": "2026-12-09T23:00:00.000Z"})  # offen zaehlt nicht
    return {"started_at": START, "exercises": [{"sets": sets[:2]}, {"sets": sets[2:]}]}


@pytest.fixture
def call(tmp_path):
    shutil.copy(ROOT / "static" / "js" / "dauer.js", tmp_path / "dauer.js")
    (tmp_path / "run.mjs").write_text(RUN)

    def run(fn, *args):
        res = subprocess.run([NODE, str(tmp_path / "run.mjs"), json.dumps([fn, *args])],
                             capture_output=True, text=True, cwd=tmp_path, timeout=30)
        assert res.returncode == 0, res.stderr
        return json.loads(res.stdout)
    return run


pytestmark = pytest.mark.skipif(not NODE, reason="Node nicht installiert")


def test_dauer_text_wie_die_uhr_im_kopf(call):
    assert call("durationText", 0) == "0 min"
    assert call("durationText", 42.9) == "42 min"
    assert call("durationText", 65) == "1 h 05 min"
    assert call("durationText", -3) == "0 min"


def test_letzter_haken_ueber_alle_uebungen(call):
    d = draft("2026-12-09T16:10:00.000Z", "2026-12-09T17:05:00.000Z", "2026-12-09T16:40:00.000Z")
    assert call("lastDoneAt", d) == MS("2026-12-09T17:05:00.000Z")
    assert call("lastDoneAt", draft(None, None)) is None          # alter Entwurf ohne Zeiten
    assert call("lastDoneAt", None) is None


def test_kurz_nach_dem_letzten_satz_keine_rueckfrage(call):
    d = draft("2026-12-09T16:50:00.000Z", "2026-12-09T17:00:00.000Z")
    # 44 Minuten nach dem letzten Haken: noch normal (lange Pause, Dehnen, Duschen)
    assert call("staleEnd", d, MS("2026-12-09T17:44:00.000Z")) is None


def test_vergessen_zu_beenden_schlaegt_letzten_satz_vor(call):
    d = draft("2026-12-09T16:50:00.000Z", "2026-12-09T17:00:00.000Z")
    out = call("staleEnd", d, MS("2026-12-09T20:30:00.000Z"))
    assert out == {"end": "2026-12-09T17:03:00.000Z", "minutes": 63,
                   "lastSet": MS("2026-12-09T17:00:00.000Z")}


def test_ohne_zeitstempel_oder_start_keine_rueckfrage(call):
    assert call("staleEnd", draft(None, None), MS("2026-12-10T08:00:00.000Z")) is None
    no_start = {**draft("2026-12-09T17:00:00.000Z"), "started_at": None}
    assert call("staleEnd", no_start, MS("2026-12-10T08:00:00.000Z")) is None


def test_training_merkt_zeit_beim_abhaken_und_sendet_sie_nicht():
    """done_at bleibt auf dem Geraet: der Satz an den Pi traegt nur die bekannten Felder."""
    src = (ROOT / "static" / "js" / "training.js").read_text()
    assert "s.done_at = s.done ? new Date().toISOString() : null" in src
    payload = re.search(r"\.map\(\(s\) => \(\{ exercise_id: ex\.exercise_id,(.*?)\}\)\)\);", src, re.S)
    assert payload and "done_at" not in payload.group(1)
    assert "finished_at: finishedAt" in src
