import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Portrait } from "../art/Portrait";
import { OneMark } from "../art/Strokes";
import { api, Failure } from "../lib/api";
import { useLoad, useTitle } from "../lib/hooks";
import type { Reveal } from "../lib/types";
import { Earned, Emph, Notice, Top, Waiting, docPicture, pointsText } from "../ui/bits";
import { ReportView } from "./Report";

export function RevealPage() {
  const { code = "" } = useParams(), { data: r, error, setData } = useLoad(() => api.reveal(code), [code]), [busy, setBusy] = useState(false), [bad, setBad] = useState(""), go = useNavigate();
  useTitle("The reveal");
  if (!r) return <Waiting error={error} />;
  const next = async () => { setBusy(true); setBad(""); try { setData(await api.revealNext(code)); scrollTo({ top: 0 }); } catch (e) { setBad(e instanceof Failure ? e.message : "That did not work."); } setBusy(false); };
  const rematch = async () => { try { go(`/d/${(await api.duelDo(code, "rematch")).code}`); } catch (e) { setBad(e instanceof Failure ? e.message : "That did not work."); } };
  const Next = ({ children }: { children: string }) => <button type="button" className="btn wide" onClick={next} disabled={busy}>{children}</button>;
  const oops = bad && <p role="alert" className="refused">{bad}</p>;

  if (r.step === "card" && r.card) return <CardPage key={r.card.n} r={r} next={<>{oops}<Next>{r.card.n === r.card.of ? "The decision" : "Next clue"}</Next></>} />;
  if (r.step === "winner" && r.winner) {
    const w = r.winner;
    return (
      <main className="page winner" data-result={w.result}>
        <Top left={r.title} />
        <h1 className="huge-title">{w.headline}</h1>
        <div className="final"><p className="you"><b>{r.you.points}</b>{r.you.name}</p><p className="them"><b>{r.them.points}</b>{r.them.name}</p></div>
        {w.detail && <p className="lead-p">Best detail: {w.detail}</p>}<p>{w.why}</p>
        <Earned e={w.earned} />
        {w.tryNow && <section className="rule thick"><p>Try it now</p><h2 className="huge">{w.tryNow.clue}</h2><p className="quiet">Two questions that would have opened it. Say them aloud once.</p><ol className="try">{w.tryNow.questions.map((q) => <li key={q} className="q">{q}</li>)}</ol></section>}
        {oops}
        {w.rematch ? <button type="button" className="btn wide" onClick={rematch}>Again, with the sides swapped</button> : <Link className="btn wide" to="/duel/new">Another duel</Link>}
        <p className="links"><Link className="line" to={`/d/${code}/report`}>Your report</Link><Link className="line" to={`/log/${code}`}>What the AI received</Link></p>
        <Notice />
      </main>
    );
  }
  return (
    <main className="page counting">
      <Top left={r.title} />
      {r.step === "count" ? <>
        <h1 className="big">The record is closed.</h1>
        <div className="tally2"><div className="you"><p className="nm">{r.you.name}</p><p className="for">counsel for {r.you.actsFor}</p><p className="count">{r.you.admissions}</p><p>{r.you.admissions === 1 ? "admission" : "admissions"}</p></div><div className="them"><p className="nm">{r.them.name}</p><p className="for">counsel for {r.them.actsFor}</p><p className="count">{r.them.admissions}</p><p>{r.them.admissions === 1 ? "admission" : "admissions"}</p></div></div>
        <div className="foot">{oops}<Next>Count the points</Next></div>
      </> : <>
        <h1 className="big">First, the small points.</h1>
        <table className="extras"><thead><tr><th scope="col"><span className="sr">For</span></th><th scope="col" className="you">{r.you.name}</th><th scope="col" className="them">{r.them.name}</th></tr></thead><tbody>{r.extras.map((e) => <tr key={e.label}><th scope="row">{e.label}</th><td>{e.you}</td><td>{e.them}</td></tr>)}</tbody></table>
        <div className="foot">{oops}<Next>Turn the first clue</Next></div>
      </>}
    </main>
  );
}

function CardPage({ r, next }: { r: Reveal; next: React.ReactNode }) {
  const c = r.card!, mine = c.hunter === "you", pic = c.document && docPicture(c.document);
  return (
    <main className="reveal">
      <header className="rv-top"><p>Clue {c.n} of {c.of}</p><p>So far: you <b className="you">{r.soFar.you}</b>, {r.them.name} <b className="them">{r.soFar.them}</b></p></header>
      <section className="rv-stage"><Portrait who={c.witness.portrait} name={c.witness.name} mood={c.opened ? "cracked" : "calm"} /><div><p className={mine ? "you" : "them"}>{mine ? "Your search" : `${c.hunterName}’s search`}</p><h1 className="head">{c.name}</h1></div></section>
      <section className="rv-mid">
        {c.document && <div className="rv-doc">{pic ? <img src={pic} alt={c.document.lines.join(" ")} /> : <><b>{c.document.title}</b>{c.document.lines.slice(0, 3).map((l) => <span key={l}>{l}</span>)}</>}</div>}
        <p className="truth"><Emph text={c.truth} strong={c.strong} /></p>
        <div className="how"><OneMark kind={c.opened ? "open" : c.closest ? "half" : "plain"} /><p>
          {c.opened ? <><strong>{mine ? "You opened it" : `${c.hunterName} opened it`}, {pointsText(c.points)}.</strong> {c.question && <>Question {c.question.n}: <span className="q">{c.question.text}</span></>}</>
            : <><strong>{mine ? "You missed it." : `${c.hunterName} missed it.`}</strong> {c.closest ? <>Question {c.closest.n} came closest. {c.closest.lacked}</> : "No question came near it."}</>}</p></div>
      </section>
      <section className="rv-other"><p>In another match, the same clue may be innocent</p><p className="truth">{c.otherTime}</p><Notice />{next}</section>
    </main>
  );
}

export function DuelReportPage() {
  const { code = "" } = useParams(), { data, error } = useLoad(() => api.duelReport(code), [code]), { data: d } = useLoad(() => api.duel(code), [code]);
  useTitle("Report");
  return data ? <ReportView r={data} back={`/d/${code}/reveal`} turns={d?.turns ?? []} /> : <Waiting error={error} />;
}
