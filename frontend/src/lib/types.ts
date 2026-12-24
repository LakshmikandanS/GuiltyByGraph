/**
 * The API contract between the web app and the server.
 * Field names are the same in Python and TypeScript. All paths start with /api/v1.
 * Nothing here may carry a hidden detail that has not been opened or revealed.
 */

export type Side = "plaintiff" | "defendant";
export type Mode = "tutorial" | "daily" | "solo" | "quick" | "full" | "live";
export type Tone = "calm" | "guarded" | "uneasy" | "cracked" | "annoyed";
export type Outcome =
  | "notice" | "which_one" | "need_document" | "opened" | "cleared" | "guarded"
  | "repeat" | "denied" | "affidavit" | "background" | "unknown";

export interface ApiError { error: { code: string; message: string; retry: boolean } }

// ---- people ---------------------------------------------------------------------------------

export interface Player {
  id: string; name: string; portrait: string; college: string | null;
  is_professor: boolean; is_sample: boolean;
}
/** POST /players {name, portrait, college?, is_professor?} */
export interface NewPlayer { player: Player; token: string }

// ---- cases, as a student may see them ----------------------------------------------------------

export interface PublicDocument {
  id: string; title: string; kind: string; date: string | null; caption: string;
  lines: { label: string; text: string; ink: "black" | "blue" | "red" | "faded"; style: "print" | "hand" | "signature" | "stamp" | "strike" }[];
}
export interface PublicWitness {
  id: string; name: string; side: Side; role: string; age: number; portrait: string; manner: string; intro: string;
  affidavit: { id: string; text: string }[];
  can_question: boolean;
}
export interface PublicCase {
  id: string; title: string; tagline: string; format: "full" | "short" | "daily"; area: string;
  difficulty: 1 | 2 | 3; regime: "BSA2023" | "IEA1872"; law_note: string; filed_on: string;
  review: "draft" | "approved"; reading_seconds: number;
  your_side: Side | null;
  parties: Record<Side, { name: string; role: string; wants: string }>;
  story: string[]; claim: string; defence: string;
  issues: { id: string; text: string }[];
  timeline: { date: string; text: string }[];
  documents: PublicDocument[];
  witnesses: PublicWitness[];
}
/** GET /cases */
export interface CaseCard {
  id: string; title: string; tagline: string; format: "full" | "short"; area: string; difficulty: 1 | 2 | 3;
  minutes: number; review: "draft" | "approved"; versions: number; best_score: number | null; plays: number;
  playable_sides: Side[]; people: { name: string; portrait: string }[];
}

// ---- asking questions ------------------------------------------------------------------------------

export interface Notice {
  id: string; title: string; text: string;
  law: string | null; // "BSA section 155", or null for practice advice
}
export interface Exchange {
  id: string; seq: number; witness_id: string; document_id: string | null;
  text: string; reply: string; tone: Tone; outcome: Outcome;
  notice: Notice | null;
  opened: { clue_id: string; title: string; points: number; kind: "hidden" | "contradiction" } | null;
  cleared: { clue_id: string; title: string } | null;
  points: number; // change of score caused by this question
  score: number; // score after this question
}
/** POST /runs {mode, case_id?, side?, pace?}; GET /runs/{id}; POST /runs/{id}/ready; POST /runs/{id}/finish */
export interface RunView {
  id: string; mode: Mode; status: "reading" | "questioning" | "finished"; side: Side; case: PublicCase;
  exchanges: Exchange[]; score: number; found: number; questions_used: number; budget: number | null;
  reading_ends_at: number | null; questions_end_at: number | null; server_time: number; // seconds since 1970
}
/** POST /runs/{id}/questions {witness_id, text, document_id?, client_key} */
export interface AskReply { exchange: Exchange; run: Pick<RunView, "score" | "found" | "questions_used" | "budget" | "status" | "server_time"> }

// ---- after play --------------------------------------------------------------------------------------

