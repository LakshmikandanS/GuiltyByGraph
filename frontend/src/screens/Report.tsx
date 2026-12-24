import { useState } from "react";
import { Link } from "react-router-dom";
import { Marks, marksLabel } from "../art/Strokes";
import type { Report, Turn } from "../lib/types";
import { Notice } from "../ui/bits";
import { QA } from "./Courtroom";

export function ReportView({ r, back, turns }: { r: Report; back: string; turns: Turn[] }) {
  const [all, setAll] = useState(false), [missed, setMissed] = useState(false), [text, setText] = useState(""), [write, setWrite] = useState(false);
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
      {r.change && (
        <section className="rule thick">
          <p>One thing to change</p><h2 className="huge">{r.change.title}</h2>
          <div className="slab"><p className="q"><span className="num">{r.change.n}</span> {r.change.question}</p><p>{r.change.why}</p></div>
          {write ? <><label className="q" htmlFor="again">Question {r.change.n}, again</label><textarea id="again" className="again" rows={3} autoFocus value={text} onChange={(e) => setText(e.target.value)} /><p className="tiny">For you only. It is not sent and not scored.</p></>
            : <button type="button" className="btn wide" onClick={() => setWrite(true)}>Write question {r.change.n} again</button>}
        </section>
      )}
      {r.missed.length > 0 && <section className="rule">{missed ? <ul className="missed">{r.missed.map((m) => <li key={m.name}><h3>{m.name}</h3><p className="a">{m.truth}</p><p className="quiet small">The clue: {m.clue}</p></li>)}</ul>
        : <button type="button" className="line" onClick={() => setMissed(true)}>{r.missed.length === 1 ? "The one you missed" : `The ${["", "", "two", "three", "four", "five", "six"][r.missed.length] ?? r.missed.length} you missed`}</button>}</section>}
      {r.help.length > 0 && <p className="quiet small">Help used: {r.help.join(", ")}.</p>}
      {turns.length > 0 && <details className="rule"><summary>The whole record</summary><QA turns={turns} /></details>}
      <Notice text={r.notice} />
    </main>
  );
}
