"""Recognized caption cues must not sever dependent speech from its antecedent."""
import copy

import pytest

import source_highlights as h


@pytest.mark.parametrize("antecedent,markers,dependent,language", [
    ("The draft price is 900 euros.", ["[music]", "[silence]"],
     "Correction: only 90 euros was approved, not 900 euros.", "en"),
    ("Η πρόταση έλεγε 900 ευρώ.", ["[Μουσική]", "(Θόρυβος)", "[Σιωπή]"],
     "Διόρθωση: εγκρίθηκαν μόνο 90 ευρώ, όχι 900 ευρώ.", "el"),
    ("Three cases passed the inspection.", ["[applause]", "[music]"],
     "The other two must not be delivered unless repaired.", "en"),
    ("Τρία κιβώτια πέρασαν τον έλεγχο.", ["[Γέλια]", "[Χειροκρότημα]"],
     "Άλλα δύο δεν πρέπει να παραδοθούν αν δεν επισκευαστούν.", "el"),
])
@pytest.mark.parametrize("joined", [False, True])
def test_dependent_excerpt_retains_speech_across_markers(antecedent, markers, dependent, language, joined):
    filler = "Routine archive report about transport and administration. " * 30
    texts = [filler] * 25 + [antecedent] + markers + [dependent] + [filler] * 25
    source = [{"start": i * 10, "end": i * 10 + 2, "text": text}
              for i, text in enumerate(texts)]
    last = 26 + len(markers)
    if joined:
        # Last marker shares the raw passage of the following speech.
        source[last - 1]["end"] = source[last]["start"]
    original = copy.deepcopy(source)
    result = h.select_highlights(source, language)
    h.validate_highlights(result, source)
    assert source == original
    assert any(set(range(25, last + 1)).issubset(e["segment_indices"])
               for e in result["excerpts"])
    assert any(e["text"] == "\n".join(source[i]["text"] for i in e["segment_indices"])
               for e in result["excerpts"] if last in e["segment_indices"])
    assert sum(len(e["text"].encode()) for e in result["excerpts"]) <= h.MAX_EXCERPT_BYTES


def test_unknown_marker_is_not_skipped():
    texts = ["Earlier unrelated topic.", "[operator speaks]", "Correction: the amount is 90 euros."]
    source = [{"start": i * 10, "end": i * 10 + 2, "text": text} for i, text in enumerate(texts)]
    assert h._passages(source) == [(0, 0), (1, 2)]


def test_independent_speech_does_not_merge_across_markers():
    texts = ["Earlier unrelated topic.", "[music]", "A new topic starts here."]
    source = [{"start": i * 10, "end": i * 10 + 2, "text": text} for i, text in enumerate(texts)]
    assert h._passages(source) == [(0, 0), (1, 1), (2, 2)]
