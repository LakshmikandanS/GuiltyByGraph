import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Marks } from "../art/Strokes";
import { api, Failure } from "../lib/api";
import { useLoad, useTitle } from "../lib/hooks";
import type { Lesson, LessonAnswer, Said } from "../lib/types";
import { Earned, Notice, Top, Waiting } from "../ui/bits";

const say = (e: unknown) => (e instanceof Failure ? e.message : "That did not work. Please try again.");

export function PathPage() {
  useTitle("Skill Path");
  const { data: u, error } = useLoad(api.path, []), go = useNavigate(), [bad, setBad] = useState("");
  if (!u) return <Waiting error={error} />;
  const open = async (id: string) => { try { go(`/path/${(await api.startLesson(id)).id}`); } catch (e) { setBad(say(e)); } };
  return (
    <main className="page">
      <Top left="Skill Path, unit 1" />
      <h1 className="title">{u.title}</h1>
      <p>{u.about}</p>
      {u.passed && <p className="lead-p"><b>You have passed this unit.</b></p>}
      {bad && <p role="alert" className="refused">{bad}</p>}
      <div className="list gap"><ol>
        {u.lessons.map((l, i) => (
          <li key={l.id}><button type="button" onClick={() => open(l.id)}><span className="num">{i + 1}</span><b>{l.title}</b>
            <span className="r"><u>{l.best !== null ? "Again" : l.id === u.next ? "Begin" : "Open"}</u><small>{l.best !== null ? `best ${l.best} of ${l.of}` : l.check ? "5 of 6 pass the unit" : "about 4 minutes"}</small></span></button></li>
        ))}
      </ol></div>
      <p className="quiet small gap">You may try the check first. If you pass it, you can skip the lessons.</p>
      <Notice />
    </main>
  );
}

type Tone = "pick" | "right" | "wrong" | undefined;
function Lines({ lines, tone, onTap }: { lines: Said[]; tone: (n: number) => Tone; onTap?: (n: number) => void }) {
  return (
    <ol className="pairlines">
      {lines.map((l, i) => {
        const t = tone(i + 1), body = <><span className="who">{l.who}</span><span className="a">{l.text}</span>{t === "right" && <span className="flag red">In conflict</span>}{t === "wrong" && <span className="flag">You chose this</span>}</>;
        return <li key={i} data-tone={t}>{onTap ? <button type="button" aria-pressed={t === "pick"} onClick={() => onTap(i + 1)}>{body}</button> : <div>{body}</div>}</li>;
      })}
    </ol>
  );
}

export function LessonPage() {
  const { id = "" } = useParams(), { data, error, setData } = useLoad(() => api.lesson(id), [id]);
  const [seen, setSeen] = useState(false), [picked, setPicked] = useState<number[]>([]), [told, setTold] = useState<{ lines: Said[]; a: LessonAnswer; mine: number[] } | null>(null), [busy, setBusy] = useState(false), [bad, setBad] = useState("");
  const top = useRef<HTMLHeadingElement>(null), step = `${seen}${data?.item?.n}${!!told}`;
  useTitle(data?.title ?? "A lesson");
  useEffect(() => { scrollTo({ top: 0 }); top.current?.focus({ preventScroll: true }); }, [step]);
  if (!data) return <Waiting error={error} />;
  const l: Lesson = data, n = told ? told.a.n : l.item?.n ?? l.of;
  const tap = (k: number) => { setBad(""); setPicked((p) => (p.includes(k) ? p.filter((x) => x !== k) : [...p.slice(-1), k])); };
  const check = async () => { setBusy(true); try { const a = await api.answerLesson(l.id, n, picked); setTold({ lines: l.item!.lines, a, mine: picked }); } catch (e) { setBad(say(e)); } setBusy(false); };
  const next = () => { setData(told!.a.view); setTold(null); setPicked([]); };
  const head = <header className="top"><span>{l.title}</span><Link className="line" to="/path">Leave</Link></header>;

  if (l.example && !seen && !told) return (
    <main className="page">{head}
      <h1 className="big" ref={top} tabIndex={-1}>First, one that is solved.</h1><p>{l.about}</p>
      <Lines lines={l.example.lines} tone={(k) => (l.example!.pair.includes(k) ? "right" : undefined)} />
      <p className="slab why">{l.example.why}</p>
      <div className="foot stick"><button type="button" className="btn wide" onClick={() => setSeen(true)}>Now you, six of them</button></div>
    </main>
  );
  if (l.status === "done" && !told) return (
    <main className="page">{head}
      <h1 className="big" ref={top} tabIndex={-1}>{l.right} of {l.of} found.</h1>
      <Marks kinds={l.marks.map((m) => (m ? "open" : "plain"))} h={64} w={6} pitch={26} width={180} label={`${l.right} of ${l.of} right`} className="row-marks lesson-marks" />
      <p className="lead-p">{l.check ? (l.passed ? "You pass the unit." : "Five right answers pass the unit. You can try again whenever you like.") : l.passed ? "You see where a statement breaks." : "Read each line again and ask: can both be true?"}</p>
      <Earned e={l.earned} />
      <Link className="btn wide gap" to="/path">{l.check && l.passed ? "To the Skill Path" : "To the next lesson"}</Link>
      <Notice />
    </main>
  );
  const lines = told?.lines ?? l.item!.lines;
  return (
    <main className="page">{head}
      <p className="qn">Case <b>{n}</b> of {l.of}</p>
      <h1 className="big" ref={top} tabIndex={-1}>{told ? (told.a.right ? "Yes. These two." : "Not those two.") : "Which two cannot both be true?"}</h1>
      <Lines lines={lines} onTap={told ? undefined : tap} tone={(k) => (told ? (told.a.pair.includes(k) ? "right" : told.mine.includes(k) ? "wrong" : undefined) : picked.includes(k) ? "pick" : undefined)} />
      {told && <p className="slab why" role="status">{told.a.why}</p>}
      {bad && <p role="alert" className="refused">{bad}</p>}
      <div className="foot stick">{told ? <button type="button" className="btn wide" onClick={next}>{n === l.of ? "See the result" : "Next case"}</button>
        : <button type="button" className="btn wide" disabled={picked.length !== 2 || busy} onClick={check}>{picked.length === 2 ? "These two conflict" : picked.length === 1 ? "Choose one more" : "Choose two"}</button>}</div>
    </main>
  );
}
