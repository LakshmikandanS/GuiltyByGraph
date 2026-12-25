import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Portrait } from "../art/Portrait";
import { api, Failure, token } from "../lib/api";
import { clockText, useCountdown, useLoad, usePoll, useTitle } from "../lib/hooks";
import { store } from "../lib/prefs";
import type { ClassDo, ClassMine, ClassRemote, ClassRoom } from "../lib/types";
import { DocView, Earned, Emph, Notice, NOTICE, Papers, Sheet, Tape, Top, Waiting } from "../ui/bits";
import { joinUrl, Qr } from "../ui/Join";

const say = (e: unknown) => (e instanceof Failure ? e.message : "That did not work. Please try again.");
const isOver = (r: ClassRoom) => r.phase === "done";
const letters = (s: string) => s.toUpperCase().replace(/[^A-Z0-9]/g, "");
const useLeft = (r: ClassRoom | null) => useCountdown(r?.leftMs ?? null, !!r && !r.paused, r?.serverNow);
const people = (n: number) => `${n} ${n === 1 ? "person" : "people"}`;

/** Join with a code, or open a class as the professor. */
export function ClassHome() {
  useTitle("A class");
  const go = useNavigate(), [code, setCode] = useState("");
  return (
    <main className="page">
      <Top left="Classroom Live" />
      <h1 className="big">The whole class questions one witness.</h1>
      <p>Everyone writes a question on a phone. The class votes, and the witness answers on the big screen.</p>
      <form className="enter" onSubmit={(e) => { e.preventDefault(); if (letters(code)) go(`/c/${letters(code)}`); }}><label htmlFor="code">Your class code</label><div><input id="code" value={code} onChange={(e) => setCode(e.target.value)} autoCapitalize="characters" autoComplete="off" spellCheck={false} placeholder="Code" /><button className="btn" disabled={!letters(code)}>Enter</button></div></form>
      <section className="rule gap"><h2>You teach the class?</h2><p>Choose a witness, open the big screen and keep the remote on your phone.</p><Link className="btn quietbtn wide gap" to="/class/new">Open a class</Link></section>
      <Notice />
    </main>
  );
}

export function ClassNew() {
  useTitle("Open a class");
  const { data, error } = useLoad(api.classCases, []), go = useNavigate(), [at, setAt] = useState(0), [minutes, setMinutes] = useState(15), [bad, setBad] = useState(""), [busy, setBusy] = useState(false);
  if (!data) return <Waiting error={error} />;
  const open = async () => {
    setBusy(true); const c = data.cases[at];
    try { if (!token.get()) await api.start(); const r = await api.newClass(c.caseId, c.side, minutes); store.write("remote." + r.code, r.key); go(`/class/${r.code}/open`); }
    catch (e) { setBad(say(e)); setBusy(false); }
  };
  return (
    <main className="page settings">
      <Top left="Classroom Live" to="/class" label="Back" />
      <h1 className="big">Who is in the witness box?</h1>
      <fieldset className="tight"><legend className="sr">Witness</legend>{data.cases.map((c, i) => <label key={c.caseId + c.side} className="pickline"><input type="radio" name="case" checked={i === at} onChange={() => setAt(i)} /><span><b>{c.witness.name}</b>, who {c.witness.role}<small className="quiet">{c.title}. The class acts for {c.actsFor}.</small></span></label>)}</fieldset>
      <fieldset><legend>How long</legend>{([[15, "15 minutes, 6 rounds"], [20, "20 minutes, 8 rounds"]] as const).map(([v, l]) => <label key={v} className="pickline"><input type="radio" name="time" checked={minutes === v} onChange={() => setMinutes(v)} /><span>{l}</span></label>)}</fieldset>
      <p className="tiny gap">{data.cases[at]?.status}</p>
      {bad && <p role="alert" className="refused">{bad}</p>}
      <button type="button" className="btn wide gap" disabled={busy} onClick={open}>{token.get() ? "Open the class" : "I am 18 or over. Open the class"}</button>
      <Notice />
    </main>
  );
}

