"""Moteur Piper : synthèse vocale neuronale offline, sur CPU.

Les modèles (*.onnx + *.onnx.json) sont chargés depuis `voices_dir` et mis en
cache en mémoire. Compatible piper-tts 1.2 (`piper.voice`) et 1.3+ (`piper`).
L'import de la lib est paresseux : les tests n'en ont pas besoin.
"""

import json
import threading
import wave
from pathlib import Path
from typing import Any

from app.core.tts.base import TTSEngine, TTSError, Voice, VoiceNotFoundError


class PiperEngine(TTSEngine):
    name = "piper"

    def __init__(self, voices_dir: Path) -> None:
        self._voices_dir = voices_dir
        self._cache: dict[str, Any] = {}
        self._lock = threading.Lock()

    def list_voices(self) -> list[Voice]:
        voices: list[Voice] = []
        if not self._voices_dir.is_dir():
            return voices
        for onnx_path in sorted(self._voices_dir.glob("*.onnx")):
            config_path = self._config_path(onnx_path)
            if not config_path.exists():
                continue
            try:
                meta = json.loads(config_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            language = meta.get("language", {}).get("code", "") or meta.get("espeak", {}).get(
                "voice", ""
            )
            voices.append(
                Voice(
                    id=onnx_path.stem,
                    name=meta.get("dataset", onnx_path.stem),
                    language=language,
                    quality=meta.get("audio", {}).get("quality", ""),
                )
            )
        return voices

    def synthesize_to_wav(self, text: str, voice_id: str, speed: float, output_path: Path) -> None:
        voice = self._load_voice(voice_id)
        # Piper exprime la vitesse en `length_scale` (durée) : inverse de la vitesse.
        length_scale = 1.0 / min(max(speed, 0.25), 4.0)
        # onnxruntime n'est pas garanti thread-safe en écriture : on sérialise.
        with self._lock, wave.open(str(output_path), "wb") as wav_file:
            if hasattr(voice, "synthesize_wav"):  # piper-tts >= 1.3
                from piper import SynthesisConfig

                voice.synthesize_wav(
                    text, wav_file, syn_config=SynthesisConfig(length_scale=length_scale)
                )
            else:  # piper-tts 1.2
                voice.synthesize(text, wav_file, length_scale=length_scale)

    def _config_path(self, onnx_path: Path) -> Path:
        return onnx_path.with_name(onnx_path.name + ".json")

    def _load_voice(self, voice_id: str) -> Any:
        with self._lock:
            if voice_id in self._cache:
                return self._cache[voice_id]
            onnx_path = self._voices_dir / f"{voice_id}.onnx"
            if not onnx_path.exists() or not self._config_path(onnx_path).exists():
                raise VoiceNotFoundError(
                    f"Voix « {voice_id} » introuvable dans {self._voices_dir}. "
                    "Téléchargez-la : python backend/scripts/download_voices.py"
                )
            piper_voice_cls = _import_piper_voice()
            voice = piper_voice_cls.load(str(onnx_path))
            self._cache[voice_id] = voice
            return voice


def _import_piper_voice() -> Any:
    try:
        from piper import PiperVoice  # piper-tts >= 1.3
    except ImportError:
        try:
            from piper.voice import PiperVoice  # piper-tts 1.2
        except ImportError as exc:
            raise TTSError(
                "Le paquet « piper-tts » n'est pas installé. "
                "Installez les dépendances backend : pip install -e backend"
            ) from exc
    return PiperVoice
