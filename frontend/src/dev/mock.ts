// Development only. Enough of a court to look at every screen without the server. Never part of the build.
import type { AskBody, Brief, Duel, Home, Me, OpenCase, Report, ResultCard, Reveal, RevealCard, Run, Stage, Turn } from "../lib/types";

const N = "Fictional case for practice. Not legal advice.";
const me: Me = { id: "p1", name: "Farhan", practiceDays: 12, playedToday: false, firstDone: true };
const selvam: Brief = {
  caseId: "first", title: "Kaveri Hardware v. Murugan", youActFor: "You act for Kaveri Hardware.",
  story: ["It says it delivered 600 bags of cement; the buyer says 200.", "His supervisor, Selvam, has sworn a statement. The delivery slip is signed “Selvam”."], issues: ["Were 600 bags delivered?"],
  witness: { id: "w", name: "Selvam", age: 41, role: "site supervisor", portrait: "selvam" },
  affidavit: [{ n: 1, text: "I receive all material that comes in." }, { n: 2, text: "The signature on the delivery slip is not mine." }],
  documents: [{ id: "D1", title: "Delivery slip", short: "the delivery slip", lines: ["18 November 2024. 600 bags of cement received.", "Signed: Selvam"] }],
  words: [{ word: "sworn", meaning: "Said under oath. A false sworn statement is an offence." }], sample: false, notice: N,
};
const ram: Brief = {
  caseId: "ram", title: "Ram v. Sita", youActFor: "You act for Sita.",
  story: ["Ram says he lent Sita ₹4,00,000 in cash on 10 March 2023 and sues on a promissory note.", "Sita says the loan was ₹1,50,000 and that she has paid it back. She signed the form when the amount and the date were blank."],
  issues: ["Did Ram lend Sita ₹4,00,000?", "Was the note complete when she signed it?", "Was the transfer of September 2023 a repayment?"],
  witness: { id: "ram", name: "Ram", age: 52, role: "owner of a hardware shop", portrait: "ram" },
  affidavit: ["I own a hardware shop and have known the defendant for eleven years.", "In early March 2023 she asked me for ₹4,00,000 to buy sewing machines.", "On the morning of 10 March 2023 I withdrew the money from my savings account.", "At about 11 a.m. I went to her house and gave her the full ₹4,00,000 in cash in a single payment.", "The promissory note was filled in and signed by her in my presence.", "The loan was entered in my shop daybook the same day.", "The defendant has not repaid any part of this loan."].map((text, i) => ({ n: i + 1, text })),
  documents: [{ id: "D1", title: "Promissory note", short: "the promissory note", picture: "note", lines: ["Sita’s signature, across the stamp, is in blue ink.", "The amount and the date are in black ink."] }, { id: "D2", title: "Demand notice", short: "the demand notice", lines: ["2 June 2025, sent by Ram’s advocate.", "Says the money was given “in two instalments”."] }, { id: "D3", title: "Sita’s bank statement", short: "the bank statement", lines: ["₹1,50,000 sent to Ram on 5 September 2023. No description."] }, { id: "D4", title: "Daybook page", short: "the daybook page", picture: "daybook", lines: ["The loan entry is dated 10 March.", "It stands below three entries dated 14 March."] }],
  words: [{ word: "promissory note", meaning: "A signed paper that promises to pay a sum of money." }, { word: "defendant", meaning: "The person who is sued." }], sample: true, notice: N,
};
const T = (n: number, question: string, reply: string, x: Partial<Turn> = {}): Turn => ({ n, question, reply, kind: "answer", mood: "calm", points: 0, at: 0, ...x });
const admission = (n: number, q: string): Turn => T(n, q, "I did not withdraw it that day. There was about sixty-two thousand rupees in the account. I had cash at home.", { kind: "opened", mood: "cracked", points: 22, opened: { name: "The withdrawal that never happened", points: 22, sworn: { n: 3, text: "On the morning of 10 March 2023 I withdrew the money from my savings account.", struck: "I withdrew the money from my savings account." }, headline: "I did not withdraw it that day.", strong: ["did not withdraw"], rest: "There was about sixty-two thousand rupees in the account. I had cash at home." } });
const ramTurns: Turn[] = [T(1, "You have known Sita for eleven years, correct?", "Yes. She has a tailoring unit two streets away."), T(2, "You say you withdrew the four lakhs from your savings account on 10 March 2023, correct?", "Yes. I took it from my savings account that morning.", { mood: "guarded" })];
const card: ResultCard = { title: "Daily Witness", date: "24 December", line: "Opened in 4 of 6 questions", marks: ["plain", "plain", "half", "open"], challenge: "Can you do it in fewer?", notice: N, text: "CHANAKYA, Daily Witness, 24 December\nOpened in 4 of 6 questions\n○ ○ ◐ ●\nCan you do it in fewer?\n" + N };
const run = (id: string): Run => ({ id, mode: id.startsWith("first") ? "first" : "daily", status: "open", brief: id.startsWith("first") ? selvam : { ...ram, sample: false, witness: { id: "m", name: "Meena", age: 45, role: "bookkeeper", portrait: "meena" } }, mood: "calm", turns: [], questionsUsed: 0, questionsMax: 6, starters: id.startsWith("first") ? ["You receive all material that comes to the site, don’t you?", "Were you on the site on 18 November 2024?", "How long have you worked for Murugan?"] : [], help: null, result: null, waiting: false });
const runs = new Map<string, Run>();
const getRun = (id: string) => { if (!runs.has(id)) { const r = run(id); if (id.endsWith("done")) finish(r, !id.includes("miss")); runs.set(id, r); } return runs.get(id)!; };
function finish(r: Run, opened: boolean) {
  r.status = "done"; if (!r.turns.length) r.turns = [T(1, "You receive all material on this site?", "Yes. All of it."), T(2, "And you were there on 18 November?", "I was on site, yes.", { mood: "guarded" })];
  r.result = { earned: null, opened, openedAt: opened ? r.turns.length : null, marks: r.turns.map((_, i) => (opened && i === r.turns.length - 1 ? "open" : i % 2 ? "half" : "plain")), name: "The signature on the slip", headline: "I signed it.", strong: ["signed it"], rest: "Later the owner told me not to accept that.", otherTime: "A driver wrote the name. I was at the back, unloading.", closest: opened ? null : { n: 2, question: r.turns[1]?.question ?? "", lacked: "It fixed that he was there, but did not say the signature is his." }, helpUsed: opened ? [] : ["the clue"], card };
}
function duel(code: string): Duel {
  const c = code.toUpperCase(), now = Date.now(), phase: Duel["phase"] = c.startsWith("LOB") ? "lobby" : c.startsWith("READ") ? "reading" : c.startsWith("START") ? "starting" : c.startsWith("WAIT") || c.startsWith("CHAL") ? "waiting" : c.startsWith("DONE") ? "done" : c.startsWith("CANC") ? "cancelled" : "questioning";
  const seat = { connected: true, ready: false, finished: false, practice: false };
  return { code: c, kind: c.startsWith("CHAL") ? "challenge" : "live", title: "Ram v. Sita", phase, serverNow: now, phaseEndsAt: phase === "reading" ? now + 200000 : phase === "starting" ? now + 4000 : null, expiresAt: null, you: { ...seat, name: "Farhan", actsFor: "Sita", admissions: 1, side: "a", clockMs: 130000, clockRunning: phase === "questioning", questionsUsed: 2, questionsMax: 8, score: 45 }, opponent: phase === "lobby" || c.startsWith("CHAL") ? null : { ...seat, name: "Ananya", actsFor: "Ram", admissions: 1 }, brief: phase === "lobby" ? null : ram, mood: "guarded", turns: phase === "reading" ? [] : ramTurns, news: { id: 1, text: "Ananya got an admission from your witness, Sita" }, reaction: null, waiting: false, holdLeft: 60, reason: phase === "cancelled" ? "The server was silent for more than a minute. Nobody loses." : null, rematchCode: null };
}
const duels = new Map<string, Duel>();
const getDuel = (c: string) => { if (!duels.has(c)) duels.set(c, duel(c)); const d = duels.get(c)!; d.serverNow = Date.now(); return structuredClone(d); };
function answer(turns: Turn[], b: AskBody, first: boolean): Turn {
  const n = turns.length + 1, t = b.text.toLowerCase();
  if (/passbook|opened/.test(t)) return { ...admission(n, b.text), documentId: b.documentId };
  if (/signature|signed/.test(t) && first) return T(n, b.text, "I signed it. Later the owner told me not to accept that.", { kind: "opened", mood: "cracked", opened: { name: "The signature on the slip", sworn: { n: 2, text: selvam.affidavit[1].text, struck: "is not mine" }, headline: "I signed it.", strong: ["signed it"], rest: "Later the owner told me not to accept that." } });
  if (/innocent|ink/.test(t)) return T(n, b.text, "Her pen ran dry. Kumar lent her his.", { kind: "explained", mood: "calm", points: 1, opened: { name: "Two inks on the note", points: 1, headline: "Her pen ran dry.", strong: [], rest: "Kumar lent her his." } });
  if (/liar|cheat/.test(t)) return T(n, b.text, "The court does not allow that. Put a question to the witness.", { kind: "court", mood: "annoyed", points: -5 });
  return T(n, b.text, first ? "I was on site, yes." : "I have told the court what I know.", { mood: "guarded", documentId: b.documentId });
}
const rc = (n: number, x: Partial<RevealCard>): RevealCard => ({ n, of: 6, hunter: "you", hunterName: "Farhan", name: "Two inks on the note", witness: ram.witness, documentId: "D1", document: ram.documents[0], truth: "The amount and the date are in my handwriting. She had already signed.", strong: ["in my handwriting.", "had already signed."], otherTime: "Her pen ran dry. Kumar lent her his.", opened: false, points: 33, question: null, closest: { n: 5, text: "The amount is in black ink?", lacked: "It asked about the ink, but not who wrote the amount." }, ...x });
const cards = [rc(1, { name: "The withdrawal that never happened", document: null, documentId: null, opened: true, points: 22, truth: "I did not withdraw it that day.", strong: ["did not withdraw"], question: { n: 3, text: "You have not filed any passbook showing that withdrawal, have you?" }, closest: null, otherTime: "I withdrew it over three days. The slips are with my advocate." }), rc(2, { hunter: "them", hunterName: "Ananya", name: "The transfer", witness: { id: "s", name: "Sita", age: 38, role: "tailor", portrait: "sita" }, document: ram.documents[2], documentId: "D3", points: 22 }), rc(3, {}), rc(4, { hunter: "them", hunterName: "Ananya", witness: { id: "s", name: "Sita", age: 38, role: "tailor", portrait: "sita" }, document: null, documentId: null, closest: null })];
let step = 0;
const reveal = (code: string): Reveal => {
  const base = { code, title: "Ram v. Sita", you: { name: "Farhan", actsFor: "Sita", admissions: 1, points: 29 }, them: { name: "Ananya", actsFor: "Ram", admissions: 0, points: 6 }, extras: [{ label: "The open contradiction", you: 4, them: 4 }, { label: "Your case put to the witness", you: 2, them: 0 }, { label: "Innocent clues ruled out", you: 1, them: 2 }], soFar: { you: step > 1 ? 29 : 7, them: 6 }, card: null, winner: null };
  if (step === 0) return { ...base, step: "count" };
  if (step === 1) return { ...base, step: "extras" };
  if (step - 2 < cards.length) return { ...base, step: "card", card: cards[step - 2] };
  return { ...base, step: "winner", winner: { earned: { xp: 40, lines: [{ label: "Finished", xp: 30 }, { label: "Hidden details", xp: 10 }], full: false, badges: [] }, result: "won", headline: "Farhan carries the day.", detail: "Best detail: The withdrawal that never happened, 22 points.", why: "More points: 29 to 6.", tryNow: { clue: "Two inks on the note", questions: ["The amount is in a different ink from her signature, isn’t it?", "You wrote the amount yourself, didn’t you?"] }, rematch: true } };
};
const report: Report = { title: "Ram v. Sita, sample case", headline: ["You opened 1 of 3", "hidden details"], marks: ["plain", "half", "open", "plain", "half", "plain", "half", "plain"], skills: [{ id: "one", label: "One fact at a time", n: 4, of: 8, meaning: "Solid: one fact. Dotted: several at once", marks: [true, true, false, true, false, false, true, false] }, { id: "lead", label: "Leading", n: 6, of: 8, meaning: "The question suggests its answer.", marks: [] }, { id: "short", label: "Short", n: 7, of: 8, meaning: "At most 20 words.", marks: [] }], tooFew: null, weak: [{ ref: "r1", n: 6, to: null, title: "Ask for one fact at a time", question: "Why did you lend the money, how did you pay it and who was there?", why: "Three questions in one. He can answer the easiest and leave the rest." }], missed: [{ name: "Two inks on the note", truth: "The amount and the date are in my handwriting.", clue: "The signature is blue, the amount is black." }, { name: "The late entry", truth: "She wrote it on Tuesday, on my word.", clue: "The loan stands below the entries of 14 March." }], help: [], notice: N };
const stage = (code: string): Stage => {
  const W = { id: "s", name: "Sita", age: 38, role: "tailor", portrait: "sita" }, wait = /wait/i.test(code);
  return { code, title: "Ram v. Sita", phase: wait ? "lobby" : "questioning", serverNow: Date.now(), phaseEndsAt: null, joinUrl: `${location.origin}/d/${code}`, winner: null, seats: wait ? [null, null] : [{ side: "a", name: "Farhan", actsFor: "Sita", witness: ram.witness, mood: "cracked", clockMs: 71000, clockRunning: false, admissions: 2, questionsLeft: 1, connected: true, finished: false, last: admission(7, "You have not filed any passbook showing that withdrawal, have you?") }, { side: "b", name: "Ananya", actsFor: "Ram", witness: W, mood: "guarded", clockMs: 64000, clockRunning: false, admissions: 1, questionsLeft: 2, connected: true, finished: false, last: T(6, "You signed the note yourself, did you not?", "I signed. I have always said so.") }] };
};
const home: Home = { me, date: "Thursday, 24 December", dayNumber: 13, solos: [], path: { title: "Know the brief", about: "", passed: false, next: null, lessons: [] }, daily: { runId: null, headline: ["Meena keeps", "the books.", "One entry", "sits in the", "wrong place."], witness: { id: "m", name: "Meena", age: 45, role: "bookkeeper", portrait: "meena" }, minutes: 4, done: false, card: null }, matters: [{ code: "PLAY1", title: "Ram v. Sita, a challenge from Ananya", state: "until Friday, 6 pm", action: "Take your side" }], past: [{ code: "DONE1", title: "Ram v. Sita", line: "Won, 29 to 6" }] };
const clue = (name: string) => ({ id: name, name, points: 33, clue: "The signature is in blue ink, the amount in black.", guarded: "The note was complete when she signed it.", damaging: "The amount and the date are in my handwriting. She had already signed.", harmless: "Her pen ran dry. Kumar lent her his.", keys: [{ test: "Points to the different ink.", counts: "blue and black, two pens", notCounts: "asks only who wrote it", documentId: "D1" }, { test: "Says that Ram wrote the amount.", counts: "whose handwriting it is", notCounts: "says only that the form was blank", documentId: null }], questions: ["You wrote that amount yourself after she signed, didn’t you?"], law: "Section 20 of the Negotiable Instruments Act may let a holder complete a stamped form." });
const sample: OpenCase = { title: "Ram v. Sita", status: "Draft, not yet approved by a professor", story: ram.story, issues: ram.issues, documents: ram.documents, rules: ["Exactly one of clues A and B is damaging."], sides: [{ side: "a", actsFor: "Sita", witness: ram.witness, affidavit: ram.affidavit, background: ["I have lent small sums to friends."], clues: [clue("Two inks on the note"), clue("The late entry")] }, { side: "b", actsFor: "Ram", witness: { id: "s", name: "Sita", age: 38, role: "tailor", portrait: "sita" }, affidavit: ram.affidavit.slice(0, 3), background: ["I have two sewing machines."], clues: [clue("The transfer")] }], notice: N };