/** After opening: which device does what. The key of the remote stands after the # and is never sent in an address. */
export function ClassOpen() {
  const { code = "" } = useParams(), key = store.read("remote." + code), [url, setUrl] = useState("");
  useTitle("Open a class");
  useEffect(() => { void joinUrl(code, "class").then((u) => setUrl(`${u}/remote#${key}`)); }, [code, key]);
  if (!key) return <main className="page still"><h1 className="big">This device did not open that class.</h1><Link className="btn" to="/class/new">Open a new class</Link></main>;
  return (
    <main className="page">
      <Top left={`Class ${code}`} to="/class" label="Leave" />
      <h1 className="big">Take the remote first.</h1>
      <p>Scan this with your own phone. Whoever holds it runs the class, so do it before the projector is on.</p>
      <div className="invitation">{url && <Qr url={url} label="Scan to take the remote" />}</div>
      <a className="btn wide" href={`/class/${code}`} target="_blank" rel="noreferrer">Open the big screen here</a>
      <Link className="line" to={`/class/${code}/remote`}>Use this device as the remote</Link>
      <Notice />
    </main>
  );
}

// ------------------------------------------------------------------ the phone of a student

export function ClassPhone() {
  const { code = "" } = useParams(), c = letters(code), has = !!token.get(), [round, again] = useState(0);
  const { data: room, error } = useLoad(() => api.classRoom(c), [c]), [name, setName] = useState(""), [bad, setBad] = useState(""), [busy, setBusy] = useState(false);
  const { data: mine, error: lost } = useLoad<ClassMine | null>(() => (token.get() ? api.classMe(c) : Promise.resolve(null)), [c, round]);
  useTitle("Your class");
  if (!room || (has && !mine && !lost)) return <Waiting error={error} />;
  if (mine?.you) return <Seat code={c} />;
  const join = async () => { setBusy(true); setBad(""); try { if (!token.get()) await api.start(name.trim() || undefined); await api.classJoin(c); } catch (e) { setBad(say(e)); } again((x) => x + 1); setBusy(false); }; // also after a failure: a new guest has a token now
  return (
    <main className="page">
      <Top left={room.title} />
      <div className="lead-stage"><Portrait who={room.witness.portrait} name={room.witness.name} mood="calm" /><h1 className="big">Your class questions {room.witness.name}.</h1></div>
      <p className="lead-p">You act for <b>{room.actsFor}</b>.</p>
      <div className="foot">
        {!has && <><label className="field">Your name or a nickname<input value={name} maxLength={24} autoComplete="nickname" onChange={(e) => setName(e.target.value)} /></label>
          <p className="tiny">We store your questions on this server. The class sees your questions, never who wrote them. If an AI service is switched on, it reads only the question and the case.</p></>}
        {bad && <p role="alert" className="refused">{bad}</p>}
        <button type="button" className="btn wide" disabled={busy || room.phase === "done"} onClick={join}>{room.phase === "done" ? "This class is over" : has ? "Join the class" : "I am 18 or over. Join the class"}</button>
        <Notice />
      </div>
    </main>
  );
}

