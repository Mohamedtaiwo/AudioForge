"""Découpage des textes longs en segments adaptés au moteur TTS.

Stratégie : découper aux frontières de phrases, regrouper les phrases tant que
la limite n'est pas atteinte, et couper les phrases (puis mots) trop longs.
"""

import re

_SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?…;:])\s+")


def split_text(text: str, max_chars: int = 800) -> list[str]:
    """Découpe `text` en segments d'au plus `max_chars` caractères.

    Retourne une liste vide si le texte est vide. Chaque segment est non vide,
    sans espaces superflus, et les frontières de phrases sont respectées
    autant que possible.
    """
    if max_chars < 1:
        raise ValueError("max_chars doit être >= 1")

    normalized = re.sub(r"\s+", " ", text).strip()
    if not normalized:
        return []

    chunks: list[str] = []
    current = ""
    for sentence in _SENTENCE_BOUNDARY.split(normalized):
        for piece in _split_oversized(sentence, max_chars):
            if not current:
                current = piece
            elif len(current) + 1 + len(piece) <= max_chars:
                current += " " + piece
            else:
                chunks.append(current)
                current = piece
    if current:
        chunks.append(current)
    return chunks


def _split_oversized(segment: str, max_chars: int) -> list[str]:
    """Coupe un segment plus long que `max_chars` sur les espaces, puis en dur."""
    if len(segment) <= max_chars:
        return [segment]

    pieces: list[str] = []
    current = ""
    for word in segment.split(" "):
        while len(word) > max_chars:  # mot géant : coupe en dur
            if current:
                pieces.append(current)
                current = ""
            pieces.append(word[:max_chars])
            word = word[max_chars:]
        if not word:
            continue
        if not current:
            current = word
        elif len(current) + 1 + len(word) <= max_chars:
            current += " " + word
        else:
            pieces.append(current)
            current = word
    if current:
        pieces.append(current)
    return pieces
