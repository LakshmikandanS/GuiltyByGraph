"""Rewriting a weak question. The old one and the new one are marked side by side, by code alone."""

from __future__ import annotations

from typing import Any

from chanakya import db, players
from chanakya.engine import conduct
from chanakya.engine.clean import clean
from chanakya.play import skills

db.register(
    """
    CREATE TABLE IF NOT EXISTS rewrites (
        id INTEGER PRIMARY KEY, player_id TEXT NOT NULL, ref TEXT NOT NULL, n INTEGER NOT NULL, text TEXT NOT NULL, better INTEGER NOT NULL, at REAL NOT NULL
    );
    """
)


def _side(text: str, document: str | None) -> dict[str, Any]:
    marks = skills.of(text, document)
    return {"question": text, "marks": [{"id": i, "label": label, "ok": marks[i]} for i, label, _ in skills.SKILLS]}


def compare(player_id: str, ref: str, turn: dict[str, Any], text: str) -> dict[str, Any]:
    text = conduct.mask(text)
    no = conduct.refused(text) or ("The court will not allow that. Put a proper question." if conduct.is_insult(text) else None)
    if not no and clean(text) == clean(turn["question"]):
        no = "That is the same question. Change something first."
    if no:
        raise players.error(422, "text", no)
    old, new = _side(turn["question"], turn["documentId"]), _side(text, turn["documentId"])
    better = [b["label"] for a, b in zip(old["marks"], new["marks"]) if b["ok"] and not a["ok"]]
    worse = [b["label"] for a, b in zip(old["marks"], new["marks"]) if a["ok"] and not b["ok"]]
    db.run("INSERT INTO rewrites (player_id, ref, n, text, better, at) VALUES (?,?,?,?,?,?)", player_id, ref, turn["n"], text, len(better) - len(worse), db.now())
    left = next((i for i, *_ in skills.SKILLS if not skills.of(text, turn["documentId"])[i]), None)
    return {"old": old, "new": new, "better": better, "worse": worse, "next": skills.WHY[left] if left else None}
