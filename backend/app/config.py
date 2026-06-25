"""Configuration de l'application (variables d'environnement, chemins, limites)."""

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Racine du dépôt : backend/app/config.py -> backend -> racine
ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Réglages de l'application, surchargés via variables d'env ou `.env` à la racine."""

    model_config = SettingsConfigDict(env_file=ROOT_DIR / ".env", extra="ignore")

    tts_engine: str = "piper"  # "piper" (léger), "xtts" (réaliste, lourd) ou "fake"
    tts_device: str = "cpu"  # "cpu" ou "cuda" (XTTS)
    voices_dir: Path = ROOT_DIR / "models"
    storage_dir: Path = ROOT_DIR / "storage"
    database_path: Path | None = None

    max_upload_mb: int = 20
    max_text_chars: int = 500_000
    chunk_char_limit: int = 800

    output_format: str = "mp3"  # "mp3" (ffmpeg requis) ou "wav"
    mp3_bitrate: str = "128k"
    inter_chunk_silence_ms: int = 100
    # Chemin explicite vers ffmpeg.exe si absent du PATH (utile sous Windows)
    ffmpeg_path: Path | None = None

    cors_origins: str = "http://localhost:3000"

    @field_validator("voices_dir", "storage_dir", "database_path", "ffmpeg_path", mode="after")
    @classmethod
    def _resolve_relative_to_root(cls, value: Path | None) -> Path | None:
        if value is None:
            return None
        path = Path(value)
        return path if path.is_absolute() else (ROOT_DIR / path).resolve()

    @property
    def audio_dir(self) -> Path:
        return self.storage_dir / "audio"

    @property
    def jobs_dir(self) -> Path:
        """Travail en cours : texte source + WAV par segment (conservés pour la reprise)."""
        return self.storage_dir / "jobs"

    @property
    def previews_dir(self) -> Path:
        """Échantillons de voix mis en cache."""
        return self.storage_dir / "previews"

    @property
    def db_path(self) -> Path:
        return self.database_path or self.storage_dir / "audioforge.db"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    def ensure_dirs(self) -> None:
        """Crée les dossiers de travail s'ils n'existent pas."""
        self.audio_dir.mkdir(parents=True, exist_ok=True)
        self.voices_dir.mkdir(parents=True, exist_ok=True)
        self.jobs_dir.mkdir(parents=True, exist_ok=True)
        self.previews_dir.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
