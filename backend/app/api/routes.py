"""Endpoints de l'API : génération, suivi, fichiers audio, voix, historique."""

import re
from typing import Annotated

from fastapi import (
    APIRouter,
    BackgroundTasks,
    File,
    Form,
    HTTPException,
    Request,
    UploadFile,
)
from fastapi.responses import FileResponse

from app import __version__, db
from app.config import Settings
from app.core.extraction import SUPPORTED_EXTENSIONS, ExtractionError, extract_text
from app.core.tts.base import TTSEngine
from app.jobs import JobStore, run_generation
from app.schemas import HealthOut, HistoryItem, JobCreated, JobStatusOut, VoiceOut

router = APIRouter(prefix="/api")

SPEED_MIN, SPEED_MAX = 0.5, 2.0
_SAFE_FILENAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
_MEDIA_TYPES = {".mp3": "audio/mpeg", ".wav": "audio/wav"}


def _settings(request: Request) -> Settings:
    return request.app.state.settings


def _engine(request: Request) -> TTSEngine:
    return request.app.state.engine


def _jobs(request: Request) -> JobStore:
    return request.app.state.jobs


@router.get("/health", response_model=HealthOut)
def health(request: Request) -> HealthOut:
    engine = _engine(request)
    settings = _settings(request)
    return HealthOut(
        status="ok",
        engine=engine.name,
        voices=len(engine.list_voices()),
        version=__version__,
        max_text_chars=settings.max_text_chars,
        max_upload_mb=settings.max_upload_mb,
    )


@router.get("/voices", response_model=list[VoiceOut])
def list_voices(request: Request) -> list[VoiceOut]:
    return [
        VoiceOut(id=voice.id, name=voice.name, language=voice.language, quality=voice.quality)
        for voice in _engine(request).list_voices()
    ]


@router.post("/generate", response_model=JobCreated, status_code=202)
async def generate(
    request: Request,
    background_tasks: BackgroundTasks,
    voice: Annotated[str, Form()],
    text: Annotated[str | None, Form()] = None,
    file: Annotated[UploadFile | None, File()] = None,
    speed: Annotated[float, Form()] = 1.0,
) -> JobCreated:
    """Crée une tâche de génération depuis un texte collé OU un fichier uploadé."""
    settings = _settings(request)
    engine = _engine(request)

    if not SPEED_MIN <= speed <= SPEED_MAX:
        raise HTTPException(
            status_code=400,
            detail=f"La vitesse doit être comprise entre {SPEED_MIN} et {SPEED_MAX}.",
        )

    known_voices = {v.id for v in engine.list_voices()}
    if voice not in known_voices:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Voix inconnue : « {voice} ». "
                "Téléchargez des voix : python backend/scripts/download_voices.py"
            ),
        )

    pasted_text = (text or "").strip()
    if pasted_text and file is not None:
        raise HTTPException(
            status_code=400, detail="Fournissez du texte OU un fichier, pas les deux."
        )

    if file is not None:
        content, title, source = await _read_upload(file, settings)
    elif pasted_text:
        content = pasted_text
        title = " ".join(pasted_text.split())[:60]
        source = "texte"
    else:
        raise HTTPException(status_code=400, detail="Fournissez du texte ou un fichier.")

    if not content:
        raise HTTPException(
            status_code=400, detail="Le document ne contient aucun texte exploitable."
        )
    if len(content) > settings.max_text_chars:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Texte trop long : {len(content):,} caractères "
                f"(maximum : {settings.max_text_chars:,})."
            ),
        )

    store = _jobs(request)
    job = store.create(text=content, voice=voice, speed=speed, title=title, source=source)
    background_tasks.add_task(run_generation, job.id, store=store, engine=engine, settings=settings)
    return JobCreated(job_id=job.id, status_url=f"/api/status/{job.id}")


async def _read_upload(file: UploadFile, settings: Settings) -> tuple[str, str, str]:
    """Valide et extrait le texte d'un fichier uploadé. Retourne (texte, titre, source)."""
    filename = file.filename or "fichier"
    extension = ("." + filename.rsplit(".", 1)[-1]).lower() if "." in filename else ""
    if extension not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(SUPPORTED_EXTENSIONS)
        raise HTTPException(
            status_code=400,
            detail=f"Format non supporté : « {extension or filename} ». Acceptés : {supported}",
        )

    data = await file.read()
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=400,
            detail=f"Fichier trop volumineux (maximum : {settings.max_upload_mb} Mo).",
        )

    try:
        content = extract_text(data, filename)
    except ExtractionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return content, filename, filename


@router.get("/status/{job_id}", response_model=JobStatusOut)
def job_status(job_id: str, request: Request) -> JobStatusOut:
    job = _jobs(request).get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Tâche inconnue.")
    return JobStatusOut(
        job_id=job.id,
        status=job.status,
        progress=job.progress,
        error=job.error,
        result=job.result,
    )


@router.get("/audio/{filename}")
def get_audio(filename: str, request: Request, download: bool = False) -> FileResponse:
    if not _SAFE_FILENAME.fullmatch(filename):
        raise HTTPException(status_code=400, detail="Nom de fichier invalide.")
    path = _settings(request).audio_dir / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Fichier audio introuvable.")
    media_type = _MEDIA_TYPES.get(path.suffix.lower(), "application/octet-stream")
    return FileResponse(path, media_type=media_type, filename=filename if download else None)


@router.get("/history", response_model=list[HistoryItem])
def history(request: Request, limit: int = 50) -> list[HistoryItem]:
    settings = _settings(request)
    items = []
    for row in db.list_generations(settings.db_path, limit=min(max(limit, 1), 200)):
        items.append(HistoryItem(audio_url=f"/api/audio/{row['filename']}", **row))
    return items


@router.delete("/history/{generation_id}", status_code=204)
def delete_history_item(generation_id: str, request: Request) -> None:
    settings = _settings(request)
    row = db.get_generation(settings.db_path, generation_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Génération inconnue.")
    db.delete_generation(settings.db_path, generation_id)
    audio_path = settings.audio_dir / row["filename"]
    if _SAFE_FILENAME.fullmatch(row["filename"]) and audio_path.is_file():
        audio_path.unlink(missing_ok=True)
