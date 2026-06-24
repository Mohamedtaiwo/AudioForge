"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { AddVoicePanel } from "@/components/AddVoicePanel";
import { Dropzone } from "@/components/Dropzone";
import { Header } from "@/components/Header";
import { HistoryPanel } from "@/components/HistoryPanel";
import { PlayerCard, type Track } from "@/components/PlayerCard";
import { SpeedSlider } from "@/components/SpeedSlider";
import { VoicePreviewButton } from "@/components/VoicePreviewButton";
import { VoiceSelect } from "@/components/VoiceSelect";
import { CloseIcon, SpinnerIcon } from "@/components/icons";
import {
  cancelGeneration,
  deleteHistoryItem,
  fetchHealth,
  fetchHistory,
  fetchStatus,
  fetchVoices,
  startGeneration,
  type Health,
  type HistoryItem,
  type Voice,
} from "@/lib/api";
import { formatEta, formatNumber } from "@/lib/format";

const DEFAULT_MAX_TEXT_CHARS = 500_000;
const DEFAULT_MAX_UPLOAD_MB = 20;
const POLL_INTERVAL_MS = 600;

type SourceTab = "text" | "file";
type Phase = "idle" | "generating";

export default function Page() {
  const [health, setHealth] = useState<Health | null>(null);
  const [voices, setVoices] = useState<Voice[]>([]);
  const [voicesLoaded, setVoicesLoaded] = useState(false);
  const [history, setHistory] = useState<HistoryItem[]>([]);

  const [tab, setTab] = useState<SourceTab>("text");
  const [text, setText] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [voice, setVoice] = useState("");
  const [speed, setSpeed] = useState(1.0);

  const [phase, setPhase] = useState<Phase>("idle");
  const [progress, setProgress] = useState(0);
  const [chunks, setChunks] = useState<{ done: number; total: number }>({ done: 0, total: 0 });
  const [eta, setEta] = useState<number | null>(null);
  const [currentText, setCurrentText] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [track, setTrack] = useState<Track | null>(null);

  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const jobIdRef = useRef<string | null>(null);

  const refreshHistory = useCallback(() => {
    fetchHistory()
      .then(setHistory)
      .catch(() => setHistory([]));
  }, []);

  const loadVoices = useCallback(() => {
    fetchVoices()
      .then((list) => {
        setVoices(list);
        const preferred = list.find((v) => v.language.startsWith("fr")) ?? list[0];
        if (preferred) setVoice((current) => current || preferred.id);
      })
      .catch(() => setVoices([]))
      .finally(() => setVoicesLoaded(true));
    fetchHealth()
      .then(setHealth)
      .catch(() => setHealth(null));
  }, []);

  useEffect(() => {
    loadVoices();
    refreshHistory();
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, [loadVoices, refreshHistory]);

  const stopPolling = () => {
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
  };

  const resetProgress = () => {
    setProgress(0);
    setChunks({ done: 0, total: 0 });
    setEta(null);
    setCurrentText(null);
  };

  const generate = async () => {
    setError("");
    setPhase("generating");
    resetProgress();

    const form = new FormData();
    form.set("voice", voice);
    form.set("speed", String(speed));
    if (tab === "file" && file) form.set("file", file);
    else form.set("text", text);

    let jobId: string;
    try {
      ({ job_id: jobId } = await startGeneration(form));
    } catch (exception) {
      setError(exception instanceof Error ? exception.message : "Erreur inattendue.");
      setPhase("idle");
      return;
    }
    jobIdRef.current = jobId;

    pollRef.current = setInterval(() => {
      fetchStatus(jobId)
        .then((status) => {
          setProgress(status.progress);
          setChunks({ done: status.chunks_done, total: status.chunks_total });
          setEta(status.eta_seconds);
          setCurrentText(status.current_text);
          if (status.status === "done" && status.result) {
            stopPolling();
            setPhase("idle");
            jobIdRef.current = null;
            setTrack({
              audioUrl: status.result.audio_url,
              filename: status.result.filename,
              title:
                tab === "file" && file ? file.name : text.trim().slice(0, 60) || "Génération",
              voice: status.result.voice,
              characters: status.result.characters,
            });
            refreshHistory();
          } else if (status.status === "error" || status.status === "cancelled") {
            stopPolling();
            setPhase("idle");
            jobIdRef.current = null;
            if (status.status === "error") {
              setError(status.error ?? "La génération a échoué.");
            }
          }
        })
        .catch((exception: unknown) => {
          stopPolling();
          setPhase("idle");
          setError(exception instanceof Error ? exception.message : "Erreur inattendue.");
        });
    }, POLL_INTERVAL_MS);
  };

  const cancel = () => {
    const jobId = jobIdRef.current;
    if (!jobId) return;
    cancelGeneration(jobId).catch(() => {
      /* le polling reflétera l'état réel */
    });
  };

  const playHistoryItem = (item: HistoryItem) => {
    setTrack({
      audioUrl: item.audio_url,
      filename: item.filename,
      title: item.title,
      voice: item.voice,
      characters: item.characters,
    });
  };

  const removeHistoryItem = (item: HistoryItem) => {
    deleteHistoryItem(item.id)
      .then(() => {
        if (track?.audioUrl === item.audio_url) setTrack(null);
        refreshHistory();
      })
      .catch((exception: unknown) =>
        setError(exception instanceof Error ? exception.message : "Suppression impossible."),
      );
  };

  const generating = phase === "generating";
  const hasInput = tab === "text" ? text.trim().length > 0 : file !== null;
  const canGenerate = hasInput && voice !== "" && !generating;
  const maxTextChars = health?.max_text_chars ?? DEFAULT_MAX_TEXT_CHARS;
  const maxUploadMb = health?.max_upload_mb ?? DEFAULT_MAX_UPLOAD_MB;

  return (
    <main className="mx-auto max-w-5xl px-4 py-8 sm:px-6 lg:py-12">
      <Header health={health} />

      <div className="mt-10 grid gap-8 lg:grid-cols-[1.2fr_1fr]">
        {/* ------------------------------------------------ Colonne entrée */}
        <section className="animate-rise space-y-5">
          {/* Onglets source */}
          <div className="flex gap-1 rounded-xl border border-coal-800 bg-coal-900 p-1">
            {(
              [
                ["text", "Coller du texte"],
                ["file", "Importer un fichier"],
              ] as const
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                onClick={() => setTab(key)}
                className={`flex-1 rounded-lg px-4 py-2 text-sm font-medium transition ${
                  tab === key
                    ? "bg-coal-800 text-stone-100 shadow-inner"
                    : "text-stone-500 hover:text-stone-300"
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          {tab === "text" ? (
            <div>
              <textarea
                value={text}
                onChange={(event) => setText(event.target.value)}
                maxLength={maxTextChars}
                rows={9}
                placeholder="Collez ici le texte à transformer en audio…"
                className="w-full resize-y rounded-xl border border-coal-800 bg-coal-900 px-4 py-3 text-sm leading-relaxed text-stone-200 placeholder:text-stone-600 outline-none transition focus:border-ember-600"
              />
              <p className="mt-1 text-right font-mono text-[11px] text-stone-600">
                {formatNumber(text.length)} / {formatNumber(maxTextChars)}
              </p>
            </div>
          ) : (
            <Dropzone file={file} onFileChange={setFile} onError={setError} maxMb={maxUploadMb} />
          )}

          {/* Options */}
          <div className="space-y-4 rounded-2xl border border-coal-800 bg-coal-900/60 p-5">
            <div>
              <label className="mb-2 block text-sm text-stone-400">Voix</label>
              <div className="flex items-center gap-2">
                <div className="min-w-0 flex-1">
                  <VoiceSelect
                    voices={voices}
                    value={voice}
                    onChange={setVoice}
                    loaded={voicesLoaded}
                  />
                </div>
                <VoicePreviewButton voiceId={voice} speed={speed} />
              </div>
            </div>
            <SpeedSlider value={speed} onChange={setSpeed} />
          </div>

          <AddVoicePanel onInstalled={loadVoices} />

          {/* Action */}
          <button
            type="button"
            onClick={generate}
            disabled={!canGenerate}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-br from-ember-400 to-ember-600 px-6 py-3.5 font-display text-base font-semibold text-coal-950 shadow-ember-strong transition enabled:hover:brightness-110 enabled:active:scale-[0.99] disabled:cursor-not-allowed disabled:opacity-40 disabled:shadow-none"
          >
            {generating ? (
              <>
                <SpinnerIcon /> Synthèse en cours…
              </>
            ) : (
              "Générer l’audio"
            )}
          </button>

          {generating && (
            <div className="animate-rise space-y-2">
              <div className="h-2 overflow-hidden rounded-full bg-coal-800">
                <div
                  className="h-full rounded-full bg-gradient-to-r from-ember-600 via-ember-300 to-ember-600 bg-[length:200%_100%] animate-shimmer transition-[width] duration-500"
                  style={{ width: `${Math.max(progress, 2)}%` }}
                />
              </div>
              <div className="flex items-center justify-between gap-3 font-mono text-[11px] text-stone-500">
                <span>
                  {chunks.total > 0
                    ? `segment ${formatNumber(chunks.done)}/${formatNumber(chunks.total)}`
                    : "préparation…"}
                  {eta !== null && chunks.done < chunks.total ? ` · ${formatEta(eta)} restantes` : ""}
                </span>
                <button
                  type="button"
                  onClick={cancel}
                  className="flex items-center gap-1 rounded-md border border-coal-700 px-2 py-1 text-stone-400 transition hover:border-red-700 hover:text-red-300"
                >
                  <CloseIcon className="h-3 w-3" /> Annuler
                </button>
              </div>
              {currentText && (
                <p className="truncate rounded-lg border border-coal-800 bg-coal-900/60 px-3 py-1.5 text-[11px] italic text-stone-500">
                  « {currentText} »
                </p>
              )}
            </div>
          )}

          {error && (
            <p
              role="alert"
              className="animate-rise rounded-xl border border-red-900/60 bg-red-950/40 px-4 py-3 text-sm text-red-300"
            >
              {error}
            </p>
          )}
        </section>

        {/* ------------------------------------------------ Colonne résultat */}
        <aside className="space-y-8">
          {track ? (
            <PlayerCard track={track} />
          ) : (
            <div className="flex flex-col items-center gap-2 rounded-2xl border border-dashed border-coal-800 px-6 py-12 text-center">
              <p className="font-display text-stone-500">Prêt à forger</p>
              <p className="text-xs text-stone-600">
                Le lecteur audio apparaîtra ici après la génération.
              </p>
            </div>
          )}

          <HistoryPanel
            items={history}
            onPlay={playHistoryItem}
            onDelete={removeHistoryItem}
            currentUrl={track?.audioUrl ?? null}
          />
        </aside>
      </div>

      <footer className="mt-16 border-t border-coal-800/60 pt-6 text-center font-mono text-[11px] text-stone-600">
        AudioForge — open source (MIT) · propulsé par Piper TTS · vos données ne quittent jamais
        cette machine
      </footer>
    </main>
  );
}
