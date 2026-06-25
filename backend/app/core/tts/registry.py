"""Fabrique du moteur TTS à partir de la configuration."""

from app.config import Settings
from app.core.tts.base import TTSEngine
from app.core.tts.fake import FakeEngine
from app.core.tts.piper import PiperEngine

_ENGINES = ("piper", "xtts", "fake")


def create_engine(settings: Settings) -> TTSEngine:
    """Instancie le moteur configuré (`TTS_ENGINE`)."""
    if settings.tts_engine == "piper":
        return PiperEngine(settings.voices_dir)
    if settings.tts_engine == "xtts":
        from app.core.tts.xtts import XttsEngine  # import paresseux (dépendances lourdes)

        return XttsEngine(device=settings.tts_device)
    if settings.tts_engine == "fake":
        return FakeEngine()
    raise ValueError(
        f"Moteur TTS inconnu : « {settings.tts_engine} ». Moteurs disponibles : {_ENGINES}"
    )
