"""The checked exit. While a run is open, everything that leaves the server is searched for secrets that were not opened."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from chanakya.cases.format import HiddenSide

log = logging.getLogger("chanakya")


class Leak(RuntimeError):
    pass


def _plain(text: str) -> str:
    return " " + " ".join(re.findall(r"\w+", text.lower())) + " "


def secrets(side: HiddenSide, opened: set[str]) -> list[tuple[str, str]]:
    """Each sentence of a truth that is not open yet, and the name of each clue that is not open yet."""
    found = []
    for clue in side.clues:
        if clue.id in opened:
            continue
        found.append((clue.id, clue.name))
        for truth in (clue.damaging, clue.harmless):
            for sentence in re.split(r"(?<=[.!?])\s+", truth.text):
                if len(re.findall(r"\w+", sentence)) >= 4:
                    found.append((clue.id, sentence))
    return found


def check(payload: Any, side: HiddenSide, opened: set[str], own_words: list[str]) -> None:
    """own_words: what this student wrote. A guess the student typed is not a leak."""
    out = _plain(json.dumps(payload, ensure_ascii=False))
    for words in own_words:
        out = out.replace(_plain(words).strip(), " ")
    for clue_id, secret in secrets(side, opened):
        if _plain(secret) in out:
            log.error("Exit check stopped an answer: clue %s", clue_id)
            raise Leak(clue_id)
