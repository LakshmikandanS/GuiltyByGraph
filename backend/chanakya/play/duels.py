"""Duels. Two players, one case, opposite sides, the same truths, the server's clock.

A duel lives in memory while it is played and is saved after every change, so a restart loses nothing.
kind "live" and "practice": both seats move together. "challenge": each seat has its own time. "prepared": starts near its end.
"""

from __future__ import annotations

import asyncio
import logging
import secrets
from collections import defaultdict
from collections.abc import Awaitable, Callable
from typing import Any

from chanakya import db, players
from chanakya.cases import library, vault
from chanakya.engine import conduct, draw, model
from chanakya.engine.witness import CONTRADICTION, INNOCENT, INSULT, MOST_INNOCENT, POINTS, PUT
from chanakya.play import common, progress, results
from chanakya.play.modes import CHALLENGE_S, HOLD_S, LATE_S, LOBBY_S, MODES, PREPARED_CLOCK_S, QUIET_S, SHOW_S, START_S

log = logging.getLogger("chanakya")
db.register("CREATE TABLE IF NOT EXISTS duels (code TEXT PRIMARY KEY, phase TEXT NOT NULL, data TEXT NOT NULL, created_at REAL NOT NULL);")
db.register("CREATE TABLE IF NOT EXISTS seats (code TEXT NOT NULL, player_id TEXT NOT NULL, side TEXT NOT NULL, PRIMARY KEY (code, player_id));")

Duel = dict[str, Any]
Seat = dict[str, Any]
QUICK = MODES["quick"]
LAST_STEP = 8  # count, extras, six cards, winner
REACTIONS = ["Well asked.", "Objection!", "I did not see that coming.", "Good luck.", "Nerves of steel.", "The court is amused."]
_live: dict[str, Duel] = {}
_locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
_moving: set[str] = set()
listeners: list[Callable[[Duel], Awaitable[None]]] = []
now = db.now


def other(side: str) -> str:
    return "b" if side == "a" else "a"


# ------------------------------------------------------------------ making, saving, finding


def _seat(state: list[str] | frozenset[str]) -> Seat:
    return {
        "player": None, "name": None, "practice": False, "ready": False, "phase": "lobby", "ends": None, "state": common.new_state(state), "turns": [],
        "left": float(QUICK.clock_s), "mark": None, "asking": False, "held": 0.0, "seen": 0.0, "gave_up": False, "step": 0, "zero_at": None,
        "news": None, "reaction": None, "bot_next": 0,
    }  # fmt: skip


def _next_case(player: players.Player | None) -> str:
    """The case this player has not met for the longest time. The open sample comes last, because anyone can read its answers."""
    rows = db.all("SELECT d.data, d.created_at FROM duels d JOIN seats s ON s.code = d.code WHERE s.player_id = ?", player["id"]) if player else []
    last = {}
    for row in rows:
        case = db.loads(row["data"])["case"]
        last[case] = max(last.get(case, 0.0), row["created_at"])
    return min(library.for_mode("quick"), key=lambda b: (last.get(b.id, 0.0), b.open)).id


def create(kind: str, player: players.Player | None, case_id: str | None = None, side: str = "a") -> Duel:
    case_id = case_id or _next_case(player)
    hidden = vault.hidden(case_id)
    model.prepare(library.brief(case_id), hidden.sides)
    drawn = draw.pair(hidden)
    code = "".join(secrets.choice("ABCDEFGHJKMNPQRSTUVWXYZ23456789") for _ in range(5))
    d: Duel = {
        "code": code, "kind": kind, "case": case_id, "created": now(), "expires": now() + CHALLENGE_S if kind == "challenge" else None,
        "seats": {s: _seat(drawn[s]) for s in ("a", "b")}, "reason": None, "rematch": None, "v": 0, "owner": player["id"] if player else None,
    }  # fmt: skip
    db.run("INSERT INTO duels VALUES (?,?,?,?)", code, "open", db.dumps(d), now())
    _live[code] = d
    common.event(code, "created", duel=kind, case=case_id)
    if player:
        sit(d, player, side)
    if kind == "practice":
        bot = d["seats"][other(side)]
        bot |= {"player": "practice", "name": "Practice opponent", "practice": True, "ready": True, "seen": now()}
        _both(d, "reading", QUICK.reading_s)
    if kind == "challenge" and player:
        _one(d["seats"][side], "reading", QUICK.reading_s)
    save(d)
    return d


