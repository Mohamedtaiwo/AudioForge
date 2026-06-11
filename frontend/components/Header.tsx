import type { Health } from "@/lib/api";
import { Equalizer } from "./Equalizer";

export function Header({ health }: { health: Health | null }) {
  return (
    <header className="flex items-center justify-between">
      <div className="flex items-center gap-3">
        <span className="flex h-10 w-10 items-center justify-center rounded-xl border border-coal-800 bg-coal-900 shadow-ember">
          <Equalizer active className="h-5" />
        </span>
        <div>
          <h1 className="font-display text-2xl font-bold tracking-tight text-stone-100">
            Audio<span className="text-ember-500">Forge</span>
          </h1>
          <p className="text-xs text-stone-500">Texte vers MP3 — 100&nbsp;% local, zéro cloud</p>
        </div>
      </div>

      {health ? (
        <span className="flex items-center gap-2 rounded-full border border-coal-800 bg-coal-900 px-3 py-1.5 font-mono text-xs text-stone-400">
          <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 shadow-[0_0_6px_rgba(52,211,153,0.8)]" />
          {health.engine} · {health.voices} voix
        </span>
      ) : (
        <span className="flex items-center gap-2 rounded-full border border-coal-800 bg-coal-900 px-3 py-1.5 font-mono text-xs text-stone-500">
          <span className="h-1.5 w-1.5 rounded-full bg-red-400" />
          API hors-ligne
        </span>
      )}
    </header>
  );
}
