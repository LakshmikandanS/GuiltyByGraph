import { useSyncExternalStore } from "react";

type Theme = "day" | "night";
export type ThemeChoice = Theme | "auto";
const dark = matchMedia("(prefers-color-scheme: dark)"), calm = matchMedia("(prefers-reduced-motion: reduce)");
const listeners = new Set<() => void>();

const read = (k: string) => { try { return localStorage.getItem("chanakya." + k); } catch { return null; } };
const write = (k: string, v: string | null) => {
  try { v === null ? localStorage.removeItem("chanakya." + k) : localStorage.setItem("chanakya." + k, v); } catch { /* private window */ }
};
export const store = { read, write };

export interface Prefs { theme: Theme; choice: ThemeChoice; still: boolean; stillChoice: boolean; mute: boolean }
function make(): Prefs {
  const c = read("theme"), choice: ThemeChoice = c === "day" || c === "night" ? c : "auto";
  const stillChoice = read("still") === "1";
  return { choice, theme: choice === "auto" ? (dark.matches ? "night" : "day") : choice, stillChoice, still: stillChoice || calm.matches, mute: read("mute") === "1" };
}
let now = make();
function changed() {
  now = make();
  document.documentElement.dataset.theme = now.theme;
  document.documentElement.toggleAttribute("data-still", now.still);
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", now.theme === "night" ? "#121917" : "#D5E0D0");
  listeners.forEach((f) => f());
}
dark.addEventListener("change", changed);
calm.addEventListener("change", changed);
changed();

export const prefs = () => now;
export const usePrefs = () => useSyncExternalStore((f) => (listeners.add(f), () => listeners.delete(f)), () => now);
export const setTheme = (t: ThemeChoice) => { write("theme", t === "auto" ? null : t); changed(); };
export const setStill = (on: boolean) => { write("still", on ? "1" : null); changed(); };
export const setMute = (on: boolean) => { write("mute", on ? "1" : null); changed(); };
