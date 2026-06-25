"""Schémas Pydantic exposés par l'API."""

from typing import Literal

from pydantic import BaseModel

JobStatusValue = Literal["pending", "processing", "done", "error", "cancelled"]


class VoiceOut(BaseModel):
    id: str
    name: str
    language: str
    quality: str = ""


class VoiceCatalogItem(BaseModel):
    id: str
    language: str
    quality: str
    installed: bool


class VoiceDownloadRequest(BaseModel):
    voice_id: str


class VoiceDownloadStatus(BaseModel):
    voice_id: str
    status: str  # downloading | done | error
    progress: int
    error: str | None = None


class JobCreated(BaseModel):
    job_id: str
    status_url: str


class GenerationResult(BaseModel):
    audio_url: str
    filename: str
    duration_seconds: float
    characters: int
    voice: str
    speed: float
    kind: str = "single"  # "single" ou "book"
    chapters: int = 0


class JobStatusOut(BaseModel):
    job_id: str
    status: JobStatusValue
    progress: int
    chunks_done: int = 0
    chunks_total: int = 0
    eta_seconds: int | None = None
    current_text: str | None = None
    error: str | None = None
    result: GenerationResult | None = None


class HistoryItem(BaseModel):
    id: str
    created_at: str
    title: str
    filename: str
    audio_url: str
    voice: str
    speed: float
    characters: int
    duration_seconds: float
    source: str
    kind: str = "single"
    chapters: int = 0


class HealthOut(BaseModel):
    status: str
    engine: str
    voices: int
    version: str
    max_text_chars: int
    max_upload_mb: int
