"""Classroom Live. One witness on the big screen, one class with phones, one professor with a remote.

A round takes 90 seconds: 30 to propose, 15 to pick, 15 to vote, 30 for the answer. The room lives in memory and is saved after every change.
When the network fails, the class raises hands and one phone types the question ("hands").
"""

from __future__ import annotations

import asyncio
import hmac
import logging
import random
import secrets
from typing import Any

from chanakya import db, players
from chanakya.cases import library
from chanakya.engine import conduct
from chanakya.engine.clean import clean
from chanakya.play import common, progress, results

log = logging.getLogger("chanakya")
db.register("CREATE TABLE IF NOT EXISTS rooms (code TEXT PRIMARY KEY, open INTEGER NOT NULL, data TEXT NOT NULL, created_at REAL NOT NULL);")

Room = dict[str, Any]
PROPOSE_S, PICK_S, VOTE_S, ANSWER_S = 30, 15, 15, 30
READ_S, EMPTY_S, MORE_S = 180, 5, 30
ROUNDS = {15: 6, 20: 8}
LONGEST = 120
FEW = 5  # with five people or fewer every proposal goes straight to the vote
SHOWN = 3
OPEN_S = 6 * 3600
MOST_PEOPLE = 200
_live: dict[str, Room] = {}
_moving: dict[str, asyncio.Task] = {}
_shared: dict[str, tuple[int, dict[str, Any]]] = {}
now = db.now


def cases() -> list[dict[str, Any]]:
    """Every witness a class can question."""
    out = []
    for b in library.briefs().values():
        for which, s in b.sides.items():
            out.append({"caseId": b.id, "side": which, "title": b.title, "actsFor": s.acts_for, "witness": s.witness.model_dump(), "status": b.status})
    return out


def create(player: players.Player, case_id: str, side: str, minutes: int) -> Room:
    if case_id not in library.briefs() or side not in library.brief(case_id).sides or minutes not in ROUNDS:
        raise players.error(404, "no_case", "This case is not listed.")
    while True:
        code = "".join(secrets.choice("ABCDEFGHJKMNPQRSTUVWXYZ23456789") for _ in range(4))
        if db.one("SELECT 1 AS x FROM rooms WHERE code = ?", code) is None:
            break
    seat = common.draw_seats([(case_id, side)])[0]
    r: Room = {
        "code": code, "key": secrets.token_urlsafe(12), "owner": player["id"], "case": case_id, "side": side, "seat": seat, "created": now(),
        "phase": "lobby", "step": None, "round": 0, "rounds": ROUNDS[minutes], "ends": None, "left": None, "locked": False, "hands": False,
        "people": {}, "proposals": [], "deal": {}, "picks": {}, "votes": {}, "options": [], "overrule": None, "pending": None, "asking": False,
        "note": None, "asked": [], "v": 0,
    }  # fmt: skip
    db.run("INSERT INTO rooms VALUES (?,?,?,?)", code, 1, db.dumps(r), now())
    _live[code] = r
    common.event(f"class.{code}", "created", case=case_id, side=side)
    return r


def save(r: Room) -> None:
    r["v"] += 1
    db.run("UPDATE rooms SET open = ?, data = ? WHERE code = ?", int(r["phase"] != "done"), db.dumps(r), r["code"])


def find(code: str) -> Room:
    code = code.upper().strip()
    if code not in _live:
        row = db.one("SELECT data FROM rooms WHERE code = ?", code)
        if row is None:
            raise players.error(404, "no_class", "No class has this code. Check the letters.")
        _live[code] = db.loads(row["data"])
    return _live[code]


# ------------------------------------------------------------------ the class


def join(r: Room, player: players.Player) -> None:
    if player["id"] in r["people"]:
        return
    if r["phase"] == "done":
        raise players.error(409, "over", "This class is over.")
    if r["locked"]:
        raise players.error(409, "locked", "The professor has closed the door.")
    if len(r["people"]) >= MOST_PEOPLE:
        raise players.error(409, "full", "This class is full.")
    r["people"][player["id"]] = {"proposed": []}
    save(r)


