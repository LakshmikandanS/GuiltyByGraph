"""Runs for one player: the first witness and the Daily Witness."""

from __future__ import annotations

import asyncio
import datetime as dt
from collections import defaultdict
from typing import Any

from chanakya import db, players
from chanakya.cases import library, vault
from chanakya.engine import conduct, draw, model
from chanakya.play import common, progress, results
from chanakya.play.modes import MODES

db.register(
    """
    CREATE TABLE IF NOT EXISTS runs (
        id TEXT PRIMARY KEY, player_id TEXT NOT NULL, mode TEXT NOT NULL, case_id TEXT NOT NULL, day TEXT NOT NULL,
        practice INTEGER NOT NULL DEFAULT 0, status TEXT NOT NULL, data TEXT NOT NULL, created_at REAL NOT NULL
    );
    CREATE UNIQUE INDEX IF NOT EXISTS one_daily ON runs (player_id, day) WHERE mode = 'daily' AND practice = 0;
    """
)
_locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
Run = dict[str, Any]


def daily_case() -> str | None:
    cases = library.for_mode("daily")
    return cases[players.today().toordinal() % len(cases)].id if cases else None


def get(run_id: str, player_id: str) -> Run:
    row = db.one("SELECT * FROM runs WHERE id = ? AND player_id = ?", run_id, player_id)
    if row is None:
        raise players.error(404, "no_run", "This session is not here.")
    return row | {"data": db.loads(row["data"])}


def _save(run: Run) -> None:
    db.run("UPDATE runs SET status = ?, data = ? WHERE id = ?", run["status"], db.dumps(run["data"]), run["id"])


def _new(player_id: str, mode: str, case_id: str, practice: bool, damaging: list[str] | None = None) -> Run:
    side = vault.side(case_id, "a")
    model.prepare(library.brief(case_id), {"a": side})
    chosen = damaging or sorted(draw.one(side))
    data = {"state": common.new_state(chosen), "turns": [], "help": [], "starters": 0}
    run_id = db.new_id("r")
    db.run("INSERT INTO runs VALUES (?,?,?,?,?,?,?,?,?)", run_id, player_id, mode, case_id, players.today().isoformat(), int(practice), "open", db.dumps(data), db.now())
    common.event(run_id, "started", mode=mode, case=case_id)
    return get(run_id, player_id)


def today_run(player_id: str) -> Run | None:
    row = db.one("SELECT id FROM runs WHERE player_id = ? AND mode = 'daily' AND practice = 0 AND day = ?", player_id, players.today().isoformat())
    return get(row["id"], player_id) if row else None


def start(player_id: str, mode: str) -> Run:
    if mode == "first":
        row = db.one("SELECT id FROM runs WHERE player_id = ? AND mode = 'first' AND status = 'open'", player_id)
        return get(row["id"], player_id) if row else _new(player_id, "first", library.for_mode("first")[0].id, False)
    case_id = daily_case()
    if case_id is None:
        raise players.error(404, "no_daily", "Nothing listed today. The court rises.")
    return today_run(player_id) or _new(player_id, "daily", case_id, False)


def retry(run: Run) -> Run:
    """The same clue again, for practice. It never replaces the first result."""
    return _new(run["player_id"], run["mode"], run["case_id"], True, run["data"]["state"]["damaging"])


def _title(run: Run) -> str:
    return "Daily Witness" if run["mode"] == "daily" else "First witness"


def _help(run: Run) -> dict[str, Any] | None:
    after = MODES[run["mode"]].help_after
    used = len(run["data"]["turns"])
    if not after or run["status"] == "done" or used < after[0]:
        return None
    kind = "half" if used >= after[1] else "clue"
    line = vault.side(run["case_id"], "a").help.get(kind)
    return {"kind": kind, "text": line.text, "documentId": line.document, "half": line.half} if line else None


def view(run: Run) -> dict[str, Any]:
    data, mode = run["data"], MODES[run["mode"]]
    done = run["status"] == "done"
    out = {
        "id": run["id"], "mode": run["mode"], "status": run["status"], "brief": common.brief_view(run["case_id"], "a"),
        "mood": data["turns"][-1]["mood"] if data["turns"] else "calm", "turns": [common.turn_view(t) for t in data["turns"]],
        "questionsUsed": len(data["turns"]), "questionsMax": mode.questions,
        "starters": vault.side(run["case_id"], "a").starters if run["mode"] == "first" and not done else [],
        "help": _help(run), "result": None, "waiting": False,
    }  # fmt: skip
    if not done:
        return common.checked(out, run["case_id"], "a", data)
    day = players.day_name(dt.date.fromisoformat(run["day"]))
    earned = None if run["practice"] else progress.earned(run["player_id"], run["id"])
    out["result"] = {"earned": earned} | results.run_result(run["case_id"], data["state"]["damaging"], data["turns"], _title(run), day, mode.questions, _helps(run))
    return out


def _helps(run: Run) -> list[str]:
    data, used = run["data"], []
    if data["starters"]:
        used.append("a ready-made question" if data["starters"] == 1 else f"{data['starters']} ready-made questions")
    used += [{"clue": "the pointer to the slip", "half": "the half-written question"}[k] for k in data["help"]]
    return used


def _finish(run: Run, complete: bool = True) -> None:
    run["status"] = "done"
    common.event(run["id"], "ended")
    players.practised(run["player_id"])
    if not run["practice"] and run["data"]["turns"]:  # "Try it now" pays nothing
        seat = {"case": run["case_id"], "side": "a", "turns": run["data"]["turns"], "state": run["data"]["state"]}
        progress.finished(run["player_id"], run["mode"], run["id"], run["case_id"], [seat], complete)


async def ask(run_id: str, player_id: str, key: str, text: str, document: str | None) -> dict[str, Any]:
    async with _locks[run_id]:
        run = get(run_id, player_id)
        data = run["data"]
        old = next((t for t in data["turns"] if t["key"] == key), None)
        if old:  # the same question sent again: the same answer, and nothing is used up
            return {"turn": common.turn_view(old), "refused": None, "view": view(run)}
        if run["status"] == "done":
            raise players.error(409, "over", "This session is over.")
        no = conduct.refused(text)
        if no:
            return {"turn": None, "refused": no, "view": view(run)}
        side = vault.side(run["case_id"], "a")
        if text.strip() in side.starters:
            data["starters"] += 1
        shown = _help(run)
        turn = await common.put_question(run["case_id"], "a", data, run_id, key, text, common.document_or_none(run["case_id"], "a", document), False)
        if shown and shown["kind"] not in data["help"]:
            data["help"].append(shown["kind"])
        if turn["kind"] == "opened" or len(data["turns"]) >= MODES[run["mode"]].questions:
            _finish(run)
        _save(run)
        return {"turn": common.turn_view(turn), "refused": None, "view": view(run)}


def end(run: Run) -> Run:
    if run["status"] == "open":
        _finish(run, complete=False)
        _save(run)
    return run


def report(run: Run) -> dict[str, Any]:
    if run["status"] != "done":
        raise players.error(409, "open", "The report opens when the session is over.")
    turns = run["data"]["turns"]
    at = next((t["n"] for t in turns if t["kind"] == "opened"), None)
    head = ["You opened it", f"with question {at}"] if at else ["It stayed closed", "this time"]
    part = results.Part(run["id"], run["case_id"], "a", run["data"]["state"]["damaging"], turns)
    return results.report(library.brief(run["case_id"]).title, [part], head, _helps(run))
