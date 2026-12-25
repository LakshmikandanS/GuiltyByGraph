"""Everything that is shown only after the end: marks, the closest question, the result card, the report, the reveal cards."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from chanakya.cases import library, vault
from chanakya.cases.format import Clue
from chanakya.cases.library import NOTICE
from chanakya.engine.witness import POINTS
from chanakya.play import skills

Turn = dict[str, Any]


def marks(turns: list[Turn]) -> list[str]:
    def mark(t: Turn) -> str:
        if t["kind"] in ("opened", "contradiction"):
            return "open"
        return "half" if any("." in r and not r.startswith("put.") for r in t["met"]) else "plain"

    return [mark(t) for t in turns]


def closest(turns: list[Turn], clue: Clue) -> dict[str, Any] | None:
    met = {r.split(".")[1] for t in turns for r in t["met"] if r.startswith(clue.id + ".")}
    missing = [k for k in clue.keys if k.id not in met]
    for t in reversed(turns):
        mine = [k for k in clue.keys if f"{clue.id}.{k.id}" in t["met"]]
        if mine and missing:
            return {"n": t["n"], "question": t["question"], "lacked": f"{mine[0].asked}, but not {mine[0].lacks}"}
    return None


def card(title: str, date: str, turns: list[Turn], opened_at: int | None, total: int) -> dict[str, Any]:
    """A fixed list of fields. Nothing about the case can get onto it."""
    m = marks(turns)
    line = f"Opened in {opened_at} of {total} questions" if opened_at else f"Not opened in {len(turns)} of {total} questions"
    signs = " ".join({"plain": "○", "half": "◐", "open": "●"}[x] for x in m)
    ask = "Can you do it in fewer?" if opened_at else "Can you open it?"
    text = "\n".join([f"CHANAKYA, {title}, {date}", line, signs, ask, NOTICE])
    return {"title": title, "date": date, "line": line, "marks": m, "challenge": ask, "notice": NOTICE, "text": text}


def run_result(case_id: str, damaging: list[str], turns: list[Turn], title: str, date: str, total: int, help_used: list[str]) -> dict[str, Any]:
    clue = vault.side(case_id, "a").clue(damaging[0])
    at = next((t["n"] for t in turns if t["kind"] == "opened"), None)
    return {
        "opened": at is not None, "openedAt": at, "marks": marks(turns), "name": clue.name,
        "headline": clue.damaging.headline, "strong": clue.damaging.strong, "rest": clue.damaging.rest, "otherTime": clue.harmless.text,
        "closest": None if at else closest(turns, clue), "helpUsed": help_used, "card": card(title, date, turns, at, total),
    }  # fmt: skip


@dataclass(frozen=True)
class Part:
    """The questions to one witness. ref names them in the log and when one is written again."""

    ref: str
    case_id: str
    which: str
    damaging: list[str]
    turns: list[Turn]


def _weak(asked: list[tuple[Part, Turn]], several: bool) -> list[dict[str, Any]]:
    """Up to two questions worth writing again: the last weak one in the skill that failed most, then the weakest of the others."""
    def view(part: Part, t: Turn, sid: str) -> dict[str, Any]:
        to = library.brief(part.case_id).sides[part.which].witness.name if several else None
        return {"ref": part.ref, "n": t["n"], "to": to, "title": skills.CHANGE[sid], "question": t["question"], "why": skills.WHY[sid]}

    order = [s[0] for s in sorted(skills.SKILLS, key=lambda s: sum(t["skills"][s[0]] for _, t in asked))]
    failed = {id(t): [s for s in order if not t["skills"][s]] for _, t in asked}
    first = next(((p, t, s) for s in order for p, t in reversed(asked) if s in failed[id(t)]), None)
    if first is None:
        return []
    others = [(p, t) for p, t in asked if t is not first[1] and failed[id(t)] and t["question"] != first[1]["question"]]
    second = max(reversed(others), key=lambda x: len(failed[id(x[1])]), default=None)
    return [view(*first)] + ([view(*second, failed[id(second[1])][0])] if second else [])


def report(title: str, parts: list[Part], headline: list[str], help_used: list[str]) -> dict[str, Any]:
    turns = [t for p in parts for t in p.turns]
    asked = [(p, t) for p in parts for t in p.turns if t["kind"] != "court"]
    rows, few = [], None
    if len(asked) < 8:
        few = f"Counts appear after eight questions. You asked {len(asked)}."
    else:
        for sid, label, meaning in skills.SKILLS:
            flags = [t["skills"][sid] for _, t in asked]
            rows.append({"id": sid, "label": label, "n": sum(flags), "of": len(flags), "meaning": meaning, "marks": flags})
    missed = []
    for p in parts:
        opened = {m.split(".")[0] for t in p.turns if t["kind"] == "opened" for m in t["met"] if "." in m and not m.startswith("put.")}
        missed += [{"name": c.name, "truth": c.damaging.text, "clue": c.clue} for c in vault.side(p.case_id, p.which).clues if c.id in p.damaging and c.id not in opened]
    sample = all(library.brief(p.case_id).open for p in parts)
    return {
        "title": f"{title}{', sample case' if sample else ''}", "headline": headline, "marks": marks(turns),
        "skills": rows, "tooFew": few, "weak": _weak(asked, len(parts) > 1), "missed": missed, "help": help_used, "notice": NOTICE,
    }  # fmt: skip


def opened_list(parts: list[Part]) -> list[dict[str, Any]]:
    """The details that came out, each with the question that opened it."""
    out = []
    for p in parts:
        name = library.brief(p.case_id).sides[p.which].witness.name
        for t in p.turns:
            if t["kind"] == "opened" and t["opened"]:
                out.append({"name": t["opened"]["name"], "witness": name, "truth": t["reply"], "n": t["n"], "question": t["question"]})
    return out


def clue_level(case_id: str, which: str, clue: str) -> str:
    return vault.side(case_id, which).clue(clue).level


def damaging_in_order(case_id: str, which: str, damaging: list[str]) -> list[Clue]:
    side = vault.side(case_id, which)
    return sorted((side.clue(c) for c in damaging), key=lambda c: POINTS[c.level])


def reveal_card(case_id: str, which: str, clue: Clue, turns: list[Turn]) -> dict[str, Any]:
    brief = library.brief(case_id)
    at = next((t for t in turns if t["kind"] == "opened" and any(r.startswith(clue.id + ".") for r in t["met"])), None)
    shown = next((d for k in clue.keys for d in k.docs), None)
    near = None if at else closest(turns, clue)
    return {
        "name": clue.name, "witness": brief.sides[which].witness.model_dump(), "documentId": shown,
        "document": brief.document(shown).model_dump() if shown else None, "truth": clue.damaging.text, "strong": clue.damaging.strong,
        "otherTime": clue.harmless.text, "opened": at is not None, "points": POINTS[clue.level],
        "question": {"n": at["n"], "text": at["question"]} if at else None,
        "closest": {"n": near["n"], "text": near["question"], "lacked": near["lacked"]} if near else None,
    }  # fmt: skip


def open_case(case_id: str) -> dict[str, Any]:
    """The open sample case with its hidden file. Refuses any case that is not marked open."""
    brief, hidden = library.brief(case_id), vault.hidden(case_id)
    if not brief.open:
        raise PermissionError(case_id)
    rules = [
        "Each clue has two truths. In every match, three clues are damaging and the others are innocent.",
        "A damaging clue opens when all of its keys are met, in one question or in several.",
        "Until then the witness gives the guarded answer. An innocent clue is explained as soon as one key is met.",
        *[f"Exactly one of these is damaging: {' / '.join(s.clue(c).name for c in g)}." for s in hidden.sides.values() for g in s.links.one_of],
    ]
    return {
        "title": brief.title, "status": brief.status, "story": brief.story, "issues": brief.issues,
        "documents": [d.model_dump() for d in brief.documents], "rules": rules, "notice": NOTICE,
        "sides": [{
            "side": which, "actsFor": brief.sides[which].acts_for, "witness": brief.sides[which].witness.model_dump(),
            "affidavit": [{"n": n, "text": t} for n, t in enumerate(brief.sides[which].affidavit, 1)],
            "background": [b.say for b in s.background],
            "clues": [{
                "id": c.id, "name": c.name, "points": POINTS[c.level], "clue": c.clue, "guarded": c.guarded, "damaging": c.damaging.text,
                "harmless": c.harmless.text, "questions": c.questions, "law": c.law,
                "keys": [{"test": k.test, "counts": k.counts, "notCounts": k.not_counts, "documentId": next(iter(k.docs), None)} for k in c.keys],
            } for c in s.clues],
        } for which, s in hidden.sides.items()],
    }  # fmt: skip
