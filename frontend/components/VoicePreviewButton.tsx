"use client";

import { useEffect, useRef, useState } from "react";
import { voicePreviewUrl } from "@/lib/api";
import { PlayIcon, SpinnerIcon } from "./icons";

interface VoicePreviewButtonProps {
  voiceId: string;
  speed: number;
}

/** Bouton « écouter un échantillon » : synthétise et joue un court aperçu de la voix. */
export function VoicePreviewButton({ voiceId, speed }: VoicePreviewButtonProps) {
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const audio = new Audio();
    audio.onplaying = () => setLoading(false);
    audio.onended = () => setLoading(false);
    audio.onerror = () => setLoading(false);
    audioRef.current = audio;
    return () => {
      audio.pause();
      audioRef.current = null;
    };
  }, []);

  const play = () => {
    const audio = audioRef.current;
    if (!audio || !voiceId) return;
    setLoading(true);
    audio.src = voicePreviewUrl(voiceId, speed);
    audio.play().catch(() => setLoading(false));
  };

  return (
    <button
      type="button"
      onClick={play}
      disabled={!voiceId || loading}
      title="Écouter un échantillon de la voix"
      aria-label="Écouter un échantillon de la voix"
      className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-coal-700 text-stone-400 transition hover:border-ember-600 hover:text-ember-400 disabled:opacity-40"
    >
      {loading ? <SpinnerIcon /> : <PlayIcon className="ml-0.5 h-4 w-4" />}
    </button>
  );
}
