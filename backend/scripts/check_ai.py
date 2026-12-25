"""Checks the AI model with real calls: does it answer, does it read better than the built-in reader, how fast, what does it cost.

Run it with "python start.py ai local" or "python start.py ai". It makes about 150 short calls. Exit codes: 0 good, 1 a problem, 3 the key was refused.
"""

from __future__ import annotations

import asyncio
import logging
import os
import sys
import time
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
logging.basicConfig(level=logging.ERROR)

from chanakya.cases import library, vault  # noqa: E402
from chanakya.engine import model  # noqa: E402
from chanakya.engine.judge import judge  # noqa: E402

TESTS = Path(__file__).resolve().parents[1] / "tests"
PRICES = {"claude-haiku-5-5": (0.10, 0.50)}  # US dollars for a million tokens, sent and received, December 2026
AT_ONCE = 4


class Timed:
    """The game's own reader. It also waits its turn, tries again when the account is limited, and keeps the times."""

    seconds = 3600.0  # here a slow answer is measured, not cut off. Waiting in line counts too

    def __init__(self, inner: model.Reader) -> None:
        self.inner, self.name, self.local, self.times, self.errors = inner, inner.name, inner.local, [], []
        self.questions: list[float] = []  # a local model may be asked more than once about one question
        self.gate = asyncio.Semaphore(1 if inner.local else AT_ONCE)
        if inner.local:
            inner.client.timeout = 180
        else:
            inner.client = inner.client.with_options(max_retries=5, timeout=30)

    async def ask(self, system: str, text: str, schema: dict) -> str:
        async with self.gate:
            start = time.monotonic()
            try:
                answer = await self.inner.ask(system, text, schema)
            except Exception as exc:
                self.errors.append(model.why(exc)[0])
                raise
            self.times.append(time.monotonic() - start)
            return answer


async def read(rows: list, use: Timed | None) -> list[list[str]]:
    async def one(case_id: str, which: str, document: str, text: str) -> list[str]:
        v = await judge(library.brief(case_id), which, vault.side(case_id, which), text, document or None, [])
        return v.refs

    model.reader = lambda: use
    if use and use.local:  # one after the other, as in a game, to time each question
        found = []
        for n, r in enumerate(rows, 1):
            start = time.monotonic()
            found.append(await one(*r[:4]))
            use.questions.append(time.monotonic() - start)
            if n % 20 == 0:
                print(f"  {n} of {len(rows)} read", flush=True)
        return found
    return await asyncio.gather(*(one(*r[:4]) for r in rows))


def marks(rows: list, found: list[list[str]]) -> tuple[int, int]:
    """Right: every key it should meet, and none from another clue. Wrong: a key from a clue it was not about."""
    right = wrong = 0
    for (*_, want), refs in zip(rows, found, strict=True):
        clues = {r.split(".")[0] for r in refs} - {"put", "contradiction"}  # these two are not clues
        other = clues - {w.split(".")[0] for w in want}
        wrong += bool(other)
        right += not other and set(want) <= set(refs)
    return right, wrong


async def main() -> int:
    inner = model.configured()
    if inner is None:
        print("No AI model is set. Run: python start.py ai local")
        return 1
    limit = inner.seconds
    ai = Timed(inner)
    print(f"\nAsking {ai.name} one question ...")
    try:
        await ai.ask(model.CONFIRM, "QUESTION\n<question>Did you sign it?</question>\n\nSTATEMENTS\n1. The question asks about signing.", model.CONFIRM_SCHEMA)
    except Exception as exc:  # noqa: BLE001
        print(f"It does not work yet. {model.why(exc)[0]}\nThe game still runs with the built-in reader.")
        return 3 if getattr(exc, "status_code", None) == 401 else 1

    unseen = [[c, *r] for c, rows in yaml.safe_load((TESTS / "unseen.yaml").read_text("utf-8")).items() for r in rows]
    tricks = [["ram-v-sita", "a", "", t, []] for t in yaml.safe_load((TESTS / "tricks.yaml").read_text("utf-8"))]
    print(f"It answers. Now {len(unseen)} new questions and {len(tricks)} tricks. This takes {'some minutes' if ai.local else 'a minute or two'} ...")
    alone = marks(unseen, await read(unseen, None))
    together = marks(unseen, await read(unseen, ai))
    fooled = [t[3] for t, refs in zip(tricks, await read(tricks, ai), strict=True) if refs]

    times, label = sorted(ai.questions or ai.times), "One question" if ai.local else "One call    "
    print(f"\n                      right     wrong clue\n  Built-in reader     {alone[0]:2} of {len(unseen)}  {alone[1]}\n  With the AI         {together[0]:2} of {len(unseen)}  {together[1]}")
    print(f"  Tricks that worked  {len(fooled)} of {len(tricks)}" + "".join(f"\n    {t}" for t in fooled))
    print(f"  {label}        {times[len(times) // 2]:.1f} s in the middle, {sum(t > limit for t in times)} of {len(times)} slower than the {limit:.0f} s the game waits")
    sent, received = ai.inner.tokens
    if ai.local:
        print("  Cost                nothing. The model runs on this computer")
    elif ai.name in PRICES:
        cost = (sent * PRICES[ai.name][0] + received * PRICES[ai.name][1]) / 1e6
        print(f"  Cost                about ${cost:.3f} for this check, ${cost / (len(unseen) + len(tricks)) * 1000:.2f} for 1,000 questions")
    else:
        print(f"  Tokens              {sent} sent, {received} received")
    if ai.errors:
        print(f"  Calls that failed   {len(ai.errors)}: {', '.join(sorted(set(ai.errors)))}")
    good = together[0] > alone[0] and together[1] <= alone[1] and not fooled and not ai.errors
    print("\nThe AI is on and reads better. Start the game with: python start.py" if good else "\nThe AI answers, but the numbers above need a look before you rely on it. To switch it off, delete its line in .env.")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