def save(d: Duel) -> None:
    d["v"] += 1
    db.run("UPDATE duels SET phase = ?, data = ? WHERE code = ?", "over" if over(d) else "open", db.dumps(d), d["code"])


def over(d: Duel) -> bool:
    return all(s["phase"] in ("done", "cancelled") for s in d["seats"].values())


def find(code: str) -> Duel:
    code = code.upper().strip()
    if code not in _live:
        row = db.one("SELECT data FROM duels WHERE code = ?", code)
        if row is None:
            raise players.error(404, "no_duel", "No duel has this code. Check the letters.")
        _live[code] = db.loads(row["data"])
    return _live[code]


def seat_of(d: Duel, player_id: str) -> str | None:
    return next((s for s, seat in d["seats"].items() if seat["player"] == player_id), None)


def my_side(d: Duel, player_id: str) -> str:
    side = seat_of(d, player_id)
    if side is None:
        raise players.error(403, "not_seated", "You are not part of this duel.")
    return side


def sit(d: Duel, player: players.Player, side: str) -> None:
    d["seats"][side] |= {"player": player["id"], "name": player["name"], "seen": now()}
    db.run("INSERT OR IGNORE INTO seats VALUES (?,?,?)", d["code"], player["id"], side)
    common.event(d["code"], "joined", side=side)


def _unique_names(d: Duel) -> None:
    a, b = d["seats"]["a"], d["seats"]["b"]
    if a["name"] and a["name"] == b["name"]:
        b["name"] = f"{b['name']} (2)"


def join(d: Duel, player: players.Player) -> str:
    mine = seat_of(d, player["id"])
    if mine:
        _begin_rematch(d)
        return mine
    free = [s for s in ("a", "b") if d["seats"][s]["player"] is None]
    if not free or d["reason"]:
        raise players.error(409, "full", "This duel already has two players.")
    sit(d, player, free[0])
    _unique_names(d)
    if d["kind"] == "challenge":
        _one(d["seats"][free[0]], "reading", QUICK.reading_s)
    elif len(free) == 1:
        if d["kind"] == "prepared":
            _both(d, "starting", START_S + 5)
        else:
            _both(d, "reading", QUICK.reading_s)
    save(d)
    return free[0]


# ------------------------------------------------------------------ phases and the clock


def _one(seat: Seat, phase: str, seconds: float | None) -> None:
    seat["phase"], seat["ends"] = phase, now() + seconds if seconds else None
    if phase == "questioning":
        seat["mark"] = now()


def _both(d: Duel, phase: str, seconds: float | None) -> None:
    for seat in d["seats"].values():
        _one(seat, phase, seconds)
    common.event(d["code"], phase)


def settle(seat: Seat, t: float) -> None:
    """Takes the time since the last look off the clock, except time that is protected."""
    if seat["phase"] != "questioning" or seat["asking"] or seat["mark"] is None or t <= seat["mark"]:
        return
    spent = t - seat["mark"]
    if t - seat["seen"] > QUIET_S and not seat["practice"]:  # the connection is lost: hold the clock from the last contact
        lost = min(t - max(seat["mark"], seat["seen"]), HOLD_S - seat["held"])
        seat["held"] += max(0.0, lost)
        spent -= max(0.0, lost)
    seat["left"], seat["mark"] = max(0.0, seat["left"] - spent), t
    if seat["left"] <= 0 and seat["zero_at"] is None:
        seat["zero_at"] = t


def running(seat: Seat, t: float) -> bool:
    lost = t - seat["seen"] > QUIET_S and seat["held"] < HOLD_S and not seat["practice"]
    return seat["phase"] == "questioning" and not seat["asking"] and seat["mark"] is not None and seat["mark"] <= t and seat["left"] > 0 and not lost