export async function transport(method: string, path: string, body?: unknown): Promise<{ status: number; data: unknown }> {
  await new Promise((r) => setTimeout(r, path.endsWith("/ask") ? 500 : 60));
  const p = path.replace(/^\/api\//, "").split("/"), ok = (data: unknown) => ({ status: 200, data: structuredClone(data) }), no = (s: number, m: string) => ({ status: s, data: { error: { code: "mock", message: m, retry: false } } });
  if (p[0] === "players") return ok({ token: "mock", me });
  if (p[0] === "me") { if (method === "PATCH") me.name = (body as { name: string }).name; return ok(me); }
  if (p[0] === "home") return ok(home);
  if (p[0] === "first") return ok(selvam);
  if (p[0] === "sample") return ok(sample);
  if (p[0] === "demo") return ok({ baseUrl: "http://192.168.1.20:8000", model: "none, offline matcher only", wordModel: true, cases: 4 });
  if (p[0] === "runs") {
    if (!p[1]) return ok(getRun((body as { mode: string }).mode + "-" + Math.random().toString(36).slice(2, 6)));
    const r = getRun(p[1]);
    if (p[2] === "report") return ok(report);
    if (p[2] === "retry") return ok(getRun("first-" + Math.random().toString(36).slice(2, 6)));
    if (p[2] === "ask") {
      const b = body as AskBody, t = answer(r.turns, b, r.mode === "first");
      r.turns.push(t); r.questionsUsed++; r.mood = t.mood;
      r.help = r.mode !== "first" ? null : r.questionsUsed >= 5 ? { kind: "half", text: "Begin with the slip.", half: "The signature on the slip is" } : r.questionsUsed >= 3 ? { kind: "clue", text: "Look at the delivery slip again.", documentId: "D1" } : null;
      if (t.kind === "opened" || r.questionsUsed >= 6) finish(r, t.kind === "opened");
      return ok({ turn: t, refused: null, view: r });
    }
    return ok(r);
  }
  if (p[0] === "duels") {
    if (!p[1]) return ok(getDuel({ live: "LOBBY", challenge: "READC", practice: "READP", prepared: "PLAYP" }[(body as { kind: string }).kind]!));
    if (p[2] === "invite") return ok({ title: "Ram v. Sita", from: "Ananya", actsFor: "Sita", kind: "live", expiresAt: null, full: false });
    if (p[1].startsWith("INV") && !p[2]) return no(403, "You are not in this duel.");
    if (p[2] === "report") return ok(report);
    if (p[2] === "reveal") { if (p[3]) step++; else step = Number(new URLSearchParams(location.search).get("step") ?? 0); return ok(reveal(p[1])); }
    if (p[2] === "ask") { const d = duels.get(p[1])!, t = answer(d.turns, body as AskBody, false); d.turns.push(t); d.mood = t.mood; d.you.questionsUsed++; d.you.score += t.points; if (t.kind === "opened") d.you.admissions++; return ok({ turn: t, refused: null, view: getDuel(p[1]) }); }
    if (p[2] === "ready") { duels.set(p[1], { ...duel("PLAY"), code: p[1] }); }
    if (p[2] === "leave") { duels.set(p[1], { ...duel("CANC"), code: p[1] }); }
    return ok(getDuel(p[1]));
  }
  if (p[0] === "stage") return ok(p[1] === "prepared" ? { code: "WAITS" } : stage(p[1]));
  if (p[0] === "log") return ok(p[2] ? { question: "x", provider: "Offline matcher and a language model", sent: "You match a law student’s question with numbered keys.\n\nWitness: Ram\nKeys\n1. Asks for bank proof of the withdrawal.\n2. Asks who wrote the amount.\n\nQuestion: You have not filed any passbook, have you?", received: '{"keys":[{"id":1,"words":"have not filed any passbook"}]}', confirmSent: null, confirmReceived: null, offline: [{ key: "1. Asks for bank proof", score: 0.71, words: true, found: true }, { key: "2. Asks who wrote the amount", score: 0.12, words: false, found: false }], decision: ["The question is allowed: no insult, no private data.", "The offline matcher found key 1.", "The second check confirmed key 1.", "All keys of this clue are met. The clue is damaging in this match.", "The admission written for this clue was sent to the student."], notSent: ["Which version is true this time", "The admission", "The student’s name and score"] } : { runId: p[1], title: "Ram v. Sita", turns: [...ramTurns, admission(3, "You have not filed any passbook, have you?")] });
  return no(404, "Not found.");
}
