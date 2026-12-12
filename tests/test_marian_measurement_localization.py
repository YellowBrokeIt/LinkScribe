"""Conservative copied-measurement localization at the optional Marian boundary."""
from copy import deepcopy

import pytest

import enhancements as ai
import marian_translation as mt


# Actual retained Marian paragraph-context output, artifact 16600560099.
SOURCE = [
    {"start": 0.75, "end": 8.0, "speaker": "Speaker 6", "text":
     "The digital scale displays 0.875 g, not 8.75 g. The handwritten label repeats the smaller reading."},
    {"start": 8.0, "end": 15.25, "speaker": "Speaker 6", "text":
     "The sample used 45.6 ml of distilled water. This was a measured volume, not an estimate of its weight."},
]
OBSERVED = [
    {**SOURCE[0], "text": "Η ψηφιακή κλίμακα εμφανίζει 0.875 g, όχι 8.75 g. Η χειρόγραφη ετικέτα επαναλαμβάνει τη μικρότερη ανάγνωση."},
    {**SOURCE[1], "text": "Το δείγμα χρησιμοποίησε 45,6 ml απεσταγμένου νερού. Αυτός ήταν μετρημένος όγκος, όχι εκτίμηση του βάρους του."},
]


def test_actual_copied_measurement_replay_preserves_other_text_and_metadata():
    before = deepcopy((SOURCE, OBSERVED))
    with pytest.raises(ai.EnhancementError, match="numeric value"):
        ai._translation_result(SOURCE, OBSERVED, "en", "el")
    corrected = [{**result, "text": mt._localize_copied_measurements(src["text"], result["text"], "en", "el")}
                 for src, result in zip(SOURCE, OBSERVED)]
    assert corrected == [{**OBSERVED[0], "text": OBSERVED[0]["text"].replace("0.875 g", "0,875 g")}, OBSERVED[1]]
    assert ai._translation_result(SOURCE, corrected, "en", "el") == corrected
    assert (SOURCE, OBSERVED) == before


@pytest.mark.parametrize("source,target,original,translated,expected", [
    ("en", "el", "0.875 g", "0.875 g", "0,875 g"),
    ("el", "en", "0,875 g", "0,875 g", "0.875 g"),
    ("en", "el", "0.012 ml", "0.012\u202fml", "0,012\u202fml"),
    ("en", "el", "0.123 kg and 0.456 ml", "0.456 ml και 0.123 kg", "0,456 ml και 0,123 kg"),
    ("en", "el", "0.875 g", "0,875 g", "0,875 g"),
    ("en", "el", "0.875 g", "0.876 g", "0.876 g"),
    ("en", "el", "0.875 g", "0.875 kg", "0.875 kg"),
    ("en", "el", "0.875 g", "0.875 grams", "0.875 grams"),
    ("en", "el", "0.875 g", "0.875 g/mL", "0.875 g/mL"),
    ("en", "el", "0.875 g", "0.875 g·cm", "0.875 g·cm"),
    ("en", "el", "0.875 g", "0.875 g.cm", "0.875 g.cm"),
    ("en", "el", "0.875 g", "0.875 g και 0.875 g", "0.875 g και 0.875 g"),
    ("en", "el", "0.875 g and code 0.875", "0.875 g", "0.875 g"),
    ("en", "el", "0.875 g and version 0.000.875", "0.875 g", "0.875 g"),
    ("en", "el", "A-0.875 g", "0.875 g", "0.875 g"),
    ("en", "el", "1.875 g", "1.875 g", "1.875 g"),
    ("en", "el", "0,875 g", "0,875 g", "0,875 g"),
    ("en", "el", "0.875 g", "«0.875 g»", "«0.875 g»"),
    ("en", "el", 'The label says "0.875 g"', "0.875 g", "0.875 g"),
    ("en", "el", "0.875 g", "0.875 g. τέλος", "0,875 g. τέλος"),
    ("en", "en", "0.875 g", "0.875 g", "0.875 g"),
])
def test_localization_boundaries(source, target, original, translated, expected):
    assert mt._localize_copied_measurements(original, translated, source, target) == expected


def test_application_marian_boundary_localizes_before_unchanged_guard(monkeypatch):
    class Characters:
        def encode(self, text, out_type=str):
            return list(text)

    monkeypatch.setenv("LINKSCRIBE_TRANSLATION_BACKEND", "marian")
    monkeypatch.setattr(mt, "_load_model", lambda *args: (object(), Characters(), Characters()))
    monkeypatch.setattr(mt, "release_model", lambda: None)
    calls = []

    def infer(*args):
        calls.extend(args[-1])
        return ["Η ζυγαριά δείχνει 0.875 g." for _ in args[-1]]

    monkeypatch.setattr(mt, "_translate_batch", infer)
    source = [{"start": 1, "end": 2, "speaker": "Speaker 1", "text": "The scale reads 0.875 g."}]
    before = deepcopy(source)
    assert ai.translate_segments(source, "el", "en") == [{**source[0], "text": "Η ζυγαριά δείχνει 0,875 g."}]
    assert source == before and calls == [source[0]["text"]]


def test_another_numeric_error_is_not_hidden():
    source = [{"text": "The scale reads 0.875 g, not 8.75 g."}]
    bad = "Η ζυγαριά δείχνει 0.875 g, όχι 87.5 g."
    result = [{"text": mt._localize_copied_measurements(source[0]["text"], bad, "en", "el")}]
    with pytest.raises(ai.EnhancementError, match="numeric value"):
        ai._translation_result(source, result, "en", "el")
