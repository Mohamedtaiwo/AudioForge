"""Tests du découpage en chapitres."""

from app.core.chapters import clean_title, split_into_chapters

BOOK = """Cet ouvrage pose le contexte dès les premières pages et reste assez long
pour être conservé comme préambule indépendant : on y présente le sujet, la
démarche suivie, ainsi que les remerciements d'usage, sur plusieurs lignes, de
manière à dépasser largement le seuil minimal de conservation du préambule.

Chapitre 1 : Les débuts
Contenu du premier chapitre.

Chapitre 2 : La suite
Contenu du deuxième chapitre.

Chapitre 3 : La fin
Contenu du troisième chapitre.
"""


def test_auto_detects_numbered_chapters() -> None:
    chapters = split_into_chapters(BOOK)
    titles = [chapter.title for chapter in chapters]
    assert "Introduction" in titles
    assert any(title.startswith("Chapitre 1") for title in titles)
    assert len([t for t in titles if t.startswith("Chapitre")]) == 3
    assert "Contenu du deuxième chapitre." in next(
        c.text for c in chapters if c.title.startswith("Chapitre 2")
    )


def test_short_preamble_is_dropped() -> None:
    text = "Avant.\n\nChapitre 1\nUn.\n\nChapitre 2\nDeux."
    chapters = split_into_chapters(text)
    assert [c.title for c in chapters] == ["Chapitre 1", "Chapitre 2"]


def test_named_headings() -> None:
    text = "Prologue\nDébut mystérieux.\n\nÉpilogue\nFin tragique."
    titles = [c.title for c in split_into_chapters(text)]
    assert titles == ["Prologue", "Épilogue"]


def test_no_chapters_returns_single() -> None:
    text = "Juste un paragraphe sans aucune structure de chapitre."
    chapters = split_into_chapters(text)
    assert len(chapters) == 1
    assert chapters[0].title == ""
    assert chapters[0].text == text


def test_custom_marker_overrides_auto() -> None:
    text = "SECTION Alpha\nUn.\n\nSECTION Beta\nDeux.\n\nSECTION Gamma\nTrois."
    chapters = split_into_chapters(text, marker="SECTION")
    assert [c.title for c in chapters] == ["SECTION Alpha", "SECTION Beta", "SECTION Gamma"]


def test_roman_numerals() -> None:
    text = "Chapitre I\nUn.\n\nChapitre II\nDeux."
    assert len(split_into_chapters(text)) == 2


def test_clean_title_sanitizes() -> None:
    assert clean_title("Chapitre 1 : Les débuts/fins") == "Chapitre 1 Les débuts fins"
    assert clean_title("   ") == "Chapitre"
    assert len(clean_title("x" * 200)) <= 70
