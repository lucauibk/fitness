"""Tagesskript: ein Profil mit kaputtem Kontext haelt die weiteren Profile nicht auf."""
import importlib.util
import pathlib

from app import coach, db

_spec = importlib.util.spec_from_file_location(
    "coach_daily", pathlib.Path(__file__).resolve().parent.parent / "scripts" / "coach_daily.py")
coach_daily = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(coach_daily)


def test_broken_context_does_not_stop_other_profiles(profile_id, monkeypatch):
    other = db.insert_row("profiles", {"name": "Zweites Profil", "created_at": db.now()})["id"]
    ids = [r["id"] for r in db.rows("SELECT id FROM profiles ORDER BY id")]
    broken = ids[0]
    asked = []

    def context(pid):
        if pid == broken:
            raise TypeError("kaputt")
        return {"pid": pid}

    monkeypatch.setattr(coach, "context", context)
    monkeypatch.setattr(coach, "prompt", lambda ctx: ctx)
    monkeypatch.setattr(coach, "parse", lambda raw: {"impuls": None, "message": None, "aktionen": []})
    monkeypatch.setattr(coach_daily.claude_cli, "ask_with_retry",
                        lambda prompt, *a, **k: asked.append(prompt["pid"]) or "")
    assert coach_daily.main() == 1                       # Fehler wird gezaehlt …
    assert asked == [i for i in ids if i != broken]      # … die anderen Profile laufen trotzdem
    assert other in ids
