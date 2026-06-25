"""Découpage d'un document en chapitres (pour générer un audio par chapitre).

Deux modes :
- **marqueur fourni** : chaque ligne commençant par ce marqueur ouvre un chapitre ;
- **automatique** : on repère les en-têtes explicites (« Chapitre 1 », « Chapter II »,
  « Partie 3 », « Prologue »…). Précision privilégiée : en cas de doute, un seul
  chapitre est renvoyé (l'utilisateur peut alors fournir un marqueur).
"""

import re
from dataclasses import dataclass

# En-têtes numérotés : « Chapitre 1 », « Chapter II », « Partie 3 », « Tome 2 »…
_NUMBERED_HEADING = re.compile(
    r"^\s*(chapitre|chapter|partie|part|section|livre|tome|book)\s+([0-9]{1,4}|[ivxlcdm]+)\b",
    re.IGNORECASE,
)
# En-têtes nommés autonomes : « Prologue », « Épilogue », « Introduction »…
_NAMED_HEADING = re.compile(
    r"^\s*(prologue|[ée]pilogue|introduction|conclusion|pr[ée]face|avant-propos|"
    r"avertissement|liminaire)\b",
    re.IGNORECASE,
)
_INVALID_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_MIN_PREAMBLE_CHARS = 200  # en-deçà, le texte avant le 1er chapitre est ignoré
_MAX_HEADING_LEN = 70  # une ligne plus longue est de la prose, pas un titre


@dataclass(frozen=True)
class Chapter:
    title: str
    text: str


def split_into_chapters(text: str, marker: str | None = None) -> list[Chapter]:
    """Découpe `text` en chapitres. Retourne au moins un chapitre (titre vide si aucun)."""
    lines = text.splitlines()
    boundaries = _find_boundaries(lines, marker)

    if len(boundaries) < 2:
        # Pas de structure exploitable : un seul « chapitre » (tout le texte).
        return [Chapter(title="", text=text.strip())]

    chapters: list[Chapter] = []
    first_index = boundaries[0][0]
    preamble = "\n".join(lines[:first_index]).strip()
    if len(preamble) >= _MIN_PREAMBLE_CHARS:
        chapters.append(Chapter(title="Introduction", text=preamble))

    for position, (start, raw_title) in enumerate(boundaries):
        end = boundaries[position + 1][0] if position + 1 < len(boundaries) else len(lines)
        body = "\n".join(lines[start:end]).strip()
        if body:
            chapters.append(Chapter(title=clean_title(raw_title), text=body))
    return chapters


def _find_boundaries(lines: list[str], marker: str | None) -> list[tuple[int, str]]:
    """Retourne les (index de ligne, titre) qui ouvrent un chapitre."""
    boundaries: list[tuple[int, str]] = []
    marker_norm = (marker or "").strip().lower()
    for index, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            continue
        if marker_norm:
            if stripped.lower().startswith(marker_norm):
                boundaries.append((index, stripped))
        elif len(stripped) <= _MAX_HEADING_LEN and (
            _NUMBERED_HEADING.match(stripped) or _NAMED_HEADING.match(stripped)
        ):
            boundaries.append((index, stripped))
    return boundaries


def clean_title(title: str, *, max_length: int = 70) -> str:
    """Nettoie un titre pour l'affichage et l'usage en nom de fichier."""
    title = re.sub(r"\s+", " ", _INVALID_FILENAME_CHARS.sub(" ", title)).strip(" .-")
    return title[:max_length].strip() or "Chapitre"
