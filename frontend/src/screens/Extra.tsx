import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Portrait } from "../art/Portrait";
import { api, token } from "../lib/api";
import { useLoad, useTitle } from "../lib/hooks";
import { setMute, setStill, setTheme, usePrefs, type ThemeChoice } from "../lib/prefs";
import type { OpenCase } from "../lib/types";
import { DocView, Notice, Sheet, Top, Waiting } from "../ui/bits";

export function LogPage() {
  const { ref = "" } = useParams(), { data: list, error } = useLoad(() => api.logs(ref), [ref]), [n, setN] = useState<number | null>(null);
  const at = n ?? list?.turns.find((t) => t.kind === "opened")?.n ?? list?.turns[0]?.n ?? null;
  const { data: l, error: bad } = useLoad(() => (at === null ? new Promise<never>(() => undefined) : api.log(ref, at)), [ref, at]);
  useTitle("What the AI received");
  if (!list) return <Waiting error={error} />;
  return (
    <main className="page wide log">
      <Top left={list.title} />
      <h1 className="big">What the AI received</h1>
      <p className="lead-p">The AI only says which key a question meets. The code decides what opens, and every word of the witness was written before.</p>
      <div className="log-grid">
        <ol className="log-list" aria-label="Questions">{list.turns.map((t) => <li key={t.n}><button type="button" aria-current={t.n === at || undefined} onClick={() => setN(t.n)}><span className="num">{t.n}</span><span>{t.question}{t.kind === "opened" && <span className="flag red">Opened a detail</span>}</span></button></li>)}</ol>
        {l ? <div className="log-body">
          <section><h2>What the code did</h2><ol className="steps">{l.decision.map((d, i) => <li key={i}>{d}</li>)}</ol></section>
          <section><h2>What the AI never saw</h2><ul className="never">{l.notSent.map((x) => <li key={x}>{x}</li>)}</ul></section>
          <section><h2>The exact text sent</h2><p className="quiet small">{l.provider}</p>{l.sent ? <pre tabIndex={0}>{l.sent}</pre> : <p>Nothing was sent. The offline matcher read this question on this computer.</p>}{l.received && <><h3>What came back</h3><pre tabIndex={0}>{l.received}</pre></>}</section>
          {l.confirmSent && <section><h2>The second check, worded differently</h2><pre tabIndex={0}>{l.confirmSent}</pre>{l.confirmReceived && <><h3>What came back</h3><pre tabIndex={0}>{l.confirmReceived}</pre></>}</section>}
          {l.offline.length > 0 && <section><h2>The offline matcher</h2><table className="plain"><thead><tr><th scope="col">Key</th><th scope="col">Closeness</th><th scope="col">Words</th><th scope="col">Found</th></tr></thead><tbody>{l.offline.map((o) => <tr key={o.key} className={o.found ? "found" : ""}><th scope="row">{o.key}</th><td>{o.score.toFixed(2)}</td><td>{o.words ? "yes" : "no"}</td><td>{o.found ? "yes" : "no"}</td></tr>)}</tbody></table></section>}
        </div> : <p className="quiet">{bad?.message}</p>}
      </div>
    </main>
  );
}

