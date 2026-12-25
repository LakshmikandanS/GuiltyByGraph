"""The Solo Case: one student, one side, every witness against it. No clock. It can be left and taken up again for seven days."""

from __future__ import annotations

import asyncio
from collections import defaultdict
from typing import Any

from chanakya import db, players
from chanakya.cases import library
from chanakya.engine import conduct
from chanakya.play import common, progress, results
from chanakya.play.modes import SOLO_S

db.register(
    """
    CREATE TABLE IF NOT EXISTS solos (
        id TEXT PRIMARY KEY, player_id TEXT NOT NULL, solo_id TEXT NOT NULL, status TEXT NOT NULL, data TEXT NOT NULL, created_at REAL NOT NULL
    );
    CREATE INDEX IF NOT EXISTS solos_player ON solos (player_id);
    """
)
_locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
Solo = dict[str, Any]


def _used(run: Solo) -> int:
    return sum(len(s["turns"]) for s in run["data"]["seats"])


def get(run_id: str, player_id: str) -> Solo:
    row = db.one("SELECT * FROM solos WHERE id = ? AND player_id = ?", run_id, player_id)
    if row is None:
        raise players.error(404, "no_run", "This session is not here.")
    run = row | {"data": db.loads(row["data"])}
    if run["status"] == "open" and db.now() > run["created_at"] + SOLO_S:
        _finish(run, complete=False)
    return run


def _save(run: Solo) -> None:
    db.run("UPDATE solos SET status = ?, data = ? WHERE id = ?", run["status"], db.dumps(run["data"]), run["id"])


def start(player_id: str, solo_id: str) -> Solo:
    case = next((s for s in library.solos() if s.id == solo_id), None)
    if case is None:
        raise players.error(404, "no_case", "This case is not listed.")
    with db.tx():  # two taps at once must find the same run
        old = db.one("SELECT id FROM solos WHERE player_id = ? AND solo_id = ? AND status = 'open'", player_id, solo_id)
        if old:
            run = get(old["id"], player_id)
            if run["status"] == "open":
                return run
        seats = common.draw_seats([(w.case, w.side) for w in case.witnesses], case.same)
        run_id = db.new_id("s")
        db.run("INSERT INTO solos VALUES (?,?,?,?,?,?)", run_id, player_id, solo_id, "open", db.dumps({"seats": seats}), db.now())
    common.event(run_id, "started", mode="solo", case=solo_id)
    return get(run_id, player_id)


def listed(player_id: str) -> list[dict[str, Any]]:
    """Every Solo Case, with the run that is open or the last one that ended."""
    out = []
    for case in library.solos():
        first = library.brief(case.witnesses[0].case)
        row = db.one("SELECT id FROM solos WHERE player_id = ? AND solo_id = ? ORDER BY created_at DESC, rowid DESC LIMIT 1", player_id, case.id)
        run = get(row["id"], player_id) if row else None
        out.append({
            "id": case.id, "title": case.title, "minutes": case.minutes, "questions": case.questions, "youActFor": f"You act for {first.sides[case.witnesses[0].side].acts_for}.",
            "witnesses": [library.brief(w.case).sides[w.side].witness.model_dump() for w in case.witnesses], "issues": first.issues, "status": case.status,
            "run": {"id": run["id"], "status": run["status"], "used": _used(run), "daysLeft": _days_left(run)} if run else None,
        })  # fmt: skip
    return out


def _days_left(run: Solo) -> int:
    return max(0, int((run["created_at"] + SOLO_S - db.now()) // 86400) + 1)


def view(run: Solo) -> dict[str, Any]:
    case, done = library.solo(run["solo_id"]), run["status"] == "done"
    witnesses = []
    for s in run["data"]["seats"]:
        one = {
            "brief": common.brief_view(s["case"], s["side"]) | {"title": case.title}, "mood": s["turns"][-1]["mood"] if s["turns"] else "calm",
            "turns": [common.turn_view(t) for t in s["turns"]],
        }  # fmt: skip
        witnesses.append(one if done else common.checked(one, s["case"], s["side"], s))
    return {
        "id": run["id"], "title": case.title, "status": run["status"], "questionsUsed": _used(run), "questionsMax": case.questions,
        "daysLeft": _days_left(run), "witnesses": witnesses,
    }  # fmt: skip


def _finish(run: Solo, complete: bool) -> None:
    run["status"] = "done"
    seats, case = run["data"]["seats"], library.solo(run["solo_id"])
    run["data"]["lapsed"] = not complete
    _save(run)
    common.event(run["id"], "ended", lapsed=not complete)
    if _used(run):
        progress.finished(run["player_id"], "solo", run["id"], run["solo_id"], seats, complete, 1 - _used(run) / case.questions, case.questions)
        if complete:
            players.practised(run["player_id"])


async def ask(run_id: str, player_id: str, witness: int, key: str, text: str, document: str | None) -> dict[str, Any]:
    async with _locks[run_id]:
        run = get(run_id, player_id)
        seats = run["data"]["seats"]
        old = next((t for s in seats for t in s["turns"] if t["key"] == key), None)
        if old:
            return {"turn": common.turn_view(old), "refused": None, "view": view(run)}
        if run["status"] == "done":
            raise players.error(409, "over", "This session is over.")
        if not 0 <= witness < len(seats):
            raise players.error(404, "no_witness", "This witness is not listed.")
        no = conduct.refused(text)
        if no:
            return {"turn": None, "refused": no, "view": view(run)}
        s = seats[witness]
        turn = await common.put_question(s["case"], s["side"], s, f"{run_id}.{witness}", key, text, common.document_or_none(s["case"], s["side"], document), False)
        if _used(run) >= library.solo(run["solo_id"]).questions:
            _finish(run, complete=True)
        else:
            _save(run)
        return {"turn": common.turn_view(turn), "refused": None, "view": view(run)}


async def end(run_id: str, player_id: str) -> Solo:
    async with _locks[run_id]:
        run = get(run_id, player_id)
        if run["status"] == "open":
            _finish(run, complete=True)
        return run


def report(run: Solo) -> dict[str, Any]:
    if run["status"] != "done":
        raise players.error(409, "open", "The report opens when the session is over.")
    case, seats = library.solo(run["solo_id"]), run["data"]["seats"]
    parts = [results.Part(f"{run['id']}.{i}", s["case"], s["side"], s["state"]["damaging"], s["turns"]) for i, s in enumerate(seats)]
    words = ["no detail", "one detail", "two details", "three details"]
    head = []
    for s in seats:
        n = len(s["state"]["opened"])
        head.append(f"{library.brief(s['case']).sides[s['side']].witness.name} gave up {words[n] if n < len(words) else f'{n} details'}.")
    return results.report(case.title, parts, head, []) | {"earned": progress.earned(run["player_id"], run["id"]), "opened": results.opened_list(parts)}