def _finished(d: Duel, side: str) -> None:
    seat = d["seats"][side]
    _one(seat, "waiting", None)
    common.event(d["code"], "finished", side=side, score=seat["state"]["score"])
    if not seat["practice"] and seat["player"] and seat["turns"]:
        players.practised(seat["player"])
        if d["kind"] != "prepared":  # it starts near its end, for the show
            part = {"case": d["case"], "side": side, "turns": seat["turns"], "state": seat["state"]}
            progress.finished(seat["player"], "quick", f"{d['code']}.{side}", d["case"], [part], not seat["gave_up"], seat["left"] / QUICK.clock_s)
    if all(s["phase"] in ("waiting", "done") for s in d["seats"].values()):
        _both(d, "done", None)


def advance(d: Duel, t: float) -> bool:
    """Moves the duel on to time t. Returns True when something changed that the players must see."""
    before = [(s["phase"], running(s, t), s["ends"]) for s in d["seats"].values()], d["reason"], d.get("_ran")
    seats = d["seats"]
    if d["kind"] == "challenge" and not over(d) and t > d["expires"]:
        for seat in seats.values():
            _one(seat, "done" if seat["phase"] == "waiting" else "cancelled", None)
        d["reason"] = "The 48 hours are over."
    if d["kind"] in ("live", "prepared") and seats["a"]["phase"] == "lobby" and t > d["created"] + LOBBY_S:
        d["reason"] = "Nobody joined within an hour."
        _both(d, "cancelled", None)
    groups = [[s] for s in seats.values()] if d["kind"] == "challenge" else [list(seats.values())]
    for group in groups:
        phase = group[0]["phase"]
        if phase == "reading" and (all(s["ready"] for s in group) or t >= group[0]["ends"]):
            for s in group:
                _one(s, "starting", START_S)
        elif phase == "starting" and t >= group[0]["ends"]:
            for s in group:
                _one(s, "questioning", None)
                s["started"] = t
    for side, seat in seats.items():
        settle(seat, t)
        if seat["phase"] != "questioning" or seat["asking"]:
            continue
        out_of_questions = len(seat["turns"]) >= QUICK.questions and t >= seat["mark"]
        if out_of_questions or seat["zero_at"] and t > seat["zero_at"] + LATE_S or seat["gave_up"]:
            _finished(d, side)
    after = [(s["phase"], running(s, t), s["ends"]) for s in seats.values()]
    d["_ran"] = [[r, t - s["seen"] <= QUIET_S] for (_, r, _), s in zip(after, seats.values())]
    return (after, d["reason"]) != before[:2] or before[2] != d["_ran"]


async def move(d: Duel) -> None:
    """One step of the game: phases, clocks, the practice opponent. Safe to call at any time."""
    if d["code"] in _moving:
        return
    _moving.add(d["code"])
    try:
        changed = advance(d, now())
        changed = await _practice(d) or changed
        if changed:
            save(d)
            await tell(d)
    finally:
        _moving.discard(d["code"])


async def tell(d: Duel) -> None:
    for listen in listeners:
        await listen(d)


async def _practice(d: Duel) -> bool:
    """The practice opponent asks the questions its professor approved, one after another, at fixed times."""
    if d["kind"] != "practice":
        return False
    side = next(s for s, seat in d["seats"].items() if seat["practice"])
    seat, plan, changed = d["seats"][side], vault.side(d["case"], side).practice, False
    while seat["phase"] == "questioning":
        if seat["bot_next"] >= len(plan):
            seat["gave_up"] = False
            _finished(d, side)
            return True
        at, document, text = plan[seat["bot_next"]]
        if now() < seat["started"] + at and d["seats"][other(side)]["phase"] == "questioning":
            break
        seat["bot_next"] += 1
        await _answer(d, side, f"practice-{seat['bot_next']}", text, document or None)
        changed = True
    return changed


# ------------------------------------------------------------------ questions


