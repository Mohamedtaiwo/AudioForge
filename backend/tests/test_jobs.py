"""Tests du worker de génération : reprise, reprise au démarrage, annulation.

Travaillent directement sur `JobManager` avec le moteur factice (déterministe,
sans modèles ni ffmpeg).
"""

import time
from datetime import UTC, datetime
from pathlib import Path

from app import db
from app.config import Settings
from app.core.chunking import split_text
from app.core.tts.fake import FakeEngine
from app.jobs import JobManager

MULTI_CHUNK_TEXT = "Phrase de test numero. " * 60


class CountingEngine(FakeEngine):
    """Compte les appels de synthèse pour vérifier que la reprise saute les segments faits."""

    def __init__(self) -> None:
        super().__init__()
        self.calls = 0

    def synthesize_to_wav(self, text: str, voice_id: str, speed: float, output_path: Path) -> None:
        self.calls += 1
        super().synthesize_to_wav(text, voice_id, speed, output_path)


class SlowEngine(FakeEngine):
    """Ralentit chaque segment pour laisser le temps d'annuler en cours de route."""

    def synthesize_to_wav(self, text: str, voice_id: str, speed: float, output_path: Path) -> None:
        time.sleep(0.03)
        super().synthesize_to_wav(text, voice_id, speed, output_path)


def _wait_terminal(settings: Settings, job_id: str, timeout: float = 15.0) -> dict:
    deadline = time.monotonic() + timeout
    job: dict | None = None
    while time.monotonic() < deadline:
        job = db.get_job(settings.db_path, job_id)
        if job and job["status"] in db.TERMINAL_STATUSES:
            return job
        time.sleep(0.02)
    raise AssertionError(f"Job {job_id} non terminé à temps : {job}")


def _seed_processing_job(settings: Settings, job_id: str, text: str) -> None:
    """Simule un job laissé « processing » par une exécution précédente."""
    settings.ensure_dirs()
    (settings.jobs_dir / job_id).mkdir(parents=True, exist_ok=True)
    (settings.jobs_dir / f"{job_id}.txt").write_text(text, encoding="utf-8")
    now = datetime.now(UTC).isoformat(timespec="seconds")
    db.create_job(
        settings.db_path,
        {
            "id": job_id,
            "status": "processing",
            "progress": 10,
            "total_chunks": 0,
            "completed_chunks": 0,
            "characters": len(text),
            "voice": "fake-fr",
            "speed": 1.0,
            "title": "Reprise",
            "source": "texte",
            "output_format": settings.output_format,
            "error": None,
            "created_at": now,
            "updated_at": now,
            "kind": "single",
            "chapter_marker": None,
            "book_title": "Reprise",
        },
    )


def test_full_generation(settings: Settings) -> None:
    manager = JobManager(settings, FakeEngine())
    manager.start()
    try:
        job_id = manager.enqueue(
            text=MULTI_CHUNK_TEXT, voice="fake-fr", speed=1.0, title="t", source="texte"
        )
        job = _wait_terminal(settings, job_id)
    finally:
        manager.stop()
    assert job["status"] == "done"
    assert (settings.audio_dir / f"{job_id}.wav").exists()
    # Le travail intermédiaire est nettoyé après succès.
    assert not (settings.jobs_dir / job_id).exists()
    assert not (settings.jobs_dir / f"{job_id}.txt").exists()


def test_resume_skips_already_synthesized_chunks(settings: Settings) -> None:
    job_id = "resumejob"
    chunks = split_text(MULTI_CHUNK_TEXT, settings.chunk_char_limit)
    assert len(chunks) >= 4
    _seed_processing_job(settings, job_id, MULTI_CHUNK_TEXT)

    # Pré-synthétiser les 3 premiers segments (comme avant un crash).
    pre = FakeEngine()
    for index in range(3):
        pre.synthesize_to_wav(
            chunks[index], "fake-fr", 1.0, settings.jobs_dir / job_id / f"{index:05d}.wav"
        )

    counting = CountingEngine()
    manager = JobManager(settings, counting)
    manager.start()  # reprend le job laissé « processing »
    try:
        job = _wait_terminal(settings, job_id)
    finally:
        manager.stop()

    assert job["status"] == "done"
    # Seuls les segments manquants sont resynthétisés.
    assert counting.calls == len(chunks) - 3
    assert (settings.audio_dir / f"{job_id}.wav").exists()


