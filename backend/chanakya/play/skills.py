"""What code can count about a question. Each skill is a plain yes or no. There is no total."""

from __future__ import annotations

import re

from chanakya.engine.clean import clean

_TAG = re.compile(
    r"\b(correct|right|yes|true|agree|(is|are|was|were|do|does|did|have|has|had|can|could|would|will|should)(nt| not)? (it|you|he|she|they|there|that)(( not)?)?|"
    r"(did|do|is|was|were|does|has|have)( you| it| he| she)? not)\s*\??\s*$"
)
_OPEN = re.compile(r"^(so |but |and |then |mr \w+ |ms \w+ )*(who|what|when|where|why|how|which|explain|describe|tell)\b")
_JOIN = re.compile(r"\?.*\w.*\?|;|\band (then )?(why|who|what|when|where|how|you|he|she|did|was|were|is)\b|, (why|who|what|when|where|how)\b")
_SPECIFIC = re.compile(
    r"\bn\d|\bd\d+[a-z]{3}\b|\b\d+[.:]\d\d\b|\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday|january|february|march|april|may|june|july|august|"
    r"september|october|november|december)\b|\b(note|notice|statement|daybook|cash book|passbook|message|slip|bill|register|entry|affidavit|application|"
    r"attendance|signature|ink|page|drawer|account|machines?|transfer|reply|stamp|form)\b"
)
SKILLS = [
    ("one_fact", "One fact at a time", "A question that holds one fact leaves the witness no room to choose which part to answer."),
    ("leading", "Leading form", "You state the fact and the witness agrees or denies. In cross-examination this is allowed."),
    ("specific", "Tied to something specific", "The question names a date, an amount or a document."),
    ("short", "Twenty words or fewer", "A short question is hard to escape."),
]
WHY = {
    "one_fact": "Several questions in one. The witness can answer the easiest and leave the rest.",
    "leading": "This asks the witness to tell a story. State the fact yourself and ask for a yes or no.",
    "specific": "Nothing here ties the witness to a date, an amount or a document.",
    "short": "A long question gives the witness time and a choice of what to answer.",
}
CHANGE = {
    "one_fact": "Ask for one fact at a time",
    "leading": "State the fact yourself",
    "specific": "Name the date, the amount or the document",
    "short": "Cut it to one short sentence",
}


def of(text: str, document: str | None) -> dict[str, bool]:
    t = clean(text).rstrip("? .")
    return {
        "one_fact": not _JOIN.search(clean(text)),
        "leading": bool(_TAG.search(t)) or not _OPEN.search(t) and bool(re.search(r"^(so |but |and |then )*(you|your|the|this|that|there|on|it|he|she|kumar|sita|ram|meena)\b", t)),
        "specific": bool(document) or bool(_SPECIFIC.search(t)),
        "short": len(text.split()) <= 20,
    }
