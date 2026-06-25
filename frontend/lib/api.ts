/** Client typé de l'API AudioForge. */

export const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export interface Voice {
  id: string;
  name: string;
  language: string;
  quality: string;
}

export interface Health {
  status: string;
  engine: string;
  voices: number;
  version: string;
  max_text_chars: number;
  max_upload_mb: number;
}

export interface VoiceCatalogItem {
  id: string;
  language: string;
  quality: string;
  installed: boolean;
}

export type DownloadState = "downloading" | "done" | "error";

export interface VoiceDownloadStatus {
  voice_id: string;
  status: DownloadState;
  progress: number;
  error: string | null;
}

export interface GenerationResult {
  audio_url: string;
  filename: string;
  duration_seconds: number;
  characters: number;
  voice: string;
  speed: number;
  kind: "single" | "book";
  chapters: number;
}

export type JobState = "pending" | "processing" | "done" | "error" | "cancelled";

export interface JobStatus {
  job_id: string;
  status: JobState;
  progress: number;
  chunks_done: number;
  chunks_total: number;
  eta_seconds: number | null;
  current_text: string | null;
  error: string | null;
  result: GenerationResult | null;
}

export interface HistoryItem {
  id: string;
  created_at: string;
  title: string;
  filename: string;
  audio_url: string;
  voice: string;
  speed: number;
  characters: number;
  duration_seconds: number;
  source: string;
  kind: "single" | "book";
  chapters: number;
}

export function apiUrl(path: string): string {
  return `${API_BASE}${path}`;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(apiUrl(path), init);
  } catch {
    throw new Error("API injoignable. Le backend est-il démarré sur le port 8000 ?");
  }
  if (!response.ok) {
    let detail = `Erreur ${response.status}`;
    try {
      const body = (await response.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      /* corps non JSON */
    }
    throw new Error(detail);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export const fetchHealth = (): Promise<Health> => request("/api/health");
export const fetchVoices = (): Promise<Voice[]> => request("/api/voices");
export const fetchVoiceCatalog = (): Promise<VoiceCatalogItem[]> =>
  request("/api/voices/catalog");
export const fetchVoiceDownloadStatus = (voiceId: string): Promise<VoiceDownloadStatus> =>
  request(`/api/voices/download/${voiceId}`);
export const startVoiceDownload = (voiceId: string): Promise<VoiceDownloadStatus> =>
  request("/api/voices/download", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ voice_id: voiceId }),
  });

export const voicePreviewUrl = (voiceId: string, speed: number): string =>
  apiUrl(`/api/voices/${voiceId}/preview?speed=${speed.toFixed(2)}`);
export const fetchHistory = (): Promise<HistoryItem[]> => request("/api/history");
export const fetchStatus = (jobId: string): Promise<JobStatus> =>
  request(`/api/status/${jobId}`);
export const deleteHistoryItem = (id: string): Promise<void> =>
  request(`/api/history/${id}`, { method: "DELETE" });

export const startGeneration = (form: FormData): Promise<{ job_id: string }> =>
  request("/api/generate", { method: "POST", body: form });

export const cancelGeneration = (jobId: string): Promise<{ status: string }> =>
  request(`/api/jobs/${jobId}/cancel`, { method: "POST" });

export const jobPartialUrl = (jobId: string, cacheBust: number): string =>
  apiUrl(`/api/jobs/${jobId}/partial?t=${cacheBust}`);
