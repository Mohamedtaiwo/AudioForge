"""Assemblage des segments audio et export final (MP3 via ffmpeg, ou WAV)."""

from pathlib import Path

from pydub import AudioSegment


class AudioExportError(RuntimeError):
    """Échec de l'export audio (typiquement : ffmpeg absent pour le MP3)."""


def configure_ffmpeg(ffmpeg_path: Path | None) -> None:
    """Pointe pydub vers un binaire ffmpeg explicite plutôt que le PATH.

    Sans effet si `ffmpeg_path` est None (pydub cherche alors dans le PATH).
    """
    if ffmpeg_path is None:
        return
    AudioSegment.converter = str(ffmpeg_path)
    ffprobe = ffmpeg_path.with_name(ffmpeg_path.name.replace("ffmpeg", "ffprobe"))
    if ffprobe.exists():
        AudioSegment.ffprobe = str(ffprobe)


def concatenate_wavs(wav_paths: list[Path], silence_ms: int = 100) -> AudioSegment:
    """Concatène des fichiers WAV en un seul segment, avec un court silence entre eux."""
    if not wav_paths:
        raise ValueError("Aucun segment audio à concaténer.")

    combined: AudioSegment | None = None
    silence: AudioSegment | None = None
    for path in wav_paths:
        segment = AudioSegment.from_wav(str(path))
        if combined is None:
            combined = segment
            silence = AudioSegment.silent(duration=silence_ms, frame_rate=segment.frame_rate)
        else:
            assert silence is not None
            combined = combined + silence + segment
    assert combined is not None
    return combined


def export_audio(segment: AudioSegment, output_path: Path, *, bitrate: str = "128k") -> float:
    """Exporte `segment` vers `output_path` (format déduit de l'extension).

    Retourne la durée en secondes. L'export WAV ne nécessite pas ffmpeg.
    """
    audio_format = output_path.suffix.lstrip(".").lower() or "mp3"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        if audio_format == "mp3":
            segment.export(str(output_path), format="mp3", bitrate=bitrate)
        else:
            segment.export(str(output_path), format=audio_format)
    except FileNotFoundError as exc:
        raise AudioExportError(
            "ffmpeg introuvable : installez-le pour exporter en MP3 "
            "(ou définissez OUTPUT_FORMAT=wav)."
        ) from exc
    return len(segment) / 1000.0


def write_mp3_metadata(
    path: Path,
    *,
    title: str,
    artist: str = "AudioForge",
    album: str = "AudioForge",
    date: str | None = None,
    track: int | None = None,
) -> None:
    """Écrit des tags ID3 sur un MP3 (best-effort : ignoré si mutagen absent)."""
    try:
        from mutagen.easyid3 import EasyID3
        from mutagen.id3 import ID3NoHeaderError
    except ImportError:
        return

    try:
        tags = EasyID3(str(path))
    except ID3NoHeaderError:
        tags = EasyID3()
    tags["title"] = title
    tags["artist"] = artist
    tags["album"] = album
    tags["genre"] = "Speech"
    if date:
        tags["date"] = date
    if track is not None:
        tags["tracknumber"] = str(track)
    tags.save(str(path))


def file_duration_seconds(path: Path) -> float:
    """Durée d'un fichier audio existant, en secondes (utile à la reprise)."""
    return len(AudioSegment.from_file(str(path))) / 1000.0


def build_zip(zip_path: Path, files: list[tuple[Path, str]]) -> None:
    """Crée une archive ZIP. `files` = liste de (source, nom dans l'archive).

    Les MP3 sont déjà compressés : on stocke sans recompression (ZIP_STORED).
    """
    import zipfile

    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_STORED) as archive:
        for source, arcname in files:
            archive.write(source, arcname)
