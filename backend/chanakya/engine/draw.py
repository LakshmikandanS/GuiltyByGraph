"""Draws which clues are damaging this time. Everything else on that side is innocent."""

from __future__ import annotations

import itertools
import random

from chanakya.cases.format import Hidden, HiddenSide


def possible(side: HiddenSide) -> list[frozenset[str]]:
    """Every set of damaging clues that keeps the witness consistent."""
    ids = [c.id for c in side.clues]
    fixed = [set(group) for group in side.links.one_of]
    if not fixed:
        return [frozenset(ids[:1])]
    loose = [i for i in ids if not any(i in g for g in fixed)]
    result = []
    for picks in itertools.product(*[sorted(g) for g in fixed]):
        for n in range(len(loose) + 1):
            for extra in itertools.combinations(loose, n):
                chosen = frozenset(picks) | frozenset(extra)
                if all(b in chosen for a, b in side.links.implies if a in chosen):
                    result.append(chosen)
    return result


def one(side: HiddenSide, rng: random.Random | None = None) -> frozenset[str]:
    return (rng or random.SystemRandom()).choice(possible(side))


def linked(options: list[list[frozenset[str]]], same: list[tuple[str, str]]) -> list[tuple[frozenset[str], ...]]:
    """Every draw for several witnesses together. same: pairs like ("0.daybook", "1.entry") that must agree."""
    def damaging(ref: str, drawn: tuple[frozenset[str], ...]) -> bool:
        seat, clue = ref.split(".")
        return clue in drawn[int(seat)]

    return [d for d in itertools.product(*options) if all(damaging(a, d) == damaging(b, d) for a, b in same)]


def pair(case: Hidden, rng: random.Random | None = None) -> dict[str, frozenset[str]]:
    """Both sides of one match. Both players always play the same truths."""
    rng = rng or random.SystemRandom()
    options = [
        {"a": a, "b": b}
        for a in possible(case.sides["a"])
        for b in possible(case.sides["b"])
        if consistent(case, {"a": a, "b": b})
    ]
    return rng.choice(options)


def consistent(case: Hidden, drawn: dict[str, frozenset[str]]) -> bool:
    def damaging(ref: str) -> bool:
        side, clue = ref.split(".")
        return clue in drawn[side]

    return all(damaging(b) for a, b in case.across if damaging(a))
