// The contract between the server and the screens. The server builds exactly these shapes in chanakya/play/views.py.
// Nothing here ever says how many details are left, or that a question was close, while a run is still open.

export type Mood = "calm" | "guarded" | "uneasy" | "cracked" | "annoyed";
export type Mode = "first" | "daily" | "quick";

export interface ApiError { error: { code: string; message: string; retry: boolean } }

export interface Me { id: string; name: string; practiceDays: number; playedToday: boolean; firstDone: boolean }
/** POST /api/players */
export interface NewPlayer { token: string; me: Me }

export interface Doc {
  id: string;
  title: string;
  /** How a person would say it: "the promissory note" */
  short: string;
  /** What can be seen on it. */
  lines: string[];
  /** A drawing the screens know. Others are shown as plain text on a sheet. */
  picture?: "note" | "daybook" | null;
}

export interface WitnessInfo { id: string; name: string; age: number; role: string; portrait: string }

export interface Brief {
  caseId: string;
  title: string;
  /** "You act for Sita." */
  youActFor: string;
  /** Short paragraphs. */
  story: string[];
  issues: string[];
  witness: WitnessInfo;
  affidavit: { n: number; text: string }[];
  documents: Doc[];
  /** Court words that open a plain meaning on a tap. */
  words: { word: string; meaning: string }[];
  sample: boolean;
  notice: string;
}

export type TurnKind =
  | "answer"        // an ordinary reply, including guarded answers. Never says that a question was close
  | "opened"        // the admission
  | "explained"     // the clue was innocent this time
  | "contradiction" // the witness cannot explain two statements that conflict
  | "put"           // your side's case was put and denied
  | "which"         // several topics in one question
  | "need_document" // "I would need to see that document."
  | "court"         // the court stops an insulting question
  ;

export interface Opened {
  name: string;
  /** Only in a duel. */
  points?: number;
  /** The sworn paragraph that breaks, with the exact words to strike. Absent for an innocent explanation. */
  sworn?: { n: number; text: string; struck: string } | null;
  /** The sentence to set large, and the words in it that carry the weight. */
  headline: string;
  strong: string[];
  rest: string;
}

export interface Turn {
  n: number;
  question: string;
  documentId?: string | null;
  /** The exact words of the reply. */
  reply: string;
  kind: TurnKind;
  mood: Mood;
  opened?: Opened | null;
  points: number;
  at: number;
}

/** Shown after 3 questions without an admission ("clue"), and after 5 ("half"). Only in the first witness. */
export interface Help { kind: "clue" | "half"; text: string; documentId?: string | null; half?: string | null }

export interface RunResult {
  opened: boolean;
  openedAt: number | null;
  /** One mark for each question asked. "half" met one key. Only sent when the run is over. */
  marks: ("plain" | "half" | "open")[];
  name: string;
  headline: string;
  strong: string[];
  rest: string;
  /** The harmless truth this clue has at other times. */
  otherTime: string;
  /** The closest question, when it stayed closed. */
  closest: { n: number; question: string; lacked: string } | null;
  helpUsed: string[];
  card: ResultCard;
}

/** A fixed list of fields. Nothing about the case or the clue can get onto the card. */
export interface ResultCard {
  title: string;       // "Daily Witness"
  date: string;        // "14 March"
  line: string;        // "Opened in 4 of 6 questions"
  marks: ("plain" | "half" | "open")[];
  challenge: string;   // "Can you do it in fewer?"
  notice: string;
  text: string;        // the same card as plain text for a chat
}

/** GET /api/runs/:id. mode first or daily */
export interface Run {
  id: string;
  mode: Mode;
  status: "open" | "done";
  brief: Brief;
  mood: Mood;
  turns: Turn[];
  questionsUsed: number;
  questionsMax: number;
  /** Tap-to-ask questions, first witness only. */
  starters: string[];
  help: Help | null;
  result: RunResult | null;
  /** Set when a question is saved but the answer has not come yet. */
  waiting: boolean;
}

/** POST /api/runs/:id/ask and POST /api/duels/:code/ask. key: made once by the browser for each question. Sending it again is safe. */
export interface AskBody { key: string; text: string; documentId?: string | null }
export interface AskResult<View> {
  /** null when the text was not taken as a question; then `refused` says why in one sentence. */
  turn: Turn | null;
  refused: string | null;
  view: View;
}

/** GET /api/home */
export interface Home {
  me: Me;
  date: string; // "Thursday, 24 December"
  daily: {
    runId: string | null;
    headline: string[]; // lines
    witness: WitnessInfo;
    minutes: number;
    done: boolean;
    card: ResultCard | null;
  } | null;
  /** Duels that wait for something. */
  matters: { code: string; title: string; state: string; action: string }[];
  /** Finished duels, newest first, at most 5. */
  past: { code: string; title: string; line: string }[];
  dayNumber: number;
}

export type DuelKind = "live" | "challenge" | "practice" | "prepared";
export type DuelPhase =
  | "lobby"        // waiting for the other player
  | "reading"      // 4 minutes with the brief, or until both are ready
  | "starting"     // both see the same countdown to `phaseEndsAt`
  | "questioning"
  | "waiting"      // you are finished, the other is not
  | "done"         // the reveal is open
  | "cancelled";

