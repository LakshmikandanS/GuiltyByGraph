import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Portrait } from "../art/Portrait";
import { api, Failure, token, type Invite } from "../lib/api";
import { clockText, useAsk, useCountdown, useDuelRoom, useLoad, useTitle } from "../lib/hooks";
import { usePrefs } from "../lib/prefs";
import { REACTIONS, type Duel, type DuelKind, type Seat } from "../lib/types";
import { Notice, Papers, Sheet, Top, Waiting, pointsText } from "../ui/bits";
import { Invitation } from "../ui/Join";
import { Courtroom } from "./Courtroom";

const say = (e: unknown) => (e instanceof Failure ? e.message : "That did not work. Please try again.");
const start = async () => { if (!token.get()) await api.start(); };

export function DuelNew() {
  useTitle("A duel");
  const go = useNavigate(), [busy, setBusy] = useState(false), [bad, setBad] = useState(""), [code, setCode] = useState("");
  const make = async (kind: DuelKind) => { setBusy(true); setBad(""); try { await start(); go(`/d/${(await api.newDuel(kind)).code}`); } catch (e) { setBad(say(e)); setBusy(false); } };
  const join = (e: React.FormEvent) => { e.preventDefault(); const c = code.trim().toUpperCase().replace(/[^A-Z0-9]/g, ""); if (c) go(`/d/${c}`); };
  return (
    <main className="page">
      <Top left="Quick Duel" />
      <h1 className="big">One case, two sides. Each questions the other’s witness.</h1>
      <p>4 minutes to read, 6 minutes and 8 questions to ask. The better record wins.</p>
      {bad && <p role="alert" className="refused">{bad}</p>}
      <button type="button" className="btn wide" disabled={busy} onClick={() => make("live")}>Play a friend now</button>
      <ul className="choices">
        <li><button type="button" disabled={busy} onClick={() => make("challenge")}><b>Send a challenge</b><span>You play first. Your friend has 48 hours.</span></button></li>
        <li><button type="button" disabled={busy} onClick={() => make("practice")}><b>Practise alone</b><span>Against the practice opponent, a program with one level.</span></button></li>
      </ul>
      <form className="enter" onSubmit={join}><label htmlFor="code">You have a code?</label><div><input id="code" value={code} onChange={(e) => setCode(e.target.value)} autoCapitalize="characters" autoComplete="off" spellCheck={false} placeholder="Code" /><button className="btn quietbtn" disabled={!code.trim()}>Enter</button></div></form>
      <Notice />
    </main>
  );
}

/** /d/:code. Someone who is not in the match yet sees the invitation; a player sees the room. */
export function DuelPage() {
  const { code = "" } = useParams(), c = code.toUpperCase(), [inside, setInside] = useState<boolean | null>(token.get() ? null : false);
  useEffect(() => {
    if (inside !== null) return;
    let live = true;
    const look = () => api.duel(c).then(() => live && setInside(true), (e: unknown) => { if (!live) return; if (e instanceof Failure && e.retry) setTimeout(look, 2500); else setInside(false); });
    void look(); return () => { live = false; };
  }, [c, inside]);
  if (inside === null) return <Waiting />;
  return inside ? <Room key={c} code={c} /> : <Invited code={c} onIn={() => setInside(true)} />;
}