async def _answer(d: Duel, side: str, key: str, text: str, document: str | None) -> dict[str, Any]:
    seat = d["seats"][side]
    turn = await common.put_question(d["case"], side, seat, f"{d['code']}.{side}", key, text, common.document_or_none(d["case"], side, document), True)
    if turn["kind"] == "opened" and d["kind"] != "challenge":
        witness = library.brief(d["case"]).sides[side].witness.name
        d["seats"][other(side)]["news"] = {"id": int(now() * 1000), "text": f"{seat['name']} got an admission from your witness, {witness}"}
    return turn


async def ask(d: Duel, side: str, key: str, text: str, document: str | None) -> dict[str, Any]:
    async with _locks[f"{d['code']}.{side}"]:
        seat = d["seats"][side]
        t = now()
        touch(d, side)
        old = next((x for x in seat["turns"] if x["key"] == key), None)
        if old:
            return {"turn": common.turn_view(old), "refused": None, "view": view(d, side)}
        advance(d, t)
        late = seat["zero_at"] is not None and t <= seat["zero_at"] + LATE_S
        if seat["phase"] != "questioning" or len(seat["turns"]) >= QUICK.questions or (seat["left"] <= 0 and not late):
            raise players.error(409, "not_now", "Questions are closed.")
        no = conduct.refused(text)
        if no:
            return {"turn": None, "refused": no, "view": view(d, side)}
        seat["asking"] = True
        save(d)
        await tell(d)
        try:
            turn = await _answer(d, side, key, text, document)
        finally:
            seat["asking"] = False
            seat["mark"] = now() + SHOW_S  # the clock stands while the answer is read
        save(d)
        await tell(d)
        return {"turn": common.turn_view(turn), "refused": None, "view": view(d, side)}


def touch(d: Duel, side: str) -> None:
    """The player is here. Time without contact has been settled first."""
    seat = d["seats"][side]
    settle(seat, now())
    seat["seen"] = now()


async def ready(d: Duel, side: str) -> None:
    if d["seats"][side]["phase"] == "reading":
        d["seats"][side]["ready"] = True
        await move(d)
        save(d)
        await tell(d)


async def leave(d: Duel, side: str) -> None:
    seat = d["seats"][side]
    if seat["phase"] == "lobby":
        d["reason"] = "The duel was closed."
        _both(d, "cancelled", None)
    elif seat["phase"] in ("reading", "starting") and d["kind"] in ("live", "practice"):
        d["reason"] = f"{seat['name']} left before the start."
        _both(d, "cancelled", None)
    elif seat["phase"] in ("reading", "starting", "questioning"):
        seat["gave_up"] = True
        _finished(d, side)
    save(d)
    await tell(d)


async def react(d: Duel, side: str, n: int) -> None:
    if 0 <= n < len(REACTIONS) and not d["seats"][other(side)]["practice"]:
        d["seats"][other(side)]["reaction"] = {"id": int(now() * 1000), "text": REACTIONS[n]}
        save(d)
        await tell(d)


# ------------------------------------------------------------------ views


def _public_seat(d: Duel, side: str, hide: bool) -> dict[str, Any]:
    seat, t = d["seats"][side], now()
    return {
        "name": seat["name"], "actsFor": library.brief(d["case"]).sides[side].acts_for, "admissions": 0 if hide else len(seat["state"]["opened"]),
        "connected": seat["practice"] or seat["phase"] == "done" or t - seat["seen"] <= QUIET_S, "ready": seat["ready"], "finished": seat["phase"] in ("waiting", "done"),
        "practice": seat["practice"],
    }  # fmt: skip