def _person(r: Room, player_id: str) -> dict[str, Any]:
    if player_id not in r["people"]:
        raise players.error(403, "not_here", "Join the class first.")
    return r["people"][player_id]


def _need(r: Room, step: str) -> None:
    if r["phase"] != "round" or r["step"] != step or r["left"] is not None or (r["ends"] and now() > r["ends"] + 1):
        raise players.error(409, "not_now", "That part of the round is over.")


_HELPERS = set("is are was were do does did has have had ca could would wo should".split())


def _same(a: str, b: str) -> bool:
    """Nearly the same words, in the same order. "You did pay" and "you did not pay" are two questions."""
    x, y = ([w for w in dict.fromkeys(clean(t).split()) if any(c.isalnum() for c in w)] for t in (a, b))
    both, either = {*x} & {*y}, {*x} | {*y}
    if any(w in ("not", "no", "never", "without") or w.endswith("nt") and w[:-2] in _HELPERS for w in either - both):
        return False
    return len(both) >= 0.8 * len(either) and [w for w in x if w in both] == [w for w in y if w in both]


def propose(r: Room, player_id: str, text: str) -> str | None:
    """Returns why the text was not taken, or None. The filter runs at once, so there is still time to write another."""
    person = _person(r, player_id)
    _need(r, "propose")
    if any(p["by"] == player_id for p in r["proposals"]):
        raise players.error(409, "one", "One question for each round.")
    if len(text.strip()) > LONGEST:
        return f"Keep it under {LONGEST} characters."
    text = conduct.mask(text)
    no = conduct.refused(text)
    if no:
        return no
    if conduct.is_insult(text) or conduct.is_for_the_machine(text):
        return "The court will not allow that. Put a proper question."
    if any(_same(text, a) for a in r["asked"]):
        return "The class has already asked that."
    if any(_same(text, p["text"]) for p in r["proposals"]):
        return "Someone has just proposed that. Try another."
    r["proposals"].append({"id": len(r["proposals"]) + 1, "by": player_id, "text": text, "blocked": False})
    person["proposed"].append(r["round"])
    common.event(f"class.{r['code']}", "proposed", round=r["round"], text=text)
    save(r)
    return None


def _allowed(r: Room) -> list[dict[str, Any]]:
    return [p for p in r["proposals"] if not p["blocked"]]


def _dealt(r: Room, player_id: str) -> list[dict[str, Any]]:
    """Three proposals for this phone: the least shown ones, never its own. Dealt when the phone asks, so a sleeping phone does not count."""
    allowed = {p["id"]: p for p in _allowed(r)}
    if player_id not in r["deal"]:
        shown = [i for d in r["deal"].values() for i in d]
        others = [i for i, p in allowed.items() if p["by"] != player_id]
        random.shuffle(others)
        r["deal"][player_id] = sorted(others, key=shown.count)[:SHOWN]
    return [allowed[i] for i in r["deal"][player_id] if i in allowed]


def pick(r: Room, player_id: str, chosen: int) -> None:
    _person(r, player_id)
    _need(r, "pick")
    if chosen not in [p["id"] for p in _dealt(r, player_id)]:
        raise players.error(409, "gone", "That question is not open.")
    r["picks"].setdefault(player_id, chosen)
    save(r)


def vote(r: Room, player_id: str, chosen: int) -> None:
    _person(r, player_id)
    _need(r, "vote")
    if chosen not in _options(r):
        raise players.error(409, "gone", "That question is not open.")
    r["votes"].setdefault(player_id, chosen)
    save(r)


def _options(r: Room) -> list[int]:
    allowed = {p["id"] for p in _allowed(r)}
    return [i for i in r["options"] if i in allowed]


