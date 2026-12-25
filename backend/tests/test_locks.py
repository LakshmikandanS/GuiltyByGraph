"""Hidden files are opened by the locked parts only."""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "chanakya"
MAY_OPEN = {"engine/witness.py", "engine/gate.py", "play/results.py", "play/runs.py", "play/duels.py", "play/common.py"}


def test_only_the_locked_parts_open_hidden_files():
    for file in ROOT.rglob("*.py"):
        names = set()
        for node in ast.walk(ast.parse(file.read_text("utf-8"))):
            if isinstance(node, ast.ImportFrom):
                names |= {f"{node.module}.{a.name}" for a in node.names}
            elif isinstance(node, ast.Import):
                names |= {a.name for a in node.names}
        where = file.relative_to(ROOT).as_posix()
        if any(n.startswith("chanakya.cases.vault") for n in names):
            assert where in MAY_OPEN, f"{where} opens hidden files"
        if where != "cases/vault.py":
            assert "hidden.yaml" not in file.read_text("utf-8") or where == "cases/format.py", where


def test_addresses_never_open_hidden_files():
    for file in (ROOT / "api").glob("*.py"):
        assert "vault" not in file.read_text("utf-8")
