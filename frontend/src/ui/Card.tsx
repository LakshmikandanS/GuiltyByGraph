import { useState } from "react";
import { cardMarks } from "../art/ink";
import { CardMarks } from "../art/Strokes";
import type { ResultCard } from "../lib/types";

const C = { paper: "#D5E0D0", sheet: "#F1F5EE", ink: "#16201B", quiet: "#46534B", red: "#A8201A" };

/** The same card as a picture, always in day colours, drawn from the fixed fields only. */
async function picture(card: ResultCard): Promise<Blob> {
  const S = 2.77, W = 390, H = 488, c = document.createElement("canvas");
  c.width = Math.round(W * S); c.height = Math.round(H * S);
  const g = c.getContext("2d")!, face = (w: number, s: number) => `${w} ${s}px "Anek Latin Variable", system-ui, sans-serif`;
  await Promise.all([800, 700, 500, 400].map((w) => document.fonts.load(face(w, 20)))).catch(() => undefined);
  g.scale(S, S);
  const text = (t: string, x: number, y: number, w: number, s: number, col: string, max: number, right = false) => { g.font = face(w, s); g.fillStyle = col; g.textAlign = right ? "right" : "left"; g.fillText(t, x, y, max); };
  g.fillStyle = C.paper; g.fillRect(0, 0, W, H);
  text(card.title, 24, 52, 800, 36, C.ink, 342); text(card.date, 24, 80, 400, 17, C.quiet, 342);
  const m = cardMarks(card.marks);
  g.save(); g.translate(24, 104);
  g.fillStyle = C.ink; [...m.ink, ...m.side].forEach((d) => g.fill(new Path2D(d)));
  g.fillStyle = C.red; m.red.forEach((d) => g.fill(new Path2D(d)));
  g.restore();
  text(card.line, 24, 366, 800, 28, C.ink, 342); text(card.challenge, 24, 400, 500, 23, C.ink, 342);
  g.fillStyle = C.sheet; g.fillRect(0, H - 44, W, 44);
  text("CHANAKYA", 24, H - 16, 800, 17, C.ink, 110); text(card.notice, W - 24, H - 17, 400, 12.5, C.quiet, 235, true);
  return new Promise((ok, no) => c.toBlob((b) => (b ? ok(b) : no(new Error("no picture"))), "image/png"));
}

export async function copyText(t: string) {
  try { await navigator.clipboard.writeText(t); return true; } catch {
    // plain http in a local network has no clipboard access
    const a = document.createElement("textarea"); a.value = t; a.style.position = "fixed"; a.style.opacity = "0"; document.body.append(a); a.select();
    const ok = document.execCommand("copy"); a.remove(); return ok;
  }
}

export function Card({ card, share = true }: { card: ResultCard; share?: boolean }) {
  const [said, setSaid] = useState("");
  const send = async () => {
    try {
      const file = new File([await picture(card)], "chanakya-daily.png", { type: "image/png" });
      if (navigator.canShare?.({ files: [file] })) { await navigator.share({ files: [file], text: card.text }); return; }
      const a = document.createElement("a"); a.href = URL.createObjectURL(file); a.download = file.name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
      setSaid("The picture is saved on this device.");
    } catch (e) { if (!(e instanceof DOMException && e.name === "AbortError")) setSaid("The picture could not be made. Copy the text instead."); }
  };
  return (
    <>
      <article className="card" aria-label="Your result card">
        <h2>{card.title}</h2><p className="quiet">{card.date}</p>
        <div className="card-marks"><CardMarks kinds={card.marks} /></div>
        <p className="card-line">{card.line}</p><p className="card-ask">{card.challenge}</p>
        <footer><b>CHANAKYA</b><span>{card.notice}</span></footer>
      </article>
      {share && <div className="card-do"><button type="button" className="btn" onClick={send}>Share this card</button>
        <button type="button" className="line" onClick={async () => setSaid((await copyText(card.text)) ? "Copied as text." : "Copying is blocked in this browser.")}>Copy as text</button>
        <span className="quiet" role="status">{said}</span></div>}
    </>
  );
}