export interface DetailResult {
  clue_id: string; witness_id: string; witness_name: string; title: string; kind: "hidden" | "contradiction";
  points: number; truth: "damaging" | "harmless";
  status: "opened" | "missed" | "cleared" | "untouched"; // untouched: harmless this time and never asked
  said: string; // the admission, or the innocent explanation
  other_truth: string | null; // what the same clue means in another session
  where: string; // where the brief hinted at it
  keys_met: number; keys_total: number;
  opened_by: string | null; closest: string | null; // question ids
  note: string; // what it proves and does not prove
}
export interface QuestionReview {
  question_id: string; seq: number; witness_name: string; text: string; reply: string; outcome: Outcome;
  verdict: "strong" | "fine" | "weak";
  marks: { id: string; label: string; ok: boolean | null; why: string }[];
}
export interface TechniqueRate { id: string; label: string; good: number; total: number; tip: string }
export interface ShareCard {
  title: string; line: string; score: number; seconds: number;
  cells: ("opened" | "key" | "cleared" | "nothing" | "notice")[]; // one per question. Reveals no answer
}
export interface Reward {
  xp: { reason: string; amount: number }[]; xp_total: number;
  rank: { title: string; level: number; xp: number; xp_floor: number; xp_next: number; levelled_up: boolean };
  streak: { before: number; after: number; first_today: boolean };
  badges: Badge[]; law_cards: LawCard[];
  quests: Quest[]; // quests this activity moved
  rating: { before: number; after: number } | null;
}
/** GET /runs/{id}/report */
export interface Report {
  run_id: string; mode: Mode; case_id: string; case_title: string; side: Side;
  score: number; found: number; total: number; contradictions_found: number; contradictions_total: number;
  details: DetailResult[];
  puts: { id: string; text: string; done: boolean }[];
  technique: TechniqueRate[]; // empty when fewer than 4 questions were asked
  notices: Notice[];
  advice: { text: string; question_id: string | null }[]; // at most 3
  questions: QuestionReview[];
  rewrite: string[]; // up to 2 question ids worth rewriting
  minutes: number; share: ShareCard; reward: Reward | null;
}
/** POST /questions/{id}/rewrite {text} */
export interface RewriteResult { before: QuestionReview; after: QuestionReview; better: boolean; comment: string }

// ---- progress ----------------------------------------------------------------------------------------------

export interface Badge { id: string; name: string; how: string; icon: string; earned_at: number | null; progress: number; goal: number }
export interface LawCard { id: string; title: string; section: string; text: string; tip: string; verified: boolean; owned: boolean }
export interface Quest { id: string; title: string; progress: number; goal: number; xp: number; done: boolean }
export interface LeagueRow { place: number; player: Player; xp: number; is_you: boolean }
export interface StreakView {
  days: number; best: number; adjournments: number; today_done: boolean; pace: 3 | 5 | 7; on_vacation: boolean;
  week: { date: string; label: string; state: "done" | "missed" | "adjourned" | "today" | "ahead" }[];
}
/** GET /home */
export interface Home {
  player: Player;
  rank: { title: string; level: number; xp: number; xp_floor: number; xp_next: number };
  rating: number | null;
  streak: StreakView;
  daily: DailyCard;
  quests: Quest[];
  league: { name: string; place: number; size: number; ends_at: number; sample: boolean; rows: LeagueRow[] };
  next_lesson: { id: string; unit: string; title: string } | null;
  cases: CaseCard[];
}
/** GET /daily */
export interface DailyCard {
  date: string; number: number; case_id: string; headline: string;
  witness: { name: string; portrait: string; role: string };
  done: boolean; run_id: string | null; share: ShareCard | null; players_today: number;
}
/** GET /profile */
export interface Profile {
  player: Player; home: Pick<Home, "rank" | "rating" | "streak">;
  totals: { details: number; contradictions: number; questions: number; cases: number; duels: number; wins: number };
  skills: { id: string; label: string; value: number; sample: number }[]; // 0 to 100, with the number of questions behind it
  badges: Badge[]; law_cards: LawCard[];
  history: { id: string; kind: string; title: string; score: number; result: "win" | "loss" | "draw" | "none"; at: number }[];
}

// ---- Skill Path ------------------------------------------------------------------------------------------------

export interface PathView {
  units: { id: string; title: string; skill: string; about: string;
    lessons: { id: string; title: string; state: "done" | "open" | "locked"; stars: number }[] }[];
}
export type Exercise =
  | { id: string; kind: "choose"; prompt: string; scene?: ExerciseScene; options: { id: string; text: string }[] }
  | { id: string; kind: "order"; prompt: string; scene?: ExerciseScene; items: { id: string; text: string }[] }
  | { id: string; kind: "match"; prompt: string; scene?: ExerciseScene; left: { id: string; text: string }[]; right: { id: string; text: string }[] }
  | { id: string; kind: "spot"; prompt: string; scene?: ExerciseScene; lines: { id: string; text: string }[]; pick: number }
  | { id: string; kind: "write"; prompt: string; scene?: ExerciseScene; placeholder: string };
