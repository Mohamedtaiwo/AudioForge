"""File de génération persistante : worker unique, reprise après redémarrage, annulation.

Source de vérité : la table `jobs` en base. Le texte source et les WAV par segment
vivent sous `storage/jobs/{id}/` et ne sont supprimés qu'après export final réussi —
ce qui permet de reprendre un job interrompu exactement là où il s'est arrêté.
"""

import queue
import shutil
import threading
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from app import db
from app.config import Settings
from app.core.audio import (
    build_zip,
    concatenate_wavs,
    export_audio,
    file_duration_seconds,
    write_mp3_metadata,
)
from app.core.chapters import split_into_chapters
from app.core.chunking import split_text
from app.core.normalize import normalize_text
from app.core.tts.base import TTSEngine, TTSError
from app.schemas import GenerationResult, JobStatusOut

# Lissage exponentiel du temps par segment (poids du nouvel échantillon).
_ETA_SMOOTHING = 0.3


class _Cancelled(Exception):
    """Annulation demandée pendant la synthèse (remonte pour arrêter proprement)."""


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


@dataclass
class JobRuntime:
    """État volatile d'un job : drapeau d'annulation et timing pour l'ETA.

    Reconstruit à chaque démarrage ; l'ETA se recalibre après une reprise.
    """

    cancel_requested: bool = False
    seconds_per_chunk: float = 0.0
    current_text: str | None = None


