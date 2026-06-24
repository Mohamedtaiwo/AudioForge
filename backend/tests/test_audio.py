"""Tests de l'assemblage audio (FakeEngine -> WAV -> concaténation -> export)."""

from pathlib import Path

import pytest
from pydub import AudioSegment

from app.core.audio import concatenate_wavs, configure_ffmpeg, export_audio, write_mp3_metadata
from app.core.tts.base import VoiceNotFoundError
from app.core.tts.fake import FakeEngine


def _make_wavs(tmp_path: Path, texts: list[str]) -> list[Path]:
    engine = FakeEngine()
    paths = []
    for index, text in enumerate(texts):
        path = tmp_path / f"{index}.wav"
        engine.synthesize_to_wav(text, "fake-fr", 1.0, path)
        paths.append(path)
    return paths


def test_fake_engine_writes_valid_wav(tmp_path: Path) -> None:
    [path] = _make_wavs(tmp_path, ["Bonjour"])
    assert path.stat().st_size > 44


def test_fake_engine_rejects_unknown_voice(tmp_path: Path) -> None:
    with pytest.raises(VoiceNotFoundError):
        FakeEngine().synthesize_to_wav("texte", "nope", 1.0, tmp_path / "x.wav")


def test_concatenation_is_longer_than_parts(tmp_path: Path) -> None:
    paths = _make_wavs(tmp_path, ["Première partie du texte", "Seconde partie du texte"])
    combined = concatenate_wavs(paths, silence_ms=50)
    parts_duration = sum(len(concatenate_wavs([p])) for p in paths)
    assert len(combined) == parts_duration + 50


def test_concatenate_empty_list_raises() -> None:
    with pytest.raises(ValueError):
        concatenate_wavs([])


def test_configure_ffmpeg_points_pydub_to_binary(tmp_path: Path) -> None:
    original = AudioSegment.converter
    fake_ffmpeg = tmp_path / "ffmpeg.exe"
    fake_ffmpeg.write_bytes(b"")
    try:
        configure_ffmpeg(fake_ffmpeg)
        assert AudioSegment.converter == str(fake_ffmpeg)
        configure_ffmpeg(None)  # sans chemin : ne touche à rien
        assert AudioSegment.converter == str(fake_ffmpeg)
    finally:
        AudioSegment.converter = original


def test_export_wav_reports_duration(tmp_path: Path) -> None:
    paths = _make_wavs(tmp_path, ["Un texte suffisamment long pour durer."])
    combined = concatenate_wavs(paths)
    output = tmp_path / "out.wav"
    duration = export_audio(combined, output)
    assert output.is_file()
    assert duration == pytest.approx(len(combined) / 1000.0)


def test_mp3_metadata_tags(tmp_path: Path) -> None:
    from pydub import AudioSegment

    mp3_path = tmp_path / "tagged.mp3"
    try:
        AudioSegment.silent(duration=300).export(str(mp3_path), format="mp3")
    except Exception:
        pytest.skip("ffmpeg indisponible : export MP3 impossible")

    write_mp3_metadata(mp3_path, title="Mon Titre", date="2026-06-11")

    from mutagen.easyid3 import EasyID3

    tags = EasyID3(str(mp3_path))
    assert tags["title"][0] == "Mon Titre"
    assert tags["artist"][0] == "AudioForge"
    assert tags["date"][0] == "2026-06-11"
