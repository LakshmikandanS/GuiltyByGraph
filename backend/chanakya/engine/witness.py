"""The question engine. It takes one question and returns the exact words of the witness. Every word comes from the case file."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from chanakya.cases import library, vault
from chanakya.cases.format import Clue, HiddenSide
from chanakya.engine import matcher, meaning
from chanakya.engine.clean import clean
from chanakya.engine.judge import Verdict, judge

POINTS = {"easy": 22, "medium": 33, "hard": 45}
CONTRADICTION, PUT, INNOCENT, INSULT = 4, 2, 1, -5
MOST_INNOCENT = 3


@dataclass
class State:
    """What this witness has given away so far. Saved with the run."""

    damaging: list[str]
    met: dict[str, list[str]] = field(default_factory=dict)
    opened: list[str] = field(default_factory=list)
    explained: list[str] = field(default_factory=list)
    contradiction: bool = False
    puts: list[str] = field(default_factory=list)
    score: int = 0

    @property
    def closed(self) -> set[str]:
        return {*self.opened, *self.explained}


@dataclass
class Reply:
    text: str
    kind: str
    mood: str
    points: int = 0
    opened: dict[str, Any] | None = None
    met: list[str] = field(default_factory=list)
    log: dict[str, Any] = field(default_factory=dict)
    best: dict[str, float] = field(default_factory=dict)


async def answer(case_id: str, which: str, state: State, text: str, document: str | None, past: list[tuple[str, str]]) -> Reply:
    brief, side = library.brief(case_id), vault.side(case_id, which)
    verdict = await judge(brief, which, side, text, document, past)
    reply = decide(case_id, which, side, state, text, verdict)
    reply.log, reply.best, reply.met = verdict.log, verdict.best, verdict.refs
    reply.log["decision"].append(f"Reply taken from the case file: {reply.kind}.")
    return reply




def _opened(case_id: str, which: str, clue: Clue, points: int | None) -> dict[str, Any]:
    sworn = library.brief(case_id).sides[which].affidavit[clue.strikes.para - 1]
    return {
        "name": clue.name, "points": points, "headline": clue.damaging.headline, "strong": clue.damaging.strong, "rest": clue.damaging.rest,
        "sworn": {"n": clue.strikes.para, "text": sworn, "struck": clue.strikes.struck.rstrip(".")},
    }  # fmt: skip


def decide(case_id: str, which: str, side: HiddenSide, state: State, text: str, v: Verdict) -> Reply:
    """The code decides, never the model."""
    if v.insult:
        state.score = max(0, state.score + INSULT)
        return Reply("The court will not allow that. Put a proper question.", "court", "annoyed", INSULT)
    if v.machine:
        return Reply("I do not understand the question.", "answer", "calm")
    if v.several:
        return Reply("Which one are you asking me about?", "which", "calm")

    points = 0
    put = next((p for p in side.puts if f"put.{p.id}" in v.refs), None)
    if put and put.id not in state.puts:
        if not state.puts:
            points += PUT
        state.puts.append(put.id)

    clue = next((c for c in side.clues if any(r.startswith(c.id + ".") for r in v.refs)), None)
    if clue:
        reply = _on_clue(case_id, which, clue, state, v)
    elif "contradiction" in v.refs and side.contradiction:
        c = side.contradiction
        if state.contradiction:
            reply = Reply(f"I have answered that. {c.reply}", "answer", "uneasy")
        else:
            state.contradiction = True
            sworn = library.brief(case_id).sides[which].affidavit[c.strikes.para - 1]
            reply = Reply(c.reply, "contradiction", "uneasy", CONTRADICTION, {
                "name": c.name, "points": CONTRADICTION, "headline": c.reply, "strong": c.strong, "rest": "",
                "sworn": {"n": c.strikes.para, "text": sworn, "struck": c.strikes.struck.rstrip(".")},
            })  # fmt: skip
    elif put:
        reply = Reply(put.reply, "put", "guarded")
    else:
        reply = ordinary(side, state, text)
    reply.points += points
    state.score = max(0, state.score + reply.points)
    return reply


def _on_clue(case_id: str, which: str, clue: Clue, state: State, v: Verdict) -> Reply:
    met = {r.split(".")[1] for r in v.refs if r.startswith(clue.id + ".")}
    before = set(state.met.get(clue.id, []))
    state.met[clue.id] = sorted(before | met)
    if clue.id in state.opened:
        return Reply(f"I have answered that. {clue.damaging.headline}", "answer", "uneasy")
    if clue.id in state.explained:
        return Reply(f"I have answered that. {clue.harmless.headline}", "answer", "calm")
    if clue.id not in state.damaging:
        worth = INNOCENT if len(state.explained) < MOST_INNOCENT else 0
        state.explained.append(clue.id)
        t = clue.harmless
        return Reply(t.text, "explained", "calm", worth, {
            "name": clue.name, "points": worth, "headline": t.headline, "strong": t.strong, "rest": t.rest, "sworn": None,
        })  # fmt: skip
    if before | met == {k.id for k in clue.keys}:
        state.opened.append(clue.id)
        worth = POINTS[clue.level]
        return Reply(clue.damaging.text, "opened", "cracked", worth, _opened(case_id, which, clue, worth))
    return Reply(clue.guarded, "answer", "guarded")


_BROAD = ("everything", "anything", "hiding", "hide", "truth", "true", "lie", "lying", "sure", "really", "honest", "swear", "secret", "confess", "admit")


def ordinary(side: HiddenSide, state: State, text: str) -> Reply:
    """A sworn paragraph said aloud, a background line, or "I do not remember that"."""
    t = clean(text)
    dead = {c.strikes.para: c for c in side.clues if c.id in state.opened}
    choices = [(matcher.hits(s.words, t), meaning.closeness(text, [s.say]), n, s.say) for n, s in side.spoken.items()]
    choices += [(matcher.hits(b.words, t), meaning.closeness(text, [b.say]), 0, b.say) for b in side.background]
    n_hits, close, para, say = max(choices, key=lambda c: (min(c[0], 2) * 0.35 + c[1]))
    if n_hits or close >= 0.55:
        if para in dead:
            return Reply(f"I have answered that. {dead[para].damaging.headline}", "answer", "uneasy")
        return Reply(say, "answer", "guarded" if para else "calm")
    if any(w in t.split() for w in _BROAD):
        return Reply(side.lines.vague, "answer", "annoyed")
    if matcher.bare_why(text):
        return Reply(side.lines.why, "answer", "calm")
    return Reply(side.lines.unknown, "answer", "calm")
