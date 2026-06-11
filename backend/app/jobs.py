"""Gestion des tâches de génération : suivi en mémoire + pipeline texte -> audio."""

import shutil
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from threading import RLock

from app import db
from app.config import Settings
from app.core.audio import concatenate_wavs, export_audio
from app.core.chunking import split_text
from app.core.tts.base import TTSEngine
from app.schemas import GenerationResult, JobStatusValue


@dataclass
class Job:
    """État d'une génération en cours ou terminée."""

    id: str
    text: str
    voice: str
    speed: float
    title: str
    source: str
    status: JobStatusValue = "pending"
    progress: int = 0
    error: str | None = None
    result: GenerationResult | None = None


@dataclass
class JobStore:
    """Registre thread-safe des jobs (en mémoire : l'app est mono-instance et locale)."""

    _jobs: dict[str, Job] = field(default_factory=dict)
    _lock: RLock = field(default_factory=RLock)

    def create(self, *, text: str, voice: str, speed: float, title: str, source: str) -> Job:
        job = Job(
            id=uuid.uuid4().hex,
            text=text,
            voice=voice,
            speed=speed,
            title=title,
            source=source,
        )
        with self._lock:
            self._jobs[job.id] = job
        return job

    def get(self, job_id: str) -> Job | None:
        with self._lock:
            return self._jobs.get(job_id)

    def update(self, job_id: str, **fields: object) -> None:
        with self._lock:
            job = self._jobs[job_id]
            for key, value in fields.items():
                setattr(job, key, value)


def run_generation(job_id: str, *, store: JobStore, engine: TTSEngine, settings: Settings) -> None:
    """Pipeline complet : découpage -> synthèse par segment -> concaténation -> export.

    Conçu pour tourner en tâche de fond (FastAPI `BackgroundTasks`). Met à jour
    la progression du job au fil des segments et enregistre l'historique en fin.
    """
    job = store.get(job_id)
    if job is None:  # pragma: no cover - garde-fou
        return

    temp_dir = settings.audio_dir / f".tmp-{job_id}"
    store.update(job_id, status="processing", progress=1)
    try:
        chunks = split_text(job.text, settings.chunk_char_limit)
        if not chunks:
            raise ValueError("Le texte est vide après nettoyage.")

        temp_dir.mkdir(parents=True, exist_ok=True)
        wav_paths = []
        for index, chunk in enumerate(chunks):
            wav_path = temp_dir / f"{index:05d}.wav"
            engine.synthesize_to_wav(chunk, job.voice, job.speed, wav_path)
            wav_paths.append(wav_path)
            store.update(job_id, progress=max(1, int((index + 1) / len(chunks) * 90)))

        combined = concatenate_wavs(wav_paths, silence_ms=settings.inter_chunk_silence_ms)
        store.update(job_id, progress=95)

        filename = f"{job_id}.{settings.output_format}"
        duration = export_audio(
            combined, settings.audio_dir / filename, bitrate=settings.mp3_bitrate
        )

        result = GenerationResult(
            audio_url=f"/api/audio/{filename}",
            filename=filename,
            duration_seconds=round(duration, 2),
            characters=len(job.text),
            voice=job.voice,
            speed=job.speed,
        )
        db.add_generation(
            settings.db_path,
            {
                "id": job.id,
                "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
                "title": job.title,
                "filename": filename,
                "voice": job.voice,
                "speed": job.speed,
                "characters": len(job.text),
                "duration_seconds": result.duration_seconds,
                "source": job.source,
            },
        )
        store.update(job_id, status="done", progress=100, result=result)
    except Exception as exc:
        store.update(job_id, status="error", progress=100, error=str(exc))
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
