"""Normalisation du texte pour la synthèse vocale.

Piper lit mal les nombres, pourcentages, symboles, abréviations et acronymes.
On les transforme en mots prononçables **selon la langue de la voix** (fr/en).
Les langues non gérées sont renvoyées telles quelles (aucune dégradation).
"""

import re

from num2words import num2words

_SUPPORTED_LANGS = {"fr", "en"}

# Acronymes courants qu'il vaut mieux NE PAS épeler (lus comme des mots).
_ACRONYM_STOPLIST = {"OK", "OUI", "NON"}

_UNIT_WORDS: dict[str, dict[str, str]] = {
    "fr": {"%": "pour cent", "€": "euros", "$": "dollars", "£": "livres"},
    "en": {"%": "percent", "€": "euros", "$": "dollars", "£": "pounds"},
}

_SYMBOL_WORDS: dict[str, dict[str, str]] = {
    "fr": {"&": " et ", "+": " plus ", "=": " égale ", "@": " arobase ", "°": " degrés "},
    "en": {"&": " and ", "+": " plus ", "=": " equals ", "@": " at ", "°": " degrees "},
}

# (motif, remplacement) — appliqués en IGNORECASE.
_ABBREVIATIONS: dict[str, list[tuple[str, str]]] = {
    "fr": [
        (r"\bM\.(?=\s)", "Monsieur"),
        (r"\bMme\b", "Madame"),
        (r"\bMlle\b", "Mademoiselle"),
        (r"\bDr\b\.?", "Docteur"),
        (r"\bProf\b\.?", "Professeur"),
        (r"\betc\.", "et cetera"),
        (r"\bc\.-à-d\.", "c'est-à-dire"),
        (r"\bp\.\s?ex\.", "par exemple"),
        (r"\bcf\.", "confer"),
        (r"\benv\.", "environ"),
        (r"\bart\.", "article"),
        (r"[Nn]°", "numéro "),
    ],
    "en": [
        (r"\bMr\.", "Mister"),
        (r"\bMrs\.", "Missus"),
        (r"\bDr\.", "Doctor"),
        (r"\bProf\.", "Professor"),
        (r"\betc\.", "et cetera"),
        (r"\be\.g\.", "for example"),
        (r"\bi\.e\.", "that is"),
        (r"\bvs\.?", "versus"),
        (r"\bapprox\.", "approximately"),
    ],
}

# Espaces pouvant servir de séparateurs de milliers : normale, insécable, fine.
_GROUP_SPACES = "   "
_NUM_BODY = rf"-?\d[\d.,{_GROUP_SPACES}]*\d|-?\d"
_NUMBER_RE = re.compile(rf"(?<![\w.,])(?:{_NUM_BODY})")
_ACRONYM_RE = re.compile(r"\b[A-Z]{2,5}\b")


def language_code(language: str) -> str:
    """« fr_FR » / « en-US » -> « fr ». Chaîne vide si la langue n'est pas gérée."""
    base = re.split(r"[_-]", language)[0].lower() if language else ""
    return base if base in _SUPPORTED_LANGS else ""


def normalize_text(text: str, language: str) -> str:
    """Normalise `text` pour la voix de langue `language`. No-op si langue non gérée."""
    lang = language_code(language)
    if not lang:
        return text
    text = _expand_abbreviations(text, lang)
    text = _convert_units(text, lang)
    text = _convert_numbers(text, lang)
    text = _spell_acronyms(text)
    text = _replace_symbols(text, lang)
    return re.sub(r"[ \t]{2,}", " ", text)


def _expand_abbreviations(text: str, lang: str) -> str:
    for pattern, replacement in _ABBREVIATIONS[lang]:
        text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
    return text


def _convert_units(text: str, lang: str) -> str:
    """Nombres collés à %/€/$ -> « <nombre en mots> <unité> » (ordre correct fr+en)."""
    units = _UNIT_WORDS[lang]
    symbols = re.escape("".join(units))

    def after(match: re.Match[str]) -> str:
        return f"{_number_to_words(match.group(1), lang)} {units[match.group(2)]}"

    def before(match: re.Match[str]) -> str:
        return f"{_number_to_words(match.group(2), lang)} {units[match.group(1)]}"

    text = re.sub(rf"({_NUM_BODY})\s?([{symbols}])", after, text)
    text = re.sub(rf"([{symbols}])\s?({_NUM_BODY})", before, text)
    return text


def _convert_numbers(text: str, lang: str) -> str:
    return _NUMBER_RE.sub(lambda m: _number_to_words(m.group(0), lang), text)


def _number_to_words(raw: str, lang: str) -> str:
    cleaned = raw.strip().translate({ord(ch): None for ch in _GROUP_SPACES})
    if lang == "fr":
        cleaned = (
            cleaned.replace(".", "").replace(",", ".")
            if "," in cleaned
            else cleaned.replace(".", "")
        )
    else:
        cleaned = cleaned.replace(",", "")
    if not re.fullmatch(r"-?\d+(\.\d+)?", cleaned):
        return raw  # parsing incertain : on ne touche pas
    try:
        value: float | int = float(cleaned) if "." in cleaned else int(cleaned)
        return num2words(value, lang=lang)
    except (ValueError, NotImplementedError, OverflowError):
        return raw


def _spell_acronyms(text: str) -> str:
    def spell(match: re.Match[str]) -> str:
        token = match.group(0)
        return token if token in _ACRONYM_STOPLIST else " ".join(token)

    return _ACRONYM_RE.sub(spell, text)


def _replace_symbols(text: str, lang: str) -> str:
    for symbol, word in _SYMBOL_WORDS[lang].items():
        text = text.replace(symbol, word)
    return text