function Seat({ code }: { code: string }) {
  const { data: r, error, accept } = usePoll<ClassMine>(() => api.classMe(code), 1500, isOver, [code]), { data: brief } = useLoad(() => api.classBrief(code), [code]);
  const [text, setText] = useState(""), [refused, setRefused] = useState(""), left = useLeft(r), round = r?.round;
  useEffect(() => { setText(""); setRefused(""); }, [round]);
  useEffect(() => { setRefused(""); }, [r?.step]);
  if (!r?.you) return <Waiting error={error} />;
  const you = r.you, w = r.witness.name;
  const propose = async (e: React.FormEvent) => { e.preventDefault(); try { const x = await api.classPropose(code, text); accept(x.view); setRefused(x.refused ?? ""); } catch (x) { setRefused(say(x)); } };
  const tap = async (what: "pick" | "vote", id: number) => { try { accept(await api.classTap(code, what, id)); } catch (x) { setRefused(say(x)); } };
  const choices = (what: "pick" | "vote", items: { id: number; text: string }[], mine: number | null) => <ol className="choices">{items.map((o) => <li key={o.id}><button type="button" className="proposal" aria-pressed={mine === o.id} disabled={mine !== null} onClick={() => tap(what, o.id)}><span className="q">{o.text}</span>{mine === o.id && <span className="flag">Your choice</span>}</button></li>)}</ol>;
  const papers = brief && <details className="rule"><summary>The case papers</summary><Papers brief={brief} open="brief" /></details>;

  if (r.phase === "done") return (
    <main className="page">
      <Top left="Your class" />
      <h1 className="big">{r.opened ? `The class opened ${r.opened} of ${r.reveal?.length ?? 0}.` : `${w} gave nothing away.`}</h1>
      <Reveal r={r} /><Earned e={you.earned} />
      <Link className="btn wide gap" to="/">To today’s cause list</Link><Notice />
    </main>
  );
  let body: ReactNode;
  if (r.phase === "lobby") body = <><h1 className="big">You are in.</h1><p>{people(r.joined)} so far. Your professor starts the class. You can read the papers now.</p></>;
  else if (r.phase === "reading") body = <><h1 className="big">Read. What does {w} leave out?</h1><p>The class will question {w} together.</p></>;
  else if (r.step === "propose") body = you.proposal && !you.proposal.blocked
    ? <><h1 className="big">Your question is in.</h1><p className="q">{you.proposal.text}</p><p className="quiet">{r.proposed} proposed so far.</p></>
    : you.proposal ? <><h1 className="big">Your professor took this one out.</h1><p className="q">{you.proposal.text}</p><p>You can write again in the next round.</p></>
    : <form onSubmit={propose}><h1 className="big">What should {w} be asked?</h1><textarea rows={3} maxLength={120} value={text} aria-label={`Your question to ${w}`} placeholder="One fact, one question" onChange={(e) => { setText(e.target.value); setRefused(""); }} /><p className="tiny">{120 - text.length} characters left</p>{refused && <p role="alert" className="refused">{refused}</p>}<button className="btn wide" disabled={!text.trim() || r.paused}>Propose it</button></form>;
  else if (r.step === "pick") body = <><h1 className="big">{you.picked !== null ? "Taken." : "Which one is best?"}</h1>{you.deal.length ? choices("pick", you.deal, you.picked) : <p>Only your own question is left. The vote comes next.</p>}</>;
  else if (r.step === "vote") body = <><h1 className="big">{you.voted !== null ? "Your vote is in." : `One of these goes to ${w}.`}</h1>{choices("vote", r.options, you.voted)}</>;
  else if (r.step === "hands") body = <><h1 className="big">Raise your hand.</h1><p>The network is weak, so the class agrees aloud. One phone writes the question.</p></>;
  else body = r.note ? <h1 className="big">{r.note}</h1> : <><h1 className="big">{r.asking ? `${w} is thinking.` : "Look at the big screen."}</h1>{r.question && <p className="q">{r.question}</p>}{!r.asking && r.last && <p className="a">{r.last.reply}</p>}{r.last?.kind === "opened" && !r.asking && <p className="flag red">Hidden detail opened: {r.last.opened?.name}</p>}</>;
  return (
    <main className="page classphone">
      <header className="top"><span>{r.phase === "round" ? `Round ${r.round} of ${r.rounds}` : r.title}</span><span className="readclock">{r.paused ? "Stopped" : r.leftMs !== null ? <b>{clockText(left)}</b> : ""}</span></header>
      <div aria-live="polite">{body}</div>
      {refused && r.step !== "propose" && <p role="alert" className="refused">{refused}</p>}
      {error && <p role="status" className="quiet">{error.message}</p>}
      {papers}
    </main>
  );
}

function Reveal({ r }: { r: ClassRoom }) {
  return <ul className="missed classreveal">{r.reveal?.map((c) => (
    <li key={c.name}><h2>{c.name}</h2><p className="truth"><Emph text={c.truth} strong={c.strong} /></p>
      <p>{c.opened ? <><b className="you">The class opened it.</b> <span className="q">{c.question?.text}</span></> : <><b>It stayed hidden.</b> {c.closest ? <>Question {c.closest.n} came closest. {c.closest.lacked}</> : "No question came near it."}</>}</p>
      <p className="quiet small">In another class the same clue may be innocent: {c.otherTime}</p></li>
  ))}</ul>;
}

// ------------------------------------------------------------------ the professor’s remote

