"""Moteur XTTS-v2 (Coqui) : voix très naturelles, multilingue, proches de l'humain.

Lourd : ~2 Go de modèle + PyTorch, synthèse **lente sur CPU**. Activé en option via
`TTS_ENGINE=xtts` et l'extra d'installation « xtts ». L'import de la bibliothèque est
paresseux : l'application démarre même si XTTS n'est pas installé (l'erreur n'apparaît
qu'à la première synthèse).

Licence : le **modèle** XTTS-v2 est sous Coqui Public Model License (CPML, usage non
commercial). Le code d'AudioForge reste MIT ; activer ce moteur implique d'accepter la
licence du modèle.
"""

import os
import threading
from typing import Any

from app.core.tts.base import TTSEngine, TTSError, Voice, VoiceNotFoundError

MODEL_NAME = "tts_models/multilingual/multi-dataset/xtts_v2"

# Voix exposées = locuteurs de studio intégrés à XTTS, mappés homme/femme et langue.
_VOICES: tuple[Voice, ...] = (
    Voice(id="xtts-fr-femme", name="Femme — naturelle (XTTS)", language="fr_FR", quality="xtts"),
    Voice(id="xtts-fr-homme", name="Homme — naturelle (XTTS)", language="fr_FR", quality="xtts"),
    Voice(id="xtts-en-female", name="Female — natural (XTTS)", language="en_US", quality="xtts"),
    Voice(id="xtts-en-male", name="Male — natural (XTTS)", language="en_US", quality="xtts"),
)
# voice_id -> (locuteur intégré XTTS, code langue de synthèse)
_SPEAKERS: dict[str, tuple[str, str]] = {
    "xtts-fr-femme": ("Ana Florence", "fr"),
    "xtts-fr-homme": ("Damien Black", "fr"),
    "xtts-en-female": ("Ana Florence", "en"),
    "xtts-en-male": ("Damien Black", "en"),
}


class XttsEngine(TTSEngine):
    name = "xtts"

    def __init__(self, device: str = "cpu") -> None:
        self._device = device
        self._tts: Any = None
        self._lock = threading.RLock()

    def list_voices(self) -> list[Voice]:
        # Statique : ne nécessite ni torch ni le modèle (l'app peut lister les voix).
        return list(_VOICES)

    def synthesize_to_wav(self, text: str, voice_id: str, speed: float, output_path) -> None:
        if voice_id not in _SPEAKERS:
            raise VoiceNotFoundError(f"Voix XTTS inconnue : « {voice_id} »")
        speaker, language = _SPEAKERS[voice_id]
        tts = self._load()
        with self._lock:  # onnx/torch : on sérialise les synthèses
            tts.tts_to_file(
                text=text,
                speaker=speaker,
                language=language,
                speed=min(max(speed, 0.5), 2.0),
                file_path=str(output_path),
            )

    def _load(self) -> Any:
        with self._lock:
            if self._tts is not None:
                return self._tts
            try:
                # Accepte la licence du modèle de façon non interactive (sinon : blocage).
                os.environ.setdefault("COQUI_TOS_AGREED", "1")
                from TTS.api import TTS
            except ImportError as exc:
                raise TTSError(
                    "Le moteur XTTS n'est pas installé. Installez l'extra : "
                    'pip install -e "backend[xtts]" (≈ 2 Go de modèle au 1er lancement).'
                ) from exc
            self._tts = TTS(MODEL_NAME).to(self._device)
            return self._tts
