"""Shared by runs and duels: the open brief, one question through the engine, and the checked exit."""

from __future__ import annotations

import random
import re
from dataclasses import asdict
from typing import Any

from chanakya import db
from chanakya.cases import library, vault
from chanakya.engine import conduct, draw, guard, model, witness
from chanakya.play import skills

db.register(
    """
    CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, ref TEXT NOT NULL, at REAL NOT NULL, kind TEXT NOT NULL, data TEXT NOT NULL);
    CREATE INDEX IF NOT EXISTS events_ref ON events (ref);
    CREATE TABLE IF NOT EXISTS ailog (ref TEXT NOT NULL, n INTEGER NOT NULL, data TEXT NOT NULL, PRIMARY KEY (ref, n));
    """
)
NOT_SENT = [
    "The admissions and the innocent explanations", "Which clues are damaging this time", "The student’s name", "The score", "Anything about the other player",
]  # fmt: skip
PUBLIC = ("n", "question", "documentId", "reply", "kind", "mood", "opened", "points", "at")


def event(ref: str, kind: str, **data: Any) -> None:
    """The saved list of everything that happened. Nothing on it is ever changed."""
    db.run("INSERT INTO events (ref, at, kind, data) VALUES (?,?,?,?)", ref, db.now(), kind, db.dumps(data))


def brief_view(case_id: str, which: str) -> dict[str, Any]:
    b = library.brief(case_id)
    s = b.sides[which]
    return {
        "caseId": b.id, "title": b.title, "youActFor": f"You act for {s.acts_for}.", "story": b.story, "issues": b.issues,
        "witness": s.witness.model_dump(), "affidavit": [{"n": n, "text": t} for n, t in enumerate(s.affidavit, 1)],
        "documents": [b.document(d).model_dump() for d in s.documents], "words": [w.model_dump() for w in b.words],
        "sample": b.open, "notice": library.NOTICE,
    }  # fmt: skip


def new_state(damaging: list[str] | frozenset[str]) -> dict[str, Any]:
    return asdict(witness.State(damaging=sorted(damaging)))


def draw_seats(parts: list[tuple[str, str]], same: list[tuple[str, str]] = []) -> list[dict[str, Any]]:  # noqa: B006
    """One seat for each witness of one side, drawn together. same: pairs like ("0.daybook", "1.entry") that must agree."""
    drawn = random.SystemRandom().choice(draw.linked([draw.possible(vault.side(case, which)) for case, which in parts], same))
    for case, which in parts:
        model.prepare(library.brief(case), {which: vault.side(case, which)})
    return [{"case": case, "side": which, "state": new_state(d), "turns": []} for (case, which), d in zip(parts, drawn)]


async def put_question(
    case_id: str, which: str, seat: dict[str, Any], ref: str, key: str, text: str, document: str | None, points: bool
) -> dict[str, Any]:
    """Runs one question and adds the answer to seat["turns"]. The question is saved before any reader sees it."""
    text = conduct.mask(text)
    event(ref, "asked", key=key, text=text, document=document)
    state = witness.State(**seat["state"])
    past = [(t["question"], t["reply"]) for t in seat["turns"]]
    reply = await witness.answer(case_id, which, state, text, document, past)
    n = len(seat["turns"]) + 1
    if reply.opened and not points:
        reply.opened.pop("points", None)
    turn = {
        "n": n, "question": text, "documentId": document, "reply": reply.text, "kind": reply.kind, "mood": reply.mood, "opened": reply.opened,
        "points": reply.points if points else 0, "at": db.now(), "key": key, "met": reply.met, "skills": skills.of(text, document),
    }  # fmt: skip
    seat["state"] = asdict(state)
    seat["turns"].append(turn)
    db.run("INSERT OR REPLACE INTO ailog VALUES (?,?,?)", ref, n, db.dumps(reply.log | {"question": text, "notSent": NOT_SENT}))
    event(ref, "answered", key=key, n=n, reply=reply.kind, met=reply.met, points=turn["points"])
    return turn


def turn_view(turn: dict[str, Any]) -> dict[str, Any]:
    return {k: turn[k] for k in PUBLIC}


def checked(payload: dict[str, Any], case_id: str, hunted: str, seat: dict[str, Any], own_words: list[str] | None = None) -> dict[str, Any]:
    """Nothing leaves while a run is open unless this has read it."""
    opened = {*seat["state"]["opened"], *seat["state"]["explained"]}
    own = [t["question"] for t in seat["turns"]] + (own_words or [])
    for which in library.brief(case_id).sides:
        guard.check(payload, vault.side(case_id, which), opened if which == hunted else set(), own)
    return payload


def document_or_none(case_id: str, which: str, document: str | None) -> str | None:
    return document if document in library.brief(case_id).sides[which].documents else None


def log_view(ref: str, n: int, case_id: str, which: str) -> dict[str, Any] | None:
    """The log of one question, with every key written as its plain sentence."""
    row = db.one("SELECT data FROM ailog WHERE ref = ? AND n = ?", ref, n)
    if row is None:
        return None
    log, side = db.loads(row["data"]), vault.side(case_id, which)
    names = {f"{c.id}.{k.id}": k.test.rstrip(".") for c in side.clues for k in c.keys}

    def plain(key: str) -> str:
        return names.get(key) or ("Two statements that conflict" if key == "contradiction" else "Puts your side’s case to the witness")

    for row_ in log["offline"]:
        row_["key"] = plain(row_["key"])
    known = re.compile("|".join(map(re.escape, sorted(names, key=len, reverse=True))) + r"|\bput\.\w+|\bcontradiction\b(?=[,.]| \()")
    log["decision"] = [step if step.startswith("Reply taken") else known.sub(lambda m: f"“{plain(m[0])}”", step) for step in log["decision"]]
    return log