def _share(r: Room, i: int) -> float:
    """Taps for each time it was shown. A question that few phones saw is not punished for it."""
    shown = sum(i in d for d in r["deal"].values())
    return sum(x == i for x in r["picks"].values()) / shown if shown else 0.0


# ------------------------------------------------------------------ the clock


def _step(r: Room, step: str, seconds: float | None) -> None:
    r["step"], r["ends"], r["left"] = step, now() + seconds if seconds else None, None


def _round(r: Room, n: int) -> None:
    r |= {"phase": "round", "round": n, "proposals": [], "deal": {}, "picks": {}, "votes": {}, "options": [], "overrule": None, "pending": None, "note": None}
    _step(r, "hands", None) if r["hands"] else _step(r, "propose", PROPOSE_S)


def _finish(r: Room) -> None:
    if r["phase"] == "done":
        return
    played = r["round"]
    with db.tx():  # one write for the whole class: two hundred would hold up every phone
        for player_id, person in r["people"].items():
            if person["proposed"]:
                players.practised(player_id)
            if played and len(set(person["proposed"])) * 2 >= played:
                progress.classroom(player_id, f"class.{r['code']}")
    r["phase"], r["step"], r["ends"], r["left"] = "done", None, None, None
    common.event(f"class.{r['code']}", "ended", rounds=played)


async def _put(r: Room, text: str) -> None:
    """The question of the class goes to the witness."""
    _step(r, "answer", None)
    r["asking"], r["note"] = True, None
    r["asked"].append(text)
    save(r)
    try:
        await common.put_question(r["case"], r["side"], r["seat"], f"class.{r['code']}", f"round-{r['round']}", text, None, False)
        wait = ANSWER_S
    except Exception:  # noqa: BLE001
        log.exception("class %s", r["code"])
        wait = EMPTY_S
        _unanswered(r)
    r["asking"] = False
    _step(r, "answer", wait)
    if r.get("ending"):
        _finish(r)
    save(r)


def _unanswered(r: Room) -> None:
    """The question may be asked again later."""
    r["note"] = "The witness could not answer. The class goes on."
    r["asked"].pop()


def _text(r: Room, i: int) -> str:
    return next(p["text"] for p in r["proposals"] if p["id"] == i)


async def _advance(r: Room) -> None:
    """One step of the game. Does nothing while the professor has stopped the clock."""
    if r["phase"] not in ("reading", "round") or r["left"] is not None or r["asking"]:
        return
    if r["pending"] and r["step"] == "hands":
        text, r["pending"] = r["pending"], None
        return await _put(r, text)
    if r["overrule"] and r["step"] in ("propose", "pick", "vote"):
        return await _put(r, _text(r, r["overrule"]))
    if r["ends"] is None or now() < r["ends"]:
        return
    if r["phase"] == "reading":
        _round(r, 1)
    elif r["step"] == "answer":
        _finish(r) if r["round"] >= r["rounds"] or r.get("ending") else _round(r, r["round"] + 1)
    elif r["step"] == "propose":
        ids = [p["id"] for p in _allowed(r)]
        if len(ids) > SHOWN and len(r["people"]) > FEW:
            _step(r, "pick", PICK_S)
        else:
            return await _to_vote(r, ids)
    elif r["step"] == "pick":
        ids = [p["id"] for p in _allowed(r)]
        return await _to_vote(r, sorted(sorted(ids, key=lambda i: -_share(r, i))[:SHOWN]))
    elif r["step"] == "vote":
        ids, votes = _options(r), list(r["votes"].values())
        if not ids:
            return _nothing(r)
        return await _put(r, _text(r, max(ids, key=lambda i: (votes.count(i), _share(r, i), -i))))
    save(r)


async def _to_vote(r: Room, ids: list[int]) -> None:
    if not ids:
        return _nothing(r)
    if len(ids) == 1:
        return await _put(r, _text(r, ids[0]))
    r["options"] = ids
    _step(r, "vote", VOTE_S)
    save(r)


