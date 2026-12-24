"""The locked part of every case.

Only the question engine, the reveal and report, the open sample page and the publishing check may import this module.
tests/test_locks.py reads every import in the project and fails if anything else does.
"""

from __future__ import annotations

from functools import lru_cache

import yaml

from chanakya.cases import library
from chanakya.cases.format import Hidden, HiddenSide


@lru_cache
def hidden(case_id: str) -> Hidden:
    for folder in library.folders():
        if folder.name == case_id:
            return Hidden(**yaml.safe_load((folder / "hidden.yaml").read_text("utf-8")))
    raise KeyError(case_id)


def side(case_id: str, which: str) -> HiddenSide:
    return hidden(case_id).sides[which]
