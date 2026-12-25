import { useEffect, useId, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";
import note from "../art/note.svg";
import daybook from "../art/daybook.svg";
import { strikeLine } from "../art/ink";
import type { Failure } from "../lib/api";
import type { Brief, Doc, Earned as EarnedInfo } from "../lib/types";

export const NOTICE = "Fictional case for practice. Not legal advice.";
export const Notice = ({ text = NOTICE }: { text?: string }) => <p className="notice">{text}</p>;

/** Bold words inside a sentence. */
export function Emph({ text, strong }: { text: string; strong: string[] }) {
  return <>{split(text, strong).map((p, i) => (p.bold ? <strong key={i}>{p.t}</strong> : p.t))}</>;
}
export function split(text: string, strong: string[]) {
  const out: { t: string; bold: boolean }[] = [], hits: [number, number][] = [];
  for (const s of strong) { const i = s ? text.toLowerCase().indexOf(s.toLowerCase()) : -1; if (i >= 0 && !hits.some(([a, b]) => i < b && i + s.length > a)) hits.push([i, i + s.length]); }
  let at = 0;
  for (const [a, b] of hits.sort((x, y) => x[0] - y[0])) { if (a > at) out.push({ t: text.slice(at, a), bold: false }); out.push({ t: text.slice(a, b), bold: true }); at = b; }
  if (at < text.length) out.push({ t: text.slice(at), bold: false });
  return out;
}

/** Red pen through the sworn words, line by line, wherever the lines break. */
export function Struck({ text, struck, on = true }: { text: string; struck: string; on?: boolean }) {
  const box = useRef<HTMLSpanElement>(null), del = useRef<HTMLModElement>(null), [lines, setLines] = useState<{ x0: number; x1: number; y: number }[]>([]);
  const i = text.indexOf(struck), found = i >= 0 && !!struck;
  useLayoutEffect(() => {
    if (!box.current || !del.current) return;
    const measure = () => {
      if (!box.current || !del.current) return;
      const o = box.current.getBoundingClientRect(), rows: { x0: number; x1: number; y: number }[] = [];
      for (const r of del.current.getClientRects()) {
        if (r.width < 3) continue;
        const y = r.top - o.top + r.height * 0.56, same = rows.find((q) => Math.abs(q.y - y) < 6);
        if (same) { same.x0 = Math.min(same.x0, r.left - o.left); same.x1 = Math.max(same.x1, r.right - o.left); } else rows.push({ x0: r.left - o.left, x1: r.right - o.left, y });
      }
      setLines(rows.length > 1 ? rows.filter((r) => r.x1 - r.x0 > 14) : rows);
    };
    measure();
    const seen = new ResizeObserver(measure); seen.observe(box.current);
    void document.fonts?.ready.then(measure);
    return () => seen.disconnect();
  }, [text, struck]);
  if (!found) return <span>{text}</span>;
  return (
    <span ref={box} className={on ? "struck on" : "struck"}>
      {text.slice(0, i)}<del ref={del}>{struck}</del>{text.slice(i + struck.length)}
      {on && <svg aria-hidden>{lines.map((l, k) => <path key={k} style={{ animationDelay: `${k * 170}ms` }} d={strikeLine(l.x0, l.x1, l.y, 12 + k * 3)} />)}</svg>}
    </span>
  );
}

/** Red cotton tape laid across the page. Only for an opened detail. */
export const Tape = ({ children, right }: { children: ReactNode; right?: ReactNode }) => (
  <div className="tape">
    <svg aria-hidden viewBox="0 0 390 47" preserveAspectRatio="none"><path d="M-6 3.2C90 2 260 1.4 383 0L371.5 44.4C260 45 120 46.4 -6 47Z" /></svg>
    <span>{children}</span>{right && <span className="right">{right}</span>}
  </div>
);

/** A sheet of paper over the page. The browser keeps the focus inside and closes it with Escape. */
export function Sheet({ title, onClose, children, side }: { title: string; onClose: () => void; children: ReactNode; side?: boolean }) {
  const ref = useRef<HTMLDialogElement>(null), id = useId();
  useEffect(() => { const d = ref.current; if (d && !d.open) d.showModal(); return () => d?.close(); }, []);
  return (
    <dialog ref={ref} className={side ? "sheet side" : "sheet"} aria-labelledby={id} onCancel={(e) => { e.preventDefault(); onClose(); }} onClick={(e) => { if (e.target === ref.current) onClose(); }}>
      <div className="sheet-in">
        <header><h2 id={id}>{title}</h2><button type="button" className="line" onClick={onClose}>Close</button></header>
        {children}
      </div>
    </dialog>
  );
}

export function DocView({ doc, name = true }: { doc: Doc; name?: boolean }) {
  return (
    <figure className="doc">
      {name && <figcaption>{doc.title}</figcaption>}
      {doc.picture ? <img src={doc.picture === "note" ? note : daybook} alt={doc.lines.join(" ")} className="doc-pic" /> : null}
      <ul>{doc.lines.map((l, i) => <li key={i}>{l}</li>)}</ul>
    </figure>
  );
}
export const docPicture = (d: Doc) => (d.picture === "note" ? note : d.picture === "daybook" ? daybook : null);

/** Text in which court words open their plain meaning on a tap. */
export function Plain({ text, words }: { text: string; words: Brief["words"] }) {
  const [open, setOpen] = useState<number | null>(null);
  if (!words.length) return <>{text}</>;
  const esc = words.map((w) => w.word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).sort((a, b) => b.length - a.length);
  const parts = text.split(new RegExp(`\\b(${esc.join("|")})\\b`, "gi")), seen = new Set<string>();
  const hit = open === null ? null : words.find((w) => w.word.toLowerCase() === parts[open]?.toLowerCase());
  return (
    <>
      {parts.map((p, i) => {
        const k = p.toLowerCase();
        if (i % 2 === 0 || seen.has(k)) return p;
        seen.add(k);
        return <button key={i} type="button" className="word" aria-expanded={open === i} onClick={() => setOpen(open === i ? null : i)}>{p}</button>;
      })}
      {hit && <span className="meaning" role="note"><b>{hit.word}</b>: {hit.meaning}</span>}
    </>
  );
}

const cap = (n: number) => String(n);
export function Papers({ brief, open, broken }: { brief: Brief; open?: "statement" | "brief"; broken?: { n: number; struck: string }[] }) {
  const [tab, setTab] = useState(open ?? "statement"), [doc, setDoc] = useState<string | null>(null);
  return (
    <div className="papers">
      <div className="tabs" role="tablist" aria-label="Papers">
        <button role="tab" type="button" aria-selected={tab === "statement"} onClick={() => setTab("statement")}>{brief.witness.name}’s sworn statement</button>
        <button role="tab" type="button" aria-selected={tab === "brief"} onClick={() => setTab("brief")}>The brief</button>
      </div>
      {tab === "statement" ? (
        <ol className="sworn">{brief.affidavit.map((a) => { const b = broken?.find((x) => x.n === a.n); return <li key={a.n}><span className="num">{cap(a.n)}</span><span>{b ? <Struck text={a.text} struck={b.struck} /> : <Plain text={a.text} words={brief.words} />}</span></li>; })}</ol>
      ) : (
        <div className="brief-text"><Story brief={brief} /></div>
      )}
      {brief.documents.length > 0 && <ul className="doclist" aria-label="Documents">
        {brief.documents.map((d, i) => (
          <li key={d.id}>
            <button type="button" aria-expanded={doc === d.id} onClick={() => setDoc(doc === d.id ? null : d.id)}><span className="num">{i + 1}</span><span className="t">{d.title}</span></button>
            {doc === d.id && <DocView doc={d} name={false} />}
          </li>
        ))}
      </ul>}
      <Notice text={brief.notice} />
    </div>
  );
}

/** What a run brought, in one quiet line. Shown only at its end. */
export function Earned({ e }: { e: EarnedInfo | null | undefined }) {
  if (!e || (!e.xp && !e.badges.length && !e.full)) return null;
  return (
    <section className="earned" aria-label="What this run brought">
      {e.xp > 0 && <p><b>{e.xp} XP</b> <span className="quiet">{e.lines.map((l) => `${l.label} ${l.xp}`).join(", ")}</span></p>}
      {e.full && <p className="quiet small">That is the most a day can bring. The court sits again tomorrow.</p>}
      {e.badges.map((b) => <p key={b.name}><b>{b.name}</b> <span className="quiet">New badge. {b.how}</span></p>)}
    </section>
  );
}

export const pointsText = (n: number) => `${n} ${Math.abs(n) === 1 ? "point" : "points"}`;

export function Story({ brief }: { brief: Brief }) {
  return (
    <>
      {!brief.story[0]?.startsWith(brief.youActFor) && <p className="act">{brief.youActFor}</p>}
      {brief.story.map((s, i) => <p key={i}><Plain text={s} words={brief.words} /></p>)}
      {brief.issues.length > 0 && <><h3>What the court must decide</h3><ol className="issues">{brief.issues.map((s, i) => <li key={i}><Plain text={s} words={brief.words} /></li>)}</ol></>}
    </>
  );
}

export function Waiting({ error, what = "One moment." }: { error?: Failure | null; what?: string }) {
  const [slow, setSlow] = useState(false), go = useNavigate();
  useEffect(() => { const t = setTimeout(() => setSlow(true), 500); return () => clearTimeout(t); }, []);
  if (error && !error.retry) return <main className="page still"><h1 className="big">{error.status === 404 ? "No such matter is listed." : "The court cannot hear this."}</h1><p>{error.message}</p><button className="btn" type="button" onClick={() => go("/")}>To today’s cause list</button></main>;
  return <main className="page still" aria-busy>{(slow || error) && <p role="status">{error ? error.message : what}</p>}</main>;
}

export const Top = ({ left, to = "/", label = "Cause list" }: { left: ReactNode; to?: string; label?: string }) => (
  <header className="top"><span>{left}</span><Link className="line" to={to}>{label}</Link></header>
);