function Invited({ code, onIn }: { code: string; onIn: () => void }) {
  const { data: i, error } = useLoad<Invite>(() => api.invite(code), [code]), [bad, setBad] = useState(""), [busy, setBusy] = useState(false), [name, setName] = useState(""), has = !!token.get();
  useTitle("An invitation");
  if (!i) return <Waiting error={error} />;
  const join = async () => { setBusy(true); try { if (!token.get()) await api.start(name.trim() || undefined); await api.duelDo(code, "join"); onIn(); } catch (e) { setBad(say(e)); setBusy(false); } };
  if (i.full) return <main className="page still"><h1 className="big">Both sides are taken.</h1><p>{i.title} already has two counsel.</p><Link className="btn" to="/duel/new">Start your own duel</Link></main>;
  return (
    <main className="page">
      <Top left={i.title} />
      <h1 className="big">{i.from} {i.kind === "challenge" ? "has played. Now it is your side." : "is waiting for you in court."}</h1>
      <p className="lead-p">You act for <b>{i.actsFor}</b>. You question the other side’s witness and look for what the sworn statement leaves out.</p>
      <p>4 minutes to read, 6 minutes and 8 questions to ask.{i.expiresAt ? ` Open until ${new Date(i.expiresAt).toLocaleString("en-IN", { weekday: "long", hour: "numeric", minute: "2-digit" })}.` : ""}</p>
      <div className="foot">
        {!has && <><label className="field">Your name or a nickname<input value={name} maxLength={24} autoComplete="nickname" onChange={(e) => setName(e.target.value)} /></label>
          <p className="tiny">We store your questions and results on this server, so that you can go on where you stopped. If an AI service is switched on, it reads only your questions and the case.</p></>}
        {bad && <p role="alert" className="refused">{bad}</p>}
        <button type="button" className="btn wide" onClick={join} disabled={busy}>{has ? "Take your side" : "I am 18 or over. Take my side"}</button>
        <Notice />
      </div>
    </main>
  );
}

const SeatView = ({ s, who, extra }: { s: Seat; who: "you" | "them"; extra?: string }) => (
  <div className={`seat ${who}`}><p className="nm">{s.practice ? "Practice" : s.name}</p><p className={s.practice ? "for program" : "for"}>{s.practice ? "a program" : `counsel for ${s.actsFor}`}</p><p className="count">{s.admissions}</p><p className="unit">{s.admissions === 1 ? "admission" : "admissions"}</p>
    {extra ? <p className="own">{extra}</p> : <p className="own">{!s.connected && !s.practice ? "connection lost" : s.finished ? "finished" : ""}</p>}</div>
);

