"""Extraction de texte depuis les fichiers uploadés (PDF, TXT, DOCX)."""

import io
import re
from pathlib import Path

SUPPORTED_EXTENSIONS = (".pdf", ".txt", ".docx")


class ExtractionError(ValueError):
    """Fichier illisible ou format non supporté (message destiné à l'utilisateur)."""


def extract_text(data: bytes, filename: str) -> str:
    """Extrait le texte brut de `data` selon l'extension de `filename`."""
    extension = Path(filename).suffix.lower()
    if extension == ".pdf":
        text = _extract_pdf(data)
    elif extension == ".docx":
        text = _extract_docx(data)
    elif extension == ".txt":
        text = _extract_txt(data)
    else:
        supported = ", ".join(SUPPORTED_EXTENSIONS)
        raise ExtractionError(
            f"Format non supporté : « {extension or filename} ». Formats acceptés : {supported}"
        )
    return _clean(text)


def _extract_pdf(data: bytes) -> str:
    try:
        import pymupdf as fitz
    except ImportError:  # PyMuPDF < 1.24 expose uniquement `fitz`
        import fitz

    try:
        with fitz.open(stream=data, filetype="pdf") as document:
            pages = [page.get_text("text") for page in document]
    except Exception as exc:
        raise ExtractionError("Impossible de lire le PDF (corrompu ou protégé).") from exc
    pages = [_dehyphenate(page) for page in pages]
    pages = _strip_repeated_lines(pages)
    return "\n\n".join(pages)


def _extract_docx(data: bytes) -> str:
    from docx import Document

    try:
        document = Document(io.BytesIO(data))
    except Exception as exc:
        raise ExtractionError("Impossible de lire le fichier DOCX (corrompu ?).") from exc

    parts = [paragraph.text for paragraph in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells]
            parts.append(" ; ".join(cell for cell in cells if cell))
    return "\n".join(parts)


def _extract_txt(data: bytes) -> str:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("latin-1")


def _clean(text: str) -> str:
    """Normalise les fins de ligne et les espaces superflus."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _dehyphenate(text: str) -> str:
    """Recolle les mots coupés en fin de ligne : « ges-\\ngestion » -> « gesgestion »."""
    return re.sub(r"([^\W\d_])-\n([^\W\d_])", r"\1\2", text)


_PAGE_NUMBER_RE = re.compile(r"(?i)^(page\s+)?\d{1,4}$|^\d{1,4}\s*[/|]\s*\d{1,4}$")


def _is_page_number(line: str) -> bool:
    return bool(_PAGE_NUMBER_RE.match(line.strip()))


def _strip_repeated_lines(pages: list[str]) -> list[str]:
    """Retire en-têtes/pieds de page (lignes courtes répétées) et numéros de page.

    Une ligne de bord (première/dernière non vide d'une page) répétée sur au moins
    la moitié des pages est considérée comme un en-tête/pied et supprimée.
    """
    from collections import Counter

    edge_counts: Counter[str] = Counter()
    for page in pages:
        lines = [line.strip() for line in page.splitlines() if line.strip()]
        if not lines:
            continue
        for edge in {lines[0], lines[-1]}:
            if len(edge) < 80:  # un vrai paragraphe n'est pas un en-tête
                edge_counts[edge] += 1

    threshold = max(2, len(pages) // 2)
    repeated = {line for line, count in edge_counts.items() if count >= threshold}

    cleaned: list[str] = []
    for page in pages:
        kept = [
            line
            for line in page.splitlines()
            if line.strip() not in repeated and not _is_page_number(line)
        ]
        cleaned.append("\n".join(kept))
    return cleaned
