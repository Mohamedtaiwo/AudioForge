"""Tests légers du moteur XTTS : ils ne chargent NI torch NI le modèle (~2 Go).

La synthèse réelle est vérifiée à part (installation lourde) ; ici on valide la
fabrique, le catalogue de voix statique et l'erreur claire si la lib est absente.
"""

import pytest

from app.config import Settings
from app.core.tts import create_engine
from app.core.tts.base import TTSError, VoiceNotFoundError
from app.core.tts.xtts import XttsEngine


def test_registry_creates_xtts_engine() -> None:
    engine = create_engine(Settings(_env_file=None, tts_engine="xtts"))
    assert isinstance(engine, XttsEngine)
    assert engine.name == "xtts"


def test_list_voices_has_male_and_female_without_heavy_import() -> None:
    voices = XttsEngine().list_voices()
    ids = {voice.id for voice in voices}
    assert {"xtts-fr-femme", "xtts-fr-homme", "xtts-en-female", "xtts-en-male"} <= ids
    languages = {voice.language for voice in voices}
    assert "fr_FR" in languages and "en_US" in languages


def test_unknown_voice_raises(tmp_path) -> None:
    with pytest.raises(VoiceNotFoundError):
        XttsEngine().synthesize_to_wav("bonjour", "voix-inexistante", 1.0, tmp_path / "x.wav")


def test_missing_library_gives_clear_error(tmp_path, monkeypatch) -> None:
    # Simule l'absence de la lib TTS : la synthèse doit lever une TTSError explicite.
    import builtins

    real_import = builtins.__import__

    def fake_import(name: str, *args, **kwargs):
        if name == "TTS.api" or name.startswith("TTS."):
            raise ImportError("pas de TTS")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    with pytest.raises(TTSError, match="XTTS n'est pas installé"):
        XttsEngine().synthesize_to_wav("bonjour", "xtts-fr-homme", 1.0, tmp_path / "x.wav")