def _nothing(r: Room) -> None:
    r["note"] = "The class asked nothing in this round."
    _step(r, "answer", EMPTY_S)
    save(r)


async def _safe(r: Room) -> None:
    try:
        if now() > r["created"] + OPEN_S and not r["asking"]:
            _finish(r)
            save(r)
        else:
            await _advance(r)
    except Exception:  # noqa: BLE001
        log.exception("class %s", r["code"])


async def clockwork() -> None:
    """Runs as long as the server. Each room moves in its own task, so a slow answer in one class never stops another."""
    for row in db.all("SELECT code, data, created_at FROM rooms WHERE open = 1"):
        r = _live[row["code"]] = db.loads(row["data"])
        if r["asking"]:  # the server stopped before the witness had answered
            r["asking"] = False
            _unanswered(r)
        if r["phase"] in ("reading", "round") and r["left"] is None and r["step"] != "hands":
            r["ends"] = max(r["ends"] or 0, now() + EMPTY_S)
    while True:
        for code, r in list(_live.items()):
            if r["phase"] == "done":
                continue
            if code not in _moving or _moving[code].done():
                _moving[code] = asyncio.create_task(_safe(r))
        await asyncio.sleep(0.25)


# ------------------------------------------------------------------ the professor’s remote


def _check(r: Room, key: str) -> None:
    if not hmac.compare_digest(r["key"].encode(), key.encode()):
        raise players.error(403, "not_yours", "This remote belongs to another class.")


def command(r: Room, key: str, what: str, chosen: int | None, text: str | None) -> dict[str, Any]:
    _check(r, key)
    refused, playing = None, r["phase"] in ("reading", "round")
    if what == "start" and r["phase"] == "lobby":
        r["phase"] = "reading"
        _step(r, "read", READ_S)
    elif what in ("lock", "unlock"):
        r["locked"] = what == "lock"
    elif what == "pause" and playing and r["left"] is None and (r["ends"] or 0) > now():  # a step whose time is up moves on first
        r["left"], r["ends"] = r["ends"] - now(), None
    elif what == "resume" and playing and r["left"] is not None:
        r["ends"], r["left"] = now() + r["left"], None
    elif what == "more" and playing and r["left"] is not None:
        r["left"] += MORE_S
    elif what == "more" and playing and r["ends"]:
        r["ends"] = max(r["ends"], now()) + MORE_S
    elif what == "next" and playing and (r["ends"] or r["left"] is not None) and not r["asking"]:
        r["ends"], r["left"] = now(), None
    elif what in ("block", "overrule") and r["step"] in ("propose", "pick", "vote"):
        p = next((p for p in r["proposals"] if p["id"] == chosen and not p["blocked"]), None)
        if p is None:
            raise players.error(409, "gone", "That question is not open.")
        if what == "block":
            p["blocked"] = True
            for d in (r["picks"], r["votes"]):  # those phones may choose again
                for who in [w for w, i in d.items() if i == chosen]:
                    del d[who]
        else:
            r["overrule"], r["left"], r["ends"] = chosen, None, now()
        common.event(f"class.{r['code']}", what, text=p["text"])
    elif what == "hands" and r["phase"] != "done":
        r["hands"] = True
        if r["step"] in ("propose", "pick", "vote") and not r["asking"]:
            _step(r, "hands", None)
    elif what == "rounds" and r["phase"] != "done":
        r["hands"] = False
        if r["step"] == "hands" and not r["pending"]:
            _round(r, r["round"])
    elif what == "ask" and r["step"] == "hands" and not r["pending"]:
        text = conduct.mask(text or "")
        refused = conduct.refused(text)
        if not refused:
            r["pending"] = text
    elif what == "end" and r["phase"] != "done":
        if r["asking"]:  # the answer on its way still counts, and the class ends right after it
            r["ending"] = True
        else:
            _finish(r)
    else:
        raise players.error(409, "not_now", "That is not possible at this moment.")
    save(r)
    return remote(r, key) | {"refused": refused}