export function ClassRemotePage() {
  const { code = "" } = useParams(), [key] = useState(() => { const h = decodeURIComponent(location.hash.slice(1)); if (h) { store.write("remote." + code, h); history.replaceState(null, "", location.pathname); } return h || store.read("remote." + code) || ""; });
  const { data: r, error, accept } = usePoll<ClassRemote>(() => api.classRemote(code, key), 1000, isOver, [code, key]), left = useLeft(r);
  const [bad, setBad] = useState(""), [text, setText] = useState(""), [ending, setEnding] = useState(false);
  useTitle("The remote");
  if (!r) return <Waiting error={error} />;
  const act = async (what: ClassDo, more?: { id?: number; text?: string }) => { setBad(""); try { const x = await api.classDo(code, key, what, more); accept(x); if (x.refused) setBad(x.refused); else if (what === "ask") setText(""); } catch (e) { setBad(say(e)); } };
  const now = { read: "The class is reading", propose: `${r.proposed} proposed`, pick: "Phones choose the best three", vote: `${r.voted} of ${r.joined} have voted`, answer: r.asking ? `${r.witness.name} is thinking` : "The answer is on the screen", hands: "Raised hands" }[r.step ?? "read"];
  const B = ({ what, children, off }: { what: ClassDo; children: string; off?: boolean }) => <button type="button" className="btn quietbtn" disabled={off} onClick={() => act(what)}>{children}</button>;
  return (
    <main className="page remote">
      <header className="top"><span>Remote, class {code}</span><span>{people(r.joined)}</span></header>
      {r.phase === "lobby" ? <><h1 className="big">{r.witness.name} waits outside.</h1><p>Start when most phones are in. The class then has three minutes to read.</p><button type="button" className="btn wide gap" onClick={() => act("start")}>Start the class</button></>
        : r.phase === "done" ? <><h1 className="big">The class is over.</h1><Reveal r={r} /><Link className="btn wide gap" to="/class/new">Open another class</Link></>
        : <><p className="qn">{r.phase === "reading" ? "Reading" : <>Round <b>{r.round}</b> of {r.rounds}</>}</p><h1 className="remoteclock">{r.leftMs !== null ? clockText(left) : r.asking ? "…" : "No clock"}</h1><p>{r.paused ? "The clock stands still." : now}</p>
          <div className="keys2"><B what={r.paused ? "resume" : "pause"} off={r.leftMs === null}>{r.paused ? "Go on" : "Stop the clock"}</B><B what="more" off={r.leftMs === null}>30 seconds more</B><B what="next" off={r.leftMs === null || r.asking}>Next step now</B><B what={r.locked ? "unlock" : "lock"}>{r.locked ? "Open the door" : "Close the door"}</B></div></>}
      {bad && <p role="alert" className="refused">{bad}</p>}
      {r.step === "hands" && <form className="rule" onSubmit={(e) => { e.preventDefault(); void act("ask", { text }); }}><label className="q" htmlFor="hand">The question the class agreed on</label><textarea id="hand" rows={2} maxLength={400} value={text} onChange={(e) => setText(e.target.value)} /><button className="btn wide gap" disabled={!text.trim()}>Put it to {r.witness.name}</button></form>}
      {r.proposals.length > 0 && <section className="rule"><h2>Proposals</h2><ul className="proposals">{r.proposals.map((p) => <li key={p.id} data-blocked={p.blocked || undefined}><p className="q">{p.text}</p>{p.blocked ? <p className="quiet small">Taken out.</p> : <p><button type="button" className="line" onClick={() => act("block", { id: p.id })}>Take it out</button><button type="button" className="line" onClick={() => act("overrule", { id: p.id })}>Ask this one</button>{r.step === "vote" && p.option && <span className="quiet">{p.votes} {p.votes === 1 ? "vote" : "votes"}</span>}</p>}</li>)}</ul></section>}
      {r.phase !== "done" && <section className="rule gap"><p>{r.hands ? "The class plays with raised hands. This phone writes the question." : "Phones cannot connect? The class can raise hands, and this phone writes the question."}</p><p className="links"><button type="button" className="line" onClick={() => act(r.hands ? "rounds" : "hands")}>{r.hands ? "Back to the phones" : "Play with raised hands"}</button><button type="button" className="line" onClick={() => setEnding(true)}>End the class</button></p></section>}
      {ending && r.phase !== "done" && <Sheet title="End the class now?" onClose={() => setEnding(false)}><p>The hidden details appear on the big screen. This cannot be taken back.</p><button type="button" className="btn wide danger" onClick={() => { setEnding(false); void act("end"); }}>End it and show the details</button></Sheet>}
    </main>
  );
}

// ------------------------------------------------------------------ the big screen

/** Makes the words as large as the space allows, so that nothing of the case is cut off. */
function Fit({ className, children }: { className: string; children: ReactNode }) {
  const box = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const e = box.current!, fit = () => { for (let k = 1; k >= 0.5; k -= 0.02) { e.style.setProperty("--fit", k.toFixed(2)); if (e.scrollHeight <= e.clientHeight + 1) break; } };
    fit(); void document.fonts?.ready.then(fit); addEventListener("resize", fit); return () => removeEventListener("resize", fit);
  }, [children]);
  return <div ref={box} className={className}>{children}</div>;
}

