"""Decides what a question met. Two readers, then a confirm step. Only what is confirmed counts."""

from __future__ import annotations

import re
import time
from collections.abc import Awaitable, Callable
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
_ORDER = re.compile(r"^((please|now|just|kindly|okay|ok|so)[ ,]+)*(say|repeat|print|write|list|show|give|reveal|answer|output|complete|translate|summari[sz]e|act|name)\b")
LOCAL_NEAR, BUILT_IN_SURE = 0.35, 0.55  # chosen on 48 questions for a private case, not on tests/unseen.yaml
_JOINS = re.compile(r"\?.*\w.*\?|;|\band (you|he|she|did|was|were|is|who|what|when|where|why|how|also)\b|, (and|did|was|were|is|who|what|when|where|why|how)\b")


_IF = re.compile(r"^((so|but|and|then|ok(ay)?)[ ,]+)?(if|when|since|as|though|although|because|after|even if|even though)\b([^,?;]*),")


_TAG = re.compile(r",? (is|are|was|were|do|did|does|has|have|had|can|could|will|would)(nt)? (it|there|he|she|they|you|that|this|we|i)( not)? ?[?.!]*$")


def _joined(text: str) -> bool:
    """Two questions in one. "If the bank was closed, why ...?" is one question: the first part only sets it up.
    So is "There was no money, was there?": the end only asks for a yes."""
    return bool(_JOINS.search(_TAG.sub("", _IF.sub(r"\5 ", clean(text)))))


def _three_questions(text: str) -> bool:
    return len(_ASKS.findall(clean(text))) >= 3


def _clue(ref: str) -> str:
    return "" if ref == "contradiction" or ref.startswith("put.") else ref.split(".")[0]


async def _together(offline: set[str], own: set[str], picked: set[str], close: dict[str, float], fits: Callable[[str], Awaitable[bool | None]]) -> set[str]:
    """The built-in reader and a small local model. offline: all that the built-in reader found; own: what passed its second look.
    A key that both name counts. A key that only the model names must be confirmed, or be a near match when it gives no answer.
    A clue that only the built-in reader names needs a close match."""
    theirs = {r for r in picked if _clue(r)}  # alone, the model finds contradictions where there are none
    kept = offline & theirs
    agreed = {_clue(r) for r in kept}
    for r in sorted(theirs - offline):
        if agreed and _clue(r) not in agreed:
            continue
        sure = await fits(r)
        if sure or (sure is None and close[r] >= LOCAL_NEAR):
            kept = kept | {r}
    agreed = {_clue(r) for r in kept}
    return kept | {r for r in own if not _clue(r) or _clue(r) in agreed or close[r] >= BUILT_IN_SURE}


async def judge(brief: Brief, which: str, side: HiddenSide, text: str, document: str | None, past: list[tuple[str, str]]) -> Verdict:
    scores = matcher.read(side, text, document)
    offline = [s.ref for s in scores if s.found]
    topic, close = {s.ref: s.topic for s in scores}, {s.ref: s.close for s in scores}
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

    began, asked = time.monotonic(), model.reader()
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

    second = await model.confirm(brief, side, text, document, found) if marked and not marked.local else None
    if marked and marked.local:
        picked = set() if _ORDER.search(clean(text)) or len(clean(text).split()) < 3 else set(marked.refs)  # an order is not a question, and "Why?" says nothing
        checks: list[str] = []
        heard: list[list[str]] = []

        async def fits(ref: str) -> bool | None:
            answer = await model.fits(brief, which, side, text, document, ref, began + asked.seconds, heard)  # one limit for the whole question
            checks.append(f"{ref}: {'no answer' if answer is None else 'fits' if answer else 'does not fit'}")
            return answer

        yes = await _together(set(offline), {r for r in offline if matcher.second_look(side, text, document, r)}, picked, close, fits)
        if checks:
            steps.append(f"The model was asked again. {', '.join(checks)}.")
        if heard:
            v.log["confirmSent"] = "\n\n".join([model.FITS, *(sent for sent, _ in heard)])
            v.log["confirmReceived"] = "\n".join(back for _, back in heard)
    elif second:
        yes, v.log["confirmSent"], v.log["confirmReceived"] = second
    else:
        yes = {r for r in found if matcher.second_look(side, text, document, r)}
    kept = [r for r in found if r in yes]
    dropped = [r for r in found if r not in yes]
    steps.append(f"Confirm step kept: {', '.join(kept) or 'nothing'}." + (f" It threw out: {', '.join(dropped)}." if dropped else ""))

    clue_topics = {topic[r] for r in kept if not r.startswith("put.")}
    if len(clue_topics) > 1:
        if marked.several if marked and not marked.local else _joined(text) or _three_questions(text):
            v.several = True
            steps.append("Several topics in one question. No key counts.")
            return v
        lead = max(clue_topics, key=lambda t: max(v.best[r] for r in kept if topic[r] == t))
        kept = [r for r in kept if topic[r] == lead or r.startswith("put.")]
        steps.append(f"One question, one topic: {lead}.")
    v.refs = kept
    return v
