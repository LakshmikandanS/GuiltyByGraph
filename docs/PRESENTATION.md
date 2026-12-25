# CHANAKYA: a 10-minute presentation

**Do this before the talk.** Run `python start.py` in the project folder once, with internet, so that everything is installed. For the talk, run it again and wait for the address. Open `http://localhost:8000` in a private browser window. The game then treats you as a new guest and shows the witness Selvam.

| Part | Time | Clock |
| --- | --- | --- |
| 1. The problem and the idea | 1:30 | 0:00 |
| 2. How one question travels | 2:00 | 1:30 |
| 3. The ways to play | 1:00 | 3:30 |
| 4. What the AI does | 1:15 | 4:30 |
| 5. How it is built | 0:45 | 5:45 |
| 6. Live demo | 2:30 | 6:30 |
| 7. Limits and next steps | 1:00 | 9:00 |

<!-- main text starts -->

## 1. The problem and the idea (1:30)

In court, each side brings witnesses. The other side's lawyer may then question them. This is called **cross-examination**.

It is hard to practise alone. A book cannot answer back. A chatbot can, but it may invent facts or give the secret away.

CHANAKYA is a game for this practice. The project folder is called GuiltyByYou. You read a short, invented case. You read the witness's **sworn statement**, a written text that the witness promises is true. Then you type questions in your own words.

The statement always leaves something out. The case papers contain **clues**, and behind each clue is a hidden detail. Your questions must find it.

Memorising the answers is not enough. Each clue has two possible truths. One damages the witness, the other is innocent. In the full cases, the server, the program that runs the game, draws the truths by chance before each match.

## 2. How one question travels (2:00)

Take the sample case "Ram v. Sita". Ram says he lent Sita ₹4,00,000 in cash. He swears: "I withdrew the money from my savings account." But he has filed no bank record. That is the clue.

This clue has two **keys**. A key is a point that your questions must raise:

1. The money is said to come from his bank account.
2. There is no bank record of it.

```mermaid
flowchart TD
    A[Student types a question] --> B[Reader: which key does it meet?]
    B --> C{Code: which truth was drawn?}
    C -->|Innocent, one key met| D[Innocent explanation]
    C -->|Damaging, keys missing| E[Guarded answer]
    C -->|Damaging, all keys met| F[Hidden detail opens]
```

Suppose the damaging truth was drawn.

- **You ask:** "You say you withdrew the four lakhs from your savings account on 10 March 2023, correct?" This meets the first key.
- **Ram answers, guarded:** "I took it from my savings account that morning."
- **You ask:** "You have not filed any passbook showing that withdrawal, have you?" This meets the second key.
- **The detail opens:** "I did not withdraw it that day."

If the innocent truth was drawn, the first question is enough. Ram says: "The withdrawal is in my passbook."

You may use other words. The reader looks for the meaning, not the exact sentence.

## 3. The ways to play (1:00)

| Mode | What happens |
| --- | --- |
| Daily Witness | One witness, 6 questions, one try a day |
| Duel | Two students take opposite sides: 4 minutes to read, 6 minutes and 8 questions to ask |
| Solo Case | A whole case: two witnesses, 30 questions, no clock |
| Skill Path | Short exercises: find the two statements that cannot both be true |
| Classroom Live | Students propose and vote on phones; the witness answers on the big screen |

After a run, a report shows your weakest questions. You can write one again and compare both versions.

## 4. What the AI does and does not do (1:15)

The game reads each question with a built-in **matcher**, which looks for word patterns and compares meanings. An AI model can be added. It has one job. It reads your question and says which key it seems to meet. The matcher must agree, or a second check must confirm it, before it counts.

- It never writes the witness's words. A person can read every answer in the case file beforehand.
- It is never sent the hidden truths, or told which truth was drawn.
- It does not decide what opens or who wins. Code does that.

Without the AI, the matcher reads alone. It is not free of AI methods itself: it compares meanings with a very small language model on the same computer. That model writes nothing.

I compared both on 51 test questions kept apart from development:

| Reader | Read right | Wrong clue named |
| --- | --- | --- |
| Matcher alone | 34 | 6 |
| Matcher with local AI | 46 | 1 |

I also tried 50 trick prompts, texts that try to fool the AI. At first, one worked. I blocked orders of that kind, and now none works. A question took about 0.2 seconds on this laptop's graphics chip.

## 5. How it is built (0:45)

| Part | Made with | Folder |
| --- | --- | --- |
| Backend: the server with all the rules | Python, FastAPI | `backend/chanakya` |
| Frontend: the pages you see | React, TypeScript | `frontend/src` |
| Cases: plain text files | YAML | `backend/content` |
| Database: saved questions and results | SQLite, one file | `backend/chanakya.db` |
| Local AI: reads questions on this computer | Ollama, model `qwen3` | Installed separately |

Two checks protect the game. A case is served only if its own test questions work. And during a match, every answer is searched for secrets that are still closed.

## 6. Live demo (2:30)

The witness is Selvam, who supervises a building site. A seller says 600 bags of cement arrived. The buyer says 200. The delivery slip is signed "Selvam", but he swears: "The signature on the delivery slip is not mine."

1. Click **I am 18 or over. Question Selvam**.
2. Click the ready-made question **You were at the site on 18 November 2024, weren't you?** He answers: "I was at the site. I did not sign that slip." One key is met.
3. Type `That signature on the slip is yours, isn't it?` and click **Ask**. The detail opens: "I signed it. Later the owner told me not to accept that." The words "is not mine" are struck out in his statement.
4. Click **See how you opened it**. The page also shows the innocent version: "The driver is also called Selvam."
5. At the bottom, click **What the AI received**. Show the headings "What the code did" and "What the AI never saw".

Selvam has only one clue, and it is always damaging. That is why this demo gives the same result each time. In the full cases, the same question can get a different answer.

## 7. Honest limits and next steps (1:00)

- The sample cases, the Solo Case and the lessons are drafts. No law professor has approved them yet.
- The reader still makes mistakes. With the local AI, 5 of the 51 test questions were not read right.
- Classroom Live was tested with 200 simulated phones, not yet with real phones or a projector.
- It is not a real court. Nobody objects to your questions, and a real witness may simply deny everything.

The next steps follow from this: have a law professor check the cases, try a real class with real phones, and improve the reading of questions.

The main idea stays simple: the AI helps to read the question, but written cases and clear rules decide the answer.

<!-- main text ends -->

## Likely questions and answers

**Why not let the AI play the witness?**
It could invent facts or reveal the secret. Here every answer is written in advance, so a teacher can check it.

**Does it need the internet?**
Only for the first start and to download the local AI. After that it runs without it. There is also an option to use Claude, an AI service on the internet. Then the question, the last few answers and the case text are sent to that service. The student's name and the score are not added.

**Can a student cheat by telling the AI to reveal the answer?**
The AI is never sent the hidden truths, so it has none to reveal. Texts that are clearly meant for the computer meet no key. Anyone can read the answers to the sample cases, though. They are public on purpose.

**Can the AI's mistakes affect the game?**
Yes. If a question is read wrongly, a key may be missed or wrongly counted. The second check does not remove every mistake.

**How do you know that it works?**
92 automatic server tests pass, and the reading was measured on 51 separate questions. This shows how the program behaves. It does not show that students learn more. That has not been tested.

**What if the demo fails?**
If port 8000 is taken, run `$env:PORT = "8001"` in PowerShell, start the game again in the same window and open `http://localhost:8001`. If the page shows "Today's cause list" and not Selvam, click **Your first witness**, or open a new private window. If nothing works, read the Ram example in part 2 aloud.