def view(d: Duel, side: str) -> dict[str, Any]:
    t, seat, them = now(), d["seats"][side], d["seats"][other(side)]
    settle(seat, t)
    phase = seat["phase"]
    out = {
        "code": d["code"], "kind": d["kind"], "title": library.brief(d["case"]).title, "phase": phase, "serverNow": int(t * 1000),
        "phaseEndsAt": int(seat["ends"] * 1000) if seat["ends"] else None, "expiresAt": int(d["expires"] * 1000) if d["expires"] else None,
        "you": _public_seat(d, side, False) | {
            "side": side, "clockMs": int(seat["left"] * 1000), "clockRunning": running(seat, t), "questionsUsed": len(seat["turns"]),
            "questionsMax": QUICK.questions, "score": seat["state"]["score"],
        },
        "opponent": _public_seat(d, other(side), d["kind"] == "challenge" and phase != "done") if them["player"] else None,
        "brief": common.brief_view(d["case"], side) if phase not in ("lobby", "cancelled") else None,
        "mood": seat["turns"][-1]["mood"] if seat["turns"] else "calm", "turns": [common.turn_view(x) for x in seat["turns"]],
        "news": seat["news"], "reaction": seat["reaction"], "waiting": seat["asking"], "holdLeft": max(0, round(HOLD_S - seat["held"])),
        "reason": d["reason"], "rematchCode": d["rematch"],
    }  # fmt: skip
    return out if phase == "done" else common.checked(out, d["case"], side, seat)


def invite(d: Duel) -> dict[str, Any]:
    taken = [s for s in d["seats"].values() if s["player"]]
    free = next((s for s in ("a", "b") if d["seats"][s]["player"] is None), None)
    b = library.brief(d["case"])
    return {
        "title": b.title, "from": taken[0]["name"] if taken else None, "actsFor": b.sides[free].acts_for if free else None, "kind": d["kind"],
        "expiresAt": int(d["expires"] * 1000) if d["expires"] else None, "full": free is None or d["reason"] is not None,
    }  # fmt: skip


# ------------------------------------------------------------------ the end


def winner(d: Duel) -> tuple[str | None, str]:
    """Who won, and why in one sentence."""
    a, b = d["seats"]["a"], d["seats"]["b"]
    out = {s: d["seats"][s]["gave_up"] or not d["seats"][s]["turns"] for s in ("a", "b")}
    if out["a"] != out["b"]:
        gone = "a" if out["a"] else "b"
        seat = d["seats"][gone]
        return other(gone), f"{seat['name']} {'gave up' if seat['gave_up'] else 'asked no question'}."
    sa, sb = a["state"]["score"], b["state"]["score"]
    if sa != sb:
        return ("a", _why(d, "a")) if sa > sb else ("b", _why(d, "b"))
    da, db_ = (sum(POINTS[vault.side(d["case"], s).clue(c).level] for c in d["seats"][s]["state"]["opened"]) for s in ("a", "b"))
    if da != db_:
        return ("a" if da > db_ else "b"), "Equal points, but more of them came from hidden details."
    qa, qb = _questions_to_score(a), _questions_to_score(b)
    if qa != qb:
        return ("a" if qa < qb else "b"), "Equal points, but reached with fewer questions."
    return None, "Equal points, equal details, equal questions."


def _why(d: Duel, won: str) -> str:
    """Where the difference in points came from."""
    mine, theirs = (d["seats"][s]["state"]["opened"] for s in (won, other(won)))
    if len(mine) > len(theirs):
        count = {1: "One hidden detail", 2: "Two hidden details", 3: "All three hidden details"}[len(mine)]
        return f"{count} against {['none', 'one', 'two'][len(theirs)]}."
    points = [sum(POINTS[vault.side(d["case"], s).clue(c).level] for c in d["seats"][s]["state"]["opened"]) for s in (won, other(won))]
    if points[0] > points[1]:
        return "The details opened were harder to find." if len(mine) == len(theirs) else "Fewer details, but harder ones."
    return "The small points made the difference."


def _questions_to_score(seat: Seat) -> int:
    return max((t["n"] for t in seat["turns"] if t["points"] > 0), default=0)


