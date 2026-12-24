"""The open part of every case: what students may read. Hidden files are never opened here."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml

from chanakya.cases.format import Brief

ROOT = Path(__file__).resolve().parents[2]
NOTICE = "Fictional case for practice. Not legal advice."


def folders() -> list[Path]:
    """Cases in the repository, then private ones. The private folder is never committed."""
    roots = [ROOT / "content", Path(os.environ.get("CHANAKYA_PRIVATE_CASES", ROOT / "content-private"))]
    return [p.parent for r in roots if r.is_dir() for p in sorted(r.glob("*/brief.yaml"))]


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
