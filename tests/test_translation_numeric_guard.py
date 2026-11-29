"""Narrow English/Greek numeric preservation regressions; no model is invoked."""
from __future__ import annotations

import copy

import pytest

import enhancements as ai


@pytest.fixture(autouse=True)
def clean_translation_environment(monkeypatch):
    for name in (
        "LINKSCRIBE_TRANSLATION_MODEL",
        "LINKSCRIBE_TRANSLATION_BACKEND",
        "LINKSCRIBE_OLLAMA_MODEL",
        "LINKSCRIBE_OLLAMA_URL",
        "LINKSCRIBE_OLLAMA_THREADS",
        "LINKSCRIBE_OLLAMA_RETAIN_MODELS",
    ):
        monkeypatch.delenv(name, raising=False)


def translate(monkeypatch, source_text, translated_text, *, source_language="en", target="el"):
    source = [{
        "start": 0.125,
        "end": 1.25,
        "text": source_text,
        "speaker": "Speaker 1",
        "extra": {"preserve": True},
    }]
    before = copy.deepcopy(source)
    monkeypatch.setattr(ai, "_ollama", lambda _payload: {"translations": [translated_text]})
    try:
        result = ai.translate_segments(source, target, source_language)
    except ai.EnhancementError:
        assert source == before
        raise
    assert source == before
    return result


@pytest.mark.parametrize(
    "source_text,translated_text,source_language,target",
    [
        ("The total is €84.75.", "Το σύνολο είναι 84,75 €.", "en", "el"),
        ("The amount is 1,234.50.", "Το ποσό είναι 1.234,50.", "en", "el"),
        ("The count is 5,000.", "Ο αριθμός είναι 5.000.", "en", "el"),
        ("The price is 1000000.", "Η τιμή είναι 1.000.000.", "en", "el"),
        ("The price is 1,234.", "Η τιμή είναι 1.234.", "en", "el"),
        ("The price is 1.234.", "Η τιμή είναι 1,234.", "en", "el"),
        ("Η τιμή είναι 1.234,50.", "The price is 1,234.50.", "el", "en"),
        ("Η τιμή είναι 1,234.", "The price is 1.234.", "el", "en"),
        ("Use 5-7 days.", "Χρησιμοποιήστε 5–7 ημέρες.", "en", "el"),
        ("The code is BIP-110.", "Ο κωδικός είναι BIP-110.", "en", "el"),
        ("The loss is -7 units.", "Η απώλεια είναι −7 μονάδες.", "en", "el"),
        ("The meeting is at 08:30.", "Η συνάντηση είναι στις 8:30.", "en", "el"),
        ("The amount is 12.", "Το ποσό είναι ١٢.", "en", "el"),
    ],
)
def test_equivalent_english_greek_numeric_formats_are_accepted(
    monkeypatch, source_text, translated_text, source_language, target
):
    result = translate(
        monkeypatch,
        source_text,
        translated_text,
        source_language=source_language,
        target=target,
    )
    assert result[0]["text"] == translated_text
    assert result[0]["start"] == 0.125
    assert result[0]["speaker"] == "Speaker 1"
    assert result[0]["extra"] == {"preserve": True}


@pytest.mark.parametrize(
    "source_text,translated_text,source_language,target",
    [
        # This is the exact malformed amount observed in the retained Qwen run.
        ("The total is 5,000.", "Το σύνολο είναι 5,00.000.", "en", "el"),
        ("The price is 1,234.", "Η τιμή είναι 1,234.", "en", "el"),
        ("The price is 1.234.", "Η τιμή είναι 1.234.", "en", "el"),
        ("Η τιμή είναι 1,234.", "The price is 1,234.", "el", "en"),
        ("The total is €84.75.", "Το σύνολο είναι 84,7 €.", "en", "el"),
        ("The total is 5,000.", "Το σύνολο είναι πέντε χιλιάδες.", "en", "el"),
        ("No amount was stated.", "Δεν αναφέρθηκε ποσό 84,75.", "en", "el"),
        ("The loss is -7 units.", "Η απώλεια είναι 7 μονάδες.", "en", "el"),
        ("The total is 5,000.", "Το σύνολο είναι 5.000 και 20.", "en", "el"),
        ("The total is 12 and 12.", "Το σύνολο είναι 12.", "en", "el"),
    ],
)
def test_changed_ambiguous_added_or_dropped_numbers_are_rejected(
    monkeypatch, source_text, translated_text, source_language, target
):
    with pytest.raises(ai.EnhancementError, match="numeric value"):
        translate(
            monkeypatch,
            source_text,
            translated_text,
            source_language=source_language,
            target=target,
        )



def test_numeric_values_may_reorder_when_translation_reorders_clauses(monkeypatch):
    # This guard preserves the values and their counts; it does not judge which
    # value belongs to which clause or certify the meaning of the translation.
    result = translate(
        monkeypatch,
        "Maria saved 12 transcripts, not 21.",
        "Η Μαρία αποθήκευσε 21 απομαγνητοφωνήσεις, όχι 12.",
        source_language="en",
        target="el",
    )
    assert result[0]["text"] == "Η Μαρία αποθήκευσε 21 απομαγνητοφωνήσεις, όχι 12."

def test_unknown_source_uses_digit_groups_without_guessing_locale(monkeypatch):
    result = translate(
        monkeypatch,
        "The amount is 84.75.",
        "Το ποσό είναι 84,75.",
        source_language=None,
        target="el",
    )
    assert result[0]["text"] == "Το ποσό είναι 84,75."


def test_unknown_source_still_rejects_changed_digit_groups(monkeypatch):
    with pytest.raises(ai.EnhancementError, match="numeric value"):
        translate(
            monkeypatch,
            "The amount is 84.75.",
            "Το ποσό είναι 8475.",
            source_language=None,
            target="el",
        )


def test_guard_checks_every_segment(monkeypatch):
    source = [
        {"start": 0, "text": "The budget is 5,000."},
        {"start": 1, "text": "The fee is 84.75."},
    ]
    before = copy.deepcopy(source)
    monkeypatch.setattr(
        ai,
        "_ollama",
        lambda _payload: {"translations": ["Ο προϋπολογισμός είναι 5.000.", "Η χρέωση είναι 84,7."]},
    )
    with pytest.raises(ai.EnhancementError, match="numeric value"):
        ai.translate_segments(source, "el", "en")
    assert source == before
