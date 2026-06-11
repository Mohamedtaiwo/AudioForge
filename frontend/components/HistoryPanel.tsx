"use client";

import type { HistoryItem } from "@/lib/api";
import { apiUrl } from "@/lib/api";
import { formatDate, formatDuration } from "@/lib/format";
import { DownloadIcon, PlayIcon, TrashIcon } from "./icons";

interface HistoryPanelProps {
  items: HistoryItem[];
  onPlay: (item: HistoryItem) => void;
  onDelete: (item: HistoryItem) => void;
  currentUrl: string | null;
}

export function HistoryPanel({ items, onPlay, onDelete, currentUrl }: HistoryPanelProps) {
  return (
    <section>
      <h2 className="mb-3 flex items-baseline gap-2 font-display text-sm font-semibold uppercase tracking-widest text-stone-500">
        Historique
        <span className="font-mono text-xs text-stone-600">({items.length})</span>
      </h2>

      {items.length === 0 ? (
        <p className="rounded-xl border border-dashed border-coal-800 px-4 py-8 text-center text-sm text-stone-600">
          Aucune génération pour l&apos;instant — votre prochain audio apparaîtra ici.
        </p>
      ) : (
        <ul className="space-y-2">
          {items.map((item) => {
            const isCurrent = currentUrl === item.audio_url;
            return (
              <li
                key={item.id}
                className={`group flex items-center gap-3 rounded-xl border px-3 py-2.5 transition ${
                  isCurrent
                    ? "border-ember-700/50 bg-ember-500/5"
                    : "border-coal-800 bg-coal-900/60 hover:border-coal-700"
                }`}
              >
                <button
                  type="button"
                  onClick={() => onPlay(item)}
                  aria-label={`Écouter : ${item.title}`}
                  className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full border transition ${
                    isCurrent
                      ? "border-ember-500 bg-ember-500 text-coal-950"
                      : "border-coal-700 text-stone-400 hover:border-ember-500 hover:text-ember-400"
                  }`}
                >
                  <PlayIcon className="ml-0.5 h-3.5 w-3.5" />
                </button>

                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm text-stone-300">{item.title}</p>
                  <p className="font-mono text-[11px] text-stone-600">
                    {formatDate(item.created_at)} · {formatDuration(item.duration_seconds)} ·{" "}
                    {item.voice} · {item.speed.toFixed(2)}×
                  </p>
                </div>

                <a
                  href={apiUrl(`${item.audio_url}?download=true`)}
                  download={item.filename}
                  aria-label="Télécharger"
                  title="Télécharger"
                  className="rounded-lg p-2 text-stone-600 opacity-0 transition hover:text-ember-400 group-hover:opacity-100"
                >
                  <DownloadIcon />
                </a>
                <button
                  type="button"
                  onClick={() => onDelete(item)}
                  aria-label="Supprimer"
                  title="Supprimer"
                  className="rounded-lg p-2 text-stone-600 opacity-0 transition hover:text-red-400 group-hover:opacity-100"
                >
                  <TrashIcon />
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