export function SamplePage() {
  const { data: c, error } = useLoad(api.sample, []);
  useTitle("The open sample case");
  if (!c) return <Waiting error={error} />;
  return (
    <main className="page wide sample">
      <Top left={c.status} />
      <h1 className="title">{c.title}</h1>
      <p className="lead-p">This is an open sample case, so you can read its hidden file. It shows how a case is built, and what a student has to find.</p>
      {c.story.map((s, i) => <p key={i}>{s}</p>)}
      <h2>What the court must decide</h2><ol className="issues">{c.issues.map((s) => <li key={s}>{s}</li>)}</ol>
      <h2>Rules between the clues</h2><ul>{c.rules.map((s) => <li key={s}>{s}</li>)}</ul>
      <h2>Documents</h2><div className="docs">{c.documents.map((d) => <DocView key={d.id} doc={d} />)}</div>
      {c.sides.map((s) => (
        <section key={s.side} className="sample-side">
          <header><div><p className="quiet">Counsel for {s.actsFor} questions</p><h2 className="huge">{s.witness.name}, {s.witness.age}, who {s.witness.role}</h2></div><Portrait who={s.witness.portrait} name={s.witness.name} mood="calm" /></header>
          <h3>Sworn statement</h3><ol className="sworn">{s.affidavit.map((a) => <li key={a.n}><span className="num">{a.n}</span><span>{a.text}</span></li>)}</ol>
          {s.clues.map((k) => (
            <details key={k.id} className="clue"><summary><b>{k.name}</b><span>{k.points} points</span></summary>
              <p><i>The clue.</i> {k.clue}</p>
              <div className="two"><div className="bad"><h4>When it is damaging</h4><p className="a">{k.damaging}</p></div><div><h4>When it is innocent</h4><p className="a">{k.harmless}</p></div></div>
              <p><i>The guarded answer until every key is met.</i> <span className="a">{k.guarded}</span></p>
              <ol className="keys">{k.keys.map((y) => <li key={y.test}><b>{y.test}</b><br />Counts: {y.counts}<br />Does not count: {y.notCounts}{y.documentId && <><br />Needs the document: {c.documents.find((d) => d.id === y.documentId)?.short}</>}</li>)}</ol>
              <p><i>Questions that open it.</i></p><ul>{k.questions.map((q) => <li key={q} className="q">{q}</li>)}</ul>
              <p className="quiet"><i>Law, for a professor to check.</i> {k.law}</p>
            </details>
          ))}
        </section>
      ))}
      <p className="links"><Link className="line" to="/paper">The paper version, to print</Link></p>
      <Notice text={c.notice} />
    </main>
  );
}

export function PaperPage() {
  const { data: c, error } = useLoad(api.sample, []);
  useTitle("Paper version");
  if (!c) return <Waiting error={error} />;
  const other = (s: OpenCase["sides"][number]) => c.sides.find((x) => x.side !== s.side) ?? s;
  return (
    <main className="print">
      <div className="no-print page"><Top left={c.title} to="/sample" label="Back" /><h1 className="big">The duel on paper</h1><p>Four people and one clock. Two are counsel, two play the witnesses. The last sheets hold the secrets: give them only to the witnesses.</p><button type="button" className="btn wide" onClick={() => print()}>Print, A4</button></div>
      {c.sides.map((s) => (
        <section className="a4" key={"b" + s.side}><h1>{c.title}. Brief for counsel for {s.actsFor}</h1>
          {c.story.map((x) => <p key={x}>{x}</p>)}
          <h2>What the court must decide</h2><ol>{c.issues.map((x) => <li key={x}>{x}</li>)}</ol>
          <h2>You question {s.witness.name}, who {s.witness.role}. The sworn statement</h2><ol>{s.affidavit.map((a) => <li key={a.n}>{a.text}</li>)}</ol>
          <h2>Documents</h2>{c.documents.map((d) => <p key={d.id}><b>{d.title}.</b> {d.lines.join(" ")}</p>)}
          <p>4 minutes to read. 6 minutes and 8 questions to ask. One fact in each question.</p><footer>{c.notice}</footer></section>
      ))}
      <section className="a4"><h1>Score sheet</h1><table><thead><tr><th>No.</th><th>Counsel for {c.sides[0]?.actsFor}</th><th>Key</th><th>Counsel for {c.sides[1]?.actsFor}</th><th>Key</th></tr></thead><tbody>{Array.from({ length: 8 }, (_, i) => <tr key={i}><td>{i + 1}</td><td /><td /><td /><td /></tr>)}</tbody></table>
        <p>Opened detail: easy 22, medium 33, hard 45. Open contradiction 4, once. Your case put to the witness 2, once. Innocent clue ruled out 1, up to three. Insult: minus 5.</p><footer>{c.notice}</footer></section>
      {c.sides.map((s) => (
        <section className="a4" key={"w" + s.side}><h1>SECRET. For the person who plays {s.witness.name}</h1>
          <p>Counsel for {s.actsFor} questions you. Before the start, toss a coin for each clue: heads, it is damaging; tails, it is innocent. Keep to these rules: {c.rules.join(" ")}</p>
          <p>If a question meets no key, repeat your sworn statement, or say one of these: {s.background.join(" ")}</p>
          {s.clues.map((k) => <div key={k.id} className="p-clue"><h2>{k.name} ({k.points})</h2><p><b>Keys:</b> {k.keys.map((y, i) => `${i + 1}. ${y.test}`).join(" ")}</p><p><b>Damaging.</b> Until every key is met: “{k.guarded}” Then: “{k.damaging}”</p><p><b>Innocent.</b> At the first key: “{k.harmless}”</p></div>)}
          <footer>{c.notice}</footer></section>
      ))}
    </main>
  );
}

