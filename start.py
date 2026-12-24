"""Starts CHANAKYA on this computer: python start.py
Switches an AI model on and checks it:  python start.py ai local   (runs on this computer, no key)
                                        python start.py ai         (Claude, with a key)

The first start sets everything up and needs the internet. After that it runs without it.
Phones on the same Wi-Fi open the address that is printed.
"""

from __future__ import annotations

import getpass
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACK, FRONT = ROOT / "backend", ROOT / "frontend"
VENV = BACK / ".venv"
PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
PAGES = BACK / "chanakya" / "static" / "index.html"
PORT = os.environ.get("PORT", "8000")
LOCAL_MODEL = "qwen3.5:4b"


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


def ask_for_key() -> None:
    """The key goes into .env on this computer. Git ignores that file."""
    print("\nPaste your Claude API key and press Enter. It stays hidden while you paste.")
    print("You get one at https://platform.claude.com, under API keys. The account there needs credit.")
    key = getpass.getpass("Key: ").strip()
    if not key.startswith("sk-ant-") or any(c.isspace() for c in key):
        sys.exit("That is not a Claude API key. It begins with sk-ant-. Nothing was saved.")
    save("ANTHROPIC_API_KEY", key)
    print("Saved in .env on this computer.")


def save(name: str, value: str) -> None:
    file = ROOT / ".env"
    lines = file.read_text("utf-8").splitlines() if file.exists() else []
    lines = [line for line in lines if line.partition("=")[0].strip() != name] + [f"{name}={value}"]
    file.touch(mode=0o600)
    file.write_text("\n".join(lines) + "\n", "utf-8")
    os.environ[name] = value


def ollama(path: str, body: dict | None = None, timeout: float = 5):
    url = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434") + path
    data = json.dumps(body).encode() if body is not None else None
    # no proxy: this address is this computer
    return urllib.request.build_opener(urllib.request.ProxyHandler({})).open(urllib.request.Request(url, data), timeout=timeout)


def ollama_answers() -> bool:
    try:
        with ollama("/api/version"):
            return True
    except OSError:
        return False


def switch_local_ai_on(name: str) -> None:
    """A model on this computer, run by Ollama. Nothing is sent anywhere after the download."""
    if not ollama_answers() and shutil.which("ollama"):
        quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        subprocess.Popen(["ollama", "serve"], **quiet, **({} if os.name == "nt" else {"start_new_session": True}))
        for _ in range(20):
            time.sleep(0.5)
            if ollama_answers():
                break
    if not ollama_answers():
        sys.exit("Ollama is missing or not open. Get it from https://ollama.com/download, open it, then run this again.")
    print(f"Fetching {name}. The first time this takes a while ...")
    try:
        with ollama("/api/pull", {"model": name}, timeout=600) as lines:
            shown = -1
            for line in lines:
                step = json.loads(line)
                if "error" in step:
                    sys.exit(f"The model could not be fetched: {step['error']}")
                part = int(100 * step.get("completed", 0) / step["total"]) if step.get("total", 0) > 50_000_000 else shown
                if part // 5 != shown // 5:
                    shown = part
                    print(f"  {part}% of {step['total'] / 1e9:.1f} GB", flush=True)
    except OSError as exc:
        sys.exit(f"The model could not be fetched: {exc}")
    save("CHANAKYA_LOCAL_MODEL", name)
    sys.exit(subprocess.run([str(PYTHON), "scripts/check_ai.py"], cwd=BACK, check=False).returncode)


def switch_ai_on() -> None:
    save("CHANAKYA_LOCAL_MODEL", "")  # Claude takes over from a local model
    os.environ.pop("CHANAKYA_LOCAL_MODEL", None)
    if not os.environ.get("ANTHROPIC_API_KEY"):
        ask_for_key()
    check = [str(PYTHON), "scripts/check_ai.py"]
    code = subprocess.run(check, cwd=BACK, check=False).returncode
    if code == 3:  # the key was refused
        ask_for_key()
        code = subprocess.run(check, cwd=BACK, check=False).returncode
    sys.exit(code)


def main() -> None:
    if sys.version_info < (3, 11):
        sys.exit("Python 3.11 or later is needed.")
    want = sys.argv[1:]
    if want not in ([], ["ai"]) and not (want[:2] == ["ai", "local"] and len(want) <= 3):
        sys.exit("Use: python start.py   or: python start.py ai local   or: python start.py ai")
    settings()
    packages()
    if subprocess.run([str(PYTHON), "scripts/get_word_model.py"], cwd=BACK, check=False).returncode:
        print("Going on without the word model. The witness understands fewer ways to ask the same thing.")
    if want == ["ai"]:
        switch_ai_on()
    if want:
        switch_local_ai_on(want[2] if len(want) == 3 else LOCAL_MODEL)
    pages()
    url = os.environ.setdefault("CHANAKYA_URL", f"http://{address()}:{PORT}")
    ai = "off (switch it on with: python start.py ai local)"
    if os.environ.get("CHANAKYA_OFFLINE") != "1":
        if local := os.environ.get("CHANAKYA_LOCAL_MODEL"):
            ai = f"{local}, on this computer" if ollama_answers() else f"{local} waits for Ollama. Open Ollama, then start the game again."
        elif os.environ.get("ANTHROPIC_API_KEY"):
            ai = "Claude, over the internet"
    print(f"\n  On this computer:  http://localhost:{PORT}\n  On phones nearby:  {url}\n  Big screen:        http://localhost:{PORT}/stage\n  AI model:          {ai}\n  Stop with Ctrl+C\n", flush=True)
    try:
        run(PYTHON, "-m", "uvicorn", "chanakya.main:app", "--host", "0.0.0.0", "--port", PORT, "--log-level", "warning", cwd=BACK)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
