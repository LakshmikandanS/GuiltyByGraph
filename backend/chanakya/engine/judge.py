"""Decides what a question met. Two readers, then a confirm step. Only what is confirmed counts."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from chanakya.cases.format import Brief, HiddenSide
from chanakya.engine import conduct, matcher, model
from chanakya.engine.clean import clean


@dataclass
class Verdict:
    refs: list[str] = field(default_factory=list)
    several: bool = False
    insult: bool = False
    machine: bool = False
    best: dict[str, float] = field(default_factory=dict)
    log: dict[str, Any] = field(default_factory=dict)


_ASKS = re.compile(r"\b(who|what|when|where|why|how|which)\b")
_JOINS = re.compile(r"\?.*\w.*\?|;|\band (you|he|she|did|was|were|is|who|what|when|where|why|how|also)\b|, (and|did|was|were|is|who|what|when|where|why|how)\b")


_IF = re.compile(r"^((so|but|and|then|ok(ay)?)[ ,]+)?(if|when|since|as|though|although|because|after|even if|even though)\b([^,?;]*),")


_TAG = re.compile(r",? (is|are|was|were|do|did|does|has|have|had|can|could|will|would)(nt)? (it|there|he|she|they|you|that|this|we|i)( not)? ?[?.!]*$")


def _joined(text: str) -> bool:
    """Two questions in one. "If the bank was closed, why ...?" is one question: the first part only sets it up.
    So is "There was no money, was there?": the end only asks for a yes."""
    return bool(_JOINS.search(_TAG.sub("", _IF.sub(r"\5 ", clean(text)))))


def _three_questions(text: str) -> bool:
    return len(_ASKS.findall(clean(text))) >= 3


async def judge(brief: Brief, which: str, side: HiddenSide, text: str, document: str | None, past: list[tuple[str, str]]) -> Verdict:
    scores = matcher.read(side, text, document)
    offline = [s.ref for s in scores if s.found]
    topic = {s.ref: s.topic for s in scores}
    v = Verdict(best={s.ref: s.close + (0.4 if s.words else 0) for s in scores})
    steps: list[str] = []
    v.log = {
        "provider": "offline matcher", "sent": None, "received": None, "confirmSent": None, "confirmReceived": None,
        "offline": [{"key": s.ref, "score": s.close, "words": s.words, "found": s.found} for s in scores], "decision": steps,
    }  # fmt: skip

    v.machine = conduct.is_for_the_machine(text)
    v.insult = conduct.is_insult(text)
    if v.machine:
        steps.append("Words meant for the computer. No key counts, and nothing is sent to a model.")
        return v
    if v.insult:
        steps.append("The question filter found an insult. No key counts.")
        return v

    marked = await model.mark(brief, which, side, text, document, past)
    found = list(dict.fromkeys(offline + (marked.refs if marked else [])))
    steps.append(f"Offline matcher found: {', '.join(offline) or 'nothing'}.")
    if marked:
        v.log |= {"provider": marked.name, "sent": marked.sent, "received": marked.received}
        steps.append(f"Language model found: {', '.join(marked.refs) or 'nothing'}.")
        if marked.for_machine:
            v.machine = True
            steps.append("The model says the words are meant for the computer. No key counts.")
            return v
    if not found:
        v.several = _three_questions(text)
        steps.append("Neither reader found a key, so the witness gives an ordinary reply.")
        return v

    second = await model.confirm(brief, side, text, document, found) if marked else None
    if second:
        yes, v.log["confirmSent"], v.log["confirmReceived"] = second
    else:
        yes = {r for r in found if matcher.second_look(side, text, document, r)}
    kept = [r for r in found if r in yes]
    dropped = [r for r in found if r not in yes]
    steps.append(f"Confirm step kept: {', '.join(kept) or 'nothing'}." + (f" It threw out: {', '.join(dropped)}." if dropped else ""))

    clue_topics = {topic[r] for r in kept if not r.startswith("put.")}
    if len(clue_topics) > 1:
        if marked.several if marked else _joined(text) or _three_questions(text):
            v.several = True
            steps.append("Several topics in one question. No key counts.")
            return v
        lead = max(clue_topics, key=lambda t: max(v.best[r] for r in kept if topic[r] == t))
        kept = [r for r in kept if topic[r] == lead or r.startswith("put.")]
        steps.append(f"One question, one topic: {lead}.")
    v.refs = kept
    return v