def reveal(d: Duel, side: str) -> dict[str, Any]:
    """Only the step that has turned is sent. The next card is not in the answer."""
    if d["seats"][side]["phase"] != "done":
        raise players.error(409, "open", "The reveal opens when both players are finished.")
    foe = other(side)
    brief = library.brief(d["case"])
    order = {s: results.damaging_in_order(d["case"], s, d["seats"][s]["state"]["damaging"]) for s in (side, foe)}
    cards = [(s, clue) for pair in zip(order[side], order[foe]) for s, clue in zip((side, foe), pair)]
    step = min(d["seats"][side]["step"], len(cards) + 2)
    kind = "count" if step == 0 else "extras" if step == 1 else "winner" if step == len(cards) + 2 else "card"
    turned = len(cards) if kind == "winner" else max(0, step - 1)

    def seat_view(s: str) -> dict[str, Any]:
        seat = d["seats"][s]
        still = sum(POINTS[c.level] for who, c in cards[turned:] if who == s and c.id in seat["state"]["opened"])
        shown = seat["state"]["score"] if kind == "winner" else max(0, seat["state"]["score"] - still)
        return {"name": seat["name"], "actsFor": brief.sides[s].acts_for, "admissions": len(seat["state"]["opened"]), "points": shown if step else 0}

    you, them = seat_view(side), seat_view(foe)
    out: dict[str, Any] = {
        "code": d["code"], "title": brief.title, "step": kind, "you": you, "them": them, "extras": _extras(d, side) if step else [],
        "card": None, "soFar": {"you": you["points"], "them": them["points"]}, "winner": None,
    }  # fmt: skip
    if kind == "card":
        who, clue = cards[step - 2]
        out["card"] = results.reveal_card(d["case"], who, clue, d["seats"][who]["turns"]) | {
            "n": step - 1, "of": len(cards), "hunter": "you" if who == side else "them", "hunterName": d["seats"][who]["name"],
        }  # fmt: skip
    if kind == "winner":
        out["winner"] = _winner_view(d, side, order[side], you, them)
    return out


def _extras(d: Duel, side: str) -> list[dict[str, Any]]:
    a, b = d["seats"][side], d["seats"][other(side)]

    def row(label: str, count: Callable[[Seat], int]) -> dict[str, Any]:
        return {"label": label, "you": count(a), "them": count(b)}

    return [
        row("Two statements that conflict", lambda s: CONTRADICTION if s["state"]["contradiction"] else 0),
        row("Your side’s case put to the witness", lambda s: PUT if s["state"]["puts"] else 0),
        row("Innocent clues ruled out", lambda s: INNOCENT * min(MOST_INNOCENT, len(s["state"]["explained"]))),
        row("Stopped by the court", lambda s: INSULT * sum(1 for t in s["turns"] if t["kind"] == "court")),
    ]


def _winner_view(d: Duel, side: str, mine: list[Any], you: dict[str, Any], them: dict[str, Any]) -> dict[str, Any]:
    won, why = winner(d)
    result = "draw" if won is None else "won" if won == side else "lost"
    score = f"{max(you['points'], them['points'])} to {min(you['points'], them['points'])}"
    headline = {"draw": f"A draw, {you['points']} all", "won": f"You won, {score}", "lost": f"{them['name']} won, {score}"}[result]
    if won and (d["seats"][won]["state"]["score"] < d["seats"][other(won)]["state"]["score"]):
        headline = "You won" if won == side else f"{them['name']} won"
    best = d["seats"][won or side]["state"]["opened"]
    clues = [vault.side(d["case"], won or side).clue(c) for c in best]
    top = max(clues, key=lambda c: POINTS[c.level], default=None)
    missed = next((c for c in mine if c.id not in d["seats"][side]["state"]["opened"]), None)
    return {
        "result": result, "headline": headline, "detail": top.name if top and won else None, "why": why,
        "tryNow": {"clue": missed.name, "questions": missed.questions[:2]} if missed else None,
        "rematch": d["kind"] in ("live", "practice"), "earned": progress.earned(d["seats"][side]["player"], f"{d['code']}.{side}"),
    }  # fmt: skip


def reveal_next(d: Duel, side: str) -> dict[str, Any]:
    reveal(d, side)
    d["seats"][side]["step"] = min(d["seats"][side]["step"] + 1, LAST_STEP)
    save(d)
    return reveal(d, side)


def report(d: Duel, side: str) -> dict[str, Any]:
    seat = d["seats"][side]
    if seat["phase"] != "done":
        raise players.error(409, "open", "The report opens when both players are finished.")
    n = len(seat["state"]["opened"])
    part = results.Part(d["code"], d["case"], side, seat["state"]["damaging"], seat["turns"])
    return results.report(library.brief(d["case"]).title, [part], [f"You opened {n} of 3", "hidden details"], [])


