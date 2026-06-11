"use client";

import { useRef, useState } from "react";
import { formatBytes } from "@/lib/format";
import { CloseIcon, FileIcon, UploadIcon } from "./icons";

const ACCEPTED = ".pdf,.txt,.docx";

interface DropzoneProps {
  file: File | null;
  onFileChange: (file: File | null) => void;
  onError: (message: string) => void;
  maxMb: number;
}

export function Dropzone({ file, onFileChange, onError, maxMb }: DropzoneProps) {
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const accept = (candidate: File | undefined) => {
    if (!candidate) return;
    const extension = candidate.name.toLowerCase().split(".").pop() ?? "";
    if (!["pdf", "txt", "docx"].includes(extension)) {
      onError(`Format non supporté : .${extension}. Formats acceptés : PDF, TXT, DOCX.`);
      return;
    }
    if (candidate.size > maxMb * 1024 * 1024) {
      onError(`Fichier trop volumineux (${formatBytes(candidate.size)}, maximum ${maxMb} Mo).`);
      return;
    }
    onError("");
    onFileChange(candidate);
  };

  if (file) {
    return (
      <div className="flex items-center gap-3 rounded-xl border border-coal-800 bg-coal-900 px-4 py-3.5">
        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-ember-500/10 text-ember-400">
          <FileIcon />
        </span>
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-medium text-stone-200">{file.name}</p>
          <p className="font-mono text-xs text-stone-500">{formatBytes(file.size)}</p>
        </div>
        <button
          type="button"
          onClick={() => onFileChange(null)}
          className="rounded-lg p-2 text-stone-500 transition hover:bg-coal-800 hover:text-stone-200"
          aria-label="Retirer le fichier"
        >
          <CloseIcon />
        </button>
      </div>
    );
  }

  return (
    <button
      type="button"
      onClick={() => inputRef.current?.click()}
      onDragOver={(event) => {
        event.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(event) => {
        event.preventDefault();
        setDragging(false);
        accept(event.dataTransfer.files[0]);
      }}
      className={`group flex w-full flex-col items-center gap-2 rounded-xl border border-dashed px-6 py-10 transition-all duration-200 ${
        dragging
          ? "border-ember-500 bg-ember-500/5 shadow-ember"
          : "border-coal-700 bg-coal-900/50 hover:border-ember-600/60 hover:bg-coal-900"
      }`}
    >
      <span
        className={`flex h-11 w-11 items-center justify-center rounded-full border transition ${
          dragging
            ? "border-ember-500 text-ember-400"
            : "border-coal-700 text-stone-500 group-hover:text-ember-400"
        }`}
      >
        <UploadIcon />
      </span>
      <span className="text-sm text-stone-300">
        Glissez un document ici, ou <span className="text-ember-400 underline">parcourez</span>
      </span>
      <span className="font-mono text-xs text-stone-600">PDF · TXT · DOCX — max {maxMb} Mo</span>
      <input
        ref={inputRef}
        type="file"
        accept={ACCEPTED}
        className="hidden"
        onChange={(event) => {
          accept(event.target.files?.[0]);
          event.target.value = "";
        }}
      />
    </button>
  );
}
