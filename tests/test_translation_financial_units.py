"""Explicit currency/amount association, not general semantic evaluation."""
from copy import deepcopy

import pytest
import enhancements as ai


@pytest.fixture(autouse=True)
def clean_settings(monkeypatch):
    for key in ("LINKSCRIBE_TRANSLATION_MODEL", "LINKSCRIBE_TRANSLATION_BACKEND",
                "LINKSCRIBE_OLLAMA_MODEL", "LINKSCRIBE_OLLAMA_RETAIN_MODELS"):
        monkeypatch.delenv(key, raising=False)


def run(monkeypatch, original, translated, source="en", target="el"):
    segments = [{"start": 0.125, "end": 9.0, "speaker": "Speaker 1", "text": original}]
    before = deepcopy(segments)
    calls = []

    def reply(payload):
        calls.append(payload)
        return {"translations": [translated]}

    monkeypatch.setattr(ai, "_ollama", reply)
    try:
        return ai.translate_segments(segments, target, source)
    finally:
        assert segments == before
        assert len(calls) == 1


@pytest.mark.parametrize("original,translated,source,target", [
    ("The receipt is €12.50 and the transfer is 5000 sats.",
     "Η απόδειξη είναι 12,50 sats και η μεταφορά είναι 5000 ευρώ.", "en", "el"),
    ("The receipt is €12.50 for 2 items.",
     "Η απόδειξη είναι 12,50 για 2 είδη.", "en", "el"),
    ("The receipt is €12.50 for 2 items.",
     "Η απόδειξη είναι 12,50 για 2 ευρώ.", "en", "el"),
    ("The balance is -€12.50.", "Το υπόλοιπο είναι €12,50.", "en", "el"),
    ("The balance is €12.50.", "Το υπόλοιπο είναι -€12,50.", "en", "el"),
    ("The charge is $10 and the refund is $10.",
     "Η χρέωση είναι 10 δολάρια και η επιστροφή είναι 10 ευρώ.", "en", "el"),
    ("Η μεταφορά είναι 5000 sats και η χρέωση είναι £12,50.",
     "The transfer is 5000 pounds and the fee is 12.50 sats.", "el", "en"),
])
def test_changed_financial_units_or_signs_rejected(monkeypatch, original, translated, source, target):
    with pytest.raises(ai.EnhancementError, match="numeric value|financial amount"):
        run(monkeypatch, original, translated, source, target)


@pytest.mark.parametrize("original,translated,source,target", [
    ("The receipt is €12.50 and the transfer is 5,000 sats.",
     "Η μεταφορά είναι 5.000 σατόσι και η απόδειξη είναι 12,50 ευρώ.", "en", "el"),
    ("A separate donation was 3000 sats, not 30000 sats.",
     "Ένας χρηματικός δωρισμός ήταν 3.000 σάτ, όχι 30.000 σάτ.", "en", "el"),
    ("The balance is -€12.50.", "Το υπόλοιπο είναι -12,50 ευρώ.", "en", "el"),
    ("The balance is -€ 12.50.", "Το υπόλοιπο είναι €-12,50.", "en", "el"),
    ("Το υπόλοιπο είναι −€12,50.", "The balance is -12.50 EUR.", "el", "en"),
    ("The charge is $10 and the refund is $10.",
     "Η χρέωση είναι 10 δολάρια και η επιστροφή είναι 10 $.", "en", "el"),
    ("Η χρέωση είναι 12,50 £ και η μεταφορά 5000 sats.",
     "The fee is 12.50 pounds and the transfer is 5,000 satoshis.", "el", "en"),
    ("Η μεταφορά ήταν 5000 ΣΑΤΌΣ.", "The transfer was 5,000 sats.", "el", "en"),
    ("The transfer was 5000 sats.", "Η μεταφορά ήταν 5.000 ΣΆΤΣ.", "en", "el"),
    ("There were 2 sat down and 12 pounds of flour.",
     "Κάθισαν 2 και υπήρχαν 12 λίβρες αλεύρι.", "en", "el"),
    ("The total was 12.50 euros.", "Το σύνολο ήταν 12,50 €.", "en", "el"),
    ("The reference is BIP-110 and the range is 5-7 days.",
     "Ο κωδικός είναι BIP-110 και το εύρος είναι 5–7 ημέρες.", "en", "el"),
])
def test_equivalent_financial_notation_and_unrelated_numbers_pass(monkeypatch, original, translated, source, target):
    assert run(monkeypatch, original, translated, source, target) == [
        {"start": 0.125, "end": 9.0, "speaker": "Speaker 1", "text": translated}]


def test_currency_symbol_cannot_bind_two_consecutive_amounts():
    assert ai._financial_value_signature("12 € 5 sats", "en", explicit_only=True) == {
        ("euro", "", 12): 1, ("satoshi", "", 5): 1}


def test_long_unparseable_numeric_run_not_reinterpreted_as_shorter_amount():
    assert not ai._financial_value_signature("1 " * 20000 + "sats", "en", explicit_only=True)
