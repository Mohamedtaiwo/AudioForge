"""Endpoints de l'API : génération, suivi, fichiers audio, voix, historique."""

import re
from typing import Annotated

from fastapi import (
    APIRouter,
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
from app.core.normalize import language_code
from app.core.tts.base import TTSEngine, VoiceNotFoundError
from app.core.voices import SUGGESTED_VOICES, VoiceDownloader, is_installed
from app.jobs import JobManager
from app.schemas import (
    HealthOut,
    HistoryItem,
    JobCreated,
    JobStatusOut,
    VoiceCatalogItem,
    VoiceDownloadRequest,
    VoiceDownloadStatus,
    VoiceOut,
)

router = APIRouter(prefix="/api")

SPEED_MIN, SPEED_MAX = 0.5, 2.0
_SAFE_FILENAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
_MEDIA_TYPES = {".mp3": "audio/mpeg", ".wav": "audio/wav", ".zip": "application/zip"}

# Phrase d'aperçu par langue (langue de la voix ; repli français).
_PREVIEW_SAMPLES = {
    "fr": "Bonjour, ceci est un aperçu de cette voix de synthèse.",
    "en": "Hello, this is a preview of this synthetic voice.",
}
_PREVIEW_FALLBACK = "AudioForge."


def _settings(request: Request) -> Settings:
    return request.app.state.settings


def _engine(request: Request) -> TTSEngine:
    return request.app.state.engine


def _jobs(request: Request) -> JobManager:
    return request.app.state.jobs


def _voices(request: Request) -> VoiceDownloader:
    return request.app.state.voices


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


@router.get("/voices/catalog", response_model=list[VoiceCatalogItem])
def voices_catalog(request: Request) -> list[VoiceCatalogItem]:
    voices_dir = _settings(request).voices_dir
    return [
        VoiceCatalogItem(
            id=item["id"],
            language=item["language"],
            quality=item["quality"],
            installed=is_installed(item["id"], voices_dir),
        )
        for item in SUGGESTED_VOICES
    ]


@router.get("/voices/{voice_id}/preview")
def voice_preview(voice_id: str, request: Request, speed: float = 1.0) -> FileResponse:
    """Synthétise (et met en cache) un court échantillon de la voix, en WAV."""
    engine = _engine(request)
    settings = _settings(request)
    try:
        voice = engine.get_voice(voice_id)
    except VoiceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    speed = min(max(speed, SPEED_MIN), SPEED_MAX)
    if not _SAFE_FILENAME.fullmatch(voice_id):
        raise HTTPException(status_code=400, detail="Identifiant de voix invalide.")
    sample_path = settings.previews_dir / f"{voice_id}_{speed:.2f}.wav"
    if not sample_path.exists():
        text = _PREVIEW_SAMPLES.get(language_code(voice.language), _PREVIEW_FALLBACK)
        engine.synthesize_to_wav(text, voice_id, speed, sample_path)
    return FileResponse(sample_path, media_type="audio/wav")


@router.post("/voices/download", status_code=202, response_model=VoiceDownloadStatus)
def download_voice_endpoint(payload: VoiceDownloadRequest, request: Request) -> VoiceDownloadStatus:
    known = {item["id"] for item in SUGGESTED_VOICES}
    if payload.voice_id not in known:
        raise HTTPException(status_code=400, detail="Voix absente du catalogue.")
    if not _voices(request).start(payload.voice_id):
        raise HTTPException(status_code=409, detail="Téléchargement déjà en cours.")
    return VoiceDownloadStatus(voice_id=payload.voice_id, status="downloading", progress=0)


@router.get("/voices/download/{voice_id}", response_model=VoiceDownloadStatus)
def download_voice_status(voice_id: str, request: Request) -> VoiceDownloadStatus:
    state = _voices(request).status(voice_id)
    if state is None:
        raise HTTPException(status_code=404, detail="Aucun téléchargement pour cette voix.")
    return VoiceDownloadStatus(
        voice_id=voice_id, status=state.status, progress=state.progress, error=state.error
    )


@router.post("/generate", response_model=JobCreated, status_code=202)
async def generate(
    request: Request,
    voice: Annotated[str, Form()],
    text: Annotated[str | None, Form()] = None,
    file: Annotated[UploadFile | None, File()] = None,
    speed: Annotated[float, Form()] = 1.0,
    split_by_chapter: Annotated[bool, Form()] = False,
    chapter_marker: Annotated[str | None, Form()] = None,
    book_title: Annotated[str | None, Form()] = None,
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

    job_id = _jobs(request).enqueue(
        text=content,
        voice=voice,
        speed=speed,
        title=title,
        source=source,
        split_by_chapter=split_by_chapter,
        chapter_marker=chapter_marker,
        book_title=book_title,
    )
    return JobCreated(job_id=job_id, status_url=f"/api/status/{job_id}")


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
    status = _jobs(request).status(job_id)
    if status is None:
        raise HTTPException(status_code=404, detail="Tâche inconnue.")
    return status


@router.post("/jobs/{job_id}/cancel", status_code=202)
def cancel_job(job_id: str, request: Request) -> dict[str, str]:
    if not _jobs(request).cancel(job_id):
        raise HTTPException(status_code=409, detail="Tâche inconnue ou déjà terminée.")
    return {"status": "cancelling"}


@router.get("/jobs/{job_id}/partial")
def job_partial(job_id: str, request: Request) -> FileResponse:
    """Écoute progressive : concaténation des segments déjà synthétisés (WAV)."""
    partial = _jobs(request).build_partial(job_id)
    if partial is None:
        raise HTTPException(status_code=404, detail="Aucun segment encore disponible.")
    return FileResponse(partial, media_type="audio/wav")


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
