"""Tests de l'extraction de texte (PDF, TXT, DOCX) — fichiers générés en mémoire."""

import io

import pytest

from app.core.extraction import ExtractionError, extract_text


def _make_pdf(text: str) -> bytes:
    import pymupdf

    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), text)
    return document.tobytes()


def _make_docx(paragraphs: list[str]) -> bytes:
    from docx import Document

    document = Document()
    for paragraph in paragraphs:
        document.add_paragraph(paragraph)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_txt_utf8() -> None:
    assert extract_text("Bonjour, café crème.".encode(), "note.txt") == "Bonjour, café crème."


def test_txt_latin1_fallback() -> None:
    data = "Déjà vu".encode("latin-1")
    assert extract_text(data, "legacy.TXT") == "Déjà vu"


def test_pdf_extraction() -> None:
    data = _make_pdf("Contenu du PDF de test")
    assert "Contenu du PDF de test" in extract_text(data, "document.pdf")


def test_docx_extraction() -> None:
    data = _make_docx(["Premier paragraphe.", "Deuxième paragraphe."])
    text = extract_text(data, "rapport.docx")
    assert "Premier paragraphe." in text
    assert "Deuxième paragraphe." in text


def test_corrupted_pdf_raises_extraction_error() -> None:
    with pytest.raises(ExtractionError):
        extract_text(b"pas un vrai pdf", "broken.pdf")


def test_unsupported_extension_raises() -> None:
    with pytest.raises(ExtractionError, match="Format non supporté"):
        extract_text(b"data", "archive.zip")


def test_whitespace_is_cleaned() -> None:
    data = b"ligne 1\r\n\r\n\r\n\r\nligne   2\t\tfin"
    assert extract_text(data, "brut.txt") == "ligne 1\n\nligne 2 fin"
