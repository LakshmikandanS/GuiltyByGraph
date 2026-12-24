"""Cleans a question for the word rules: amounts become n400000, dates become d10mar, common misspellings are mended."""

from __future__ import annotations

import re
import unicodedata

_MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
_MONTH = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
_FULL = dict(zip(_MONTHS, "january february march april may june july august september october november december".split()))
_ONES = dict(zip(
    "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(),
    range(1, 20),
))  # fmt: skip
_TENS = dict(zip("twenty thirty forty fourty fifty sixty seventy eighty ninety".split(), (20, 30, 40, 40, 50, 60, 70, 80, 90)))
_UNITS = {
    "hundred": 100, "thousand": 1000, "k": 1000, "lakh": 100000, "lakhs": 100000, "lac": 100000, "lacs": 100000,
    "lkh": 100000, "lkhs": 100000, "l": 100000, "crore": 10**7,
}  # fmt: skip

_SUBS = [(re.compile(p), r) for p, r in [
    (r"(?<=\d),(?=\d)", ""),
    (r"₹|\brs\b\.?|\binr\b|\brupees?\b|/-", " "),
    (r"n't\b|n’t\b", "nt"), (r"'", ""),
    (r"\bu\b", "you"), (r"\bur\b", "your"), (r"\br\b(?! v)", "are"),
    (r"\brec(?:ie|ei|i|e)ve?", "receiv"), (r"\breceiv(?=\b|d\b|r\b)", "receive"),
    (r"\breciepts?\b|\brecipts?\b", "receipt"),
    (r"\bhand[ -]writ", "handwrit"), (r"\bpass[ -]book", "passbook"), (r"\bday[ -]book", "daybook"), (r"\bcash[ -]book", "cash book"),
    (r"\binstall?ments?\b|\binstal?ls?ments?\b", "instalment"),
    (r"\bsing(?=ed\b|ature\b|nature\b)", "sign"), (r"\bsignat\w*|\bsigniture\b", "signature"),
    (r"\bwithdraw?l\b|\bwithdrawls?\b|\bwithdrawel\b", "withdrawal"), (r"\bdelivary\b", "delivery"),
]]  # fmt: skip


def _dates(t: str) -> str:
    def one(day: str, month: str) -> str:
        return f" d{int(day)}{month[:3]} "

    t = re.sub(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?(?: of)? {_MONTH}\b(?:,? 20\d\d)?", lambda m: one(m[1], m[2]), t)
    t = re.sub(rf"\b{_MONTH} (\d{{1,2}})(?:st|nd|rd|th)?\b(?:,? 20\d\d)?", lambda m: one(m[2], m[1]), t)
    t = re.sub(r"\b(\d{1,2})[/.-](0?[1-9]|1[0-2])[/.-](?:20)?\d\d\b", lambda m: one(m[1], _MONTHS[int(m[2]) - 1]), t)
    return re.sub(rf"\b{_MONTH}\b", lambda m: _FULL[m[1][:3]], t)


def _numbers(t: str) -> str:
    """Reads amounts the Indian way. Small counts such as "two" stay as they are."""
    words = re.findall(r"\d+(?:\.\d+)?(?=[a-z])|\d+\.\d+|[a-z0-9]+|[^\sa-z0-9]+", t)
    out: list[str] = []
    i = 0
    while i < len(words):
        j, total, small, seen, unit_seen = i, 0.0, 0.0, False, False
        while j < len(words):
            w = words[j]
            after = words[j + 1] if j + 1 < len(words) else ""
            if re.fullmatch(r"\d+(\.\d+)?", w):
                if seen and small:
                    break
                small += float(w)
            elif w in _ONES or w in _TENS:
                small += _ONES.get(w) or _TENS[w]
            elif w == "half" and unit_or(after):
                small = small + 0.5 if seen else 0.5
            elif w in _UNITS and seen and (w not in ("l", "k") or re.fullmatch(r"[\d.]+", words[j - 1])):
                total, small, unit_seen = total + (small or 1) * _UNITS[w], 0.0, True
            elif w == "hundred" or (w in ("lakh", "lakhs", "thousand") and j == i and i and words[i - 1] in ("a", "one")):
                total, unit_seen = total + _UNITS[w], True
            elif seen and w in ("and", "a", "point") and (after in _ONES or after in _TENS or after == "half" or after.isdigit() or after == "a"):
                if w == "point":
                    small, j = small + (_ONES.get(after) or float(after)) / 10, j + 1
                j += 1
                continue
            else:
                break
            seen = True
            j += 1
        value = total + small
        if seen and (unit_seen or value >= 100) and value >= 100:
            out.append(f"n{int(round(value))}")
            i = j
        else:
            out.append(words[i])
            i += 1
    return " ".join(out)


def unit_or(word: str) -> bool:
    return word in _UNITS


def clean(text: str) -> str:
    t = unicodedata.normalize("NFKC", text).lower()
    for a, b in (("’", "'"), ("‘", "'"), ("“", '"'), ("”", '"'), ("–", "-"), ("—", "-")):
        t = t.replace(a, b)
    t = re.sub(rf"\b({'|'.join(_TENS)})-(?=[a-z])", r"\1 ", t)
    t = re.sub(r"\b(?:a|one) (lakh|lac)s? and (?:a )?half\b", "1.5 lakh", t)
    for pattern, new in _SUBS:
        t = pattern.sub(new, t)
    t = _numbers(_dates(t))
    t = re.sub(r"\bn(20[12]\d)\b", r"\1", t)  # a year is not an amount
    return re.sub(r"\s+", " ", t).strip()
