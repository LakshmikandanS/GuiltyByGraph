import { useEffect, useLayoutEffect, useMemo, useRef, useState, type FormEvent, type ReactNode } from "react";
import { Portrait } from "../art/Portrait";
import { Marks } from "../art/Strokes";
import { DocView, Papers, Plain, Sheet, Struck, Tape, docPicture, split } from "../ui/bits";
import type { Pending } from "../lib/hooks";
import { prefs, store } from "../lib/prefs";
import type { Brief, Doc, Help, Mood, Turn } from "../lib/types";

interface Props {
  refId: string;
  brief: Brief;
  mood: Mood;
  turns: Turn[];
  pending: Pending | null;
  lost: boolean;
  refused: string | null;
  back: Pending | null;
  onAsk: (text: string, documentId: string | null, after: number) => void;
  onTyping: () => void;
  /** Clock, question number, both sides: whatever this mode shows above the record. */
  status: ReactNode;
  /** One line under the status: news from the other side. */
  news?: ReactNode;
  leave: ReactNode;
  /** Reactions, only in a duel between two people. */
  say?: ReactNode;
  starters?: string[];
  help?: Help | null;
  /** Shown in place of the question box when no more questions can be asked. */
  after?: ReactNode;
  total: number;
}

type Step = "asked" | "speaking" | "struck" | "named";
const isBig = (t: Turn) => (t.kind === "opened" || t.kind === "explained") && !!t.opened;

