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
            parts.extend(cell.text for cell in row.cells)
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
