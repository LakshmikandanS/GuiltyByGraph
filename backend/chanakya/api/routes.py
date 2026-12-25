"""Every address the screens use. The shapes are in frontend/src/lib/types.ts."""

from __future__ import annotations

import os
from typing import Any, Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from chanakya import db, players
from chanakya.cases import library
from chanakya.engine import meaning, model
from chanakya.play import classroom, common, duels, path, progress, results, rewrites, runs, solo

router = APIRouter(prefix="/api")
Json = dict[str, Any]
KINDS = {"live": "Duel", "challenge": "Challenge", "practice": "Practice duel", "prepared": "Duel"}


class NewPlayer(BaseModel):
    adult: Literal[True]
    name: str | None = Field(None, max_length=60)


class Name(BaseModel):
    name: str = Field(max_length=60)


class StartRun(BaseModel):
    mode: Literal["first", "daily"]


class Ask(BaseModel):
    key: str = Field(min_length=8, max_length=64)
    text: str = Field(max_length=2000)
    documentId: str | None = Field(None, max_length=8)


class StartSolo(BaseModel):
    caseId: str = Field(max_length=60)


class AskSolo(Ask):
    witness: int


class Rewrite(BaseModel):
    ref: str = Field(max_length=40)
    n: int
    text: str = Field(max_length=2000)


class StartLesson(BaseModel):
    lesson: str = Field(max_length=40)


class Pair(BaseModel):
    n: int
    pair: list[int] = Field(min_length=2, max_length=2)


class NewClass(BaseModel):
    caseId: str = Field(max_length=60)
    side: Literal["a", "b"]
    minutes: Literal[15, 20]


class Proposal(BaseModel):
    text: str = Field(max_length=2000)


class Choice(BaseModel):
    id: int


class Key(BaseModel):
    key: str = Field(max_length=64)


class Command(Key):
    what: Literal["start", "lock", "unlock", "pause", "resume", "more", "next", "block", "overrule", "end", "hands", "rounds", "ask"]
    id: int | None = None
    text: str | None = Field(None, max_length=2000)


class NewDuel(BaseModel):
    kind: Literal["live", "challenge", "practice"]


class React(BaseModel):
    n: int


@router.post("/players")
def new_player(body: NewPlayer) -> Json:
    token, player = players.create(body.name)
    return {"token": token, "me": players.me(player)}


@router.get("/me")
def me(player: players.Current) -> Json:
    return players.me(player)


@router.patch("/me")
def rename(body: Name, player: players.Current) -> Json:
    players.rename(player["id"], body.name)
    return players.me(players.get(player["id"]))


@router.get("/first")
def first_brief() -> Json:
    return common.brief_view(library.for_mode("first")[0].id, "a")


@router.get("/home")
def home(player: players.Current) -> Json:
    today = players.today()
    daily, case_id = None, runs.daily_case()
    if case_id:
        run = runs.today_run(player["id"])
        done = bool(run and run["status"] == "done")
        brief = library.brief(case_id)
        daily = {
            "runId": run["id"] if run else None, "headline": brief.headline or [brief.title], "witness": brief.sides["a"].witness.model_dump(),
            "minutes": 4, "done": done, "card": runs.view(run)["result"]["card"] if done else None,
        }  # fmt: skip
    matters, past = [], []
    for row in db.all("SELECT s.code, s.side FROM seats s JOIN duels d ON d.code = s.code WHERE s.player_id = ? ORDER BY d.created_at DESC LIMIT 20", player["id"]):
        d = duels.find(row["code"])
        phase = d["seats"][row["side"]]["phase"]
        foe = d["seats"][duels.other(row["side"])]["name"]
        title = f"{KINDS[d['kind']]}{f' with {foe}' if foe and d['kind'] != 'practice' else ''}"
        if phase == "done":
            won, _ = duels.winner(d)
            line = "A draw" if won is None else "Won" if won == row["side"] else "Lost"
            past.append({"code": d["code"], "title": title, "line": line})
        elif phase != "cancelled":
            state, action = {"waiting": ("Waiting for the other side", "Look"), "lobby": ("Waiting for the other side", "Open")}.get(phase, ("Your move", "Continue"))
            matters.append({"code": d["code"], "title": title, "state": state, "action": action})
    me_ = players.me(player)
    return {"me": me_, "date": f"{today:%A}, {players.day_name(today)}", "daily": daily, "matters": matters[:5], "past": past[:5], "dayNumber": me_["practiceDays"],
            "solos": solo.listed(player["id"]), "path": path.unit(player["id"])}


# ------------------------------------------------------------------ runs


@router.post("/runs")
def start_run(body: StartRun, player: players.Current) -> Json:
    return runs.view(runs.start(player["id"], body.mode))


@router.get("/runs/{run_id}")
def get_run(run_id: str, player: players.Current) -> Json:
    return runs.view(runs.get(run_id, player["id"]))


@router.post("/runs/{run_id}/ask")
async def ask_run(run_id: str, body: Ask, player: players.Current) -> Json:
    return await runs.ask(run_id, player["id"], body.key, body.text, body.documentId)


