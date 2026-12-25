"""The Skill Path. Lessons of six exercises, marked by code. The right answer leaves the server only after the student has answered."""

from __future__ import annotations

from typing import Any

from chanakya import db, players
from chanakya.cases import library
from chanakya.cases.format import Exercise, Lesson
from chanakya.play import progress

db.register(
    """
    CREATE TABLE IF NOT EXISTS lessons (
        id TEXT PRIMARY KEY, player_id TEXT NOT NULL, lesson TEXT NOT NULL, status TEXT NOT NULL, data TEXT NOT NULL, created_at REAL NOT NULL
    );
    CREATE INDEX IF NOT EXISTS lessons_player ON lessons (player_id);
    """
)
PASS = 5
Try = dict[str, Any]


def _lesson(lesson_id: str) -> Lesson:
    found = next((x for x in library.unit().lessons if x.id == lesson_id), None)
    if found is None:
        raise players.error(404, "no_lesson", "There is no such lesson.")
    return found


def _lines(e: Exercise) -> list[dict[str, str]]:
    return [{"who": who, "text": text} for who, text in e.lines]


def unit(player_id: str) -> dict[str, Any]:
    best: dict[str, int] = {}
    for row in db.all("SELECT lesson, data FROM lessons WHERE player_id = ? AND status = 'done'", player_id):
        best[row["lesson"]] = max(best.get(row["lesson"], 0), _right(db.loads(row["data"])))
    u = library.unit()
    passed = any(best.get(x.id, 0) >= PASS for x in u.lessons if x.check)
    out = [{"id": x.id, "title": x.title, "about": x.about, "check": x.check, "best": best.get(x.id), "of": len(x.items), "done": x.id in best and (not x.check or passed)} for x in u.lessons]
    after = next((x["id"] for x in out if not x["done"]), None)
    return {"title": u.title, "about": u.about, "passed": passed, "next": None if passed else after, "lessons": out}


def _right(data: Try) -> int:
    return sum(a["right"] for a in data["answers"])


def _get(try_id: str, player_id: str) -> Try:
    row = db.one("SELECT * FROM lessons WHERE id = ? AND player_id = ?", try_id, player_id)
    if row is None:
        raise players.error(404, "no_lesson", "This lesson is not here.")
    return row | {"data": db.loads(row["data"])}


def start(player_id: str, lesson_id: str) -> dict[str, Any]:
    _lesson(lesson_id)
    with db.tx():  # two taps at once must find the same try
        old = db.one("SELECT id FROM lessons WHERE player_id = ? AND lesson = ? AND status = 'open'", player_id, lesson_id)
        try_id = old["id"] if old else db.new_id("l")
        if not old:
            db.run("INSERT INTO lessons VALUES (?,?,?,?,?,?)", try_id, player_id, lesson_id, "open", db.dumps({"answers": []}), db.now())
    return view(try_id, player_id)


def view(try_id: str, player_id: str) -> dict[str, Any]:
    t = _get(try_id, player_id)
    lesson, answers = _lesson(t["lesson"]), t["data"]["answers"]
    n, done = len(answers), t["status"] == "done"
    e = lesson.example
    return {
        "id": try_id, "lesson": lesson.id, "title": lesson.title, "about": lesson.about, "check": lesson.check, "status": t["status"], "of": len(lesson.items),
        "example": {"lines": _lines(e), "pair": list(e.pair), "why": e.why} if e and not n else None,
        "item": None if done else {"n": n + 1, "lines": _lines(lesson.items[n])}, "marks": [a["right"] for a in answers],
        "right": _right(t["data"]) if done else None, "passed": _right(t["data"]) >= PASS if done else None,
        "earned": progress.earned(player_id, try_id) if done else None,
    }  # fmt: skip


def answer(try_id: str, player_id: str, n: int, pair: list[int]) -> dict[str, Any]:
    with db.tx():
        t = _get(try_id, player_id)
        lesson, answers = _lesson(t["lesson"]), t["data"]["answers"]
        if 1 <= n <= len(answers):  # sent twice: the first answer stands
            pair = answers[n - 1]["pair"]
        elif n != len(answers) + 1 or t["status"] == "done":
            raise players.error(409, "order", "This exercise is not open.")
        e = lesson.items[n - 1]
        if len(set(pair)) != 2 or not all(1 <= p <= len(e.lines) for p in pair):
            raise players.error(422, "pair", "Choose two statements.")
        right = sorted(pair) == sorted(e.pair)
        if n == len(answers) + 1:
            answers.append({"pair": sorted(pair), "right": right})
            done = len(answers) == len(lesson.items)
            db.run("UPDATE lessons SET status = ?, data = ? WHERE id = ?", "done" if done else "open", db.dumps(t["data"]), try_id)
            if done:
                progress.lesson(player_id, lesson.id, _right(t["data"]), try_id)
                players.practised(player_id)
    return {"n": n, "right": right, "pair": list(e.pair), "why": e.why, "view": view(try_id, player_id)}
