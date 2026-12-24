"""Shared types between the engine, the matcher and every game mode.

The rule that matters most: a model (or the offline matcher) only suggests which keys a question
meets. Code in ``engine.run`` decides what opens, and the professor's words answer.
"""

from __future__ import annotations

from typing import Literal, Protocol

from pydantic import BaseModel, Field

from chanakya.cases.models import Case, Side, TruthKind, Witness

Mode = Literal["tutorial", "daily", "solo", "quick", "full", "live"]

Conduct = Literal["proper", "insulting", "no_basis", "privileged", "not_for_witness"]

Outcome = Literal[
    "notice",  # the court stops the question
    "which_one",  # more than one topic: nothing counts
    "need_document",  # the document was not shown
    "opened",  # a hidden detail opened
    "cleared",  # the clue had an innocent explanation this time
    "guarded",  # a key was met, the detail is still closed
    "repeat",  # already answered
    "denied",  # part of the student's case was put and denied
    "affidavit",  # answered from the sworn statement
    "background",  # answered from harmless background
    "unknown",  # nothing matched
]

Tone = Literal["calm", "guarded", "uneasy", "cracked", "annoyed"]


# ---- matching --------------------------------------------------------------------------------


class KeyHit(BaseModel):
    clue_id: str
    key_id: str
    confidence: float  # 0 to 1
    quote: str = ""  # the student's words that met the key


class MatchResult(BaseModel):
    keys: list[KeyHit] = Field(default_factory=list)
    puts: list[str] = Field(default_factory=list)
    affidavit: str | None = None  # best sworn paragraph, if the question asks about one
    background: str | None = None
    conduct: Conduct = "proper"
    source: str = "offline"  # "offline", "llm:<model>", "offline+llm"
    ms: float = 0.0
    notes: list[str] = Field(default_factory=list)  # for the server log only


class Turn(BaseModel):
    """One earlier exchange with the same witness, so that "and why is that?" can be understood."""

    question: str
    reply: str


class Matcher(Protocol):
    name: str

    def match(
        self, case: Case, witness: Witness, question: str, document_id: str | None, history: list[Turn]
    ) -> MatchResult:
        """Must never read ``Clue.damaging`` or ``Clue.harmless``."""
        ...


# ---- technique (coaching only, never decides a match) ------------------------------------------


class Mark(BaseModel):
    id: Literal["leading", "one_fact", "specific", "short", "document", "relevant"]
    label: str
    ok: bool | None  # None: not marked
    why: str = ""


# ---- a run: one student, one side, one case ------------------------------------------------------


class ModeSettings(BaseModel):
    mode: Mode
    budget: int | None  # number of questions allowed. None: no limit
    reading_seconds: int
    question_seconds: int | None  # None: no clock
    witnesses: list[str] | None = None  # limit to these witnesses


class Asked(BaseModel):
    """One question with everything the server knows. Never sent whole to a browser during play."""

    id: str
    seq: int
    at: float
    witness_id: str
    document_id: str | None = None
    text: str
    reply: str
    outcome: Outcome
    tone: Tone
    clue_id: str | None = None
    keys: list[str] = Field(default_factory=list)  # every key this question met
    new_keys: list[str] = Field(default_factory=list)  # met for the first time
    puts: list[str] = Field(default_factory=list)
    notice_id: str | None = None
    points: int = 0  # change of score caused by this question
    marks: list[Mark] = Field(default_factory=list)
    source: str = "offline"
    ms: float = 0.0


class RunState(BaseModel):
    """Everything about one run. Stored as JSON. Replaying ``asked`` must give the same score."""

    id: str
    case_id: str
    side: Side  # the side the student acts for. They question the other side's witnesses
    settings: ModeSettings
    truths: dict[str, TruthKind]  # for every clue of the case in this session
    values: dict[str, int]  # clue id to points, for the witnesses this student may question. Adds up to 100
    status: Literal["reading", "questioning", "finished"] = "reading"
    asked: list[Asked] = Field(default_factory=list)
    keys_met: dict[str, str] = Field(default_factory=dict)  # key id to the question id that met it
    opened: dict[str, str] = Field(default_factory=dict)  # clue id to question id
    cleared: dict[str, str] = Field(default_factory=dict)
    puts_done: dict[str, str] = Field(default_factory=dict)
    held: list[str] = Field(default_factory=list)  # routes complete, but another detail must open first
    score: int = 0
    created_at: float = 0.0
    reading_ends_at: float | None = None
    questions_end_at: float | None = None
    finished_at: float | None = None


# ---- rewards -------------------------------------------------------------------------------------


class Activity(BaseModel):
    """What a mode tells the progress service when something is finished. The service decides rewards."""

    player_id: str
    kind: Literal["tutorial", "daily", "solo", "duel", "live", "lesson", "rewrite"]
    ref_id: str  # run, match, room or lesson id. The same ref is never rewarded twice
    case_id: str | None = None
    score: int = 0  # 0 to 100
    questions: int = 0
    opened: list[str] = Field(default_factory=list)  # clue ids
    contradictions: int = 0
    puts: int = 0
    good_marks: dict[str, int] = Field(default_factory=dict)  # mark id to count
    notices: int = 0
    result: Literal["win", "loss", "draw", "none"] = "none"
    ranked: bool = False
    opponent_rating: float | None = None
    opponent_is_computer: bool = False
    seconds: int = 0
    detail: dict = Field(default_factory=dict)
