import type { ApiError, AiLog, AiLogList, AskBody, AskResult, Brief, DemoInfo, Duel, DuelKind, Home, Me, NewPlayer, OpenCase, Report, Reveal, Run, Stage } from "./types";
import { store } from "./prefs";

export class Failure extends Error {
  constructor(public status: number, public code: string, message: string, public retry: boolean) { super(message); }
}

export const token = {
  get: () => store.read("token"),
  set: (t: string | null) => store.write("token", t),
};

export interface Invite { title: string; from: string; actsFor: string; kind: DuelKind; expiresAt: number | null; full: boolean }

type Transport = (method: string, path: string, body?: unknown) => Promise<{ status: number; data: unknown }>;

let mock: Promise<Transport> | null = null;
export const mocked = import.meta.env.DEV && (new URLSearchParams(location.search).has("mock") || sessionStorage.getItem("mock") === "1" || !!import.meta.env.VITE_MOCK);
if (import.meta.env.DEV && mocked) {
  sessionStorage.setItem("mock", "1");
  mock = import("../dev/mock").then((m) => m.transport);
}

const web: Transport = async (method, path, body) => {
  const headers: Record<string, string> = {}, t = token.get();
  if (t) headers["X-Player-Token"] = t;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const res = await fetch(path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body), signal: AbortSignal.timeout(20000) });
  const data = await res.json().catch(() => null);
  return { status: res.status, data };
};

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  let r: { status: number; data: unknown };
  try {
    r = await (mock ? (await mock)(method, path, body) : web(method, path, body));
  } catch {
    throw new Failure(0, "offline", "No connection to the court. Trying again.", true);
  }
  if (r.status >= 400 || r.data === null) {
    const e = (r.data as ApiError | null)?.error;
    if (r.status === 401) token.set(null);
    throw new Failure(r.status, e?.code ?? "http", e?.message ?? "That did not work. Please try again.", e?.retry ?? (r.status >= 500 || r.status === 429));
  }
  return r.data as T;
}

const get = <T,>(p: string) => call<T>("GET", p), post = <T,>(p: string, b: unknown = {}) => call<T>("POST", p, b);

export const api = {
  start: async (name?: string) => { const p = await post<NewPlayer>("/api/players", { adult: true, name }); token.set(p.token); return p.me; },
  me: () => get<Me>("/api/me"),
  rename: (name: string) => call<Me>("PATCH", "/api/me", { name }),
  home: () => get<Home>("/api/home"),
  first: () => get<Brief>("/api/first"),
  newRun: (mode: "first" | "daily") => post<Run>("/api/runs", { mode }),
  run: (id: string) => get<Run>(`/api/runs/${id}`),
  askRun: (id: string, b: AskBody) => post<AskResult<Run>>(`/api/runs/${id}/ask`, b),
  endRun: (id: string) => post<Run>(`/api/runs/${id}/end`),
  retryRun: (id: string) => post<Run>(`/api/runs/${id}/retry`),
  runReport: (id: string) => get<Report>(`/api/runs/${id}/report`),
  newDuel: (kind: DuelKind) => post<Duel>("/api/duels", { kind }),
  invite: (c: string) => get<Invite>(`/api/duels/${c}/invite`),
  duel: (c: string) => get<Duel>(`/api/duels/${c}`),
  duelDo: (c: string, what: "join" | "ready" | "leave" | "rematch") => post<Duel>(`/api/duels/${c}/${what}`),
  askDuel: (c: string, b: AskBody) => post<AskResult<Duel>>(`/api/duels/${c}/ask`, b),
  react: (c: string, n: number) => post<unknown>(`/api/duels/${c}/react`, { n }),
  reveal: (c: string) => get<Reveal>(`/api/duels/${c}/reveal`),
  revealNext: (c: string) => post<Reveal>(`/api/duels/${c}/reveal/next`),
  duelReport: (c: string) => get<Report>(`/api/duels/${c}/report`),
  stage: (c: string) => get<Stage>(`/api/stage/${c}`),
  openStage: () => post<{ code: string }>("/api/stage/prepared"),
  logs: (ref: string) => get<AiLogList>(`/api/log/${ref}`),
  log: (ref: string, n: number) => get<AiLog>(`/api/log/${ref}/${n}`),
  sample: () => get<OpenCase>("/api/sample"),
  demo: () => get<DemoInfo>("/api/demo"),
};