export interface ExerciseScene { portrait?: string; name?: string; says?: string; note?: string; document?: PublicDocument }
/** GET /path/lessons/{id} */
export interface Lesson { id: string; unit: string; title: string; intro: string; exercises: Exercise[] }
/** POST /path/lessons/{id}/check {exercise_id, answer}: answer is an option id, a list of ids, a map of ids, or text */
export interface CheckResult { correct: boolean; explain: string; answer: unknown; law_card: LawCard | null }
/** POST /path/lessons/{id}/complete {wrong: number} */
export interface LessonDone { stars: number; reward: Reward; next: { id: string; title: string } | null }

// ---- duels --------------------------------------------------------------------------------------------------------

export type DuelPhase = "waiting" | "reading" | "questioning" | "review" | "closing" | "reveal" | "cancelled";
export type Ground = "several_topics" | "already_answered" | "insulting" | "private_talks" | "no_document";
export interface Seat {
  player: Player; side: Side; kind: "human" | "computer" | "ghost"; level: "gentle" | "steady" | "sharp" | null;
  connected: boolean; ready: boolean; finished: boolean;
  questions_used: number; found: number; score: number; rating: number | null;
}
export interface ScoreSheet {
  details: number; puts: number; objections: number; repairs: number; closing: number; penalties: number; total: number;
  questions: number; lines: { label: string; points: number }[];
}
export interface RevealStep {
  side: Side; // whose secret it was
  detail: DetailResult; found_by: "you" | "opponent" | null; question: string | null;
}
export interface DuelResult {
  winner: "you" | "opponent" | "draw"; reason: string;
  you: ScoreSheet; opponent: ScoreSheet; steps: RevealStep[];
  opponent_log: Exchange[]; reward: Reward | null; report: Report;
}
export interface DuelView {
  id: string; code: string; join_url: string; kind: "quick" | "full"; pace: "normal" | "demo"; ranked: boolean;
  phase: DuelPhase; phase_ends_at: number | null; server_time: number;
  case: PublicCase; you: Seat; opponent: Seat | null; run: RunView;
  /** Full Duel, from the review phase: what the other side asked your witnesses. */
  heard: Exchange[] | null;
  review: { objections_left: number; repairs_left: number;
    objections: { question_id: string; ground: Ground; right: boolean; points: number; why: string }[];
    repairable: { clue_id: string; title: string; points: number; witness_id: string }[];
    repairs: { clue_id: string; text: string; reply: string; worked: boolean; points: number }[] } | null;
  closing: { admissions: { clue_id: string; title: string }[]; issues: { id: string; text: string }[];
    sent: boolean; right: Record<string, boolean> | null } | null;
  result: DuelResult | null;
}
/** POST /duels {kind, opponent: "friend"|"anyone"|"computer"|"ghost", case_id?, side?, level?, pace?}
 *  POST /duels/join {code}; GET /duels/{id}; GET /duels (recent and open)
 *  Socket: /ws/duels/{id}?token=... */
export type DuelSend =
  | { type: "ready" } | { type: "finish" } | { type: "ping" } | { type: "rematch" } | { type: "leave" }
  | { type: "ask"; client_key: string; witness_id: string; document_id: string | null; text: string }
  | { type: "object"; question_id: string; ground: Ground }
  | { type: "repair"; clue_id: string; text: string }
  | { type: "closing"; answer: Record<string, string> } // clue id to issue id
  | { type: "reaction"; id: string };
export type DuelReceive =
  | { type: "state"; duel: DuelView } // sent after every change. Always replaces the old state
  | { type: "exchange"; exchange: Exchange } // the reply to your own question
  | { type: "opponent"; event: "joined" | "ready" | "asked" | "admission" | "finished" | "left" | "back"; seat: Seat }
  | { type: "reaction"; from: "you" | "opponent"; id: string }
  | { type: "rematch"; duel_id: string }
  | { type: "error"; code: string; message: string; client_key?: string } | { type: "pong"; server_time: number };