/** Runs one reply: silence, words, the redrawing, the red pen, the name. Any tap ends it. */
function useMoment(turn: Turn | null, fresh: boolean) {
  const [step, setStep] = useState<Step>(fresh ? "asked" : "named"), [shown, setShown] = useState(fresh ? 0 : 999);
  const timers = useRef<number[]>([]);
  const stop = () => { timers.current.forEach(clearTimeout); timers.current = []; };
  const finish = () => { stop(); setShown(999); setStep("named"); };
  useLayoutEffect(() => {
    stop();
    if (!turn || !fresh || prefs().still) { setShown(999); setStep("named"); return; }
    const at = (ms: number, f: () => void) => timers.current.push(window.setTimeout(f, ms));
    setShown(0); setStep("asked");
    let t = 520, i = 0;
    if (isBig(turn) && turn.opened) {
      const o = turn.opened, head = split(o.headline, turn.kind === "opened" ? o.strong : []).flatMap((p) => p.t.split(/\s+/).filter(Boolean).map((w) => ({ w, bold: p.bold })));
      t = 700; at(t, () => setStep("speaking"));
      const slow = Math.min(300, 1500 / Math.max(1, head.filter((h) => h.bold).length));
      for (const h of head) { const n = ++i; at(t, () => setShown(n)); t += h.bold ? slow : 90; }
      at(t + 60, () => setStep("struck"));
      const rest = o.rest.split(/\s+/).filter(Boolean), pace = Math.min(48, 900 / Math.max(1, rest.length));
      t += 160;
      for (let k = 0; k < rest.length; k++) { const n = ++i; at(t, () => setShown(n)); t += pace; }
      at(t + 200, () => setStep("named"));
    } else {
      at(t, () => setStep("speaking"));
      const words = turn.reply.split(/\s+/).filter(Boolean), pace = Math.min(85, 1500 / words.length);
      words.forEach((w) => { const n = ++i; at(t, () => setShown(n)); t += pace + (/[.!?]$/.test(w) ? 140 : 0); });
      at(t + 80, () => setStep("named"));
    }
    return stop;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [turn?.n, fresh]);
  return { step, shown, finish, busy: step !== "named" };
}

function Said({ text, strong = [], from = 0, shown }: { text: string; strong?: string[]; from?: number; shown: number }) {
  let i = from;
  return <>{split(text, strong).map((p, k) => {
    const body = p.t.split(/(\s+)/).map((w, j) => (/\S/.test(w) ? <span key={j} className={i++ < shown ? "w" : "w off"}>{w}</span> : w));
    return p.bold ? <strong key={k}>{body}</strong> : <span key={k}>{body}</span>;
  })}</>;
}
const count = (s: string) => s.split(/\s+/).filter(Boolean).length;
const headSize = (s: string) => (s.length <= 40 ? "h1" : s.length <= 78 ? "h2" : "h3");

export function QA({ turns, broken = true }: { turns: Turn[]; broken?: boolean }) {
  if (!turns.length) return <p className="quiet">Nothing on the record yet.</p>;
  return (
    <ol className="qa">
      {turns.map((t) => (
        <li key={t.n} data-kind={t.kind}>
          <span className="num">{t.n}</span>
          <span><span className="q">{t.question}</span><span className="a">{t.reply}</span>
            {broken && t.kind === "opened" && t.opened && <span className="flag red">{t.opened.name}</span>}
            {broken && t.kind === "explained" && t.opened && <span className="flag">{t.opened.name}. Explained.</span>}</span>
        </li>
      ))}
    </ol>
  );
}

export function Courtroom(p: Props) {
  const { brief, turns, pending } = p, w = brief.witness;
  // answers that were there when the page opened are not played again
  const [first] = useState(turns.length), last = turns[turns.length - 1] ?? null, before = turns[turns.length - 2] ?? null;
  const asking = !!pending && !(last && last.n > pending.after);
  const m = useMoment(last, !!last && last.n > first);
  const [sheet, setSheet] = useState<"papers" | "record" | "docs" | null>(null);
  const [draft, setDraft] = useState(() => store.read("draft." + p.refId) ?? ""), [doc, setDoc] = useState<Doc | null>(null);
  const [slow, setSlow] = useState(false), box = useRef<HTMLTextAreaElement>(null), stage = useRef<HTMLDivElement>(null), played = useRef(false);
  const kept = turns.filter((t, i) => t.kind === "opened" && t.opened?.sworn && (i < turns.length - 1 || !m.busy)).map((t) => ({ n: t.opened!.sworn!.n, struck: t.opened!.sworn!.struck }));

  useEffect(() => { store.write("draft." + p.refId, draft || null); }, [draft, p.refId]);
  useEffect(() => {
    // the server did not take the text as a question: give it back
    if (p.back) { setDraft((d) => d || p.back!.text); setDoc(brief.documents.find((d) => d.id === p.back!.documentId) ?? null); }
  }, [p.back, brief]);
  useEffect(() => { setSlow(false); if (!asking) return; const t = setTimeout(() => setSlow(true), 4000); return () => clearTimeout(t); }, [asking]);
  useLayoutEffect(() => { const b = box.current; if (b) { b.style.height = "0"; b.style.height = Math.min(b.scrollHeight + 2, 132) + "px"; } }, [draft, p.after]);
  useEffect(() => { stage.current?.scrollTo({ top: 0 }); }, [last?.n, asking]);
  useEffect(() => {
    // on a short phone the end of a long admission is below the edge: follow it
    if (m.step !== "named") { played.current = true; return; }
    const r = stage.current; if (played.current && r && r.scrollHeight > r.clientHeight + 14) r.scrollTo({ top: r.scrollHeight, behavior: prefs().still ? "auto" : "smooth" });
    played.current = false;
  }, [m.step]);
  useEffect(() => {
    if (!m.busy) return;
    const skip = (e: KeyboardEvent) => { if (e.key === "Escape" || (e.key === " " && document.activeElement !== box.current)) m.finish(); };
    addEventListener("keydown", skip); return () => removeEventListener("keydown", skip);
  });

  const send = (text: string) => {
    const t = text.trim();
    if (!t || asking || m.busy) return;
    p.onAsk(t, doc?.id ?? null, last?.n ?? 0);
    setDraft(""); setDoc(null); box.current?.blur();
  };
  const submit = (e: FormEvent) => { e.preventDefault(); send(draft); };

  // while the witness thinks, the face stays as it was; the new mood comes with the words
  const old = before?.mood ?? "calm";
  const mood: Mood = asking ? (last?.mood === "cracked" ? "uneasy" : last?.mood ?? p.mood)
    : m.step === "asked" ? (last?.kind === "opened" ? "uneasy" : old === "cracked" ? "uneasy" : old)
    : m.step === "speaking" && last?.kind === "opened" ? "uneasy" : last?.mood ?? p.mood;

  const big = !asking && last && isBig(last), o = big ? last.opened! : null, opened = big && last.kind === "opened";
  const q = asking ? { n: (last?.n ?? 0) + 1, text: pending!.text, doc: pending!.documentId } : last ? { n: last.n, text: last.question, doc: last.documentId } : null;
  const shownDoc = q?.doc ? brief.documents.find((d) => d.id === q.doc) : undefined;
  const long = !!q && !big && q.text.length + (asking ? 0 : last?.reply.length ?? 0) > 150;
  const helpDoc = p.help?.documentId ? brief.documents.find((d) => d.id === p.help!.documentId) : undefined;
  const spoken = !asking && last && !m.busy ? `${w.name} answers: ${last.reply} ${opened ? `Hidden detail opened: ${o!.name}.` : last.kind === "explained" ? `${o?.name ?? ""} Explained. Innocent this time.` : ""}` : "";
  const strokes = useMemo(() => turns.map((t) => (t.kind === "opened" ? ("open" as const) : ("plain" as const))), [turns]);

  return (
    <div className="court" onClick={() => m.busy && m.finish()}>
      <aside className="side-papers" aria-label="Case papers">
        <p className="case-name"><b>{brief.title}</b>{brief.sample && <span className="quiet">, sample case</span>}</p>
        <Papers brief={brief} broken={kept} />
      </aside>

      <div className="status">{p.status}</div>
      {p.news}

      <main className={`room ${big ? "is-big" : ""} ${long ? "is-long" : ""} ${q ? "" : "is-empty"}`}>
        <div className="names">
          <h1>{w.name}</h1>
          <button type="button" className="line only-phone" onClick={() => setSheet("papers")}>Papers</button>
          <button type="button" className="line only-phone" onClick={() => setSheet("record")}>Record</button>
          {p.say}
          <span className="leave">{p.leave}</span>
        </div>
        <div className="record" ref={stage}>
          <section className="stage" aria-label="The last question">
            <div className="easel"><Portrait who={w.portrait} name={`${w.name}, ${w.age}`} mood={mood} /></div>
            <div className="col">
              {!q && <div className="opening">
                {/* the whole statement stands beside the room on a laptop, and under Papers on a phone */}
                <p className={brief.affidavit.length > 3 ? "a" : "quiet only-phone"}>{w.name}, {w.age}, who {w.role}, has sworn{brief.affidavit.length > 3 ? ` ${brief.affidavit.length} paragraphs. Find what they leave out.` : ":"}</p>
                {brief.affidavit.length <= 3 && brief.affidavit.map((a) => <p key={a.n} className="a only-phone">{brief.affidavit.length > 1 && <span className="num">{a.n} </span>}<Plain text={a.text} words={brief.words} /></p>)}
                {brief.affidavit.length <= 3 && <p className="a only-wide">{w.name} waits for your first question.</p>}
              </div>}
              {q && <p className="q"><span className="num">{q.n}</span> {q.text}{shownDoc && <span className="shown">Shown: {shownDoc.short}</span>}</p>}
              {q && !big && !asking && <p className={last!.kind === "court" ? "a court-says" : "a"}><Said text={last!.reply} shown={m.shown} /></p>}
              {asking && (slow || p.lost) && <p className="quiet hold" role="status">{p.lost ? "No connection. Your question is saved and will be sent again." : "The witness is thinking. Your question is saved."}</p>}
            </div>
            {shownDoc && !big && docPicture(shownDoc) && <div className="notebox"><img src={docPicture(shownDoc)!} alt="" /></div>}
          </section>
          {big && o && (
            <section className={opened ? "answer admission" : "answer innocent"} aria-label="The answer">
              {opened && o.sworn && <div className={`slip ${m.step === "struck" || m.step === "named" ? "" : "later"}`}>
                <p><Struck text={o.sworn.text} struck={o.sworn.struck} on={m.step === "struck" || m.step === "named"} /></p>
                <button type="button" className="line src" onClick={() => setSheet("papers")}>Sworn statement, paragraph {o.sworn.n}</button>
              </div>}
              <p className={`adm ${headSize(o.headline)} ${m.step === "struck" || m.step === "named" ? "heavy" : ""}`}><Said text={o.headline} strong={opened ? o.strong : []} shown={m.shown} /></p>
              {o.rest && <p className="rest"><Said text={o.rest} from={count(o.headline)} shown={m.shown} /></p>}
              <div className={m.step === "named" ? "named" : "named later"}>
                {opened ? <Tape right={o.points ? `${o.points} points` : "Opened"}>{o.name}</Tape>
                  : <p className="calmline"><b>{o.name}</b><span>Explained. Innocent this time.{o.points ? ` ${o.points} ${o.points === 1 ? "point" : "points"}.` : ""}</span></p>}
              </div>
            </section>
          )}
        </div>
        <p className="sr" aria-live="polite">{spoken}</p>
      </main>

      <section className="side-record" aria-label="The record">
        <h2><span>The record</span>{strokes.length > 0 && <Marks kinds={m.busy ? strokes.slice(0, -1).concat("plain") : strokes} h={26} w={3} pitch={11} width={p.total * 11 + 8} label={`${strokes.length} questions asked`} />}</h2>
        <div className="scroll"><QA turns={asking || !m.busy ? turns.slice(0, asking ? undefined : -1) : turns.slice(0, -1)} /></div>
      </section>

      <section className="askbar" aria-label="Your question">
        {p.after && !asking && !m.busy ? p.after : (
          <form onSubmit={submit}>
            {p.refused && <p className="refused" role="alert">{p.refused}</p>}
            {p.help && !asking && !m.busy && (
              <div className="help">
                <p><Plain text={p.help.text} words={brief.words} /></p>
                {helpDoc && p.help.kind === "clue" && <DocView doc={helpDoc} />}
                {p.help.half && !draft && <button type="button" className="line" onClick={() => { setDraft(p.help!.half!); box.current?.focus(); }}>{p.help.half} …</button>}
              </div>
            )}
            {!!p.starters?.length && !q && !draft && <div className="starters">{p.starters.map((s) => <button key={s} type="button" onClick={() => send(s)}>{s}</button>)}</div>}
            <div className="write">
              <textarea ref={box} rows={1} value={draft} maxLength={400} aria-label={`Your question to ${w.name}`} placeholder={p.starters?.length && !q ? "Or write your own question" : q ? "Ask your next question" : "Ask your first question"}
                onChange={(e) => { setDraft(e.target.value); p.onTyping(); }}
                onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); send(draft); } }} />
              <button className="btn" disabled={asking || m.busy || !draft.trim()}>Ask</button>
            </div>
            <div className="under">
              {m.busy ? <span className="quiet">Tap anywhere to skip</span>
                : doc ? <span className="attached"><b>{doc.title} attached</b> <button type="button" className="line" onClick={() => setDoc(null)}>Take it back</button></span>
                : brief.documents.length > 0 ? <button type="button" className="line" onClick={() => setSheet("docs")}>Show {w.name} a document</button> : <span />}
              <span className="tiny">{brief.sample ? "Sample case" : "Fictional case"}</span>
            </div>
          </form>
        )}
      </section>

      {sheet === "papers" && <Sheet title={brief.title} onClose={() => setSheet(null)}><Papers brief={brief} broken={kept} /></Sheet>}
      {sheet === "record" && <Sheet title="The record" onClose={() => setSheet(null)}>{strokes.length > 0 && <Marks kinds={strokes} h={34} w={4} pitch={16} width={Math.max(p.total, 8) * 16 + 8} className="sheet-marks" label={`${strokes.length} questions asked`} />}<QA turns={turns} /></Sheet>}
      {sheet === "docs" && (
        <Sheet title={`Show ${w.name} a document`} onClose={() => setSheet(null)}>
          <p className="quiet">It goes with your next question.</p>
          {brief.documents.map((d) => <div key={d.id} className="pick"><DocView doc={d} /><button type="button" className="btn small" onClick={() => { setDoc(d); setSheet(null); box.current?.focus(); }}>Attach {d.short}</button></div>)}
        </Sheet>
      )}
    </div>
  );
}
