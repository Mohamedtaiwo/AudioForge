"""Point d'entrée FastAPI — fabrique d'application avec injection des dépendances.

`create_app()` accepte des `settings` et un `engine` personnalisés, ce qui permet
aux tests d'injecter un moteur factice sans toucher au reste de l'application.
Le `lifespan` démarre le worker de génération (et reprend les jobs inachevés).
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.routes import router
from app.config import Settings, get_settings
from app.core.audio import configure_ffmpeg
from app.core.tts import TTSEngine, create_engine
from app.core.voices import VoiceDownloader
from app.jobs import JobManager


def create_app(*, settings: Settings | None = None, engine: TTSEngine | None = None) -> FastAPI:
    settings = settings or get_settings()
    settings.ensure_dirs()
    configure_ffmpeg(settings.ffmpeg_path)

    resolved_engine = engine or create_engine(settings)
    manager = JobManager(settings, resolved_engine)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        manager.start()  # reprend les jobs interrompus, puis démarre le worker
        try:
            yield
        finally:
            manager.stop()

    app = FastAPI(
        title="AudioForge API",
        description="Synthèse vocale 100 % locale : texte / PDF / TXT / DOCX vers MP3.",
        version=__version__,
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.engine = resolved_engine
    app.state.jobs = manager
    app.state.voices = VoiceDownloader(settings.voices_dir)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)
    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
