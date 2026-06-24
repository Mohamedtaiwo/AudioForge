"""Tests du catalogue et du téléchargement de voix (sans accès réseau réel)."""

import time
from pathlib import Path

import pytest

from app.core import voices
from app.core.voices import VoiceDownloader, VoiceDownloadError, is_installed, voice_repo_path


def test_voice_repo_path() -> None:
    assert voice_repo_path("fr_FR-siwis-medium") == "fr/fr_FR/siwis/medium/fr_FR-siwis-medium"
    assert voice_repo_path("en_US-lessac-medium") == "en/en_US/lessac/medium/en_US-lessac-medium"


def test_voice_repo_path_invalid() -> None:
    with pytest.raises(VoiceDownloadError):
        voice_repo_path("invalide")


def test_is_installed(tmp_path: Path) -> None:
    assert not is_installed("fr_FR-siwis-medium", tmp_path)
    (tmp_path / "fr_FR-siwis-medium.onnx").write_bytes(b"x")
    assert not is_installed("fr_FR-siwis-medium", tmp_path)  # config manquante
    (tmp_path / "fr_FR-siwis-medium.onnx.json").write_text("{}")
    assert is_installed("fr_FR-siwis-medium", tmp_path)


def _wait_state(downloader: VoiceDownloader, voice_id: str, timeout: float = 5.0) -> object:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        state = downloader.status(voice_id)
        if state and state.status in ("done", "error"):
            return state
        time.sleep(0.02)
    raise AssertionError("Téléchargement non terminé à temps")


def test_downloader_success(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_download(voice_id: str, dest_dir: Path, on_progress=None) -> None:
        if on_progress:
            on_progress(50)
        (dest_dir / f"{voice_id}.onnx").write_bytes(b"x")
        (dest_dir / f"{voice_id}.onnx.json").write_text("{}")
        if on_progress:
            on_progress(100)

    monkeypatch.setattr(voices, "download_voice", fake_download)
    downloader = VoiceDownloader(tmp_path)
    assert downloader.start("fr_FR-siwis-medium") is True
    # Un second démarrage tant que c'est en cours est refusé (course possible : tolérée).
    state = _wait_state(downloader, "fr_FR-siwis-medium")
    assert state.status == "done"
    assert state.progress == 100
    assert is_installed("fr_FR-siwis-medium", tmp_path)


def test_downloader_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(voice_id: str, dest_dir: Path, on_progress=None) -> None:
        raise VoiceDownloadError("réseau coupé")

    monkeypatch.setattr(voices, "download_voice", boom)
    downloader = VoiceDownloader(tmp_path)
    downloader.start("fr_FR-siwis-medium")
    state = _wait_state(downloader, "fr_FR-siwis-medium")
    assert state.status == "error"
    assert "réseau" in (state.error or "")
