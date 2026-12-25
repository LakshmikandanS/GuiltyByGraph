import { useCallback, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Portrait } from "../art/Portrait";
import { Marks, OneMark, marksLabel } from "../art/Strokes";
import { api, Failure, token } from "../lib/api";
import { useAsk, useLoad, useTitle } from "../lib/hooks";
import { store } from "../lib/prefs";
import type { Run } from "../lib/types";
import { Card } from "../ui/Card";
import { Earned, Emph, Notice, Papers, Top, Waiting } from "../ui/bits";
import { Courtroom } from "./Courtroom";
import { ReportView } from "./Report";

/** First visit: the witness, the text, one tap. */
export function First() {
  useTitle("");
  const { data: b, error } = useLoad(api.first, []), go = useNavigate(), [busy, setBusy] = useState(false), [bad, setBad] = useState("");
  if (!b) return <Waiting error={error} />;
  const start = async () => {
    setBusy(true); setBad("");
    try { if (!token.get()) await api.start(); const r = await api.newRun("first"); go(`/run/${r.id}`, { replace: true }); }
    catch (e) { setBad(e instanceof Failure ? e.message : "That did not work. Please try again."); setBusy(false); }
  };
  return (
    <main className="page first">
      <p className="brand">CHANAKYA</p>
      <div className="first-stage"><Portrait who={b.witness.portrait} name={`${b.witness.name}, ${b.witness.age}, who ${b.witness.role}`} mood="calm" /><h1 className="big">{b.witness.name} is in the witness box.</h1></div>
      <div className="first-text">
        <p>{b.story[0]?.startsWith(b.youActFor) ? "" : b.youActFor + " "}{b.story.join(" ")}</p>
        {/* only the sentence the slip speaks against; all of them follow on the next screen */}<blockquote>{b.affidavit.slice(-1).map((a) => <p key={a.n}>{a.text}</p>)}</blockquote>
      </div>
      <div className="foot">
        <p className="tiny">We store your questions and results on this server, so that you can go on where you stopped. No name or e-mail is needed. If an AI service is switched on, it reads only your questions and the case.</p>
        {bad && <p role="alert" className="refused">{bad}</p>}
        <button type="button" className="btn wide" onClick={start} disabled={busy}>I am 18 or over. Question {b.witness.name}</button>
        <Notice text={b.notice} />
      </div>
    </main>
  );
}

export function RunPage() {
  const { id = "" } = useParams(), { data: run, error, setData } = useLoad(() => api.run(id), [id]);
  useTitle(run ? run.brief.witness.name : "");
  if (!run) return <Waiting error={error} />;
  return <RunRoom key={run.id} run={run} set={setData} />;
}

function RunRoom({ run, set }: { run: Run; set: (r: Run) => void }) {
  const go = useNavigate(), [read, setRead] = useState(run.mode === "first" || run.turns.length > 0 || store.read("read." + run.id) === "1");
  const a = useAsk<Run>(run.id, useCallback((b) => api.askRun(run.id, b), [run.id]), set);
  const w = run.brief.witness, opened = run.turns.filter((t) => t.kind === "opened").length;
  if (!read) return (
    <main className="page">
      <Top left="Daily Witness" />
      <div className="lead-stage"><Portrait who={w.portrait} name={`${w.name}, ${w.age}`} mood="calm" /><h1 className="big">You will question {w.name}, who {w.role}.</h1></div>
      <Papers brief={run.brief} open="brief" />
      <div className="foot stick"><button className="btn wide" type="button" onClick={() => { store.write("read." + run.id, "1"); setRead(true); }}>Question {w.name}</button><p className="tiny">{run.questionsMax} questions, no clock, one try today.</p></div>
    </main>
  );
  const done = run.status === "done";
  return (
    <Courtroom refId={run.id} brief={run.brief} mood={run.mood} turns={run.turns} pending={a.pending} lost={a.lost} refused={a.refused} back={a.back} onAsk={a.ask} onTyping={a.clearRefused}
      starters={run.starters} help={done ? null : run.help} total={run.questionsMax}
      status={<><p className="qn">Question <b>{Math.min(run.questionsUsed + (done ? 0 : 1), run.questionsMax)}</b> of {run.questionsMax}</p><p className="qn"><b>{opened}</b> opened</p></>}
      leave={done ? null : <Link className="line" to="/">Leave</Link>}
      after={done ? <button type="button" className="btn wide" onClick={() => go(`/run/${run.id}/result`)}>{run.result?.opened ? "See how you opened it" : "See what you missed"}</button> : undefined} />
  );
}

