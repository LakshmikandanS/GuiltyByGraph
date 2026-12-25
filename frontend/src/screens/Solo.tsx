import { useCallback, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Portrait } from "../art/Portrait";
import { api, Failure } from "../lib/api";
import { useAsk, useLoad, useTitle } from "../lib/hooks";
import { store } from "../lib/prefs";
import type { Solo, SoloCase } from "../lib/types";
import { Notice, Sheet, Top, Waiting } from "../ui/bits";
import { Courtroom, QA } from "./Courtroom";
import { ReportView } from "./Report";

const say = (e: unknown) => (e instanceof Failure ? e.message : "That did not work. Please try again.");
export const list = (names: string[]) => (names.length < 2 ? names.join("") : `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}`);

/** Every whole case, with what is still open. */
export function SoloList() {
  useTitle("A whole case");
  const { data, error } = useLoad(api.solos, []), go = useNavigate(), [bad, setBad] = useState("");
  if (!data) return <Waiting error={error} />;
  const open = async (c: SoloCase) => { try { go(`/solo/${(await api.startSolo(c.id)).id}`); } catch (e) { setBad(say(e)); } };
  return (
    <main className="page">
      <Top left="Solo Case" />
      {data.cases.length === 0 && <p className="empty">No whole case is listed yet.</p>}
      {data.cases.map((c) => {
        const live = c.run?.status === "open";
        return (
          <section key={c.id}>
            <div className="lead-stage"><Portrait who={c.witnesses[0].portrait} name={c.witnesses[0].name} mood="calm" /><h1 className="big">{list(c.witnesses.map((w) => w.name))} have sworn. You question them {c.witnesses.length === 2 ? "both" : "all"}.</h1></div>
            <p className="lead-p">{c.youActFor}</p>
            <h2 className="sub">What the court must decide</h2><ol className="issues">{c.issues.map((i) => <li key={i}>{i}</li>)}</ol>
            <p className="rule">{c.questions} questions for all witnesses together. No clock. It takes {c.minutes}, and you can leave and come back within seven days.</p>
            <button type="button" className="btn wide gap" onClick={() => open(c)}>{live ? `Go on, ${c.run!.used} of ${c.questions} asked` : c.run ? "Begin again, truths drawn again" : `Begin with ${c.witnesses[0].name}`}</button>
            {live && <p className="tiny">{c.run!.daysLeft === 1 ? "Last day." : `${c.run!.daysLeft} days left.`}</p>}
            {c.run && !live && <Link className="line" to={`/solo/${c.run.id}/report`}>Your last report</Link>}
          </section>
        );
      })}
      {bad && <p role="alert" className="refused">{bad}</p>}
      <Notice />
    </main>
  );
}

export function SoloPage() {
  const { id = "" } = useParams(), { data, error, setData } = useLoad(() => api.solo(id), [id]);
  const [at, setAt] = useState(() => Number(store.read("solo." + id)) || 0);
  useTitle(data?.title ?? "A whole case");
  if (!data) return <Waiting error={error} />;
  const w = Math.min(at, data.witnesses.length - 1), call = (n: number) => { store.write("solo." + id, String(n)); setAt(n); };
  return <Room key={`${id}.${w}`} s={data} w={w} call={call} set={setData} />;
}

function Room({ s, w, call, set }: { s: Solo; w: number; call: (n: number) => void; set: (s: Solo) => void }) {
  const go = useNavigate(), me = s.witnesses[w], [closing, setClosing] = useState(false), [bad, setBad] = useState("");
  const a = useAsk<Solo>(`${s.id}.${w}`, useCallback((b) => api.askSolo(s.id, w, b), [s.id, w]), set);
  const done = s.status === "done", left = s.questionsMax - s.questionsUsed, opened = me.turns.filter((t) => t.kind === "opened").length;
  const end = async () => { try { set(await api.endSolo(s.id)); go(`/solo/${s.id}/report`); } catch (e) { setBad(say(e)); } };
  return (
    <>
      <Courtroom refId={`${s.id}.${w}`} brief={me.brief} mood={me.mood} turns={me.turns} pending={a.pending} lost={a.lost} refused={a.refused} back={a.back} onAsk={a.ask} onTyping={a.clearRefused} total={Math.max(12, me.turns.length)}
        status={<><p className="qn">Question <b>{Math.min(s.questionsUsed + (done ? 0 : 1), s.questionsMax)}</b> of {s.questionsMax}</p><p className="qn"><b>{opened}</b> opened</p></>}
        news={<div className="news switch">{s.witnesses.map((x, i) => i !== w && <button key={i} type="button" className="line" disabled={!!a.pending} onClick={() => call(i)}>Call {x.brief.witness.name}</button>)}{!done && s.questionsUsed > 0 && <button type="button" className="line" onClick={() => setClosing(true)}>Close the case</button>}</div>}
        leave={done ? null : <Link className="line" to="/">Leave</Link>}
        after={done ? <button type="button" className="btn wide" onClick={() => go(`/solo/${s.id}/report`)}>Open your report</button> : undefined} />
      {closing && <Sheet title="Close the case?" onClose={() => setClosing(false)}>
        <p>You have {left} {left === 1 ? "question" : "questions"} left. After this, no witness can be called again, and the report shows what stayed hidden.</p>
        {bad && <p role="alert" className="refused">{bad}</p>}
        <button type="button" className="btn wide" onClick={end}>Close it and open the report</button></Sheet>}
    </>
  );
}

export function SoloReportPage() {
  const { id = "" } = useParams(), { data, error } = useLoad(() => api.soloReport(id), [id]), { data: s } = useLoad(() => api.solo(id), [id]);
  useTitle("Report");
  if (!data) return <Waiting error={error} />;
  return <ReportView r={data} back="/" turns={[]} record={s?.witnesses.map((w, i) => w.turns.length > 0 && <div key={i}><h3 className="sub">{w.brief.witness.name}</h3><QA turns={w.turns} /><Link className="line" to={`/log/${id}.${i}`}>What the AI received about {w.brief.witness.name}</Link></div>)} />;
}