export interface Seat {
  name: string;
  actsFor: string;
  admissions: number;
  connected: boolean;
  ready: boolean;
  finished: boolean;
  practice: boolean;
}

export interface Duel {
  code: string;
  kind: DuelKind;
  title: string;
  phase: DuelPhase;
  /** Server time in ms at the moment of sending. Screens count from this, never from the phone's clock. */
  serverNow: number;
  phaseEndsAt: number | null;
  /** Challenge link: when it runs out. */
  expiresAt: number | null;
  you: Seat & {
    side: "a" | "b";
    clockMs: number;
    clockRunning: boolean;
    questionsUsed: number;
    questionsMax: number;
    score: number;
  };
  opponent: Seat | null;
  brief: Brief | null; // null in the lobby
  mood: Mood;
  turns: Turn[];
  /** "Ananya got an admission from your witness, Sita". `id` changes with each new line. */
  news: { id: number; text: string } | null;
  /** The last reaction from the other player. */
  reaction: { id: number; text: string } | null;
  waiting: boolean;
  /** Seconds of protection left when the connection is lost. */
  holdLeft: number;
  /** For "cancelled". */
  reason: string | null;
  rematchCode: string | null;
}

export const REACTIONS = ["Well asked.", "Objection!", "I did not see that coming.", "Good luck.", "Nerves of steel.", "The court is amused."];

export interface RevealCard {
  n: number;
  of: number;
  /** Who was looking for this one. */
  hunter: "you" | "them";
  hunterName: string;
  name: string;
  witness: WitnessInfo;
  documentId: string | null;
  document: Doc | null;
  truth: string;
  strong: string[];
  /** What the same clue is in other matches. */
  otherTime: string;
  opened: boolean;
  points: number;
  /** The question that opened it. */
  question: { n: number; text: string } | null;
  closest: { n: number; text: string; lacked: string } | null;
}

/** GET /api/duels/:code/reveal, and POST /api/duels/:code/reveal/next turns one more. */
export interface Reveal {
  code: string;
  title: string;
  step: "count" | "extras" | "card" | "winner";
  you: { name: string; actsFor: string; admissions: number; points: number };
  them: { name: string; actsFor: string; admissions: number; points: number };
  extras: { label: string; you: number; them: number }[];
  card: RevealCard | null;
  /** Points on the table so far, in the order the cards turn. */
  soFar: { you: number; them: number };
  winner: {
    result: "won" | "lost" | "draw";
    headline: string;
    detail: string | null;
    why: string;
    /** Clues you missed, with two approved questions each. */
    tryNow: { clue: string; questions: string[] } | null;
    rematch: boolean;
  } | null;
}

/** GET /api/runs/:id/report or /api/duels/:code/report */
export interface Report {
  title: string;
  headline: string[]; // two lines
  marks: ("plain" | "half" | "open")[];
  /** Empty when fewer than 8 questions were asked. */
  skills: { id: string; label: string; n: number; of: number; meaning: string; marks: boolean[] }[];
  tooFew: string | null;
  change: { title: string; n: number; question: string; why: string } | null;
  missed: { name: string; truth: string; clue: string }[];
  help: string[];
  notice: string;
}

/** GET /api/stage/:code. The big screen. Only what both players may see. */
export interface Stage {
  code: string;
  title: string;
  phase: DuelPhase;
  serverNow: number;
  phaseEndsAt: number | null;
  joinUrl: string;
  seats: (null | {
    side: "a" | "b";
    name: string;
    actsFor: string;
    witness: WitnessInfo;
    mood: Mood;
    clockMs: number;
    clockRunning: boolean;
    admissions: number;
    questionsLeft: number;
    connected: boolean;
    finished: boolean;
    /** Shown on the big screen because both witnesses answer in open court. */
    last: Turn | null;
  })[];
  winner: string | null;
}

/** GET /api/log/:runId/:n. What the AI was given and what the code did with it. Only after the run is over. */
export interface AiLog {
  question: string;
  provider: string;
  sent: string | null;
  received: string | null;
  confirmSent: string | null;
  confirmReceived: string | null;
  offline: { key: string; score: number; words: boolean; found: boolean }[];
  decision: string[];
  notSent: string[];
}
export interface AiLogList { runId: string; title: string; turns: { n: number; question: string; reply: string; kind: TurnKind }[] }

/** GET /api/sample. The open sample case, both sides, hidden file included. */
export interface OpenCase {
  title: string;
  status: string;
  story: string[];
  issues: string[];
  documents: Doc[];
  rules: string[];
  sides: {
    side: "a" | "b";
    actsFor: string;
    witness: WitnessInfo;
    affidavit: { n: number; text: string }[];
    background: string[];
    clues: {
      id: string;
      name: string;
      points: number;
      clue: string;
      guarded: string;
      damaging: string;
      harmless: string;
      keys: { test: string; counts: string; notCounts: string; documentId: string | null }[];
      questions: string[];
      law: string;
    }[];
  }[];
  notice: string;
}

/** GET /api/demo. Is the show set up? */
export interface DemoInfo { baseUrl: string; model: string; modelLocal?: boolean; modelResting?: boolean; wordModel: boolean; cases: number }
