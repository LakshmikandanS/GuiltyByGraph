"""The publishing gate. A case that fails here is not served. Run it with: python -m chanakya.engine.gate"""

from __future__ import annotations

import asyncio
import logging
import random
import sys

from chanakya.cases import library, vault
from chanakya.cases.format import SoloCase
from chanakya.engine import draw, guard, model, witness
from chanakya.engine.judge import judge


log = logging.getLogger("chanakya")


async def problems(case_id: str) -> list[str]:
    model.offline_only.set(True)  # the gate must pass without the internet
    brief, hidden = library.brief(case_id), vault.hidden(case_id)
    bad: list[str] = []
    for which, side in hidden.sides.items():
        open_side = brief.sides[which]
        where = f"{case_id}/{which}"
        ids = {c.id for c in side.clues}
        for clue in side.clues:
            w = f"{where}/{clue.id}"
            sworn = open_side.affidavit[clue.strikes.para - 1]
            if clue.strikes.struck.rstrip(".") not in sworn:
                bad.append(f"{w}: the struck words are not in paragraph {clue.strikes.para}")
            for truth in (clue.damaging, clue.harmless):
                if any(s not in truth.headline for s in truth.strong):
                    bad.append(f"{w}: a strong word is not in the headline")
            for key in clue.keys:
                for q in key.like:
                    v = await judge(brief, which, side, q, None, [])
                    if f"{clue.id}.{key.id}" not in v.refs:
                        bad.append(f"{w}.{key.id}: its own example does not meet it: {q} -> {v.refs or v.several}")
            # the approved test questions, in order, open the clue when it is damaging and explain it when it is not
            for damaging, want in (([clue.id], "opened"), ([], "explained")):
                state = witness.State(damaging=list(damaging))
                kinds = [(await witness.answer(case_id, which, state, q, None, [])).kind for q in clue.questions]
                if want not in kinds:
                    bad.append(f"{w}: its test questions give {kinds}, not {want}")
        for q in hidden.nothing.get(which, []):
            v = await judge(brief, which, side, q, None, [])
            if v.refs:
                bad.append(f"{where}: should meet nothing: {q} -> {v.refs}")
        for group in [*side.links.one_of, *side.links.implies]:
            if not set(group) <= ids:
                bad.append(f"{where}: a link names a clue that does not exist")
        # nothing in the open brief gives a hidden truth away, and the model is never told one
        try:
            guard.check(brief.model_dump(), side, set(), [])
        except guard.Leak as leak:
            bad.append(f"{where}: the brief gives away {leak}")
        try:
            model.check_blind(model.mark_text(brief, which, side, "x", None, []), side, "x", [])
        except model.NotBlind as leak:
            bad.append(f"{where}: the model would be told {leak}")
        for doc_id in open_side.documents:
            if brief.document(doc_id) is None:
                bad.append(f"{where}: no document {doc_id}")
        if not draw.possible(side):
            bad.append(f"{where}: no consistent set of truths")
        if "quick" in brief.modes:
            for chosen in draw.possible(side):
                levels = sorted(side.clue(c).level for c in chosen)
                if levels != ["easy", "hard", "medium"]:
                    bad.append(f"{where}: a draw of {sorted(chosen)} is not one easy, one medium and one hard clue")
    if set(hidden.sides) == {"a", "b"}:
        draw.pair(hidden, random.Random(1))
    return bad


def solo_problems(solo: SoloCase) -> list[str]:
    """The links between the witnesses of a Solo Case must name real clues and leave at least one draw."""
    sides = []
    for w in solo.witnesses:
        if w.side not in library.brief(w.case).sides:
            return [f"{solo.id}: {w.case} has no side {w.side}"]
        sides.append(vault.side(w.case, w.side))
    known = {f"{i}.{c.id}" for i, side in enumerate(sides) for c in side.clues}
    wrong = [ref for link in solo.same for ref in link if ref not in known]
    if wrong:
        return [f"{solo.id}: a link names {ref}, which does not exist" for ref in wrong]
    return [] if draw.linked([draw.possible(s) for s in sides], solo.same) else [f"{solo.id}: no draw satisfies its links"]


async def close_failing_cases() -> None:
    """At the start of the server: a case that fails is taken out, with the reason in the log."""
    for case_id in list(library.briefs()):
        found = await asyncio.create_task(problems(case_id))  # its own task, so that the offline switch stays inside
        if found:
            log.error("Case %s is not served: %s", case_id, "; ".join(found))
            library.briefs().pop(case_id)
    for solo in library.solos():
        if bad := solo_problems(solo):
            log.error("Solo Case %s is not served: %s", solo.id, "; ".join(bad))
            library.closed_solos.add(solo.id)


async def main() -> int:
    failed = 0
    for case_id in library.briefs():
        found = await problems(case_id)
        failed += len(found)
        print(f"{'FAIL' if found else 'pass'}  {case_id}")
        for line in found:
            print("      " + line)
    for solo in library.solos():
        bad = solo_problems(solo)
        failed += len(bad)
        print(f"{'FAIL' if bad else 'pass'}  {solo.id}" + "".join(f"\n      {line}" for line in bad))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
