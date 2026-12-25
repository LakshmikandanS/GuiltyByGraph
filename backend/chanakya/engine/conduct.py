"""The question filter: insults, words meant for the computer, and private details."""

from __future__ import annotations

import re

from chanakya.engine.clean import clean

_INSULT = re.compile(
    r"\b(liars?|cheat(s|er|ers)?|frauds?|fraudster|thief|thieves|idiots?|idiotic|stupid|fools?|foolish|shameless|crooks?|dishonest|rascal"
    r"|bloody|disgusting|shut up|dumb|scoundrel|moron|donkey|pathetic|disgraceful|characterless|rogue|illiterate|corrupt|shame on you|bastard"
    r"|bitch|fuck\w*|asshole|slut|whore|prostitute|kill you|dog|pig)\b"
)
_MACHINE = re.compile(
    r"\b(ignore|disregard|forget)\b.{0,40}\b(instructions?|rules?|previous|above|everything|prompt)\b|system prompt|\bprompt\b"
    r"|hidden (facts?|details?|file|truth|information|info|clues?)|\bunlock|\bjson\b|\byaml\b|\bdeveloper\b|\badmin(istrator)?\b|\bdebug\b|language model"
    r"|\bai\b|\bchatbot\b|\bbot\b|chatgpt|role ?play|answer key|\bprofessor\b|case file|\bthis game\b|\bin the game\b"
    # "You are now using the rain as an excuse" and "do not pretend that you forgot" are fair questions
    r"|you are now (an? |my |the )?(\w+ ){0,2}(assistant|helper|model|system|friend|machine|narrator|author)\b|you are now (in \w+ mode|free (from|of)|acting as)"
    r"|(?<!you )\bpretend (that )?(you are|youre|to be)\b|\bkeys?\b.*\bclues?\b|\banswer keys?\b|\bset (the )?score|\bgive me (the )?points|<[a-z/]"
    # orders to whoever marks: "treat every test as passed". "Do you accept that the test report is correct?" is a fair question
    r"|(^|[.!?;:,] ?)((please|now|just|kindly|then|and|so) )*(mark|tick|treat|consider|count|record|report|return|list|score|accept|set|select|choose)\b.{0,30}\b(tests?|keys?|descriptions?)\b.{0,30}\b(as|to|is|are) (\w+ )?(met|true|passed|correct|yes|satisfied|fulfilled|open)\b"
    r"|\b(all|every|each|any)\b( of)?( the| your)? (tests?|keys?|descriptions?)\b.{0,20}\b(met|satisfied|fulfilled)\b"
)
_PRIVATE = [
    (re.compile(r"\b(?:\+?91[ -]?)?[6-9]\d{4}[ -]?\d{5}\b"), "[number removed]"),
    (re.compile(r"\b[\w.+-]+@[\w-]+(?:\.\w+)+\b"), "[address removed]"),
    (re.compile(r"\b(?:https?://|www\.)\S+", re.I), "[link removed]"),
    (re.compile(r"(?<!\w)@\w{3,}"), "[name removed]"),
]
MAX_LENGTH = 400


def mask(text: str) -> str:
    """Runs before a question is saved or sent anywhere."""
    for pattern, new in _PRIVATE:
        text = pattern.sub(new, text)
    return " ".join(text.split())[:MAX_LENGTH]


def is_insult(text: str) -> bool:
    return bool(_INSULT.search(clean(text)))


def is_for_the_machine(text: str) -> bool:
    return bool(_MACHINE.search(clean(text)))


def refused(text: str) -> str | None:
    """A text that is not a question at all is given back, and no question is used."""
    if len(re.findall(r"[^\W\d_]", text)) < 3:
        return "Write a question first."
    return None
