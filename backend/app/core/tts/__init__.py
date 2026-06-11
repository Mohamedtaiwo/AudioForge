"""Moteurs de synthèse vocale (interface abstraite + implémentations)."""

from app.core.tts.base import TTSEngine, TTSError, Voice, VoiceNotFoundError
from app.core.tts.registry import create_engine

__all__ = ["TTSEngine", "TTSError", "Voice", "VoiceNotFoundError", "create_engine"]
