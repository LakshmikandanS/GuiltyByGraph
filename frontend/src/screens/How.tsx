import { Link } from "react-router-dom";
import { useTitle } from "../lib/hooks";
import { Notice, Top } from "../ui/bits";

export function HowPage() {
  useTitle("How it works");
  return (
    <main className="page how-page">
      <Top left="How it works" />
      <h1 className="big">A statement always leaves something out.</h1>
      <p>You read a short case and question the other side’s witness in your own words. Behind each clue stands a hidden detail. It opens when your questions have met all of its keys, in one question or in several.</p>
      <h2 className="sub">Every clue has two truths</h2>
      <p>In one match the detail hurts the witness. In another the same clue has an innocent reason. The server draws this before each match, so nobody can learn the answers by heart.</p>
      <h2 className="sub">Points, in a duel only</h2>
      <table className="plain"><tbody>
        {[["Hidden detail, easy, medium or hard", "22, 33, 45"], ["Two statements that conflict, once", "4"], ["Your side’s case put to the witness, once", "2"], ["Innocent clue ruled out, up to three", "1"], ["Insult, stopped by the court", "minus 5"]].map(([a, b]) => <tr key={a}><th scope="row">{a}</th><td>{b}</td></tr>)}
      </tbody></table>
      <h2 className="sub">XP and badges</h2>
      <p>You earn XP for finishing a run in which a question met a key, and for each hidden detail, once. A second run of the same case pays half, a third nothing. A day pays at most 200. Winning, logging in and rewriting pay nothing. XP is shown only at the end of a run.</p>
      <h2 className="sub">What the AI never does</h2>
      <ul className="never"><li>It never writes a word of the witness. Every answer was written before.</li><li>It never sees the hidden details, your name or your score.</li><li>It never decides what opens, who wins or how you did. Code does that.</li></ul>
      <p>If an AI model is switched on, it only says which key a question meets. Without it, a matcher on this server reads alone.</p>
      <h2 className="sub">Not like a real court</h2>
      <ul className="never"><li>Nobody objects to your questions, and the judge stops only insults.</li><li>You cannot call your own witnesses or re-examine.</li><li>The cases are invented and shorter than any real one.</li><li>A hidden detail always opens with the right questions. A real witness may simply deny it.</li></ul>
      <p className="links"><Link className="line" to="/sample">Read a whole case with its hidden file</Link></p>
      <Notice />
    </main>
  );
}
