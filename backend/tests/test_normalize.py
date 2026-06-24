"""Tests de la normalisation du texte pour la synthèse vocale."""

from app.core.normalize import language_code, normalize_text


def test_language_code() -> None:
    assert language_code("fr_FR") == "fr"
    assert language_code("en-US") == "en"
    assert language_code("en") == "en"
    assert language_code("de_DE") == ""  # non géré
    assert language_code("") == ""


def test_unsupported_language_is_noop() -> None:
    original = "15 % en 2026 avec des KPI"
    assert normalize_text(original, "de_DE") == original


def test_percentage_fr() -> None:
    assert normalize_text("Croissance de 15 %.", "fr_FR") == "Croissance de quinze pour cent."


def test_percentage_en() -> None:
    assert normalize_text("Growth of 15%.", "en_US") == "Growth of fifteen percent."


def test_thousands_separator() -> None:
    assert "mille deux cent trente-quatre" in normalize_text("1 234 employés", "fr_FR")
    assert "one thousand" in normalize_text("1,234 employees", "en_US")


def test_decimal_fr_uses_comma() -> None:
    assert "trois virgule" in normalize_text("3,14", "fr_FR")


def test_currency_order_is_number_then_unit() -> None:
    assert normalize_text("5 €", "fr_FR") == "cinq euros"
    assert normalize_text("$5", "en_US") == "five dollars"


def test_year_is_spoken() -> None:
    assert "deux mille vingt-six" in normalize_text("en 2026", "fr_FR")


def test_acronyms_are_spelled_out() -> None:
    out = normalize_text("Les KPI et le ROI", "fr_FR")
    assert "K P I" in out
    assert "R O I" in out


def test_acronym_stoplist_preserved() -> None:
    assert "OK" in normalize_text("C'est OK", "fr_FR")


def test_abbreviations_fr() -> None:
    assert "Monsieur" in normalize_text("M. Dupont", "fr_FR")
    assert "par exemple" in normalize_text("p. ex. ceci", "fr_FR")
    assert "et cetera" in normalize_text("pommes, etc.", "fr_FR")


def test_abbreviations_en() -> None:
    assert "Mister" in normalize_text("Mr. Smith", "en_US")
    assert "for example" in normalize_text("e.g. this", "en_US")


def test_symbols() -> None:
    assert " et " in normalize_text("Pierre & Paul", "fr_FR")
    assert " and " in normalize_text("Tom & Jerry", "en_US")


def test_plain_text_untouched() -> None:
    sentence = "Bonjour, ceci est une phrase normale."
    assert normalize_text(sentence, "fr_FR") == sentence
