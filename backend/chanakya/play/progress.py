"""XP and the first five badges. Counted by code at the end of a run and shown only then. Never for winning."""

from __future__ import annotations

from typing import Any

from chanakya import db, players
from chanakya.play import results
from chanakya.play.modes import MODES

db.register(
    """
    CREATE TABLE IF NOT EXISTS plays (
        ref TEXT NOT NULL, player_id TEXT NOT NULL, mode TEXT NOT NULL, case_id TEXT NOT NULL, complete INTEGER NOT NULL,
        data TEXT NOT NULL, at REAL NOT NULL, PRIMARY KEY (ref, player_id)
    );
    CREATE INDEX IF NOT EXISTS plays_player ON plays (player_id);
    CREATE TABLE IF NOT EXISTS xp (
        player_id TEXT NOT NULL, key TEXT NOT NULL, day TEXT NOT NULL, amount INTEGER NOT NULL, ref TEXT NOT NULL, label TEXT NOT NULL,
        PRIMARY KEY (player_id, key)
    );
    CREATE TABLE IF NOT EXISTS badges (player_id TEXT NOT NULL, badge TEXT NOT NULL, ref TEXT NOT NULL, at REAL NOT NULL, PRIMARY KEY (player_id, badge));
    """
)
MOST_A_DAY = 200
FINISH = {"daily": 10, "quick": 30, "solo": 90}
DETAIL = {"easy": 10, "medium": 15, "hard": 20}
SMALL = 2  # a contradiction found, or an innocent clue ruled out
LESSON, LESSON_WEAK, LESSONS_A_DAY = 20, 10, 2
CLASS = 10
BADGES = [
    ("admission", "First Admission", "Open one hidden detail.", 1),
    ("start", "Strong Start", "Ten times, let your first question to a witness meet a key.", 10),
    ("clean", "Clean Line", "Five times, open a detail with two questions in a row.", 5),
    ("one", "One at a Time", "Five runs in a row without two topics in one question.", 5),
    ("listener", "Good Listener", "Five runs in a row without asking what was already answered.", 5),
]
ANSWERED = "I have answered that."


def _keys(turn: dict[str, Any]) -> set[str]:
    return {r for r in turn["met"] if "." in r and not r.startswith("put.")}


def _facts(parts: list[dict[str, Any]]) -> dict[str, Any]:
    """What one run says about the badges."""
    turns = [t for p in parts for t in p["turns"]]
    clean = 0
    for p in parts:
        for i, t in enumerate(p["turns"]):
            if t["kind"] != "opened" or i == 0:
                continue
            clue = next(iter(_keys(t))).split(".")[0]
            helped = [j for j, x in enumerate(p["turns"][: i + 1]) if any(k.startswith(clue + ".") for k in _keys(x))]
            clean += helped == [i - 1, i]
    return {
        "opened": sum(t["kind"] == "opened" for t in turns), "starts": sum(bool(p["turns"] and _keys(p["turns"][0])) for p in parts), "clean": clean,
        "asked": len(turns), "met": sum(bool(_keys(t)) for t in turns), "several": any(t["kind"] == "which" for t in turns),
        "again": any(t["reply"].startswith(ANSWERED) for t in turns),
    }  # fmt: skip


def _in_a_row(facts: list[dict[str, Any]], fault: str) -> int:
    """The longest row. A run with fewer than four questions, or fewer than two that met a key, neither adds nor breaks."""
    best = now = 0
    for f in facts:
        if f["asked"] >= 4 and f["met"] >= 2:
            now = 0 if f[fault] else now + 1
            best = max(best, now)
    return best


def _counts(player_id: str) -> dict[str, int]:
    facts = [db.loads(r["data"]) for r in db.all("SELECT data FROM plays WHERE player_id = ? ORDER BY at, rowid", player_id)]
    return {
        "admission": sum(f["opened"] for f in facts), "start": sum(f["starts"] for f in facts), "clean": sum(f["clean"] for f in facts),
        "one": _in_a_row(facts, "several"), "listener": _in_a_row(facts, "again"),
    }  # fmt: skip


def _pay(player_id: str, key: str, amount: int, ref: str, label: str) -> None:
    """Each key pays once in a lifetime, and a day never pays more than its limit."""
    amount = min(amount, MOST_A_DAY - today(player_id))
    if amount > 0:
        db.run("INSERT OR IGNORE INTO xp VALUES (?,?,?,?,?,?)", player_id, key, players.today().isoformat(), amount, ref, label)


