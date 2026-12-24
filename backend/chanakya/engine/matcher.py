"""The offline matcher. It reads the question with word rules and with the small word model, and never needs the internet."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

from chanakya.cases.format import HiddenSide, Match
from chanakya.engine import meaning
from chanakya.engine.clean import clean


@dataclass(frozen=True)
class Item:
    """One thing a question can meet. ref: "withdrawal.source", "contradiction", "put.p1"."""

    ref: str
    topic: str
    match: Match


@dataclass(frozen=True)
class Score:
    ref: str
    topic: str
    words: bool
    close: float
    found: bool


def items(side: HiddenSide) -> list[Item]:
    found = [Item(f"{c.id}.{k.id}", c.id, k) for c in side.clues for k in c.keys]
    if side.contradiction:
        found.append(Item("contradiction", "contradiction", side.contradiction))
    return found + [Item(f"put.{p.id}", p.topic or f"put.{p.id}", p) for p in side.puts]


@lru_cache(maxsize=4096)
def pattern(text: str) -> re.Pattern[str]:
    return re.compile(text)


def hits(patterns: list[str], text: str) -> int:
    return sum(1 for p in patterns if pattern(p).search(text))


_WHY = re.compile(r"^(so |but |and |then )?(why|explain|describe|how come|tell (me|us|the court))\b")
_FACT = re.compile(r"\b(if|when|although|though|but|after|since|not|never|\w+nt)\b|\bn\d|\bd\d+[a-z]")


_HAND_OVER = re.compile(r"^(so |but |and |then |please )?(explain|describe|tell (me|us|the court))\b")


def bare_why(text: str) -> bool:
    """A "why" that puts no fact first. It meets no key, because it hands the floor to the witness."""
    t = clean(text)
    return bool(_WHY.search(t)) and not _FACT.search(t)


WORDS_FLOOR = 0.12  # word rules need this much shared meaning
MEANING_ONLY = 0.80  # without a word rule, the meaning must be this close


def score(item: Item, text: str, document: str | None) -> Score:
    t, m = clean(text), item.match
    blocked = hits(m.unless, t) > 0
    patterns = m.words + m.docs.get(document or "", [])
    if _HAND_OVER.search(t) and not _FACT.search(t):
        blocked = True  # "Explain the entry" hands the floor to the witness
    words = not blocked and hits(patterns, t) > 0
    close = meaning.closeness(text, m.like)
    if close < 0:
        found = words
    else:
        found = (words and close >= WORDS_FLOOR) or (not blocked and not bare_why(text) and close >= MEANING_ONLY)
    return Score(item.ref, item.topic, words, round(close, 3), found)


def read(side: HiddenSide, text: str, document: str | None) -> list[Score]:
    return [score(i, text, document) for i in items(side)]


def second_look(side: HiddenSide, text: str, document: str | None, ref: str) -> bool:
    """The confirm step when no language model can be reached: a stricter test, against everything else the question could mean."""
    mine = next(s for s in read(side, text, document) if s.ref == ref)
    if not mine.found:
        return False
    if mine.close < 0:
        return mine.words
    return mine.close >= (0.20 if mine.words else MEANING_ONLY + 0.02)
