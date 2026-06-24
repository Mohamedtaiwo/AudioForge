"use client";

import { useEffect, useRef, useState } from "react";
import { apiUrl } from "@/lib/api";
import { formatDuration, formatNumber } from "@/lib/format";
import { Equalizer } from "./Equalizer";
import { DownloadIcon, PauseIcon, PlayIcon } from "./icons";

export interface Track {
  audioUrl: string;
  filename: string;
  title: string;
  voice: string;
  characters: number;
}

export function PlayerCard({ track }: { track: Track }) {
  const audioRef = useRef<HTMLAudioElement>(null);
  const [playing, setPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);

  // Nouveau morceau : recharge et lance la lecture.
  useEffect(() => {
    const audio = audioRef.current;
    if (!audio) return;
    audio.load();
    setCurrentTime(0);
    void audio.play().catch(() => {
      /* lecture auto bloquée : l'utilisateur cliquera */
    });
  }, [track.audioUrl]);

  const togglePlay = () => {
    const audio = audioRef.current;
    if (!audio) return;
    if (audio.paused) void audio.play();
    else audio.pause();
  };

  // Barre d'espace = lecture/pause, sauf si l'on est en train de saisir du texte.
  useEffect(() => {
    const onKeydown = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      const tag = target?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || target?.isContentEditable) {
        return;
      }
      if (event.code === "Space") {
        event.preventDefault();
        togglePlay();
      }
    };
    window.addEventListener("keydown", onKeydown);
    return () => window.removeEventListener("keydown", onKeydown);
  }, []);

  return (
    <section className="animate-rise rounded-2xl border border-ember-700/40 bg-gradient-to-b from-coal-850 to-coal-900 p-5 shadow-ember">
      <div className="mb-4 flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="truncate font-display text-base font-semibold text-stone-100">
            {track.title}
          </p>
          <p className="mt-0.5 font-mono text-xs text-stone-500">
            {track.voice} · {formatNumber(track.characters)} caractères
          </p>
        </div>
        <Equalizer active={playing} className="mt-1 shrink-0" />
      </div>

      <div className="flex items-center gap-4">
        <button
          type="button"
          onClick={togglePlay}
          aria-label={playing ? "Pause" : "Lecture"}
          className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-ember-400 to-ember-600 text-coal-950 shadow-ember-strong transition hover:scale-105 active:scale-95"
        >
          {playing ? <PauseIcon className="h-5 w-5" /> : <PlayIcon className="ml-0.5 h-5 w-5" />}
        </button>

        <div className="flex-1">
          <input
            type="range"
            min={0}
            max={duration || 1}
            step={0.1}
            value={currentTime}
            onChange={(event) => {
              const time = Number(event.target.value);
              if (audioRef.current) audioRef.current.currentTime = time;
              setCurrentTime(time);
            }}
            aria-label="Position de lecture"
            style={{ backgroundSize: `${duration ? (currentTime / duration) * 100 : 0}% 100%` }}
          />
          <div className="mt-1.5 flex justify-between font-mono text-[11px] text-stone-500">
            <span>{formatDuration(currentTime)}</span>
            <span>{formatDuration(duration)}</span>
          </div>
        </div>

        <a
          href={apiUrl(`${track.audioUrl}?download=true`)}
          download={track.filename}
          className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-coal-700 text-stone-400 transition hover:border-ember-600 hover:text-ember-400"
          aria-label="Télécharger le fichier audio"
          title="Télécharger"
        >
          <DownloadIcon />
        </a>
      </div>

      <audio
        ref={audioRef}
        src={apiUrl(track.audioUrl)}
        preload="metadata"
        onPlay={() => setPlaying(true)}
        onPause={() => setPlaying(false)}
        onEnded={() => setPlaying(false)}
        onTimeUpdate={(event) => setCurrentTime(event.currentTarget.currentTime)}
        onLoadedMetadata={(event) => setDuration(event.currentTarget.duration)}
      />
    </section>
  );
}
