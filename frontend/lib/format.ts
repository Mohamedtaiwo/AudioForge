/** Petits utilitaires d'affichage (durées, dates, tailles). */

export function formatDuration(totalSeconds: number): string {
  const seconds = Math.max(0, Math.round(totalSeconds));
  const minutes = Math.floor(seconds / 60);
  return `${minutes}:${String(seconds % 60).padStart(2, "0")}`;
}

export function formatEta(seconds: number): string {
  const total = Math.max(0, Math.round(seconds));
  if (total < 60) return `~${total} s`;
  const minutes = Math.round(total / 60);
  if (minutes < 60) return `~${minutes} min`;
  const hours = Math.floor(minutes / 60);
  return `~${hours} h ${String(minutes % 60).padStart(2, "0")}`;
}

export function formatDate(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return new Intl.DateTimeFormat("fr-FR", { dateStyle: "medium", timeStyle: "short" }).format(
    date,
  );
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} o`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} Ko`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} Mo`;
}

export function formatNumber(value: number): string {
  return new Intl.NumberFormat("fr-FR").format(value);
}

const LANGUAGE_NAMES = new Intl.DisplayNames(["fr"], { type: "language" });

export function languageLabel(code: string): string {
  if (!code) return "Autre";
  const base = code.split(/[_-]/)[0] ?? code;
  try {
    const label = LANGUAGE_NAMES.of(base) ?? code;
    return label.charAt(0).toUpperCase() + label.slice(1);
  } catch {
    return code;
  }
}