@router.post("/runs/{run_id}/end")
def end_run(run_id: str, player: players.Current) -> Json:
    return runs.view(runs.end(runs.get(run_id, player["id"])))


@router.post("/runs/{run_id}/retry")
def retry_run(run_id: str, player: players.Current) -> Json:
    run = runs.get(run_id, player["id"])
    if run["status"] != "done":
        raise players.error(409, "open", "Finish this one first.")
    return runs.view(runs.retry(run))


@router.get("/runs/{run_id}/report")
def run_report(run_id: str, player: players.Current) -> Json:
    return runs.report(runs.get(run_id, player["id"]))


# ------------------------------------------------------------------ the Solo Case, rewriting, the Skill Path, badges


@router.get("/solos")
def solo_cases(player: players.Current) -> Json:
    return {"cases": solo.listed(player["id"])}


@router.post("/solos")
def start_solo(body: StartSolo, player: players.Current) -> Json:
    return solo.view(solo.start(player["id"], body.caseId))


@router.get("/solos/{run_id}")
def get_solo(run_id: str, player: players.Current) -> Json:
    return solo.view(solo.get(run_id, player["id"]))


@router.post("/solos/{run_id}/ask")
async def ask_solo(run_id: str, body: AskSolo, player: players.Current) -> Json:
    return await solo.ask(run_id, player["id"], body.witness, body.key, body.text, body.documentId)


@router.post("/solos/{run_id}/end")
async def end_solo(run_id: str, player: players.Current) -> Json:
    return solo.view(await solo.end(run_id, player["id"]))


@router.get("/solos/{run_id}/report")
def solo_report(run_id: str, player: players.Current) -> Json:
    return solo.report(solo.get(run_id, player["id"]))


@router.post("/rewrites")
def rewrite(body: Rewrite, player: players.Current) -> Json:
    *_, turns = _log_source(body.ref, player)
    turn = next((t for t in turns if t["n"] == body.n), None)
    if turn is None:
        raise players.error(404, "no_question", "There is no such question.")
    return rewrites.compare(player["id"], body.ref, turn, body.text)


@router.get("/path")
def skill_path(player: players.Current) -> Json:
    return path.unit(player["id"])


@router.post("/path")
def start_lesson(body: StartLesson, player: players.Current) -> Json:
    return path.start(player["id"], body.lesson)


@router.get("/path/{try_id}")
def get_lesson(try_id: str, player: players.Current) -> Json:
    return path.view(try_id, player["id"])


@router.post("/path/{try_id}/answer")
def answer_lesson(try_id: str, body: Pair, player: players.Current) -> Json:
    return path.answer(try_id, player["id"], body.n, body.pair)


@router.get("/badges")
def badges(player: players.Current) -> Json:
    return {"badges": progress.badges(player["id"])}


# ------------------------------------------------------------------ the class


@router.get("/class/cases")
async def class_cases() -> Json:
    return {"cases": classroom.cases()}


@router.post("/class")
async def new_class(body: NewClass, player: players.Current) -> Json:
    r = classroom.create(player, body.caseId, body.side, body.minutes)
    return {"code": r["code"], "key": r["key"]}


@router.get("/class/{code}")
async def class_screen(code: str) -> Json:
    return classroom.public(classroom.find(code))


@router.get("/class/{code}/brief")
async def class_brief(code: str) -> Json:
    return classroom.brief(classroom.find(code))


@router.get("/class/{code}/me")
async def class_me(code: str, player: players.Current) -> Json:
    return classroom.mine(classroom.find(code), player["id"])


@router.post("/class/{code}/join")
async def class_join(code: str, player: players.Current) -> Json:
    r = classroom.find(code)
    classroom.join(r, player)
    return classroom.mine(r, player["id"])


@router.post("/class/{code}/propose")
async def class_propose(code: str, body: Proposal, player: players.Current) -> Json:
    r = classroom.find(code)
    refused = classroom.propose(r, player["id"], body.text)
    return {"refused": refused, "view": classroom.mine(r, player["id"])}


@router.post("/class/{code}/pick")
async def class_pick(code: str, body: Choice, player: players.Current) -> Json:
    r = classroom.find(code)
    classroom.pick(r, player["id"], body.id)
    return classroom.mine(r, player["id"])


@router.post("/class/{code}/vote")
async def class_vote(code: str, body: Choice, player: players.Current) -> Json:
    r = classroom.find(code)
    classroom.vote(r, player["id"], body.id)
    return classroom.mine(r, player["id"])


@router.post("/class/{code}/remote")
async def class_remote(code: str, body: Key) -> Json:
    return classroom.remote(classroom.find(code), body.key)


@router.post("/class/{code}/do")
async def class_do(code: str, body: Command) -> Json:
    return classroom.command(classroom.find(code), body.key, body.what, body.id, body.text)


# ------------------------------------------------------------------ duels


@router.post("/duels")
def new_duel(body: NewDuel, player: players.Current) -> Json:
    d = duels.create(body.kind, player)
    return duels.view(d, duels.my_side(d, player["id"]))