export function SettingsPage() {
  useTitle("Settings");
  const p = usePrefs(), { data: me, setData } = useLoad(api.me, [token.get()]), { data: demo } = useLoad(api.demo, []), { data: won } = useLoad(api.badges, [token.get()]), [name, setName] = useState<string | null>(null), [said, setSaid] = useState(""), [out, setOut] = useState(false), go = useNavigate();
  const save = async (e: React.FormEvent) => { e.preventDefault(); if (!name?.trim()) return; try { setData(await api.rename(name.trim())); setName(null); setSaid("Saved."); } catch { setSaid("That did not work. Please try again."); } };
  return (
    <main className="page settings">
      <Top left="Settings" />
      {me && <form onSubmit={save}><label className="field">Your name, as other players see it<input value={name ?? me.name} maxLength={24} onChange={(e) => { setName(e.target.value); setSaid(""); }} /></label><button className="btn quietbtn gap" disabled={!name?.trim() || name === me.name}>Save the name</button><p role="status" className="quiet small">{said}</p></form>}
      <fieldset><legend>Light</legend>{([["auto", "Like the phone"], ["day", "Day"], ["night", "Night"]] as [ThemeChoice, string][]).map(([v, l]) => <label key={v} className="pickline"><input type="radio" name="light" checked={p.choice === v} onChange={() => setTheme(v)} /><span>{l}</span></label>)}</fieldset>
      <fieldset><legend>Calm</legend>
        <label className="pickline"><input type="checkbox" checked={p.stillChoice} onChange={(e) => setStill(e.target.checked)} /><span>Show every answer at once, without movement</span></label>
        <label className="pickline"><input type="checkbox" checked={p.mute} onChange={(e) => setMute(e.target.checked)} /><span>Hide the other player’s short messages</span></label></fieldset>
      {won && me && <section className="rule"><h2>Badges</h2><ul className="skills">{won.badges.map((b) => <li key={b.name}><b className={b.have ? "" : "quiet"}>{b.name}</b><span>{b.have ? "Yours" : `${b.count} of ${b.of}`}</span><small>{b.how}</small></li>)}</ul></section>}
      <section className="rule"><h2>What we store</h2><p>Your name or nickname, your questions, the answers and your results, on this server. No e-mail, no phone number. {demo?.model === "offline matcher" ? "No AI service is switched on, so every question is read on this server." : demo?.modelLocal ? "An AI model on this server helps to read the questions. Nothing is sent to an outside AI service." : "An AI service, Claude by Anthropic, helps to read the questions. It gets the question, the last few answers and the case text, never your name or score."}</p>
        <button type="button" className="line" onClick={() => setOut(true)}>Forget me on this device</button></section>
      {out && <Sheet title="Forget me on this device?" onClose={() => setOut(false)}><p>You start again as a new guest. There is no password yet, so you cannot come back to these results.</p><button type="button" className="btn wide danger" onClick={() => { token.set(null); go("/"); location.reload(); }}>Forget me here</button></Sheet>}
      <Notice />
    </main>
  );
}