def today(player_id: str) -> int:
    return db.one("SELECT COALESCE(SUM(amount), 0) AS n FROM xp WHERE player_id = ? AND day = ?", player_id, players.today().isoformat())["n"]


def finished(player_id: str, mode: str, ref: str, case_id: str, parts: list[dict[str, Any]], complete: bool, left: float = 0.0, of: int = 0) -> None:
    """The end of a run. parts: one entry for each witness, with case, side, turns and state. left: the share of the clock or questions not used.
    of: all questions of a run that the student can close early, so that one good question is not "half of them"."""
    f = _facts(parts)
    with db.tx():
        if db.one("SELECT 1 AS x FROM plays WHERE ref = ? AND player_id = ?", ref, player_id):
            return
        before = db.one("SELECT COUNT(*) AS n FROM plays WHERE player_id = ? AND case_id = ? AND complete = 1", player_id, case_id)["n"]
        db.run("INSERT INTO plays VALUES (?,?,?,?,?,?,?)", ref, player_id, mode, case_id, int(complete), db.dumps(f), db.now())
        if mode in FINISH:
            if complete and f["met"]:
                every = all(set(p["state"]["damaging"]) <= set(p["state"]["opened"]) for p in parts)
                share = 1.0 if every or f["met"] * 2 >= (of or f["asked"]) else 1.0 - left
                worth = round(FINISH[mode] * share * (1.0, 0.5, 0.0)[min(before, 2)])
                _pay(player_id, f"finish:{ref}", worth, ref, "Finished" if not before else "Finished again")
            for p in parts:
                for clue in p["state"]["opened"]:
                    level = results.clue_level(p["case"], p["side"], clue)
                    _pay(player_id, f"detail:{p['case']}.{p['side']}.{clue}", 10 if mode == "daily" else DETAIL[level], ref, "Hidden details")
                small = [*p["state"]["explained"], *(["contradiction"] if p["state"]["contradiction"] else [])]
                for one in small:
                    _pay(player_id, f"small:{p['case']}.{p['side']}.{one}", SMALL, ref, "Conflicts and innocent clues")
        have = {r["badge"] for r in db.all("SELECT badge FROM badges WHERE player_id = ?", player_id)}
        counts = _counts(player_id)
        for badge, _, _, need in BADGES:
            if badge not in have and counts[badge] >= need:
                db.run("INSERT INTO badges VALUES (?,?,?,?)", player_id, badge, ref, db.now())


def lesson(player_id: str, lesson_id: str, right: int, ref: str) -> None:
    paid = db.one("SELECT COUNT(*) AS n FROM xp WHERE player_id = ? AND day = ? AND key LIKE 'lesson:%'", player_id, players.today().isoformat())["n"]
    if paid < LESSONS_A_DAY:
        _pay(player_id, f"lesson:{lesson_id}", LESSON if right >= 5 else LESSON_WEAK, ref, "Lesson")


def classroom(player_id: str, ref: str) -> None:
    _pay(player_id, f"class:{ref}", CLASS, ref, "Took part")


def earned(player_id: str, ref: str) -> dict[str, Any]:
    """What this one run brought."""
    rows = db.all("SELECT label, SUM(amount) AS xp FROM xp WHERE player_id = ? AND ref = ? GROUP BY label ORDER BY MIN(rowid)", player_id, ref)
    won = {r["badge"] for r in db.all("SELECT badge FROM badges WHERE player_id = ? AND ref = ?", player_id, ref)}
    return {
        "xp": sum(r["xp"] for r in rows), "lines": rows, "full": today(player_id) >= MOST_A_DAY,
        "badges": [{"name": name, "how": how} for badge, name, how, _ in BADGES if badge in won],
    }  # fmt: skip


def badges(player_id: str) -> list[dict[str, Any]]:
    have, counts = {r["badge"] for r in db.all("SELECT badge FROM badges WHERE player_id = ?", player_id)}, _counts(player_id)
    return [{"name": n, "how": how, "have": b in have, "count": min(counts[b], need), "of": need} for b, n, how, need in BADGES]


assert set(FINISH) <= set(MODES)