def test_recovery_requeues_unfinished_jobs_on_start(settings: Settings) -> None:
    job_id = "orphan"
    _seed_processing_job(settings, job_id, "Bonjour le monde. Une phrase de plus.")
    # Aucun WAV pré-existant : tout doit être (re)fait au démarrage.
    manager = JobManager(settings, FakeEngine())
    manager.start()
    try:
        job = _wait_terminal(settings, job_id)
    finally:
        manager.stop()
    assert job["status"] == "done"


def test_cancel_pending_job_is_deterministic(settings: Settings) -> None:
    manager = JobManager(settings, FakeEngine())  # worker NON démarré : le job reste « pending »
    job_id = manager.enqueue(
        text="Bonjour le monde.", voice="fake-fr", speed=1.0, title="t", source="texte"
    )
    assert manager.cancel(job_id) is True
    status = manager.status(job_id)
    assert status is not None
    assert status.status == "cancelled"
    assert manager.cancel(job_id) is False  # déjà terminé


def test_cancel_during_processing(settings: Settings) -> None:
    manager = JobManager(settings, SlowEngine())
    manager.start()
    try:
        job_id = manager.enqueue(
            text="Phrase. " * 200, voice="fake-fr", speed=1.0, title="t", source="texte"
        )
        # Attendre que le job démarre réellement avant d'annuler.
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            current = db.get_job(settings.db_path, job_id)
            if current and current["status"] == "processing":
                break
            time.sleep(0.01)
        assert manager.cancel(job_id) is True
        job = _wait_terminal(settings, job_id)
    finally:
        manager.stop()
    assert job["status"] == "cancelled"


def test_status_unknown_job_returns_none(settings: Settings) -> None:
    manager = JobManager(settings, FakeEngine())
    assert manager.status("nope") is None


def test_build_partial_concatenates_ready_segments(settings: Settings) -> None:
    job_id = "partialjob"
    _seed_processing_job(settings, job_id, MULTI_CHUNK_TEXT)
    chunks = split_text(MULTI_CHUNK_TEXT, settings.chunk_char_limit)
    engine = FakeEngine()
    for index in range(2):
        engine.synthesize_to_wav(
            chunks[index], "fake-fr", 1.0, settings.jobs_dir / job_id / f"{index:05d}.wav"
        )
    # Deux segments comptés terminés en base.
    db.update_job(
        settings.db_path, job_id, updated_at="2026-06-24T00:00:00+00:00", completed_chunks=2
    )

    manager = JobManager(settings, engine)
    partial = manager.build_partial(job_id)
    assert partial is not None and partial.exists()


def test_build_partial_none_when_no_segments(settings: Settings) -> None:
    job_id = "emptyjob"
    _seed_processing_job(settings, job_id, MULTI_CHUNK_TEXT)
    manager = JobManager(settings, FakeEngine())
    assert manager.build_partial(job_id) is None
    assert manager.build_partial("inconnu") is None


BOOK_TEXT = (
    "Chapitre 1 : Le commencement\n"
    + ("Une phrase du premier chapitre. " * 8)
    + "\n\nChapitre 2 : La suite\n"
    + ("Une phrase du second chapitre. " * 8)
    + "\n\nChapitre 3 : La fin\n"
    + ("Une phrase du dernier chapitre. " * 8)
)


def test_book_generation_produces_zip(settings: Settings) -> None:
    import zipfile

    manager = JobManager(settings, FakeEngine())
    manager.start()
    try:
        job_id = manager.enqueue(
            text=BOOK_TEXT,
            voice="fake-fr",
            speed=1.0,
            title="Mon Livre",
            source="texte",
            split_by_chapter=True,
            book_title="Mon Livre",
        )
        job = _wait_terminal(settings, job_id)
    finally:
        manager.stop()

    assert job["status"] == "done"
    status = manager.status(job_id)
    assert status is not None and status.result is not None
    assert status.result.kind == "book"
    assert status.result.chapters == 3
    assert status.result.filename == f"{job_id}.zip"

    zip_path = settings.audio_dir / f"{job_id}.zip"
    assert zip_path.exists()
    with zipfile.ZipFile(zip_path) as archive:
        names = archive.namelist()
    assert len(names) == 3
    assert any(name.startswith("01 - Chapitre 1") for name in names)
    # Les MP3/WAV de chapitre intermédiaires ont été nettoyés (le ZIP suffit).
    assert not list(settings.audio_dir.glob(f"{job_id}-*"))