export function ClassScreen() {
  const { code = "" } = useParams(), { data: r, error } = usePoll<ClassRoom>(() => api.classRoom(code), 1000, isOver, [code]), { data: brief } = useLoad(() => api.classBrief(code), [code]);
  const [url, setUrl] = useState(`${location.origin}/c/${code}`), left = useLeft(r);
  useTitle("Class in session");
  useEffect(() => { void joinUrl(code, "c").then(setUrl); }, [code]);
  if (!r) return <Waiting error={error && !error.retry ? error : null} what="Opening the court." />;
  const w = r.witness, last = r.last, answering = r.step === "answer" && !r.note, big = answering && !r.asking && !!last, opened = big && last.kind === "opened" && last.opened;
  const reply = opened ? last!.opened!.headline : last?.reply ?? "";
  const head = r.phase === "lobby" ? "Waiting for the class" : r.phase === "reading" ? "Reading" : r.phase === "done" ? "The record is closed" : `Round ${r.round} of ${r.rounds}`;
  const joinBox = <section className="bs-join"><Qr url={url} /><p className="bs-code">{r.code}</p><p>Scan, or type the code at {url.replace(/^https?:\/\//, "").replace(/\/c\/.*$/, "/class")}</p></section>;
  const cast = (words: ReactNode) => <div className="cs-round"><div className="cs-who"><Portrait who={w.portrait} name={w.name} mood={r.asking ? "guarded" : r.mood} /><p className="bs-witness">{w.name}</p></div><div className="cs-say" aria-live="polite">{words}</div></div>;
  let body: ReactNode;
  if (r.phase === "lobby") body = <div className="bs-sides">{joinBox}<section className="bs-join"><div><h2>Your class questions {w.name}.</h2><p>{w.name} {w.role}. You act for {r.actsFor}.</p><p className="cs-count"><b>{r.joined}</b> {r.joined === 1 ? "is" : "are"} here{r.locked ? ". The door is closed." : ""}</p></div></section></div>;
  else if (r.phase === "reading" && brief) body = <Fit className="cs-case"><section><p className="cs-act">{brief.youActFor}</p>{brief.story.map((s) => <p key={s}>{s}</p>)}<h2>{w.name} has sworn</h2><ol className="sworn">{brief.affidavit.map((a) => <li key={a.n}><span className="num">{a.n}</span><span>{a.text}</span></li>)}</ol></section><section className="cs-docs">{brief.documents.map((d) => <DocView key={d.id} doc={d} />)}</section></Fit>;
  else if (r.phase === "done") body = <Fit className="cs-reveal"><h2>{r.opened} of {r.reveal?.length} opened</h2><Reveal r={r} /></Fit>;
  else if (r.step === "vote") body = <div className="cs-vote"><h2>One of these goes to {w.name}.</h2><ol>{r.options.map((o, i) => <li key={o.id}><span>{i + 1}</span><p className="q">{o.text}</p></li>)}</ol><p className="quiet">{r.voted} of {r.joined} have voted. The counts come when the vote is closed.</p></div>;
  else if (r.step === "propose") body = cast(<><h2>What should {w.name} be asked?</h2><p>Write one question on your phone. One fact is enough.</p><p className="cs-count"><b>{r.proposed}</b> proposed</p></>);
  else if (r.step === "pick") body = cast(<><h2>Each phone shows three questions.</h2><p>Tap the best one.</p></>);
  else if (r.step === "hands") body = cast(<><h2>Raise your hands.</h2><p>Agree on one question aloud. One phone writes it.</p></>);
  else if (r.note) body = cast(<h2>{r.note}</h2>);
  else body = cast(<>
    <p className="q">{r.question}</p>
    {r.asking ? <p className="bs-a quiet">{w.name} is thinking.</p> : <p className={reply.length > 80 ? "bs-a small" : "bs-a"}>{opened ? <Emph text={reply} strong={last!.opened!.strong} /> : reply}</p>}
    {opened && last!.opened!.rest && <p className="cs-rest">{last!.opened!.rest}</p>}
    {opened && <Tape right="Opened">{last!.opened!.name}</Tape>}
    {big && r.options.length > 1 && <ul className="cs-votes">{r.options.map((o) => <li key={o.id}><b>{o.votes}</b><span>{o.text}</span></li>)}</ul>}
  </>);
  return (
    <main className="big-stage class-stage">
      <header><h1>{r.title}</h1><p>{head}{r.paused ? ", stopped" : ""}{r.leftMs !== null && <span className="cs-clock">{clockText(left)}</span>}</p></header>
      {body}
      <footer><b>CHANAKYA</b><span>{r.phase !== "lobby" && r.phase !== "done" && !r.locked ? `Join with ${r.code} at ${url.replace(/^https?:\/\//, "").replace(/\/c\/.*$/, "/class")}` : error ? "Looking for the server" : NOTICE}</span></footer>
    </main>
  );
}