class JobManager:
    """Producteur/consommateur : `enqueue()` pousse, un thread worker consomme."""

    def __init__(self, settings: Settings, engine: TTSEngine) -> None:
        self._settings = settings
        self._engine = engine
        self._queue: queue.Queue[str] = queue.Queue()
        self._runtimes: dict[str, JobRuntime] = {}
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._worker: threading.Thread | None = None

    # ------------------------------------------------------------------ cycle de vie
    def start(self) -> None:
        """Démarre le worker et remet en file les jobs inachevés (reprise)."""
        for job_id in db.list_unfinished_job_ids(self._settings.db_path):
            with self._lock:
                self._runtimes[job_id] = JobRuntime()
            self._queue.put(job_id)
        self._worker = threading.Thread(
            target=self._run_worker, name="audioforge-worker", daemon=True
        )
        self._worker.start()

    def stop(self) -> None:
        self._stop.set()
        self._queue.put("")  # sentinelle pour débloquer le worker
        if self._worker is not None:
            self._worker.join(timeout=5)

    # ------------------------------------------------------------------ API publique
    def enqueue(
        self,
        *,
        text: str,
        voice: str,
        speed: float,
        title: str,
        source: str,
        split_by_chapter: bool = False,
        chapter_marker: str | None = None,
        book_title: str | None = None,
    ) -> str:
        """Crée un job persistant et le pousse dans la file. Retourne son identifiant.

        `split_by_chapter` produit un MP3 par chapitre + une archive ZIP.
        """
        job_id = uuid.uuid4().hex
        (self._settings.jobs_dir / job_id).mkdir(parents=True, exist_ok=True)
        self._text_path(job_id).write_text(text, encoding="utf-8")
        kind = "book" if split_by_chapter else "single"
        now = _now()
        db.create_job(
            self._settings.db_path,
            {
                "id": job_id,
                "status": "pending",
                "progress": 0,
                "total_chunks": 0,
                "completed_chunks": 0,
                "characters": len(text),
                "voice": voice,
                "speed": speed,
                "title": (book_title or title) if kind == "book" else title,
                "source": source,
                "output_format": self._settings.output_format,
                "error": None,
                "created_at": now,
                "updated_at": now,
                "kind": kind,
                "chapter_marker": (chapter_marker or "").strip() or None,
                "book_title": book_title or title,
            },
        )
        with self._lock:
            self._runtimes[job_id] = JobRuntime()
        self._queue.put(job_id)
        return job_id

    def cancel(self, job_id: str) -> bool:
        """Demande l'annulation d'un job. Retourne False s'il est inconnu ou déjà terminé."""
        job = db.get_job(self._settings.db_path, job_id)
        if job is None or job["status"] in db.TERMINAL_STATUSES:
            return False
        with self._lock:
            runtime = self._runtimes.setdefault(job_id, JobRuntime())
            runtime.cancel_requested = True
        # Si le job n'a pas encore démarré, le marquer annulé tout de suite.
        if job["status"] == "pending":
            db.update_job(self._settings.db_path, job_id, updated_at=_now(), status="cancelled")
            self._cleanup(job_id)
        return True

    def build_partial(self, job_id: str) -> Path | None:
        """Concatène les segments déjà synthétisés en un WAV (écoute progressive).

        N'inclut que les segments comptés terminés en base (jamais un fichier en
        cours d'écriture). Retourne None si aucun segment n'est encore prêt.
        """
        job = db.get_job(self._settings.db_path, job_id)
        if job is None:
            return None
        job_dir = self._settings.jobs_dir / job_id
        ready = [job_dir / f"{index:05d}.wav" for index in range(job["completed_chunks"])]
        ready = [path for path in ready if path.exists()]
        if not ready:
            return None
        combined = concatenate_wavs(ready, silence_ms=self._settings.inter_chunk_silence_ms)
        partial_path = self._settings.jobs_dir / f"{job_id}_partial.wav"
        export_audio(combined, partial_path)
        return partial_path

    def status(self, job_id: str) -> JobStatusOut | None:
        job = db.get_job(self._settings.db_path, job_id)
        if job is None:
            return None
        with self._lock:
            runtime = self._runtimes.get(job_id)

        eta_seconds: int | None = None
        current_text: str | None = None
        if job["status"] == "processing" and runtime and runtime.seconds_per_chunk > 0:
            remaining = max(0, job["total_chunks"] - job["completed_chunks"])
            eta_seconds = round(runtime.seconds_per_chunk * remaining)
            current_text = runtime.current_text

        result = None
        if job["status"] == "done":
            generation = db.get_generation(self._settings.db_path, job_id)
            if generation is not None:
                result = GenerationResult(
                    audio_url=f"/api/audio/{generation['filename']}",
                    filename=generation["filename"],
                    duration_seconds=generation["duration_seconds"],
                    characters=generation["characters"],
                    voice=generation["voice"],
                    speed=generation["speed"],
                    kind=generation["kind"],
                    chapters=generation["chapters"],
                )

        return JobStatusOut(
            job_id=job["id"],
            status=job["status"],
            progress=job["progress"],
            chunks_done=job["completed_chunks"],
            chunks_total=job["total_chunks"],
            eta_seconds=eta_seconds,
            current_text=current_text,
            error=job["error"],
            result=result,
        )

    # ------------------------------------------------------------------ worker
    def _run_worker(self) -> None:
        while not self._stop.is_set():
            job_id = self._queue.get()
            if self._stop.is_set() or not job_id:
                break
            try:
                self._process(job_id)
            except Exception as exc:  # garde-fou : un job ne doit jamais tuer le worker
                db.update_job(
                    self._settings.db_path,
                    job_id,
                    updated_at=_now(),
                    status="error",
                    progress=100,
                    error=f"Erreur inattendue : {exc}",
                )

    def _process(self, job_id: str) -> None:
        job = db.get_job(self._settings.db_path, job_id)
        if job is None:
            return
        with self._lock:
            runtime = self._runtimes.setdefault(job_id, JobRuntime())
        if runtime.cancel_requested:
            db.update_job(self._settings.db_path, job_id, updated_at=_now(), status="cancelled")
            self._cleanup(job_id)
            return

        text_path = self._text_path(job_id)
        if not text_path.exists():
            db.update_job(
                self._settings.db_path,
                job_id,
                updated_at=_now(),
                status="error",
                progress=100,
                error="Texte source introuvable (job corrompu).",
            )
            return

        try:
            raw_text = text_path.read_text(encoding="utf-8")
            if job["kind"] == "book":
                self._process_book(job_id, job, runtime, raw_text)
            else:
                self._process_single(job_id, job, runtime, raw_text)
        except _Cancelled:
            db.update_job(self._settings.db_path, job_id, updated_at=_now(), status="cancelled")
            self._cleanup(job_id)
        except Exception as exc:
            db.update_job(
                self._settings.db_path,
                job_id,
                updated_at=_now(),
                status="error",
                progress=100,
                error=str(exc),
            )
            self._cleanup(job_id)

    def _process_single(self, job_id: str, job: dict, runtime: JobRuntime, raw_text: str) -> None:
        normalized = normalize_text(raw_text, self._voice_language(job["voice"]))
        chunks = split_text(normalized, self._settings.chunk_char_limit)
        if not chunks:
            raise ValueError("Le texte est vide après nettoyage.")

        db.update_job(
            self._settings.db_path,
            job_id,
            updated_at=_now(),
            status="processing",
            total_chunks=len(chunks),
            progress=max(1, job["progress"]),
        )
        wavs = self._render_chunks(
            job_id,
            runtime,
            chunks,
            job["voice"],
            job["speed"],
            self._settings.jobs_dir / job_id,
            0,
            len(chunks),
        )
        combined = concatenate_wavs(wavs, silence_ms=self._settings.inter_chunk_silence_ms)
        db.update_job(self._settings.db_path, job_id, updated_at=_now(), progress=95)

        filename = f"{job_id}.{job['output_format']}"
        audio_path = self._settings.audio_dir / filename
        duration = export_audio(combined, audio_path, bitrate=self._settings.mp3_bitrate)
        if job["output_format"] == "mp3":
            write_mp3_metadata(audio_path, title=job["title"], date=_now()[:10])

        self._record_generation(job, filename, round(duration, 2), kind="single", chapters=0)
        db.update_job(
            self._settings.db_path, job_id, updated_at=_now(), status="done", progress=100
        )
        self._cleanup(job_id)

    def _process_book(self, job_id: str, job: dict, runtime: JobRuntime, raw_text: str) -> None:
        language = self._voice_language(job["voice"])
        plans: list[tuple[str, list[str]]] = []
        for index, chapter in enumerate(
            split_into_chapters(raw_text, job.get("chapter_marker")), start=1
        ):
            chunks = split_text(
                normalize_text(chapter.text, language), self._settings.chunk_char_limit
            )
            if chunks:
                plans.append((chapter.title or f"Chapitre {index}", chunks))
        if not plans:
            raise ValueError("Le document est vide après nettoyage.")

        total_chunks = sum(len(chunks) for _, chunks in plans)
        db.update_job(
            self._settings.db_path,
            job_id,
            updated_at=_now(),
            status="processing",
            total_chunks=total_chunks,
            progress=max(1, job["progress"]),
        )

        extension = job["output_format"]
        album = job.get("book_title") or job["title"]
        job_dir = self._settings.jobs_dir / job_id
        completed = 0
        chapters_done: list[tuple[str, Path, float]] = []  # (titre, chemin mp3, durée)

        for index, (title, chunks) in enumerate(plans, start=1):
            runtime.current_text = title
            chapter_path = self._settings.audio_dir / f"{job_id}-{index:02d}.{extension}"
            if chapter_path.exists():  # reprise : chapitre déjà rendu
                completed += len(chunks)
                db.update_job(
                    self._settings.db_path,
                    job_id,
                    updated_at=_now(),
                    completed_chunks=completed,
                    progress=max(1, int(completed / total_chunks * 90)),
                )
                chapters_done.append((title, chapter_path, file_duration_seconds(chapter_path)))
                continue

            wavs = self._render_chunks(
                job_id,
                runtime,
                chunks,
                job["voice"],
                job["speed"],
                job_dir / f"{index:02d}",
                completed,
                total_chunks,
            )
            combined = concatenate_wavs(wavs, silence_ms=self._settings.inter_chunk_silence_ms)
            duration = export_audio(combined, chapter_path, bitrate=self._settings.mp3_bitrate)
            if extension == "mp3":
                write_mp3_metadata(
                    chapter_path, title=title, album=album, track=index, date=_now()[:10]
                )
            completed += len(chunks)
            chapters_done.append((title, chapter_path, duration))

        db.update_job(self._settings.db_path, job_id, updated_at=_now(), progress=95)
        zip_name = f"{job_id}.zip"
        archive = [
            (path, f"{index:02d} - {title}.{extension}")
            for index, (title, path, _) in enumerate(chapters_done, start=1)
        ]
        build_zip(self._settings.audio_dir / zip_name, archive)

        total_duration = round(sum(duration for _, _, duration in chapters_done), 2)
        self._record_generation(
            job, zip_name, total_duration, kind="book", chapters=len(chapters_done)
        )
        db.update_job(
            self._settings.db_path, job_id, updated_at=_now(), status="done", progress=100
        )
        self._cleanup(job_id)  # supprime aussi les MP3 de chapitre (le ZIP suffit)

    def _render_chunks(
        self,
        job_id: str,
        runtime: JobRuntime,
        chunks: list[str],
        voice: str,
        speed: float,
        work_dir: Path,
        completed_before: int,
        total_chunks: int,
    ) -> list[Path]:
        """Synthétise une liste de segments en WAV (reprise + annulation gérées)."""
        work_dir.mkdir(parents=True, exist_ok=True)
        wav_paths: list[Path] = []
        for index, chunk in enumerate(chunks):
            if runtime.cancel_requested:
                raise _Cancelled
            wav_path = work_dir / f"{index:05d}.wav"
            if not wav_path.exists():  # reprise : ne resynthétise pas un segment déjà fait
                started = time.monotonic()
                self._engine.synthesize_to_wav(chunk, voice, speed, wav_path)
                self._record_chunk_time(runtime, time.monotonic() - started)
            wav_paths.append(wav_path)

            completed = completed_before + index + 1
            runtime.current_text = chunk[:140]
            db.update_job(
                self._settings.db_path,
                job_id,
                updated_at=_now(),
                completed_chunks=completed,
                progress=max(1, int(completed / total_chunks * 90)),
            )
        return wav_paths

    def _record_generation(
        self, job: dict, filename: str, duration: float, *, kind: str, chapters: int
    ) -> None:
        db.add_generation(
            self._settings.db_path,
            {
                "id": job["id"],
                "created_at": _now(),
                "title": job["title"],
                "filename": filename,
                "voice": job["voice"],
                "speed": job["speed"],
                "characters": job["characters"],
                "duration_seconds": duration,
                "source": job["source"],
                "kind": kind,
                "chapters": chapters,
            },
        )

    # ------------------------------------------------------------------ utilitaires
    @staticmethod
    def _record_chunk_time(runtime: JobRuntime, elapsed: float) -> None:
        if runtime.seconds_per_chunk == 0.0:
            runtime.seconds_per_chunk = elapsed
        else:
            runtime.seconds_per_chunk = (
                1 - _ETA_SMOOTHING
            ) * runtime.seconds_per_chunk + _ETA_SMOOTHING * elapsed

    def _voice_language(self, voice_id: str) -> str:
        """Langue de la voix (« fr_FR ») pour piloter la normalisation. Vide si inconnue."""
        try:
            return self._engine.get_voice(voice_id).language
        except TTSError:
            return ""

    def _text_path(self, job_id: str) -> Path:
        return self._settings.jobs_dir / f"{job_id}.txt"

    def _cleanup(self, job_id: str) -> None:
        """Supprime le travail intermédiaire (texte, WAV, aperçu, MP3 de chapitre).

        Le ZIP final (`{job_id}.zip`) n'est PAS touché — seuls les MP3 de chapitre
        intermédiaires (`{job_id}-NN.*`) sont retirés, le ZIP les contient déjà.
        """
        shutil.rmtree(self._settings.jobs_dir / job_id, ignore_errors=True)
        self._text_path(job_id).unlink(missing_ok=True)
        (self._settings.jobs_dir / f"{job_id}_partial.wav").unlink(missing_ok=True)
        for chapter_file in self._settings.audio_dir.glob(f"{job_id}-*"):
            chapter_file.unlink(missing_ok=True)
