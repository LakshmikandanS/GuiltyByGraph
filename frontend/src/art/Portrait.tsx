import { useEffect, useState } from "react";
import { usePrefs } from "../lib/prefs";
import type { Mood } from "../lib/types";

const near: Record<Mood, Mood[]> = { calm: [], guarded: ["calm"], uneasy: ["guarded", "calm"], annoyed: ["guarded", "calm"], cracked: ["uneasy", "guarded", "calm"] };
const missing = new Set<string>();
const words: Record<Mood, string> = { calm: "Calm.", guarded: "On guard.", uneasy: "Uneasy.", annoyed: "Annoyed.", cracked: "Shaken." };

function Pic({ who, mood, alt, faint }: { who: string; mood: Mood; alt: string; faint?: boolean }) {
  const { theme } = usePrefs(), [, again] = useState(0);
  const names = [mood, ...near[mood]].flatMap((m) => (theme === "night" ? [`${who}-${m}-night`, `${who}-${m}-day`] : [`${who}-${m}-day`]));
  const name = names.find((n) => !missing.has(n));
  if (!name) return null;
  return <img key={name} className={faint ? "faint" : "drawn"} src={`/art/${name}.webp`} alt={alt} draggable={false} onError={() => { missing.add(name); again((x) => x + 1); }} />;
}

/** The court artist's drawing. When the witness breaks, darker strokes go over the calm ones. */
export function Portrait({ who, name, mood, className = "" }: { who: string; name: string; mood: Mood; className?: string }) {
  const { theme } = usePrefs();
  useEffect(() => {
    // fetch the other moods early, so that a redraw never waits for the network
    const t = setTimeout(() => (["guarded", "uneasy", "cracked"] as Mood[]).forEach((m) => { new Image().src = `/art/${who}-${m}-${theme}.webp`; }), 700);
    return () => clearTimeout(t);
  }, [who, theme]);
  return (
    <div className={`portrait ${className}`} data-mood={mood}>
      {mood === "cracked" && <Pic who={who} mood="calm" alt="" faint />}
      <Pic who={who} mood={mood} alt={`Charcoal drawing of ${name}. ${words[mood]}`} />
    </div>
  );
}
