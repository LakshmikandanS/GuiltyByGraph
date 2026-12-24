// One hand for every drawn line: turns a few points into a pressure-varied stroke (a filled path).
export type P = [number, number];
type Rand = () => number;

const rng = (s: number): Rand => () => {
  s |= 0; s = (s + 0x6d2b79f5) | 0;
  let t = Math.imul(s ^ (s >>> 15), 1 | s);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
};

function noise(seed: number) {
  const r = rng(seed), v = Array.from({ length: 512 }, () => r() * 2 - 1);
  return (x: number) => {
    const i = Math.floor(x), f = x - i, u = f * f * (3 - 2 * f);
    return v[i & 511] * (1 - u) + v[(i + 1) & 511] * u;
  };
}

function spline(p: P[], step: number): P[] {
  if (p.length === 2) p = [p[0], [(p[0][0] + p[1][0]) / 2, (p[0][1] + p[1][1]) / 2], p[1]];
  const o: P[] = [], q = [p[0], ...p, p[p.length - 1]];
  for (let i = 1; i < q.length - 2; i++) {
    const [a, b, c, d] = [q[i - 1], q[i], q[i + 1], q[i + 2]];
    const n = Math.max(2, Math.round(Math.hypot(c[0] - b[0], c[1] - b[1]) / step));
    for (let j = 0; j < n; j++) {
      const t = j / n, t2 = t * t, t3 = t2 * t;
      const at = (k: 0 | 1) =>
        0.5 * (2 * b[k] + (-a[k] + c[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t2 + (-a[k] + 3 * b[k] - 3 * c[k] + d[k]) * t3);
      o.push([at(0), at(1)]);
    }
  }
  o.push(p[p.length - 1]);
  return o;
}

export interface Brush { w?: number; seed?: number; rough?: number; start?: number; end?: number; step?: number; wob?: number }

export function brush(pts: P[], { w = 3, seed = 1, rough = 0.28, start = 0.35, end = 0.25, step = 3.2, wob = 0.5 }: Brush = {}): string {
  const s = spline(pts, step), n1 = noise(seed), n2 = noise(seed + 77), n3 = noise(seed + 991), N = s.length;
  const L: P[] = [], R: P[] = [];
  for (let i = 0; i < N; i++) {
    const a = s[Math.max(0, i - 1)], b = s[Math.min(N - 1, i + 1)];
    let dx = b[0] - a[0], dy = b[1] - a[1];
    const d = Math.hypot(dx, dy) || 1; dx /= d; dy /= d;
    const t = i / (N - 1);
    const ends = Math.min(1, start + (1 - start) * Math.min(1, (t * N) / 4)) * Math.min(1, end + (1 - end) * Math.min(1, ((1 - t) * N) / 5));
    const press = (1 + rough * n1(i * 0.11)) * ends, ox = n3(i * 0.09) * wob;
    const l = (w / 2) * press * (1 + rough * 0.55 * n2(i * 0.8)), r = (w / 2) * press * (1 + rough * 0.55 * n2(i * 0.8 + 200));
    L.push([s[i][0] - dy * (l + ox), s[i][1] + dx * (l + ox)]);
    R.push([s[i][0] + dy * (r - ox), s[i][1] - dx * (r - ox)]);
  }
  const f = (q: P) => q[0].toFixed(1) + " " + q[1].toFixed(1);
  return "M" + L.map(f).join("L") + "L" + R.reverse().map(f).join("L") + "Z";
}

export type MarkKind = "plain" | "half" | "open" | "dots";
export interface Shape { d: string; fill?: "ink" | "red"; dots?: number }

/** One mark for one question: a stroke, a stroke with a side stroke, a strip of red tape, or dots for "not yet". */
export function mark(kind: MarkKind, x: number, { h = 60, w = 6, seed = 3, arm = 0.38 } = {}): Shape[] {
  const r = rng(seed * 31 + 7), j = () => r() - 0.5;
  const top: P = [x + j() * w * 0.8, h * 0.05], bot: P = [x + j() * w * 0.8 - w * 0.3, h * 0.95];
  const mid: P = [(top[0] + bot[0]) / 2 + j() * w * 0.5, h / 2];
  if (kind === "open") {
    const b = w * 2.7, n = (v: number) => v.toFixed(1);
    return [{ fill: "red", d: `M${n(x - b / 2 + 1)} ${n(h * 0.06)}L${n(x + b / 2 + 1.5)} ${n(-h * 0.03)}L${n(x + b / 2 - 1)} ${n(h * 0.93)}L${n(x - b / 2 - 1.5)} ${n(h * 1.03)}Z` }];
  }
  if (kind === "dots") return [{ d: `M${top[0].toFixed(1)} ${top[1].toFixed(1)}L${bot[0].toFixed(1)} ${bot[1].toFixed(1)}`, dots: w * 0.72 }];
  const out: Shape[] = [{ fill: "ink", d: brush([top, mid, bot], { w: w * 0.94, seed, rough: 0.3, start: 0.78, end: 0.55 }) }];
  if (kind === "half")
    out.push({ fill: "ink", d: brush([[x + w * 0.2, h * 0.5], [x + h * arm * 0.52, h * 0.42], [x + h * arm, h * 0.33]], { w: w * 0.84, seed: seed + 5, rough: 0.3, start: 0.8, end: 0.45 }) });
  return out;
}

/** Practice days in groups of five; the fifth crosses the other four. The dotted one is today, still open. */
export function tally(n: number, next: boolean, { h = 36, gap = 9.5, group = 17, w = 3.8, seed = 21 } = {}) {
  let x = 4; const s: Shape[] = [], r = rng(seed), j = () => r() - 0.5, total = next ? n + 1 : n;
  const line = (a: P, b: P, m: P, open: boolean, k: Brush) =>
    s.push(open ? { d: `M${a[0].toFixed(1)} ${a[1].toFixed(1)}L${b[0].toFixed(1)} ${b[1].toFixed(1)}`, dots: w * 0.72 } : { fill: "ink", d: brush([a, m, b], k) });
  for (let i = 0; i < total; i++) {
    const open = next && i === n;
    if (i % 5 < 4) {
      const a: P = [x + j() * 3, 3 + j() * 4], b: P = [x + j() * 4 - 1.5, h - 3 + j() * 4];
      line(a, b, [(a[0] + b[0]) / 2 + j() * 2.2, (a[1] + b[1]) / 2], open, { w: w * (1 + j() * 0.25), seed: seed + i * 7, rough: 0.4 });
      x += gap + j() * 1.5;
    } else {
      const a: P = [x - gap * 4 - 5 + j() * 3, h * 0.74 + j() * 5], b: P = [x - gap + 8 + j() * 3, h * 0.22 + j() * 5];
      line(a, b, [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + j() * 3], open, { w: w * 1.02, seed: seed + i * 11, rough: 0.4 });
      x += group;
    }
  }
  return { shapes: s, w: Math.ceil(x + 4), h };
}

/** A big dry charcoal stroke: one body with a soft edge plus loose strands that start and stop on their own. */
export function charcoal(pts: P[], { w = 20, seed = 3, strands = 7 } = {}): string[] {
  const r = rng(seed * 97 + 5), j = () => r() - 0.5, n = pts.length - 1;
  const dx = pts[n][0] - pts[0][0], dy = pts[n][1] - pts[0][1], L = Math.hypot(dx, dy) || 1, nx = -dy / L, ny = dx / L;
  const at = (t: number): P => {
    const f = Math.max(0, t) * n, i = Math.min(n - 1, Math.floor(f)), u = f - i;
    return [pts[i][0] * (1 - u) + pts[i + 1][0] * u, pts[i][1] * (1 - u) + pts[i + 1][1] * u];
  };
  const out = [brush(pts, { w: w * 0.74, seed, rough: 0.1, start: 0.8, end: 0.62, step: 5, wob: 0.8 })];
  for (let k = 0; k < strands; k++) {
    const off = ((k + 0.5) / strands - 0.5) * w * 1.02 + j() * w * 0.06, edge = Math.abs(off) / (w * 0.5);
    const a = Math.max(0, j() * 0.03 + edge * 0.02 * r()), b = Math.min(1.012, 1 - j() * 0.03 - edge * 0.05 * r());
    const line = [0, 0.25, 0.5, 0.75, 1].map((t): P => {
      const q = at(a + (b - a) * t), d = off + j() * w * 0.05;
      return [q[0] + nx * d, q[1] + ny * d];
    });
    out.push(brush(line, { w: w * (edge > 0.6 ? 0.13 : 0.2) * (1 + j() * 0.5), seed: seed + k * 13, rough: 0.42, start: 0.3, end: 0.2, step: 3, wob: 0.5 }));
  }
  return out;
}

/** The big marks of the result card, 342 wide for up to six questions. */
export function cardMarks(kinds: MarkKind[], W = 342, H = 206) {
  const ink: string[] = [], side: string[] = [], red: string[] = [], dots: { d: string; w: number }[] = [];
  const n = Math.max(kinds.length, 4), pitch = W / n, w = Math.min(24, pitch * 0.34);
  kinds.forEach((k, i) => {
    const x = pitch * i + pitch * 0.24, l = (i % 3) - 1;
    if (k === "open") {
      const b = Math.min(77, pitch * 0.86), a = x - pitch * 0.12;
      red.push(`M${a + 3} 13L${a + b} -3L${a + b - 3} ${H - 9}L${a} ${H + 5}Z`);
    } else if (k === "dots") {
      dots.push({ d: `M${x} 8L${x - 3} ${H - 8}`, w: w * 0.3 });
    } else {
      const p: P[] = [[x + 3 + l, 5], [x - 1, H * 0.5], [x - 4 + l, H - 5]];
      ink.push(...charcoal(p, { w, seed: 3 + i * 5, strands: 9 }), brush(p, { w: w * 0.46, seed: 5 + i, rough: 0.5, start: 0.4, end: 0.2, step: 7, wob: 2.2 }));
      if (k === "half") {
        const e = Math.min(64, pitch * 0.72), q: P[] = [[x + 1, H * 0.52], [x + e * 0.5, H * 0.45], [x + e, H * 0.36]];
        side.push(...charcoal(q, { w: w * 0.83, seed: 21 + i, strands: 7 }), brush(q, { w: w * 0.38, seed: 23 + i, rough: 0.5, start: 0.5, end: 0.2, step: 7, wob: 1.6 }));
      }
    }
  });
  return { W, H, ink, side, red, dots };
}

/** Red pen through one line of text, from x0 to x1 at height y. */
export const strikeLine = (x0: number, x1: number, y: number, seed: number) =>
  brush([[x0 - 5, y + 2.5], [x0 + (x1 - x0) * 0.3, y - 0.5], [x0 + (x1 - x0) * 0.68, y + 2], [x1 + 5, y - 2]], { w: 3.6, seed, rough: 0.34, start: 0.5, end: 0.2 });
