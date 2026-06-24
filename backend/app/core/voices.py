"""Catalogue et téléchargement des voix Piper (Hugging Face, sans clé).

Module partagé par le script CLI (`scripts/download_voices.py`) et l'API
(`/api/voices/...`). Le téléchargement de fond expose une progression.
"""

import threading
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

BASE_URL = "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0"

# Catalogue suggéré (id, langue, qualité) — extrait de https://rhasspy.github.io/piper-samples/
SUGGESTED_VOICES: list[dict[str, str]] = [
    {"id": "fr_FR-siwis-medium", "language": "fr_FR", "quality": "medium"},
    {"id": "fr_FR-upmc-medium", "language": "fr_FR", "quality": "medium"},
    {"id": "fr_FR-tom-medium", "language": "fr_FR", "quality": "medium"},
    {"id": "en_US-lessac-medium", "language": "en_US", "quality": "medium"},
    {"id": "en_US-amy-medium", "language": "en_US", "quality": "medium"},
    {"id": "en_GB-alba-medium", "language": "en_GB", "quality": "medium"},
    {"id": "de_DE-thorsten-medium", "language": "de_DE", "quality": "medium"},
    {"id": "es_ES-davefx-medium", "language": "es_ES", "quality": "medium"},
    {"id": "it_IT-riccardo-x_low", "language": "it_IT", "quality": "x_low"},
    {"id": "pt_BR-faber-medium", "language": "pt_BR", "quality": "medium"},
]

DEFAULT_VOICES = ["fr_FR-siwis-medium", "en_US-lessac-medium"]

ProgressCallback = Callable[[int], None]


class VoiceDownloadError(RuntimeError):
    """Échec du téléchargement d'une voix (réseau, identifiant invalide…)."""


def voice_repo_path(voice_id: str) -> str:
    """Chemin Hugging Face d'une voix, ex. fr/fr_FR/siwis/medium/<id>."""
    try:
        locale, rest = voice_id.split("-", 1)
        name, quality = rest.rsplit("-", 1)
        language = locale.split("_")[0]
    except ValueError as exc:
        raise VoiceDownloadError(
            f"Identifiant de voix invalide : « {voice_id} » "
            "(attendu : <locale>-<nom>-<qualité>, ex. fr_FR-siwis-medium)"
        ) from exc
    return f"{language}/{locale}/{name}/{quality}/{voice_id}"


def is_installed(voice_id: str, voices_dir: Path) -> bool:
    onnx = voices_dir / f"{voice_id}.onnx"
    return onnx.exists() and (voices_dir / f"{voice_id}.onnx.json").exists()


def download_voice(
    voice_id: str, dest_dir: Path, on_progress: ProgressCallback | None = None
) -> None:
    """Télécharge le modèle (.onnx) et sa config (.onnx.json) dans `dest_dir`.

    `on_progress` reçoit un pourcentage global (0-100). Idempotent : les fichiers
    déjà présents ne sont pas retéléchargés.
    """
    dest_dir.mkdir(parents=True, exist_ok=True)
    repo_path = voice_repo_path(voice_id)
    suffixes = (".onnx", ".onnx.json")
    # Le .onnx pèse l'essentiel ; on pondère la progression en sa faveur.
    weights = {".onnx": 95, ".onnx.json": 5}
    completed = 0
    for suffix in suffixes:
        url = f"{BASE_URL}/{repo_path}{suffix}?download=true"
        destination = dest_dir / f"{voice_id}{suffix}"
        weight = weights[suffix]

        def report(
            blocks: int, block_size: int, total: int, base: int = completed, w: int = weight
        ) -> None:
            if total > 0 and on_progress is not None:
                local = min(1.0, blocks * block_size / total)
                on_progress(min(100, int(base + local * w)))

        _download_file(url, destination, report if on_progress else None)
        completed += weight
    if on_progress is not None:
        on_progress(100)


def _download_file(
    url: str, destination: Path, reporthook: Callable[[int, int, int], None] | None
) -> None:
    if destination.exists():
        return
    temp_path = destination.with_suffix(destination.suffix + ".part")
    try:
        urllib.request.urlretrieve(url, temp_path, reporthook=reporthook)
    except urllib.error.HTTPError as exc:
        temp_path.unlink(missing_ok=True)
        raise VoiceDownloadError(
            f"Échec du téléchargement ({exc.code}) : voix introuvable sur Hugging Face ?"
        ) from exc
    except urllib.error.URLError as exc:
        temp_path.unlink(missing_ok=True)
        raise VoiceDownloadError(f"Réseau indisponible : {exc.reason}") from exc
    temp_path.rename(destination)


@dataclass
class DownloadState:
    status: str = "downloading"  # downloading | done | error
    progress: int = 0
    error: str | None = None


@dataclass
class VoiceDownloader:
    """Gère les téléchargements de voix en arrière-plan (un thread par voix)."""

    voices_dir: Path
    _states: dict[str, DownloadState] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def start(self, voice_id: str) -> bool:
        """Lance un téléchargement. Retourne False si un est déjà en cours pour cette voix."""
        with self._lock:
            existing = self._states.get(voice_id)
            if existing is not None and existing.status == "downloading":
                return False
            self._states[voice_id] = DownloadState()
        thread = threading.Thread(
            target=self._run, args=(voice_id,), name=f"voice-dl-{voice_id}", daemon=True
        )
        thread.start()
        return True

    def status(self, voice_id: str) -> DownloadState | None:
        with self._lock:
            return self._states.get(voice_id)

    def _run(self, voice_id: str) -> None:
        def on_progress(percent: int) -> None:
            with self._lock:
                self._states[voice_id].progress = percent

        try:
            download_voice(voice_id, self.voices_dir, on_progress)
            with self._lock:
                self._states[voice_id].status = "done"
                self._states[voice_id].progress = 100
        except Exception as exc:
            with self._lock:
                self._states[voice_id].status = "error"
                self._states[voice_id].error = str(exc)
