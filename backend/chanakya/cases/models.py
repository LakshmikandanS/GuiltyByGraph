"""The case format. A case file is checked against these models when it is loaded.

One brief, many truths: every clue has a damaging truth (a hidden detail worth finding) and,
usually, a harmless one (an innocent explanation). Each session draws which clues are damaging.

Everything under ``Witness.clues`` and ``Case.puts`` is hidden from students. The only code that
may turn a case into something a browser receives is ``chanakya.cases.public``.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Side = Literal["plaintiff", "defendant"]
CaseFormat = Literal["full", "short", "daily"]
Regime = Literal["BSA2023", "IEA1872"]
TruthKind = Literal["damaging", "harmless"]

SIDES: tuple[Side, Side] = ("plaintiff", "defendant")


def other_side(side: Side) -> Side:
    return "defendant" if side == "plaintiff" else "plaintiff"


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Issue(Strict):
    id: str  # "I1"
    text: str


class TimelineEntry(Strict):
    date: str  # "2023-03-10", or plain words when the day is not known
    text: str


class Party(Strict):
    name: str
    role: str  # "Owns a hardware shop"
    wants: str  # one line: what this side asks the court for


class DocumentLine(Strict):
    text: str
    label: str = ""
    ink: Literal["black", "blue", "red", "faded"] = "black"
    style: Literal["print", "hand", "signature", "stamp", "strike"] = "print"


class Document(Strict):
    id: str  # "D1"
    title: str
    kind: Literal[
        "note", "letter", "notice", "statement", "ledger", "message", "receipt", "form", "report", "register", "photo"
    ]
    date: str | None = None
    lines: list[DocumentLine]
    caption: str  # what a careful reader can see on it. Shown to students and given to the matcher


class AffidavitPara(Strict):
    id: str  # "W1.A3"
    text: str
    asks: list[str] = Field(default_factory=list)  # plain questions this paragraph answers


class BackgroundLine(Strict):
    id: str  # "W1.B2"
    answer: str
    asks: list[str]


class Key(Strict):
    """One small yes/no test of a question."""

    id: str  # "W1.C1.K1"
    test: str  # "Asks whether the money came from his bank account on that date"
    examples: list[str]  # at least 5 different ways a student might ask it
    near_misses: list[str] = Field(default_factory=list)  # look similar, must not match
    document: str | None = None  # this document must be shown for the key to count
    guarded: str  # what the witness says when this key is met but the detail is still closed


class Truth(Strict):
    answer: str  # the admission (damaging) or the innocent explanation (harmless), in the witness's words
    repeat: str  # said when the student asks again afterwards
    note: str  # for the report: what this proves and what it does not prove


class Repair(Strict):
    """Re-examination by the witness's own side, used in the Full Duel."""

    test: str
    examples: list[str]  # not leading, for example "How did you come to have that cash at home?"
    answer: str


class Clue(Strict):
    id: str  # "W1.C1"
    title: str  # shown only once opened, or in the report
    kind: Literal["hidden", "contradiction"] = "hidden"
    issue: str
    where: str  # where the brief hints at it. Report only
    source: list[str] = Field(default_factory=list)  # ids of paragraphs and documents that carry the clue
    difficulty: Literal[1, 2, 3] = 2
    keys: list[Key]
    routes: list[list[str]]  # any one complete route opens the clue. Lists of key ids
    needs: list[str] = Field(default_factory=list)  # clue ids that must be opened first
    damaging: Truth
    harmless: Truth | None = None  # None: this clue is always damaging
    retires: list[str] = Field(default_factory=list)  # paragraphs the witness stops repeating once it opens
    repair: Repair | None = None


class Put(Strict):
    """Part of your own case that you should put to the witness, and the denial."""

    id: str  # "P1"
    by: Side  # the side that should put it
    witness: str
    test: str
    examples: list[str]
    denial: str
    topic: str | None = None  # a clue id. A question may reach this clue and this put together
    after_open: str | None = None  # said instead of the denial once that clue has opened


class Witness(Strict):
    id: str  # "W1"
    name: str
    side: Side  # the side that called this witness
    role: str
    age: int
    portrait: str  # key of the pixel character, for example "ram"
    manner: str
    intro: str  # one line said on entering the box
    affidavit: list[AffidavitPara]
    background: list[BackgroundLine] = Field(default_factory=list)
    unknown: list[str]  # at least 3 different ways to say "I do not know" in this witness's voice
    clues: list[Clue]


class ConsistencyRule(Strict):
    """Which damaging truths may or may not stand together in one draw."""

    kind: Literal["not_both", "needs", "together"]
    clues: list[str]  # needs: the first clue is damaging only if all the others are
    because: str


class Case(Strict):
    id: str  # "ram-v-sita"
    title: str
    tagline: str
    format: CaseFormat
    area: str  # "Money recovery"
    difficulty: Literal[1, 2, 3]
    regime: Regime
    filed_on: str
    review: Literal["draft", "approved"] = "draft"
    reading_seconds: int
    parties: dict[Side, Party]
    story: list[str]  # neutral summary, 2-6 short paragraphs
    claim: str
    defence: str
    issues: list[Issue]
    timeline: list[TimelineEntry] = Field(default_factory=list)
    documents: list[Document]
    witnesses: list[Witness]
    puts: list[Put] = Field(default_factory=list)
    draw: dict[Side, int]  # how many clues of each side's witnesses are damaging in one session
    rules: list[ConsistencyRule] = Field(default_factory=list)
    playable_sides: list[Side] = Field(default_factory=lambda: ["plaintiff", "defendant"])

    def witness(self, witness_id: str) -> Witness:
        for w in self.witnesses:
            if w.id == witness_id:
                return w
        raise KeyError(witness_id)

    def clue(self, clue_id: str) -> tuple[Witness, Clue]:
        for w in self.witnesses:
            for c in w.clues:
                if c.id == clue_id:
                    return w, c
        raise KeyError(clue_id)

    def document(self, document_id: str) -> Document:
        for d in self.documents:
            if d.id == document_id:
                return d
        raise KeyError(document_id)

    def adverse_witnesses(self, side: Side) -> list[Witness]:
        """The witnesses a student on this side may cross-examine."""
        return [w for w in self.witnesses if w.side != side]