// ---- Classroom Live --------------------------------------------------------------------------------------------------

export type LivePhase = "lobby" | "reading" | "propose" | "vote" | "answer" | "finished";
export interface LivePlayer { id: string; name: string; portrait: string; xp: number; connected: boolean }
export interface Proposal {
  id: string; witness_id: string; document_id: string | null; text: string; votes: number;
  by: string | null; // shown only after the vote
  yours: boolean; voted: boolean; from_room: boolean; // from_room false: the computer suggested it
}
export interface LiveView {
  code: string; join_url: string; role: "host" | "student"; phase: LivePhase; round: number;
  phase_ends_at: number | null; server_time: number;
  case: PublicCase; side: Side; witness_id: string;
  players: LivePlayer[]; count: number;
  proposals: Proposal[]; you: LivePlayer | null;
  exchanges: (Exchange & { by: string })[]; score: number; found: number;
  settings: { propose_seconds: number; vote_seconds: number; auto: boolean };
  result: { report: Report; stars: { name: string; portrait: string; text: string; why: string }[] } | null;
}
/** POST /live {case_id, side?, pace?} makes a room; POST /live/join {code}; GET /live/{code}
 *  Socket: /ws/live/{code}?token=... */
export type LiveSend =
  | { type: "start" } | { type: "begin" } | { type: "open_vote" } | { type: "ask"; proposal_id?: string }
  | { type: "next_round" } | { type: "witness"; witness_id: string } | { type: "finish" }
  | { type: "settings"; propose_seconds?: number; vote_seconds?: number; auto?: boolean }
  | { type: "hide"; proposal_id: string } | { type: "remove"; player_id: string } // host only, up to here
  | { type: "propose"; witness_id: string; document_id: string | null; text: string }
  | { type: "vote"; proposal_id: string } | { type: "reaction"; id: string } | { type: "ping" };
export type LiveReceive =
  | { type: "state"; live: LiveView } | { type: "answer"; exchange: Exchange & { by: string } }
  | { type: "reaction"; id: string } | { type: "removed" }
  | { type: "error"; code: string; message: string } | { type: "pong"; server_time: number };

// ---- professor -----------------------------------------------------------------------------------------------------------

export interface CaseCheck { level: "error" | "warning" | "ok"; where: string; text: string }
/** GET /professor/cases; GET /professor/cases/{id}; PUT /professor/cases/{id}; POST /professor/cases/{id}/approve */
export interface StudioCard { id: string; title: string; format: string; review: "draft" | "approved"; errors: number; warnings: number; versions: number; updated_at: number }
export interface StudioCase { case: Record<string, unknown>; checks: CaseCheck[]; versions: Record<Side, number>; updated_at: number }
/** POST /professor/cases/{id}/test */
export interface TestRun {
  passed: number; total: number; wrong_opens: number; missed: number; ms: number;
  rows: { witness_name: string; question: string; expected: string; got: string; ok: boolean }[];
}
/** POST /professor/cases/{id}/draw: one possible truth, for preview */
export interface DrawPreview { side: Side; truths: { clue_id: string; title: string; witness_name: string; truth: "damaging" | "harmless"; points: number; said: string }[] }
/** GET /professor/class */
export interface ClassDashboard {
  name: string; sample: boolean;
  totals: { students: number; active_week: number; questions: number; details: number; average_score: number };
  activity: { date: string; students: number; questions: number }[];
  details: { clue_id: string; title: string; case_title: string; witness_name: string; found: number; tried: number; closest: string | null }[];
  technique: TechniqueRate[];
  students: { player: Player; streak: number; runs: number; average_score: number; strongest: string; weakest: string; last_seen: number }[];
}
/** GET /professor/debrief/{case_id} */
export interface Debrief {
  case_title: string; sample: boolean; runs: number; headline: string;
  talking_points: { title: string; text: string; law: string | null }[];
  missed: { title: string; where: string; found: number; tried: number; closest_question: string | null; better_question: string }[];
  best_questions: { text: string; reply: string; by: string }[];
  exercise: string;
}
/** GET /professor/appeals; POST /questions/{id}/appeal {reason}; POST /professor/appeals/{id} {decision} */
export interface Appeal { id: string; question: string; reply: string; witness_name: string; case_title: string; reason: string; suggested: string | null; status: "open" | "upheld" | "rejected"; at: number }
