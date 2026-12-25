import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { Marks, marksLabel } from "../art/Strokes";
import { api, Failure } from "../lib/api";
import type { Report, Rewritten, Turn, WeakQuestion } from "../lib/types";
import { Earned, Notice } from "../ui/bits";
import { QA } from "./Courtroom";

/** The old question and the new one, side by side, marked by code. */
function Rewrite({ w, first }: { w: WeakQuestion; first: boolean }) {
  const [text, setText] = useState(""), [write, setWrite] = useState(false), [out, setOut] = useState<Rewritten | null>(null), [bad, setBad] = useState(""), [busy, setBusy] = useState(false), id = `again-${w.ref}-${w.n}`;
  const mark = async () => { setBusy(true); setBad(""); try { setOut(await api.rewrite(w.ref, w.n, text)); } catch (e) { setBad(e instanceof Failure ? e.message : "That did not work. Please try again."); } setBusy(false); };
  return (
    <section className="rule thick">
      <p>{first ? "One thing to change" : "And one more"}</p><h2 className="huge">{w.title}</h2>
      <div className="slab"><p className="q"><span className="num">{w.n}</span> {w.question}</p>{w.to && <p className="quiet small">To {w.to}</p>}<p>{w.why}</p></div>
      {out ? <>
        <div className="sidebyside">{([["Before", out.old], ["After", out.new]] as const).map(([h, s]) => <div key={h}><h3>{h}</h3><p className="q">{s.question}</p><ul>{s.marks.map((m) => <li key={m.id} data-ok={m.ok}><span>{m.label}</span><b>{m.ok ? "yes" : "no"}</b></li>)}</ul></div>)}</div>
        <p role="status"><b>{out.better.length && !out.worse.length ? "Better." : out.better.length ? "Better in one way, weaker in another." : out.worse.length ? "This one is weaker." : "The marks are the same."}</b> {out.next ?? "This question gives the witness no room."}</p>
        <p className="tiny">The marks count the form of the question. They do not say whether it would open a detail.</p>
        <button type="button" className="line" onClick={() => setOut(null)}>Change it once more</button>
      </> : write ? <form onSubmit={(e) => { e.preventDefault(); void mark(); }}>
        <label className="q" htmlFor={id}>Question {w.n}, again</label>
        <textarea id={id} className="again" rows={3} autoFocus maxLength={400} value={text} onChange={(e) => { setText(e.target.value); setBad(""); }} />
        {bad && <p role="alert" className="refused">{bad}</p>}
        <button className="btn wide" disabled={busy || !text.trim()}>Compare the two</button></form>
        : <button type="button" className={first ? "btn wide" : "btn quietbtn wide"} onClick={() => setWrite(true)}>Write question {w.n} again</button>}
    </section>
  );
}

export function ReportView({ r, back, turns, record }: { r: Report; back: string; turns: Turn[]; record?: ReactNode }) {
  const [all, setAll] = useState(false), [missed, setMissed] = useState(false);
  const pitch = Math.min(26, 342 / Math.max(r.marks.length, 1)), weak = [...r.skills].filter((s) => s.of > 0).sort((a, b) => a.n / a.of - b.n / b.of)[0], rest = r.skills.filter((s) => s !== weak);
  return (
    <main className="page report">
      <header className="top"><span>{r.title}</span><Link className="line" to={back}>Done</Link></header>
      <h1 className="big">{r.headline.map((h, i) => <span key={i}>{h} </span>)}</h1>
      <Marks kinds={r.marks} h={r.marks.length > 9 ? 90 : 64} w={6} pitch={pitch} width={342} label={marksLabel(r.marks)} className="row-marks" />
      <p className="quiet small">One stroke for each question. Red opened a detail. A side stroke met one of its keys.</p>
      {weak ? (
        <section className="rule">
          <h2>{weak.label}, {weak.n} of {weak.of}</h2>
          <Marks kinds={weak.marks.map((m) => (m ? "plain" : "dots"))} h={34} w={4.4} pitch={pitch} width={342} label={`${weak.n} of ${weak.of}`} className="row-marks" />
          <p className="quiet small">{weak.meaning}</p>
          {all ? <ul className="skills">{rest.map((s) => <li key={s.id}><b>{s.label}</b><span>{s.n} of {s.of}</span><small>{s.meaning}</small></li>)}</ul>
            : rest.length > 0 && <p className="split small"><span>{rest.map((s, i) => (i ? s.label.toLowerCase() : s.label) + " " + s.n).join(", ")}</span><button type="button" className="line" onClick={() => setAll(true)}>See all</button></p>}
        </section>
      ) : r.tooFew && <p className="rule">{r.tooFew}</p>}
      {r.weak.map((w, i) => <Rewrite key={`${w.ref}.${w.n}`} w={w} first={i === 0} />)}
      {!!r.opened?.length && <section className="rule"><h2>What they gave up</h2><ul className="missed">{r.opened.map((o) => <li key={o.name}><h3>{o.name}</h3><p className="a">{o.truth}</p><p className="quiet small">{o.witness}, question {o.n}: {o.question}</p></li>)}</ul></section>}
      {r.missed.length > 0 && <section className="rule">{missed ? <ul className="missed">{r.missed.map((m) => <li key={m.name}><h3>{m.name}</h3><p className="a">{m.truth}</p><p className="quiet small">The clue: {m.clue}</p></li>)}</ul>
        : <button type="button" className="line" onClick={() => setMissed(true)}>{r.missed.length === 1 ? "The one you missed" : `The ${["", "", "two", "three", "four", "five", "six"][r.missed.length] ?? r.missed.length} you missed`}</button>}</section>}
      {r.help.length > 0 && <p className="quiet small">Help used: {r.help.join(", ")}.</p>}
      {turns.length > 0 && <details className="rule"><summary>The whole record</summary><QA turns={turns} /></details>}
      {record && <details className="rule"><summary>The whole record</summary>{record}</details>}
      <Earned e={r.earned} />
      <Notice text={r.notice} />
    </main>
  );
}
