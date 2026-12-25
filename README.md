# CHANAKYA

A practice game for law students. You read a fictional case, question the other side's witness in writing, and find what the sworn statement leaves out. Two students can take opposite sides of the same case and duel.

Fictional cases for practice. Not legal advice.

## Start

You need Python 3.11 or later and Node.js 22 or later.

```bash
python start.py
```

The first start needs the internet and takes a few minutes. After that the game runs without it. Phones on the same Wi-Fi open the address it prints.

If port 8000 is taken, set another one first, for example `PORT=8001` (in PowerShell `$env:PORT = "8001"`).

## What you can play

- **Daily Witness:** one witness, a few minutes.
- **A duel:** two students, opposite sides of the same case.
- **Solo Case:** a whole case with two witnesses, 30 questions and no clock.
- **Skill Path:** short exercises. Find the two statements that cannot both be true.
- **Classroom Live:** the class proposes and votes on phones, and the witness answers on the big screen. The professor holds a remote. Up to 200 phones.

After a run, the report shows the weakest questions. Write one again to compare the two versions.

## Switch the AI model on

There are two ways. Without either, or when the model does not answer in time, the built-in reader works alone.

**On this computer, no key and no cost.** Install [Ollama](https://ollama.com/download), open it, then run:

```bash
python start.py ai local
```

It downloads a small open model once (3.3 GB) and then runs without the internet. Nothing is sent to an outside AI service. To try another model, add its Ollama name. With a graphics card of 8 GB, `python start.py ai local qwen3:latest` (5.2 GB) read more questions right in our tests. For a weaker computer, try `qwen3.5:2b`.

**Claude, over the internet.** Run:

```bash
python start.py ai
```

It asks for a Claude API key and saves it in `.env` on this computer. Each question is then sent to Anthropic together with the last few answers and the case text. The hidden truths, the student's name and the score are never sent.

Both commands compare the game with and without the AI on questions that neither was tuned on.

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
| `backend/chanakya/play` | Single runs, whole cases, duels, classes, lessons, XP and badges, the reveal, the report |
| `frontend/src` | The pages |

## Tests

```bash
cd backend && .venv/bin/python -m pip install -r requirements-dev.txt && .venv/bin/python -m pytest -q
```

On Windows, Python is at `.venv\Scripts\python.exe`.

The three sample cases, the Solo Case and the lessons are drafts. A law professor has not approved them yet.
