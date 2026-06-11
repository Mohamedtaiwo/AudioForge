"""Tests du découpage de texte en segments."""

import pytest

from app.core.chunking import split_text


def test_empty_text_returns_no_chunks() -> None:
    assert split_text("") == []
    assert split_text("   \n\t  ") == []


def test_short_text_is_a_single_chunk() -> None:
    assert split_text("Bonjour le monde.", max_chars=100) == ["Bonjour le monde."]


def test_whitespace_is_normalized() -> None:
    assert split_text("Bonjour\n\n  le \t monde.") == ["Bonjour le monde."]


def test_chunks_respect_max_chars() -> None:
    text = "Première phrase courte. " * 50
    chunks = split_text(text, max_chars=80)
    assert len(chunks) > 1
    assert all(len(chunk) <= 80 for chunk in chunks)


def test_sentences_are_kept_together_when_possible() -> None:
    text = "Un. Deux. Trois. Quatre."
    assert split_text(text, max_chars=12) == ["Un. Deux.", "Trois.", "Quatre."]


def test_no_content_is_lost() -> None:
    text = "Alpha beta gamma. Delta epsilon zeta! Eta theta iota ?"
    chunks = split_text(text, max_chars=20)
    assert " ".join(chunks) == " ".join(text.split())


def test_oversized_sentence_is_split_on_spaces() -> None:
    text = "mot " * 100  # une seule « phrase » très longue
    chunks = split_text(text, max_chars=30)
    assert all(len(chunk) <= 30 for chunk in chunks)
    assert " ".join(chunks) == text.strip()


def test_giant_word_is_hard_split() -> None:
    word = "a" * 250
    chunks = split_text(word, max_chars=100)
    assert chunks == ["a" * 100, "a" * 100, "a" * 50]


def test_invalid_max_chars_raises() -> None:
    with pytest.raises(ValueError):
        split_text("texte", max_chars=0)
