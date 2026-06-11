"use client";

import type { Voice } from "@/lib/api";
import { languageLabel } from "@/lib/format";

interface VoiceSelectProps {
  voices: Voice[];
  value: string;
  onChange: (voiceId: string) => void;
  loaded: boolean;
}

export function VoiceSelect({ voices, value, onChange, loaded }: VoiceSelectProps) {
  const groups = new Map<string, Voice[]>();
  for (const voice of voices) {
    const label = languageLabel(voice.language);
    groups.set(label, [...(groups.get(label) ?? []), voice]);
  }

  if (loaded && voices.length === 0) {
    return (
      <div className="rounded-xl border border-amber-900/50 bg-amber-950/30 px-4 py-3 text-sm text-amber-200/90">
        Aucune voix installée. Téléchargez-en une :
        <code className="mt-1.5 block overflow-x-auto rounded-lg bg-coal-950 px-3 py-2 font-mono text-xs text-ember-300">
          python backend/scripts/download_voices.py
        </code>
      </div>
    );
  }

  return (
    <div className="relative">
      <select
        value={value}
        onChange={(event) => onChange(event.target.value)}
        disabled={!loaded}
        className="w-full appearance-none rounded-xl border border-coal-800 bg-coal-900 px-4 py-3 pr-10 text-sm text-stone-200 outline-none transition focus:border-ember-600 disabled:opacity-50"
      >
        {!loaded && <option>Chargement…</option>}
        {[...groups.entries()].map(([label, groupVoices]) => (
          <optgroup key={label} label={label}>
            {groupVoices.map((voice) => (
              <option key={voice.id} value={voice.id}>
                {voice.name} {voice.quality ? `(${voice.quality})` : ""} — {voice.id}
              </option>
            ))}
          </optgroup>
        ))}
      </select>
      <span className="pointer-events-none absolute right-4 top-1/2 -translate-y-1/2 text-stone-500">
        ▾
      </span>
    </div>
  );
}
