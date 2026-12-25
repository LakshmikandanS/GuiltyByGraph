import { useCallback, useEffect, useRef, useState } from "react";
import { Failure, api, mocked, token } from "./api";
import { store } from "./prefs";
import type { AskBody, AskResult, Duel } from "./types";

/** Load once, keep trying while the connection is the problem. */
export function useLoad<T>(load: () => Promise<T>, deps: unknown[]) {
  const [data, setData] = useState<T | null>(null), [error, setError] = useState<Failure | null>(null), [round, setRound] = useState(0);
  useEffect(() => {
    let live = true, timer = 0;
    load().then(
      (d) => { if (live) { setData(d); setError(null); } },
      (e: unknown) => {
        if (!live) return;
        const f = e instanceof Failure ? e : new Failure(0, "app", "Something went wrong on this page.", false);
        setError(f);
        if (f.retry) timer = window.setTimeout(() => setRound((r) => r + 1), 3000);
      },
    );
    return () => { live = false; clearTimeout(timer); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, round]);
  return { data, error, setData, again: () => setRound((r) => r + 1) };
}

const newKey = () => {
  if (typeof crypto.randomUUID === "function") return crypto.randomUUID();
  // plain http in a local network has no randomUUID
  return Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, "0")).join("");
};

export interface Pending extends AskBody { after: number; at: number }

/**
 * One question at a time. It is written to this phone before it is sent, sent again with the same key until the
 * server has answered it, and only then forgotten.
 */
export function useAsk<V>(ref: string, send: (b: AskBody) => Promise<AskResult<V>>, onView: (v: V) => void) {
  const slot = "ask." + ref;
  const [pending, setPending] = useState<Pending | null>(() => { try { return JSON.parse(store.read(slot) ?? "null"); } catch { return null; } });
  const [refused, setRefused] = useState<string | null>(null), [lost, setLost] = useState(false), [back, setBack] = useState<Pending | null>(null);
  const sender = useRef(send), viewer = useRef(onView);
  sender.current = send; viewer.current = onView;

  useEffect(() => {
    if (!pending) return;
    let live = true, timer = 0;
    const go = async () => {
      try {
        const r = await sender.current({ key: pending.key, text: pending.text, documentId: pending.documentId ?? null });
        store.write(slot, null);
        if (!live) return;
        setLost(false);
        viewer.current(r.view);
        if (r.refused || !r.turn) { setRefused(r.refused ?? "That was not taken as a question."); setBack(pending); }
        setPending(null);
      } catch (e) {
        if (!live) return;
        if (e instanceof Failure && !e.retry) { store.write(slot, null); setRefused(e.message); setBack(pending); setPending(null); setLost(false); return; }
        setLost(true);
        timer = window.setTimeout(go, 2500);
      }
    };
    void go();
    return () => { live = false; clearTimeout(timer); };
  }, [pending, slot]);

  const ask = useCallback((text: string, documentId: string | null, after: number) => {
    const p: Pending = { key: newKey(), text, documentId, after, at: Date.now() };
    store.write(slot, JSON.stringify(p));
    setRefused(null); setBack(null); setPending(p);
  }, [slot]);
  return { pending, ask, refused, clearRefused: () => setRefused(null), lost, back };
}

/** Asks again and again, never two at a time, until `over` says that nothing will change any more. */
export function usePoll<T extends { serverNow: number }>(load: () => Promise<T>, ms: number, over: (d: T) => boolean, deps: unknown[]) {
  const [data, set] = useState<T | null>(null), [error, setError] = useState<Failure | null>(null), latest = useRef(0);
  const accept = useCallback((d: T) => { if (d.serverNow >= latest.current) { latest.current = d.serverNow; set(d); setError(null); } }, []);
  useEffect(() => {
    let live = true, timer = 0;
    latest.current = 0;
    const go = async () => {
      let next = ms * (0.85 + Math.random() * 0.3); // a full class must not ask in the same moment
      try { const d = await load(); if (!live) return; accept(d); if (over(d)) return; }
      catch (e) { if (!live) return; if (e instanceof Failure) { setError(e); if (!e.retry) return; } next = 2000; }
      timer = window.setTimeout(go, next);
    };
    void go();
    return () => { live = false; clearTimeout(timer); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  return { data, error, accept };
}

/** Seconds that count down from a server time, never from the phone's own clock. */
export function useCountdown(ms: number | null, running: boolean, stamp: unknown) {
  const [left, setLeft] = useState(ms ?? 0);
  useEffect(() => {
    const from = performance.now(), base = ms ?? 0;
    setLeft(base);
    if (!running || ms === null) return;
    const t = window.setInterval(() => setLeft(Math.max(0, base - (performance.now() - from))), 200);
    return () => clearInterval(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ms, running, stamp]);
  return left;
}
export const clockText = (ms: number) => { const s = Math.ceil(ms / 1000); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; };

/** The live room: a socket, polling when the socket fails, and a flag when nobody has answered for five seconds. */
export function useDuelRoom(code: string, on: boolean) {
  const [duel, set] = useState<Duel | null>(null), [error, setError] = useState<Failure | null>(null), [cut, setCut] = useState(false);
  const heard = useRef(performance.now()), latest = useRef(0);
  const accept = useCallback((d: Duel) => {
    heard.current = performance.now(); setCut(false); setError(null);
    if (d.serverNow < latest.current) return; // an older answer that came late
    latest.current = d.serverNow; set(d);
  }, []);
  useEffect(() => {
    if (!on) return;
    let live = true, ws: WebSocket | null = null, open = false, retry = 0;
    latest.current = 0;
    const poll = () => api.duel(code).then((d) => live && accept(d), (e: unknown) => { if (live && e instanceof Failure && !e.retry) setError(e); });
    const connect = () => {
      if (!live || mocked) return;
      ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws/duels/${code}`);
      ws.onopen = () => { open = true; ws?.send(JSON.stringify({ token: token.get() })); };
      ws.onmessage = (m) => {
        heard.current = performance.now();
        try { const d = JSON.parse(m.data); if (live && d && d.code && d.phase) accept(d); else if (live) setCut(false); } catch { /* not for us */ }
      };
      ws.onclose = () => { open = false; if (live) retry = window.setTimeout(connect, 2000); };
    };
    void poll(); connect();
    const beat = window.setInterval(() => { if (open && ws?.readyState === 1) ws.send(JSON.stringify({ t: "here" })); }, 2000);
    const poller = window.setInterval(() => { if (!open || performance.now() - heard.current > 3000) void poll(); }, 3000);
    const watch = window.setInterval(() => { if (performance.now() - heard.current > 6500) setCut(true); }, 500);
    const wake = () => { if (document.visibilityState === "visible") void poll(); };
    document.addEventListener("visibilitychange", wake);
    return () => { live = false; ws?.close(); [beat, poller, watch].forEach(clearInterval); clearTimeout(retry); document.removeEventListener("visibilitychange", wake); };
  }, [code, on, accept]);
  return { duel, accept, error, cut };
}

export const useTitle = (t: string) => useEffect(() => { document.title = t ? `${t} | CHANAKYA` : "CHANAKYA"; }, [t]);