@router.get("/duels/{code}/invite")
def invite(code: str) -> Json:
    return duels.invite(duels.find(code))


async def _mine(code: str, player: players.Player) -> tuple[duels.Duel, str]:
    d = duels.find(code)
    side = duels.my_side(d, player["id"])
    duels.touch(d, side)
    await duels.move(d)
    return d, side


@router.get("/duels/{code}")
async def get_duel(code: str, player: players.Current) -> Json:
    return duels.view(*await _mine(code, player))


@router.post("/duels/{code}/join")
async def join(code: str, player: players.Current) -> Json:
    d = duels.find(code)
    side = duels.join(d, player)
    duels.touch(d, side)
    await duels.tell(d)
    return duels.view(d, side)


@router.post("/duels/{code}/ready")
async def ready(code: str, player: players.Current) -> Json:
    d, side = await _mine(code, player)
    await duels.ready(d, side)
    return duels.view(d, side)


@router.post("/duels/{code}/leave")
async def leave(code: str, player: players.Current) -> Json:
    d, side = await _mine(code, player)
    await duels.leave(d, side)
    return duels.view(d, side)


@router.post("/duels/{code}/ask")
async def ask_duel(code: str, body: Ask, player: players.Current) -> Json:
    d = duels.find(code)
    return await duels.ask(d, duels.my_side(d, player["id"]), body.key, body.text, body.documentId)


@router.post("/duels/{code}/react")
async def react(code: str, body: React, player: players.Current) -> Json:
    d, side = await _mine(code, player)
    await duels.react(d, side, body.n)
    return duels.view(d, side)


@router.post("/duels/{code}/rematch")
async def rematch(code: str, player: players.Current) -> Json:
    d, side = await _mine(code, player)
    new = duels.rematch(d, side, player)
    await duels.tell(d)
    return duels.view(new, duels.my_side(new, player["id"]))


@router.get("/duels/{code}/reveal")
async def reveal(code: str, player: players.Current) -> Json:
    return duels.reveal(*await _mine(code, player))


@router.post("/duels/{code}/reveal/next")
async def reveal_next(code: str, player: players.Current) -> Json:
    return duels.reveal_next(*await _mine(code, player))


@router.get("/duels/{code}/report")
async def duel_report(code: str, player: players.Current) -> Json:
    return duels.report(*await _mine(code, player))


# ------------------------------------------------------------------ the big screen, the log, the open case


def base_url(request: Request) -> str:
    return os.environ.get("CHANAKYA_URL", str(request.base_url)).rstrip("/")


@router.post("/stage/prepared")
async def prepared() -> Json:
    return {"code": (await duels.prepared())["code"]}


@router.get("/stage/{code}")
def stage(code: str, request: Request) -> Json:
    return duels.stage(duels.find(code), base_url(request))


def _log_source(ref: str, player: players.Player) -> tuple[str, str, str, list[Json]]:
    """Whose questions these are. Only the player's own, and only when the game is over."""
    if ref.startswith("r_"):
        run = runs.get(ref, player["id"])
        if run["status"] != "done":
            raise players.error(409, "open", "The log opens when the session is over.")
        return ref, run["case_id"], "a", run["data"]["turns"]
    if ref.startswith("s_"):
        run_id, _, i = ref.partition(".")
        run = solo.get(run_id, player["id"])
        if run["status"] != "done":
            raise players.error(409, "open", "The log opens when the session is over.")
        seats = run["data"]["seats"]
        if not (i or "0").isdigit() or int(i or 0) >= len(seats):
            raise players.error(404, "no_log", "There is no such witness.")
        s = seats[int(i or 0)]
        return f"{run_id}.{i or 0}", s["case"], s["side"], s["turns"]
    d = duels.find(ref)
    side = duels.my_side(d, player["id"])
    if d["seats"][side]["phase"] != "done":
        raise players.error(409, "open", "The log opens when both players are finished.")
    return f"{d['code']}.{side}", d["case"], side, d["seats"][side]["turns"]


@router.get("/log/{ref}")
def log_list(ref: str, player: players.Current) -> Json:
    _, case_id, _, turns = _log_source(ref, player)
    return {"runId": ref, "title": library.brief(case_id).title, "turns": [{k: t[k] for k in ("n", "question", "reply", "kind")} for t in turns]}


@router.get("/log/{ref}/{n}")
def log_one(ref: str, n: int, player: players.Current) -> Json:
    saved, case_id, which, _ = _log_source(ref, player)
    found = common.log_view(saved, n, case_id, which)
    if found is None:
        raise players.error(404, "no_log", "There is no such question.")
    return found


@router.get("/sample")
def sample() -> Json:
    return results.open_case(next(b.id for b in library.for_mode("quick") if b.open))


@router.get("/demo")
def demo(request: Request) -> Json:
    r = model.configured()
    return {"baseUrl": base_url(request), "model": r.name if r else "offline matcher", "modelLocal": bool(r) and r.local, "modelResting": bool(r) and model.resting(), "wordModel": meaning.ready(), "cases": len(library.briefs())}
