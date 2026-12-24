import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { Portrait } from "../art/Portrait";
import { api, Failure } from "../lib/api";
import { clockText, useCountdown, useLoad, useTitle } from "../lib/hooks";
import type { Stage } from "../lib/types";
import { Emph, NOTICE, Tape, Top, Waiting } from "../ui/bits";
import { Qr } from "../ui/Join";

export function StageOpen() {
  useTitle("The big screen");
  const go = useNavigate(), { data: demo } = useLoad(api.demo, []), [bad, setBad] = useState(""), [code, setCode] = useState("");
  const open = async () => { try { go(`/stage/${(await api.openStage()).code}`); } catch (e) { setBad(e instanceof Failure ? e.message : "That did not work."); } };
  return (
    <main className="page">
      <Top left="For the presenter" />
      <h1 className="big">A duel that starts near its end.</h1>
      <p>Two phones join. Each side has two questions left. This screen shows both clocks and every admission.</p>
      {bad && <p role="alert" className="refused">{bad}</p>}
      <button type="button" className="btn wide" onClick={open}>Open the prepared duel</button>
      <form className="enter" onSubmit={(e) => { e.preventDefault(); if (code.trim()) go(`/stage/${code.trim().toUpperCase()}`); }}><label htmlFor="sc">Show a running duel</label><div><input id="sc" value={code} onChange={(e) => setCode(e.target.value)} placeholder="Code" autoComplete="off" /><button className="btn quietbtn" disabled={!code.trim()}>Show</button></div></form>
      {demo && <dl className="facts"><dt>Address for phones</dt><dd>{demo.baseUrl}</dd><dt>AI model</dt><dd>{demo.model}{demo.modelResting ? " (not answering, the offline matcher reads alone)" : ""}</dd><dt>Offline word model</dt><dd>{demo.wordModel ? "ready" : "not installed"}</dd><dt>Cases</dt><dd>{demo.cases}</dd></dl>}
    </main>
  );
}

type Side = NonNullable<Stage["seats"][number]>;
export function StageScreen() {
  const { code = "" } = useParams(), [s, set] = useState<Stage | null>(null), [error, setError] = useState<Failure | null>(null);
  useTitle("Court in session");
  useEffect(() => {
    let live = true, t = 0;
    const go = async () => { try { const d = await api.stage(code); if (live) { set(d); setError(null); } } catch (e) { if (live && e instanceof Failure) setError(e); } if (live) t = window.setTimeout(go, 1000); };
    void go(); return () => { live = false; clearTimeout(t); };
  }, [code]);
  const left = useCountdown(s?.phaseEndsAt ? s.phaseEndsAt - s.serverNow : null, true, s?.serverNow);
  if (!s) return <Waiting error={error && !error.retry ? error : null} what="Opening the court." />;
  const joining = s.phase === "lobby" || s.seats.some((x) => !x);
  return (
    <main className="big-stage">
      <header><h1>{s.title}</h1><p>{s.winner ? `${s.winner} wins` : s.phase === "reading" ? `Reading, ${clockText(left)} left` : s.phase === "starting" ? `The court sits in ${Math.max(1, Math.ceil(left / 1000))}` : s.phase === "done" ? "The record is closed" : s.phase === "cancelled" ? "Cancelled" : joining ? "Waiting for counsel" : "Court in session"}</p></header>
      <div className="bs-sides">{s.seats.map((x, i) => (x ? <SideView key={x.side} s={x} stamp={s.serverNow} them={i === 1} /> : (
        <section key={i} className="bs-join">{(i === 0 || s.seats[0]) && <><Qr url={s.joinUrl} /><p className="bs-code">{s.code}</p><p>Scan, or type the code at {s.joinUrl.replace(/^https?:\/\//, "").replace(/\/d\/.*$/, "")}</p></>}{i === 1 && !s.seats[0] && !s.seats[1] && <div><h2>Two phones. One side each.</h2><p>Scan the code and take your side. Each side questions the other’s witness.</p></div>}</section>)))}</div>
      <footer><b>CHANAKYA</b><span>{NOTICE}</span></footer>
    </main>
  );
}

function SideView({ s, stamp, them }: { s: Side; stamp: number; them: boolean }) {
  const clock = useCountdown(s.clockMs, s.clockRunning, stamp), last = s.last;
  const opened = last?.kind === "opened" && last.opened;
  const say = opened ? last.opened!.headline : last?.reply ?? "";
  return (
    <section className={them ? "bs-side them" : "bs-side"} aria-label={`${s.name}, counsel for ${s.actsFor}`}>
      <div className="bs-head"><div><p className="bs-name">{s.name}</p><p className="bs-for">counsel for {s.actsFor}{!s.connected ? ", connection lost" : ""}</p></div><p className="bs-clock">{s.finished ? "Done" : clockText(clock)}</p></div>
      <div className="bs-count"><b>{s.admissions}</b><span>{s.admissions === 1 ? "admission" : "admissions"}<br />{s.questionsLeft} {s.questionsLeft === 1 ? "question" : "questions"} left</span></div>
      <div className="bs-room"><Portrait who={s.witness.portrait} name={s.witness.name} mood={s.mood} /><p className="bs-witness">{s.witness.name}</p></div>
      <div className={opened ? "bs-last open" : "bs-last"} key={last?.n ?? 0} aria-live="polite">
        {last ? <><p className="q">{last.question}</p><p className={say.length > 80 ? "bs-a small" : "bs-a"}>{opened ? <Emph text={say} strong={last.opened!.strong} /> : say}</p></> : <p className="bs-a quiet">{s.witness.name} waits for the first question.</p>}
        {opened && <Tape>{last.opened!.name}</Tape>}
      </div>
    </section>
  );
}
