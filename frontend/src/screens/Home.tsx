import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Portrait } from "../art/Portrait";
import { Tally } from "../art/Strokes";
import { api, token } from "../lib/api";
import { useLoad, useTitle } from "../lib/hooks";
import { Card } from "../ui/Card";
import { Notice, Waiting } from "../ui/bits";
import { First } from "./Run";
import { list } from "./Solo";

export function Front() {
  const [has] = useState(() => !!token.get());
  return has ? <CauseList /> : <First />;
}

function CauseList() {
  useTitle("Today’s cause list");
  const { data: h, error } = useLoad(api.home, []), go = useNavigate();
  if (error?.status === 401) return <First />;
  if (!h) return <Waiting error={error} />;
  const d = h.daily, me = h.me, waiting = h.matters;
  let n = d ? 1 : 0;
  const open = async () => { const r = d!.runId ?? (await api.newRun("daily")).id; go(d!.done ? `/run/${r}/result` : `/run/${r}`); };
  return (
    <main className="page home">
      <header className="top"><span>{h.date}</span><Link className="line me" to="/settings">{me.name}</Link></header>
      <h1 className="title">Today’s cause list</h1>
      <div className="home-grid">
        <section className="daily" aria-label="Daily Witness">
          {!d ? <p className="empty">Nothing listed today. The court rises.</p> : <>
            <p className="item"><span className="num">1</span><b>Daily Witness</b></p>
            {d.done && d.card ? <Card card={d.card} /> : <>
              <div className="daily-stage"><Portrait who={d.witness.portrait} name={`${d.witness.name}, ${d.witness.age}, who ${d.witness.role}`} mood="calm" /><h2 className="lead">{d.headline.map((l, i) => <span key={i}>{l}</span>)}</h2></div>
              <button type="button" className="btn row" onClick={open}><span>{d.runId ? `Go on with ${d.witness.name}` : `Question ${d.witness.name}`}</span><small>about {d.minutes} minutes</small></button>
            </>}
          </>}
          <p className="days"><Tally days={me.practiceDays} open={!me.playedToday} /><span>{me.practiceDays === 0 ? "No practice days yet. Today can be the first." : `${me.practiceDays} ${me.practiceDays === 1 ? "day" : "days"}${me.playedToday ? " of practice" : ", today open"}`}</span></p>
        </section>
        <section className="list" aria-label="Other matters">
          <ol>
            {waiting.map((m) => <li key={m.code}><Link to={`/d/${m.code}`}><span className="num">{++n}</span><b>{m.title}</b><span className="r"><u>{m.action}</u><small>{m.state}</small></span></Link></li>)}
            <li><Link to="/duel/new"><span className="num">{++n}</span><b>A duel</b><span className="r"><u>Find an opponent</u></span></Link></li>
            {h.solos.map((s) => { const live = s.run?.status === "open"; return <li key={s.id}><Link to={live ? `/solo/${s.run!.id}` : "/solo"}><span className="num">{++n}</span><b>{s.title}</b><span className="r"><u>{live ? "Go on" : "Open"}</u><small>{live ? `${s.run!.used} of ${s.questions} asked, ${s.run!.daysLeft} ${s.run!.daysLeft === 1 ? "day" : "days"} left` : `with ${list(s.witnesses.map((w) => w.name))}`}</small></span></Link></li>; })}
            <li><Link to="/path"><span className="num">{++n}</span><b>Skill Path: {h.path.title}</b><span className="r"><u>{h.path.passed ? "Look" : "Learn"}</u><small>{h.path.passed ? "unit passed" : `${h.path.lessons.filter((l) => l.done).length} of ${h.path.lessons.length} done`}</small></span></Link></li>
            <li><Link to="/class"><span className="num">{++n}</span><b>A class</b><span className="r"><u>Join or open</u></span></Link></li>
            {!me.firstDone && <li><button type="button" onClick={async () => go(`/run/${(await api.newRun("first")).id}`)}><span className="num">{++n}</span><b>Your first witness</b><span className="r"><u>Begin</u></span></button></li>}
            <li><Link to="/sample"><span className="num">{++n}</span><b>The open sample case</b><span className="r"><u>Read it all</u><small>with its hidden file</small></span></Link></li>
          </ol>
          {h.past.length > 0 && <><h2 className="sub">Decided</h2><ol className="past">{h.past.map((p) => <li key={p.code}><Link to={`/d/${p.code}/reveal`}><b>{p.title}</b><span className="r">{p.line}</span></Link></li>)}</ol></>}
        </section>
      </div>
      <p className="links"><Link className="line" to="/how">How it works</Link></p>
      <Notice />
    </main>
  );
}
