"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  fetchVoiceCatalog,
  fetchVoiceDownloadStatus,
  startVoiceDownload,
  type VoiceCatalogItem,
} from "@/lib/api";
import { languageLabel } from "@/lib/format";
import { DownloadIcon, SpinnerIcon } from "./icons";

interface AddVoicePanelProps {
  /** Appelé quand une voix vient d'être installée (pour rafraîchir la liste). */
  onInstalled: () => void;
}

type Progress = Record<string, { status: string; progress: number; error: string | null }>;

export function AddVoicePanel({ onInstalled }: AddVoicePanelProps) {
  const [open, setOpen] = useState(false);
  const [catalog, setCatalog] = useState<VoiceCatalogItem[]>([]);
  const [progress, setProgress] = useState<Progress>({});
  const pollers = useRef<Record<string, ReturnType<typeof setInterval>>>({});

  const loadCatalog = useCallback(() => {
    fetchVoiceCatalog()
      .then(setCatalog)
      .catch(() => setCatalog([]));
  }, []);

  useEffect(() => {
    if (open) loadCatalog();
  }, [open, loadCatalog]);

  useEffect(() => {
    const active = pollers.current;
    return () => {
      Object.values(active).forEach(clearInterval);
    };
  }, []);

  const download = (voiceId: string) => {
    setProgress((prev) => ({ ...prev, [voiceId]: { status: "downloading", progress: 0, error: null } }));
    startVoiceDownload(voiceId)
      .then(() => {
        pollers.current[voiceId] = setInterval(() => {
          fetchVoiceDownloadStatus(voiceId)
            .then((status) => {
              setProgress((prev) => ({ ...prev, [voiceId]: status }));
              if (status.status === "done" || status.status === "error") {
                clearInterval(pollers.current[voiceId]);
                delete pollers.current[voiceId];
                if (status.status === "done") {
                  loadCatalog();
                  onInstalled();
                }
              }
            })
            .catch(() => {
              clearInterval(pollers.current[voiceId]);
              delete pollers.current[voiceId];
            });
        }, 700);
      })
      .catch((exception: unknown) => {
        setProgress((prev) => ({
          ...prev,
          [voiceId]: {
            status: "error",
            progress: 0,
            error: exception instanceof Error ? exception.message : "Échec",
          },
        }));
      });
  };

  return (
    <div className="rounded-2xl border border-coal-800 bg-coal-900/60">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        className="flex w-full items-center justify-between px-5 py-3 text-sm text-stone-400 transition hover:text-stone-200"
      >
        <span>Ajouter une voix</span>
        <span className="text-stone-600">{open ? "▴" : "▾"}</span>
      </button>

      {open && (
        <ul className="space-y-1.5 border-t border-coal-800 p-3">
          {catalog.map((voice) => {
            const state = progress[voice.id];
            const downloading = state?.status === "downloading";
            return (
              <li
                key={voice.id}
                className="flex items-center gap-3 rounded-lg px-2 py-1.5 text-sm"
              >
                <div className="min-w-0 flex-1">
                  <p className="truncate text-stone-300">{voice.id}</p>
                  <p className="font-mono text-[11px] text-stone-600">
                    {languageLabel(voice.language)} · {voice.quality}
                  </p>
                </div>

                {voice.installed ? (
                  <span className="font-mono text-[11px] text-emerald-400">✓ installée</span>
                ) : state?.status === "error" ? (
                  <span className="font-mono text-[11px] text-red-400">échec</span>
                ) : downloading ? (
                  <span className="flex items-center gap-1.5 font-mono text-[11px] text-ember-400">
                    <SpinnerIcon className="h-3 w-3" /> {state.progress}%
                  </span>
                ) : (
                  <button
                    type="button"
                    onClick={() => download(voice.id)}
                    className="flex items-center gap-1 rounded-lg border border-coal-700 px-2.5 py-1 text-xs text-stone-300 transition hover:border-ember-600 hover:text-ember-400"
                  >
                    <DownloadIcon className="h-3.5 w-3.5" /> Installer
                  </button>
                )}
              </li>
            );
          })}
          <li className="px-2 pt-1 font-mono text-[10px] text-stone-600">
            Téléchargement unique depuis Hugging Face — ensuite tout reste hors-ligne.
          </li>
        </ul>
      )}
    </div>
  );
}