export function RunResultPage() {
  const { id = "" } = useParams(), go = useNavigate(), { data: run, error } = useLoad(() => api.run(id), [id]), { data: me } = useLoad(api.me, []);
  const [name, setName] = useState(""), [kept, setKept] = useState(false), [bad, setBad] = useState("");
  useTitle("Your result");
  if (!run || !me) return <Waiting error={error} />;
  const r = run.result;
  if (!r) return <main className="page still"><h1 className="big">{run.brief.witness.name} is still in the box.</h1><p>The result comes when your questions are over.</p><Link className="btn" to={`/run/${id}`}>Go on</Link></main>;
  const at = r.openedAt ? run.turns.find((t) => t.n === r.openedAt) : null, first = run.mode === "first", w = run.brief.witness;
  const keep = async () => { try { if (name.trim()) await api.rename(name.trim()); setKept(true); go("/"); } catch (e) { setBad(e instanceof Failure ? e.message : "That did not work."); } };
  const again = async () => { const n = await api.retryRun(id); go(`/run/${n.id}`); };
  return (
    <main className="page result">
      <Top left={first ? "Your first witness" : "Daily Witness"} />
      <div className="lead-stage"><Portrait who={w.portrait} name={w.name} mood={r.opened ? "cracked" : "calm"} /><h1 className="big narrow">{r.name}</h1></div>
      <p className="truth"><Emph text={r.headline} strong={r.strong} /> {r.rest}</p>
      <div className="how"><OneMark kind={r.opened ? "open" : r.closest ? "half" : "plain"} /><div>
        {at ? <><b>Question {at.n} opened it.</b><p className="q">{at.question}</p></>
          : r.closest ? <><b>You missed it.</b> Question {r.closest.n} came closest. {r.closest.lacked}<p className="q">{r.closest.question}</p></>
          : <><b>You missed it.</b> No question came near this one.</>}</div></div>
      <Marks kinds={r.marks} h={54} w={5.5} pitch={26} width={220} label={marksLabel(r.marks)} className="row-marks" />
      <p className="quiet small">One stroke for each question. Red opened the detail. A side stroke met one of its keys.</p>
      {r.helpUsed.length > 0 && <p className="quiet small">Help used: {r.helpUsed.join(", ")}.</p>}
      <Earned e={r.earned} />
      <section className="other"><p>{first ? "Next time, the same clue may be innocent" : "For another student, the same clue may be innocent"}</p><p className="truth">{r.otherTime}</p></section>
      {first ? (
        r.opened ? <section className="keep"><h2>Keep this win?</h2><p>A name is enough. It is stored with your result on this server.</p>
          <form onSubmit={(e) => { e.preventDefault(); void keep(); }}><input value={name} maxLength={24} autoComplete="nickname" aria-label="Your name" placeholder="Your name or a nickname" onChange={(e) => setName(e.target.value)} />{bad && <p role="alert" className="refused">{bad}</p>}<button className="btn wide" disabled={kept || !name.trim()}>Keep it</button></form>
          <button type="button" className="line" onClick={() => go("/")}>Go on as a guest</button></section>
          : <section className="keep"><button type="button" className="btn wide" onClick={again}>Try {w.name} again, as practice</button><Link className="line" to="/">To today’s cause list</Link></section>
      ) : <section className="keep"><Card card={r.card} /></section>}
      <p className="links"><Link className="line" to={`/run/${id}/report`}>Your questions, one by one</Link><Link className="line" to={`/log/${id}`}>What the AI received</Link></p>
      <Notice text={run.brief.notice} />
    </main>
  );
}

export function RunReportPage() {
  const { id = "" } = useParams(), { data, error } = useLoad(() => api.runReport(id), [id]), { data: run } = useLoad(() => api.run(id), [id]);
  useTitle("Report");
  return data ? <ReportView r={data} back={`/run/${id}/result`} turns={run?.turns ?? []} /> : <Waiting error={error} />;
}
