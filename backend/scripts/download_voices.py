#!/usr/bin/env python3
"""Télécharge des voix Piper depuis Hugging Face (rhasspy/piper-voices).

Aucune clé requise : téléchargement HTTP public, une seule fois. Ensuite,
tout fonctionne hors-ligne.

Usage :
    python backend/scripts/download_voices.py                     # voix par défaut (fr + en)
    python backend/scripts/download_voices.py de_DE-thorsten-medium
    python backend/scripts/download_voices.py --list              # catalogue suggéré
"""

import argparse
import sys
import urllib.error
import urllib.request
from pathlib import Path

BASE_URL = "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0"
DEFAULT_VOICES = ["fr_FR-siwis-medium", "en_US-lessac-medium"]
SUGGESTED_VOICES = [
    "fr_FR-siwis-medium",
    "fr_FR-upmc-medium",
    "en_US-lessac-medium",
    "en_US-amy-medium",
    "en_GB-alba-medium",
    "de_DE-thorsten-medium",
    "es_ES-davefx-medium",
    "it_IT-riccardo-x_low",
    "pt_BR-faber-medium",
]
DEFAULT_DEST = Path(__file__).resolve().parents[2] / "models"


def voice_repo_path(voice_id: str) -> str:
    """Construit le chemin Hugging Face d'une voix, ex. fr/fr_FR/siwis/medium/<id>."""
    try:
        locale, rest = voice_id.split("-", 1)
        name, quality = rest.rsplit("-", 1)
        language = locale.split("_")[0]
    except ValueError as exc:
        raise SystemExit(
            f"Identifiant de voix invalide : « {voice_id} » "
            "(attendu : <locale>-<nom>-<qualité>, ex. fr_FR-siwis-medium)"
        ) from exc
    return f"{language}/{locale}/{name}/{quality}/{voice_id}"


def download_file(url: str, destination: Path) -> None:
    if destination.exists():
        print(f"  déjà présent : {destination.name}")
        return

    def report(blocks: int, block_size: int, total: int) -> None:
        if total > 0:
            percent = min(100, blocks * block_size * 100 // total)
            sys.stdout.write(f"\r  {destination.name} … {percent}%")
            sys.stdout.flush()

    temp_path = destination.with_suffix(destination.suffix + ".part")
    try:
        urllib.request.urlretrieve(url, temp_path, reporthook=report)
    except urllib.error.HTTPError as exc:
        temp_path.unlink(missing_ok=True)
        raise SystemExit(f"\nÉchec du téléchargement ({exc.code}) : {url}") from exc
    temp_path.rename(destination)
    sys.stdout.write("\n")


def download_voice(voice_id: str, dest_dir: Path) -> None:
    print(f"Voix : {voice_id}")
    repo_path = voice_repo_path(voice_id)
    for suffix in (".onnx", ".onnx.json"):
        url = f"{BASE_URL}/{repo_path}{suffix}?download=true"
        download_file(url, dest_dir / f"{voice_id}{suffix}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Télécharge des voix Piper (Hugging Face).")
    parser.add_argument(
        "voices",
        nargs="*",
        default=DEFAULT_VOICES,
        help=f"Identifiants de voix (défaut : {' '.join(DEFAULT_VOICES)})",
    )
    parser.add_argument(
        "--dest",
        type=Path,
        default=DEFAULT_DEST,
        help=f"Dossier de destination (défaut : {DEFAULT_DEST})",
    )
    parser.add_argument(
        "--list", action="store_true", help="Affiche un catalogue de voix suggérées"
    )
    args = parser.parse_args()

    if args.list:
        print("Voix suggérées (catalogue complet : https://rhasspy.github.io/piper-samples/) :")
        for voice_id in SUGGESTED_VOICES:
            print(f"  {voice_id}")
        return

    args.dest.mkdir(parents=True, exist_ok=True)
    for voice_id in args.voices:
        download_voice(voice_id, args.dest)
    print(f"\nTerminé. Modèles dans : {args.dest}")


if __name__ == "__main__":
    main()
