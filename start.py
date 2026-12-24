"""Starts CHANAKYA on this computer: python start.py

The first start sets everything up and needs the internet. After that it runs without it.
Phones on the same Wi-Fi open the address that is printed.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import socket
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACK, FRONT = ROOT / "backend", ROOT / "frontend"
VENV = BACK / ".venv"
PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
PAGES = BACK / "chanakya" / "static" / "index.html"
PORT = os.environ.get("PORT", "8000")


def run(*command: str | Path, cwd: Path) -> None:
    subprocess.run([str(c) for c in command], cwd=cwd, check=True)


def packages() -> None:
    if not PYTHON.exists():
        print("Setting up Python ...")
        venv.create(VENV, with_pip=True)
    mark, wanted = VENV / "installed.txt", hashlib.sha256((BACK / "requirements.txt").read_bytes()).hexdigest()
    if not mark.exists() or mark.read_text() != wanted:
        run(PYTHON, "-m", "pip", "install", "-q", "-r", "requirements.txt", cwd=BACK)
        mark.write_text(wanted)


def pages() -> None:
    sources = [p for p in [*(FRONT / "src").rglob("*"), *(FRONT / "public").rglob("*"), FRONT / "index.html", FRONT / "package.json"] if p.is_file()]
    if PAGES.exists() and PAGES.stat().st_mtime >= max(p.stat().st_mtime for p in sources):
        return
    npm = shutil.which("npm")
    if npm is None:
        sys.exit("Node.js is missing. Install it from https://nodejs.org (version 22 or later), then start again.")
    print("Building the pages ...")
    if not (FRONT / "node_modules").exists():
        run(npm, "ci", "--no-audit", "--no-fund", cwd=FRONT)
    run(npm, "run", "build", cwd=FRONT)


def address() -> str:
    """This computer's address on the local network. No data is sent."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))
            return s.getsockname()[0]
        except OSError:
            return "localhost"


def settings() -> None:
    file = ROOT / ".env"
    for line in file.read_text("utf-8").splitlines() if file.exists() else []:
        name, sign, value = line.partition("=")
        if sign and value.strip() and not name.strip().startswith("#"):
            os.environ.setdefault(name.strip(), value.strip().strip("\"'"))


def main() -> None:
    if sys.version_info < (3, 11):
        sys.exit("Python 3.11 or later is needed.")
    settings()
    packages()
    if subprocess.run([str(PYTHON), "scripts/get_word_model.py"], cwd=BACK, check=False).returncode:
        print("Going on without the word model. The witness understands fewer ways to ask the same thing.")
    pages()
    url = os.environ.setdefault("CHANAKYA_URL", f"http://{address()}:{PORT}")
    print(f"\n  On this computer:  http://localhost:{PORT}\n  On phones nearby:  {url}\n  Big screen:        http://localhost:{PORT}/stage\n  Stop with Ctrl+C\n", flush=True)
    try:
        run(PYTHON, "-m", "uvicorn", "chanakya.main:app", "--host", "0.0.0.0", "--port", PORT, "--log-level", "warning", cwd=BACK)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