function Room({ code }: { code: string }) {
  const { duel: d, accept, error, cut } = useDuelRoom(code, true), go = useNavigate(), { mute } = usePrefs();
  const [bad, setBad] = useState(""), [leaving, setLeaving] = useState(false), [react, setReact] = useState(false);
  const a = useAsk<Duel>(code, useCallback((b) => api.askDuel(code, b), [code]), accept);
  const clock = useCountdown(d?.you.clockMs ?? null, !!d?.you.clockRunning && !cut, d?.serverNow);
  const phase = useCountdown(d?.phaseEndsAt ? d.phaseEndsAt - d.serverNow : null, true, d?.serverNow);
  useTitle(d?.title ?? "A duel");
  if (!d) return <Waiting error={error} />;
  const act = async (what: "ready" | "leave" | "rematch") => { setBad(""); try { const r = await api.duelDo(code, what); if (what === "rematch") go(`/d/${r.code}`); else accept(r); } catch (e) { setBad(say(e)); } };
  const them = d.opponent, other = them?.name ?? "Your friend";
  const quit = leaving && (
    <Sheet title="Leave this duel?" onClose={() => setLeaving(false)}><p>{d.phase === "questioning" || d.phase === "reading" ? "Leaving gives the duel to the other side. If you only lose the connection, the court holds your clock for up to 60 seconds." : "The invitation is withdrawn."}</p>
      <button type="button" className="btn wide danger" onClick={() => { setLeaving(false); void act("leave"); }}>Give up this duel</button></Sheet>
  );

  if (d.phase === "lobby") return (
    <main className="page">
      <header className="top"><span>{d.title}</span><button type="button" className="line" onClick={() => setLeaving(true)}>Leave</button></header>
      <h1 className="big">Your friend takes the other side.</h1>
      <p>Show the code, or send the link. The duel begins when both are here.</p>
      <Invitation code={d.code} words="I am waiting for you in court. Take the other side:" />
      <p role="status" className="quiet">Waiting for the other counsel.</p>{quit}
    </main>
  );

  if (d.phase === "reading" && d.brief) {
    const w = d.brief.witness;
    return (
      <main className="page reading">
        <header className="top"><span className="readclock"><b>{clockText(phase)}</b> to read</span><button type="button" className="line" onClick={() => setLeaving(true)}>Leave</button></header>
        <div className="lead-stage"><Portrait who={w.portrait} name={`${w.name}, ${w.age}`} mood="calm" /><h1 className="big">You will question {w.name}, who {w.role}.</h1></div>
        <Papers brief={d.brief} open="brief" />
        {bad && <p role="alert" className="refused">{bad}</p>}
        <div className="foot stick"><button type="button" className="btn wide" disabled={d.you.ready} onClick={() => act("ready")}>{d.you.ready ? `Waiting for ${other}` : "I have read it"}</button>
          <p className="tiny">{them ? (them.practice ? "The practice opponent is ready." : them.ready ? `${other} is ready.` : `${other} is still reading.`) : "Your friend plays later."}</p></div>{quit}
      </main>
    );
  }

  if (d.phase === "starting") return <main className="page starting" aria-live="assertive"><p>{d.brief?.witness.name ?? "The witness"} takes the oath.</p><p className="countdown">{Math.max(1, Math.ceil(phase / 1000))}</p></main>;

  if (d.phase === "cancelled") return <main className="page still"><h1 className="big">This duel is off the list.</h1><p>{d.reason ?? "It was cancelled."}</p><Link className="btn" to="/duel/new">Start another duel</Link></main>;

  const over = a.pending || !d.brief ? false : d.phase === "waiting" || d.phase === "done";
  const after = d.phase === "done" ? <button type="button" className="btn wide" onClick={() => go(`/d/${code}/reveal`)}>Open the reveal</button>
    : d.kind === "challenge" ? <button type="button" className="btn wide" onClick={() => setReact(true)}>Send the challenge</button>
    : <p className="rested" role="status"><b>You are finished.</b> {other} {them?.practice ? "is" : "is still"} asking. The reveal opens for both of you.</p>;
  if (!d.brief) return <Waiting />;
  const low = clock < 30000 && d.phase === "questioning";
  return (
    <>
      <Courtroom refId={code} brief={d.brief} mood={d.mood} turns={d.turns} pending={a.pending} lost={a.lost} refused={a.refused} back={a.back} onAsk={a.ask} onTyping={a.clearRefused} total={d.you.questionsMax}
        status={<div className="seats"><SeatView s={d.you} who="you" extra={`${pointsText(d.you.score)}, ${over ? "finished" : `question ${Math.min(d.you.questionsUsed + 1, d.you.questionsMax)} of ${d.you.questionsMax}`}`} />
          <div className="clock" data-low={low || undefined}><p>{clockText(clock)}</p><p>{d.you.clockRunning || over ? "left" : "held"}</p></div>
          {them ? <SeatView s={them} who="them" /> : <div className="seat them"><p className="nm">Your friend</p><p className="for">plays later</p></div>}</div>}
        news={<div className="news"><p aria-live="polite" key={d.news?.id}>{d.news?.text ?? (d.reaction && !mute ? `${other}: ${d.reaction.text}` : them ? "Both sides are in court." : "Only you are in court.")}</p></div>}
        say={them && !them.practice && !mute && !over ? <button type="button" className="line" onClick={() => setReact(true)}>Say</button> : null}
        leave={over ? null : <button type="button" className="line" onClick={() => setLeaving(true)}>Leave</button>}
        after={over ? after : undefined} />
      {quit}
      {react && d.kind === "challenge" && d.phase === "waiting" && <Sheet title="Your side is on the record" onClose={() => setReact(false)}><p>Your friend has 48 hours for the other side. The reveal opens when both are done.</p><Invitation code={code} words="I have played my side. Can you do better on yours?" /></Sheet>}
      {react && !(d.kind === "challenge" && d.phase === "waiting") && <Sheet title={`Say to ${other}`} onClose={() => setReact(false)}><div className="says">{REACTIONS.map((r, i) => <button key={r} type="button" onClick={() => { setReact(false); void api.react(code, i).catch(() => undefined); }}>{r}</button>)}</div></Sheet>}
      {cut && d.phase === "questioning" && <div className="cover" role="alertdialog" aria-label="Connection lost"><div><h2>Connection lost.</h2><p>Your clock is held for up to {Math.round(d.holdLeft)} seconds. The papers come back with the connection.</p></div></div>}
      {bad && <p role="alert" className="toast">{bad}</p>}
    </>
  );
}

