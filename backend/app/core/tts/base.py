"""Interface abstraite des moteurs TTS.

Tout moteur (Piper aujourd'hui, Kokoro/XTTS demain) implémente `TTSEngine` :
le reste de l'application ne dépend que de cette interface.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Voice:
    """Une voix disponible pour la synthèse."""

    id: str
    name: str
    language: str
    quality: str = ""


class TTSError(RuntimeError):
    """Erreur générique du moteur TTS."""


class VoiceNotFoundError(TTSError):
    """La voix demandée n'est pas installée."""


class TTSEngine(ABC):
    """Contrat minimal d'un moteur de synthèse vocale hors-ligne."""

    name: str = "abstract"

    @abstractmethod
    def list_voices(self) -> list[Voice]:
        """Retourne les voix installées et utilisables."""

    @abstractmethod
    def synthesize_to_wav(self, text: str, voice_id: str, speed: float, output_path: Path) -> None:
        """Synthétise `text` avec la voix `voice_id` dans un fichier WAV.

        `speed` : 1.0 = vitesse normale, 2.0 = deux fois plus rapide.
        Lève `VoiceNotFoundError` si la voix est inconnue, `TTSError` sinon.
        """

    def get_voice(self, voice_id: str) -> Voice:
        """Retourne la voix `voice_id` ou lève `VoiceNotFoundError`."""
        for voice in self.list_voices():
            if voice.id == voice_id:
                return voice
        raise VoiceNotFoundError(f"Voix inconnue : « {voice_id} »")
