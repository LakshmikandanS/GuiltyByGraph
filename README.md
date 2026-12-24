# CHANAKYA

A practice game for law students. You read a fictional case, question the other side's witness in writing, and find what the sworn statement leaves out. Two students can take opposite sides of the same case and duel.

Fictional cases for practice. Not legal advice.

## Start

You need Python 3.11 or later and Node.js 22 or later.

```bash
python start.py
```

The first start needs the internet and takes a few minutes. After that the game runs without it. Phones on the same Wi-Fi open the address it prints.

## Switch the AI model on

```bash
python start.py ai
```

It asks for a Claude API key, saves it in `.env` on this computer, and compares the game with and without the AI on questions that neither was tuned on. Without a key, or when the AI does not answer, the built-in reader works alone.

With the AI on, each question is sent to Anthropic together with the last few answers and the case text. The hidden truths, the student's name and the score are never sent.

## How it works

- Every hidden detail has two truths, one damaging and one innocent. The server draws which one is true for each match.
- The reader only decides which key a question meets. Code decides what opens, and every word a witness says was written beforehand.
- Before anything is sent to a player during a match, an exit check looks for details that are still closed.
- A case is served only if it passes the publishing gate: `python -m chanakya.engine.gate`, in `backend`.

| Folder | What is in it |
| --- | --- |
| `backend/content` | The open sample cases. Their answers are public on purpose. |
| `backend/content-private` | Your real cases. Git ignores this folder. |
| `backend/chanakya/engine` | Reads a question, answers it, checks the exit |
| `backend/chanakya/play` | Single runs, duels, the clock, the reveal, the report |
| `frontend/src` | The pages |

## Tests

```bash
cd backend && .venv/bin/python -m pip install -r requirements-dev.txt && .venv/bin/python -m pytest -q
```

The three sample cases are drafts. A law professor has not approved them yet.
