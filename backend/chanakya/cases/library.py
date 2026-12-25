"""The open part of every case: what students may read. Hidden files are never opened here."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml

from chanakya.cases.format import Brief, SoloCase, Unit

ROOT = Path(__file__).resolve().parents[2]
NOTICE = "Fictional case for practice. Not legal advice."


def _roots() -> list[Path]:
    """Cases in the repository, then private ones. The private folder is never committed."""
    roots = [ROOT / "content", Path(os.environ.get("CHANAKYA_PRIVATE_CASES", ROOT / "content-private"))]
    return [r for r in roots if r.is_dir()]


def folders() -> list[Path]:
    return [p.parent for r in _roots() for p in sorted(r.glob("*/brief.yaml"))]


@lru_cache
def briefs() -> dict[str, Brief]:
    found = {}
    for folder in folders():
        brief = Brief(**yaml.safe_load((folder / "brief.yaml").read_text("utf-8")))
        found[brief.id] = brief
    return found


def brief(case_id: str) -> Brief:
    return briefs()[case_id]


def for_mode(mode: str) -> list[Brief]:
    return [b for b in briefs().values() if mode in b.modes]


@lru_cache
def _solos() -> dict[str, SoloCase]:
    files = [p for r in _roots() for p in sorted(r.glob("*.solo.yaml"))]
    return {s.id: s for s in (SoloCase(**yaml.safe_load(p.read_text("utf-8"))) for p in files)}


closed_solos: set[str] = set()  # filled by the publishing gate


def solos() -> list[SoloCase]:
    """Only those that passed the publishing gate, as did all their witnesses."""
    return [s for s in _solos().values() if s.id not in closed_solos and all(w.case in briefs() for w in s.witnesses)]


def solo(solo_id: str) -> SoloCase:
    return _solos()[solo_id]


@lru_cache
def unit() -> Unit:
    return Unit(**yaml.safe_load((ROOT / "content" / "path.yaml").read_text("utf-8")))
