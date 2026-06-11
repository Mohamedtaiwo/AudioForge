"""Moteur TTS factice : génère une sinusoïde, sans modèle ni dépendance.

Utilisé par les tests et utilisable en démo (`TTS_ENGINE=fake`).
"""

import math
import struct
import wave
from pathlib import Path

from app.core.tts.base import TTSEngine, Voice

SAMPLE_RATE = 22_050
FREQUENCY_HZ = 440.0
AMPLITUDE = 12_000


class FakeEngine(TTSEngine):
    """Produit un bip proportionnel à la longueur du texte (≈ 5 ms / caractère)."""

    name = "fake"

    def __init__(self, voices: list[Voice] | None = None) -> None:
        self._voices = voices or [
            Voice(id="fake-fr", name="Voix factice FR", language="fr_FR", quality="test"),
            Voice(id="fake-en", name="Fake voice EN", language="en_US", quality="test"),
        ]

    def list_voices(self) -> list[Voice]:
        return list(self._voices)

    def synthesize_to_wav(self, text: str, voice_id: str, speed: float, output_path: Path) -> None:
        self.get_voice(voice_id)  # valide la voix
        duration_s = min(2.0, max(0.1, len(text) * 0.005)) / max(speed, 0.1)
        n_frames = int(SAMPLE_RATE * duration_s)
        frames = b"".join(
            struct.pack(
                "<h", int(AMPLITUDE * math.sin(2 * math.pi * FREQUENCY_HZ * i / SAMPLE_RATE))
            )
            for i in range(n_frames)
        )
        with wave.open(str(output_path), "wb") as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(SAMPLE_RATE)
            wav_file.writeframes(frames)
