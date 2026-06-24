"""Tests de l'extraction de texte (PDF, TXT, DOCX) — fichiers générés en mémoire."""

import io

import pytest

from app.core.extraction import (
    ExtractionError,
    _dehyphenate,
    _is_page_number,
    _strip_repeated_lines,
    extract_text,
)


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


def _make_docx_with_table(rows: list[list[str]]) -> bytes:
    from docx import Document

    document = Document()
    table = document.add_table(rows=len(rows), cols=len(rows[0]))
    for i, row in enumerate(rows):
        for j, value in enumerate(row):
            table.cell(i, j).text = value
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


def test_docx_table_cells_are_separated() -> None:
    data = _make_docx_with_table([["Nom", "Âge"], ["Alice", "30"]])
    text = extract_text(data, "tableau.docx")
    assert "Nom ; Âge" in text
    assert "Alice ; 30" in text


def test_dehyphenate_rejoins_split_words() -> None:
    assert _dehyphenate("ges-\ntion") == "gestion"
    assert _dehyphenate("bonjour\nmonde") == "bonjour\nmonde"  # pas de césure
    assert _dehyphenate("2024-\n2025") == "2024-\n2025"  # chiffres non recollés


def test_is_page_number() -> None:
    assert _is_page_number("12")
    assert _is_page_number("Page 7")
    assert _is_page_number("3 / 10")
    assert not _is_page_number("Chapitre 3")


def test_strip_repeated_headers_and_page_numbers() -> None:
    pages = [
        "Mon Livre\nContenu de la page un.\n12",
        "Mon Livre\nContenu de la page deux.\n13",
        "Mon Livre\nContenu de la page trois.\n14",
    ]
    joined = "\n".join(_strip_repeated_lines(pages))
    assert "Mon Livre" not in joined  # en-tête répété supprimé
    assert "12" not in joined and "13" not in joined  # numéros de page supprimés
    assert "Contenu de la page deux." in joined  # contenu réel conservé