def rematch(d: Duel, side: str, player: players.Player) -> Duel:
    """Sides swapped, truths drawn again."""
    if d["seats"][side]["phase"] != "done" or d["kind"] not in ("live", "practice"):
        raise players.error(409, "open", "Finish this duel first.")
    if d["kind"] == "practice":
        return create("practice", player, d["case"], other(side))
    if d["rematch"]:
        new = find(d["rematch"])
        join(new, player)
        return new
    new = create("live", player, d["case"], other(side))
    foe = d["seats"][other(side)]
    sit(new, {"id": foe["player"], "name": foe["name"]}, side)
    new["seats"][side]["seen"] = 0.0
    new["invited"] = foe["player"]
    save(new)
    d["rematch"] = new["code"]
    save(d)
    return new


def _begin_rematch(d: Duel) -> None:
    if d.get("invited") and d["seats"]["a"]["phase"] == "lobby":
        d["invited"] = None
        _both(d, "reading", QUICK.reading_s)
        save(d)


async def prepared() -> Duel:
    """A duel in which both sides have asked six questions. Two are left on each side."""
    case = next(b for b in library.for_mode("quick") if vault.side(b.id, "a").prepared)
    d = create("prepared", None, case.id)
    for side, seat in d["seats"].items():
        hidden = vault.side(case.id, side)
        seat["state"] = common.new_state(hidden.prepared_draw)
        for n, (document, text) in enumerate(hidden.prepared):
            await common.put_question(case.id, side, seat, f"{d['code']}.{side}", f"prepared-{n}", text, document or None, True)
        seat["left"] = float(PREPARED_CLOCK_S)
    save(d)
    return d


def stage(d: Duel, base_url: str) -> dict[str, Any]:
    t, b = now(), library.brief(d["case"])
    seats = []
    for side, seat in d["seats"].items():
        settle(seat, t)
        seats.append(None if not seat["player"] else {
            "side": side, "name": seat["name"], "actsFor": b.sides[side].acts_for, "witness": b.sides[side].witness.model_dump(),
            "mood": seat["turns"][-1]["mood"] if seat["turns"] else "calm", "clockMs": int(seat["left"] * 1000), "clockRunning": running(seat, t),
            "admissions": len(seat["state"]["opened"]), "questionsLeft": QUICK.questions - len(seat["turns"]),
            "connected": seat["practice"] or seat["phase"] == "done" or t - seat["seen"] <= QUIET_S, "finished": seat["phase"] in ("waiting", "done"),
            "last": common.turn_view(seat["turns"][-1]) if seat["turns"] else None,
        })  # fmt: skip
    phases = {s["phase"] for s in d["seats"].values()}
    phase = "questioning" if "questioning" in phases else d["seats"]["a"]["phase"]
    told = phase == "done" and any(s["step"] >= LAST_STEP for s in d["seats"].values())  # not before a player has seen it
    won, _ = winner(d) if told else (None, "")
    ends = d["seats"]["a"]["ends"]
    return {
        "code": d["code"], "title": b.title, "phase": phase, "serverNow": int(t * 1000), "phaseEndsAt": int(ends * 1000) if ends else None,
        "joinUrl": f"{base_url}/d/{d['code']}", "seats": seats, "winner": d["seats"][won]["name"] if won else None,
    }  # fmt: skip


async def clockwork() -> None:
    """Runs as long as the server. Twice a second it moves every duel that is being played."""
    for row in db.all("SELECT code, data FROM duels WHERE phase = 'open'"):
        _live[row["code"]] = db.loads(row["data"])
        for seat in _live[row["code"]]["seats"].values():
            seat["asking"] = False
            if seat["mark"]:
                seat["mark"] = max(seat["mark"], now())  # time while the server was down is given back
    while True:
        for code, d in list(_live.items()):
            if over(d):
                continue
            try:
                await move(d)
            except Exception:  # noqa: BLE001
                log.exception("duel %s", code)
        await asyncio.sleep(0.5)
