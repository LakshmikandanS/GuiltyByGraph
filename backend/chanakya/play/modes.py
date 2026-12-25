"""One engine for every mode. A mode is a row of settings."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Mode:
    questions: int
    reading_s: int = 0
    clock_s: int = 0
    points: bool = False
    help_after: tuple[int, int] | None = None


MODES = {
    "first": Mode(questions=6, help_after=(3, 5)),
    "daily": Mode(questions=6),
    "quick": Mode(questions=8, reading_s=240, clock_s=360, points=True),
    "solo": Mode(questions=30),  # the case file sets the number
}
START_S = 5  # both players see the same countdown
LATE_S = 2  # a question that arrives this long after the end still counts
SHOW_S = 3  # the clock waits this long, so that the answer can be read
QUIET_S = 5  # no contact for this long means the connection is lost
HOLD_S = 60  # protection for one run
CHALLENGE_S = 48 * 3600
LOBBY_S = 3600
PREPARED_CLOCK_S = 120
SOLO_S = 7 * 86400
