import { useMemo } from "react";
import { cardMarks, mark, tally, type MarkKind, type Shape } from "./ink";

const Draw = ({ s }: { s: Shape }) =>
  s.dots ? <path d={s.d} fill="none" stroke="var(--quiet)" strokeWidth={s.dots} strokeLinecap="round" strokeDasharray={`0.1 ${(s.dots * 2.4).toFixed(1)}`} />
    : <path d={s.d} fill={s.fill === "red" ? "var(--red)" : "var(--ink)"} />;

/** A row of marks, one for each question. */
export function Marks({ kinds, h = 60, w = 6, pitch, seed = 40, label, className, width }: { kinds: MarkKind[]; h?: number; w?: number; pitch?: number; seed?: number; label: string; className?: string; width?: number }) {
  const step = pitch ?? Math.min(34, 342 / Math.max(kinds.length, 1)), W = width ?? kinds.length * step + 8;
  const shapes = useMemo(() => kinds.flatMap((k, i) => mark(k, 8 + i * step, { h, w: k === "open" ? w * 0.85 : k === "dots" ? w * 0.75 : w, seed: seed + i, arm: Math.min(0.38, (step * 0.62) / h) })), [kinds.join(), h, w, step, seed]);
  return <svg role="img" aria-label={label} viewBox={`0 0 ${W} ${h + 2}`} preserveAspectRatio="xMinYMid meet" className={className} style={{ overflow: "visible", display: "block" }}>{shapes.map((s, i) => <Draw key={i} s={s} />)}</svg>;
}

export function OneMark({ kind, h = 44 }: { kind: MarkKind; h?: number }) {
  const s = useMemo(() => mark(kind, 0, { h, w: h / 9.5, seed: 9 }), [kind, h]);
  return <svg aria-hidden width={h * 0.6} height={h} viewBox={`${-h * 0.18} 0 ${h * 0.6} ${h}`} style={{ flex: "none", overflow: "visible" }}>{s.map((x, i) => <Draw key={i} s={x} />)}</svg>;
}

export function Tally({ days, open }: { days: number; open: boolean }) {
  // long runs would leave the phone: show the last whole groups
  const shown = days > 24 ? (days % 5) + 15 : days;
  const t = useMemo(() => tally(shown, open), [shown, open]);
  const label = `${days} practice ${days === 1 ? "day" : "days"}.${open ? " Today is still open." : ""}`;
  return <svg role="img" aria-label={label} width={t.w} height={t.h} viewBox={`0 0 ${t.w} ${t.h}`} style={{ overflow: "visible", flex: "none" }}>{t.shapes.map((s, i) => <Draw key={i} s={s} />)}</svg>;
}

const Tooth = ({ id, bf, k = -7.5, b = 4.75 }: { id: string; bf: string; k?: number; b?: number }) => (
  <filter id={id} x="-8%" y="-3%" width="116%" height="106%" colorInterpolationFilters="sRGB">
    <feTurbulence type="fractalNoise" baseFrequency={bf} numOctaves="4" seed="11" result="n" />
    <feColorMatrix in="n" type="matrix" values={`0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 ${k} ${b}`} result="a" />
    <feComposite in="SourceGraphic" in2="a" operator="in" result="g" />
    <feDisplacementMap in="g" in2="n" scale="5" xChannelSelector="R" yChannelSelector="G" />
  </filter>
);

export function CardMarks({ kinds }: { kinds: MarkKind[] }) {
  const m = useMemo(() => cardMarks(kinds), [kinds.join()]);
  return (
    <svg role="img" aria-label={marksLabel(kinds)} viewBox={`0 0 ${m.W} ${m.H}`} style={{ display: "block", width: "100%", overflow: "visible" }}>
      <defs><Tooth id="tooth" bf=".42 .07" /><Tooth id="toothside" bf=".07 .42" /></defs>
      <g filter="url(#tooth)">{m.ink.map((d, i) => <path key={i} d={d} fill="var(--ink)" />)}</g>
      {m.side.length > 0 && <g filter="url(#toothside)">{m.side.map((d, i) => <path key={i} d={d} fill="var(--ink)" />)}</g>}
      {m.red.map((d, i) => <path key={i} d={d} fill="var(--red)" />)}
      {m.dots.map((d, i) => <path key={i} d={d.d} fill="none" stroke="var(--quiet)" strokeWidth={d.w} strokeLinecap="round" strokeDasharray={`.1 ${d.w * 2.4}`} />)}
    </svg>
  );
}

export const marksLabel = (kinds: MarkKind[]) => {
  const at = (k: MarkKind) => kinds.flatMap((x, i) => (x === k ? [i + 1] : []));
  const o = at("open"), h = at("half"), list = (n: number[]) => (n.length === 1 ? `question ${n[0]}` : `questions ${n.slice(0, -1).join(", ")} and ${n[n.length - 1]}`);
  return `${kinds.length} questions. ${o.length ? `Opened a detail: ${list(o)}. ` : "None opened a detail. "}${h.length ? `Met one key: ${list(h)}.` : ""}`;
};
