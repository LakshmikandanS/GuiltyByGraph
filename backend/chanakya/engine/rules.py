"""Every number that affects a score or a clock, in one place."""

from __future__ import annotations

from chanakya.engine.contracts import Mode, ModeSettings

# ---- score of one run ----------------------------------------------------------------------------

SIDE_TOTAL = 100  # each side's hidden details are always worth this much together
DIFFICULTY_WEIGHT = {1: 2, 2: 3, 3: 4}

PUT_POINTS = 2  # for each part of your own case put to the right witness
PUT_MAX = 6
INSULT_PENALTY = 5  # a question the court stops as insulting

# ---- Full Duel -------------------------------------------------------------------------------------

OBJECTION_RIGHT = 3
OBJECTION_WRONG = 2
OBJECTIONS_MAX = 3
REPAIRS_MAX = 2
REPAIR_SHARE = 0.3  # share of a detail's points the other side loses when it is repaired
CLOSING_POINTS = 2  # for each admission matched to the right issue
CLOSING_MAX = 10

# ---- clocks and budgets ------------------------------------------------------------------------------

SETTINGS: dict[Mode, ModeSettings] = {
    "tutorial": ModeSettings(mode="tutorial", budget=8, reading_seconds=0, question_seconds=None),
    "daily": ModeSettings(mode="daily", budget=6, reading_seconds=60, question_seconds=240),
    "solo": ModeSettings(mode="solo", budget=25, reading_seconds=600, question_seconds=1500),
    "quick": ModeSettings(mode="quick", budget=8, reading_seconds=240, question_seconds=360),
    "full": ModeSettings(mode="full", budget=15, reading_seconds=600, question_seconds=720),
    "live": ModeSettings(mode="live", budget=None, reading_seconds=90, question_seconds=None),
}

# For a presentation: the same game with shorter clocks.
DEMO_PACE: dict[Mode, tuple[int, int | None]] = {
    "daily": (30, 180),
    "solo": (120, 600),
    "quick": (60, 180),
    "full": (120, 300),
}

REVIEW_SECONDS = 360
CLOSING_SECONDS = 180
DEMO_REVIEW_SECONDS = 120
DEMO_CLOSING_SECONDS = 60

QUESTION_MAX_CHARS = 500


def settings_for(mode: Mode, pace: str = "normal") -> ModeSettings:
    base = SETTINGS[mode].model_copy()
    if pace == "demo" and mode in DEMO_PACE:
        base.reading_seconds, base.question_seconds = DEMO_PACE[mode]
    return base
