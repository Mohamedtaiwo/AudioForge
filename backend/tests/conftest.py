"""Fixtures partagées : app de test avec moteur factice et stockage temporaire.

Aucun test ne nécessite les modèles Piper réels ni ffmpeg (sortie en WAV).
"""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.core.tts.fake import FakeEngine
from app.main import create_app


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        tts_engine="fake",
        voices_dir=tmp_path / "models",
        storage_dir=tmp_path / "storage",
        output_format="wav",  # évite la dépendance à ffmpeg dans les tests
        max_upload_mb=1,
        max_text_chars=5_000,
        chunk_char_limit=200,
    )


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    app = create_app(settings=settings, engine=FakeEngine())
    with TestClient(app) as test_client:
        yield test_client