# ------------------------------------------------------------------ views


def _public(r: Room) -> dict[str, Any]:
    """What every screen may see. Made once for each change, because two hundred phones ask for it."""
    saved = _shared.get(r["code"])
    if saved and saved[0] == r["v"]:
        return saved[1]
    b, seat, done = library.brief(r["case"]), r["seat"], r["phase"] == "done"
    side = b.sides[r["side"]]
    closed = r["step"] == "answer"
    votes = list(r["votes"].values())
    out: dict[str, Any] = {
        "code": r["code"], "title": b.title, "actsFor": side.acts_for, "witness": side.witness.model_dump(), "phase": r["phase"], "step": r["step"],
        "round": r["round"], "rounds": r["rounds"], "locked": r["locked"], "hands": r["hands"], "joined": len(r["people"]), "asking": r["asking"], "note": r["note"],
        "mood": seat["turns"][-1]["mood"] if seat["turns"] else "calm", "proposed": len(r["proposals"]), "voted": len(votes),
        "options": [{"id": i, "text": _text(r, i), "votes": votes.count(i) if closed else None} for i in _options(r)] if r["step"] in ("vote", "answer") else [],
        "question": r["asked"][-1] if closed and r["asked"] and not r["note"] else None,
        "last": common.turn_view(seat["turns"][-1]) if seat["turns"] and not r["asking"] else None,
        "turns": [common.turn_view(t) for t in seat["turns"]], "opened": len(seat["state"]["opened"]), "reveal": None,
    }  # fmt: skip
    if done:
        cards = [results.reveal_card(r["case"], r["side"], c, seat["turns"]) for c in results.damaging_in_order(r["case"], r["side"], seat["state"]["damaging"])]
        out["reveal"] = [{k: c[k] for k in ("name", "truth", "strong", "otherTime", "opened", "question", "closest")} for c in cards]
    else:
        common.checked(out, r["case"], r["side"], seat, [p["text"] for p in r["proposals"]] + r["asked"])
    _shared[r["code"]] = (r["v"], out)
    return out


def public(r: Room) -> dict[str, Any]:
    t = now()
    left = r["left"] if r["left"] is not None else max(0.0, r["ends"] - t) if r["ends"] else None
    return _public(r) | {"leftMs": None if left is None else int(left * 1000), "paused": r["left"] is not None, "serverNow": int(t * 1000)}


def brief(r: Room) -> dict[str, Any]:
    return common.brief_view(r["case"], r["side"])


def mine(r: Room, player_id: str) -> dict[str, Any]:
    out = public(r)
    person = r["people"].get(player_id)
    if person is None:
        return out | {"you": None}
    own = next((p for p in r["proposals"] if p["by"] == player_id), None)
    deal = [{"id": p["id"], "text": p["text"]} for p in _dealt(r, player_id)] if r["step"] == "pick" else []
    return out | {"you": {
        "proposal": {"text": own["text"], "blocked": own["blocked"]} if own else None, "deal": deal,
        "picked": r["picks"].get(player_id), "voted": r["votes"].get(player_id),
        "earned": progress.earned(player_id, f"class.{r['code']}") if r["phase"] == "done" else None,
    }}  # fmt: skip


def remote(r: Room, key: str) -> dict[str, Any]:
    _check(r, key)
    votes = list(r["votes"].values())
    live = r["step"] in ("propose", "pick", "vote")
    return public(r) | {
        "refused": None,
        "proposals": [{"id": p["id"], "text": p["text"], "blocked": p["blocked"], "option": p["id"] in r["options"], "votes": votes.count(p["id"])} for p in r["proposals"]] if live else [],
    }
