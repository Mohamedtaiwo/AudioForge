#!/usr/bin/env python3
"""Télécharge des voix Piper depuis Hugging Face (rhasspy/piper-voices).

Aucune clé requise : téléchargement HTTP public, une seule fois. Ensuite,
tout fonctionne hors-ligne. La logique vit dans `app.core.voices` (partagée
avec l'API) ; ce script en est l'interface en ligne de commande.

Usage :
    python backend/scripts/download_voices.py                     # voix par défaut (fr + en)
    python backend/scripts/download_voices.py de_DE-thorsten-medium
    python backend/scripts/download_voices.py --list              # catalogue suggéré
"""

import argparse
import sys
from pathlib import Path

# Permet d'exécuter le script directement (python scripts/download_voices.py).
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.voices import (  # noqa: E402
    DEFAULT_VOICES,
    SUGGESTED_VOICES,
    VoiceDownloadError,
    download_voice,
)

DEFAULT_DEST = Path(__file__).resolve().parents[2] / "models"


def _progress(voice_id: str) -> "callable":
    def report(percent: int) -> None:
        sys.stdout.write(f"\r  {voice_id} … {percent}%")
        sys.stdout.flush()

    return report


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
        for voice in SUGGESTED_VOICES:
            print(f"  {voice['id']}")
        return

    args.dest.mkdir(parents=True, exist_ok=True)
    for voice_id in args.voices:
        print(f"Voix : {voice_id}")
        try:
            download_voice(voice_id, args.dest, _progress(voice_id))
        except VoiceDownloadError as exc:
            raise SystemExit(f"\n{exc}") from exc
        sys.stdout.write("\n")
    print(f"\nTerminé. Modèles dans : {args.dest}")


if __name__ == "__main__":
    main()
