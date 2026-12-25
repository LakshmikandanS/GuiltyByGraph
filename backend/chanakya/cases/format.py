"""The shape of a case. A case is two files: brief.yaml, which students read, and hidden.yaml, which only the vault opens."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Word(Strict):
    word: str
    meaning: str


class Document(Strict):
    id: str
    title: str
    short: str
    lines: list[str]
    picture: Literal["note", "daybook"] | None = None


class Witness(Strict):
    id: str
    name: str
    age: int
    role: str
    portrait: str


class BriefSide(Strict):
    acts_for: str
    documents: list[str]
    witness: Witness
    affidavit: list[str]


class Brief(Strict):
    id: str
    title: str
    status: str
    open: bool = False
    modes: list[Literal["first", "daily", "quick"]]
    headline: list[str] = []
    story: list[str]
    issues: list[str]
    words: list[Word] = []
    documents: list[Document]
    sides: dict[str, BriefSide]

    def document(self, doc_id: str | None) -> Document | None:
        return next((d for d in self.documents if d.id == doc_id), None)


class Match(Strict):
    """What meets a test: patterns on the cleaned question, patterns that count only with a document on the table, and examples."""

    test: str
    counts: str
    not_counts: str
    words: list[str]
    unless: list[str] = []
    docs: dict[str, list[str]] = {}
    like: list[str]


class Key(Match):
    id: str
    asked: str
    lacks: str


class Said(Strict):
    say: str
    words: list[str]


class Strike(Strict):
    para: int
    struck: str


class Truth(Strict):
    headline: str
    strong: list[str]
    rest: str = ""

    @property
    def text(self) -> str:
        return f"{self.headline} {self.rest}".strip()


class Clue(Strict):
    id: str
    level: Literal["easy", "medium", "hard"]
    name: str
    clue: str
    guarded: str
    strikes: Strike
    damaging: Truth
    harmless: Truth
    law: str
    keys: list[Key] = Field(min_length=2)
    questions: list[str] = Field(min_length=2)


class Contradiction(Match):
    name: str
    strikes: Strike
    reply: str
    strong: list[str]


class Put(Match):
    id: str
    reply: str
    topic: str | None = None


class Lines(Strict):
    vague: str
    unknown: str
    why: str


class Links(Strict):
    one_of: list[list[str]] = []
    implies: list[tuple[str, str]] = []


class HelpLine(Strict):
    text: str
    document: str | None = None
    half: str | None = None


class HiddenSide(Strict):
    lines: Lines
    spoken: dict[int, Said]
    background: list[Said]
    contradiction: Contradiction | None = None
    puts: list[Put] = []
    clues: list[Clue]
    links: Links = Links()
    practice: list[tuple[int, str, str]] = []
    prepared: list[tuple[str, str]] = []
    prepared_draw: list[str] = []
    starters: list[str] = []
    help: dict[Literal["clue", "half"], HelpLine] = {}

    def clue(self, clue_id: str) -> Clue:
        return next(c for c in self.clues if c.id == clue_id)


class Hidden(Strict):
    sides: dict[str, HiddenSide]
    across: list[tuple[str, str]] = []
    nothing: dict[str, list[str]]


class SoloSeat(Strict):
    case: str
    side: str


class SoloCase(Strict):
    """One student against every witness on the other side. The witnesses stay in their own case folders."""

    id: str
    title: str
    status: str
    questions: int
    minutes: str
    witnesses: list[SoloSeat] = Field(min_length=2)
    same: list[tuple[str, str]] = []


class Exercise(Strict):
    lines: list[tuple[str, str]] = Field(min_length=4)
    pair: tuple[int, int]
    why: str


class Lesson(Strict):
    id: str
    title: str
    about: str
    check: bool = False
    example: Exercise | None = None
    items: list[Exercise] = Field(min_length=6, max_length=6)


class Unit(Strict):
    id: str
    title: str
    about: str
    lessons: list[Lesson]
