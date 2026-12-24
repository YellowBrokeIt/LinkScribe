"""Repeated Greek-origin name consistency, based on actual 7e6539a output."""
from copy import deepcopy

import enhancements as ai
import pytest
from test_translation_clipped_satoshi_unit import install, segments, settings


@pytest.mark.parametrize("before,after,expected", [
    ("Eleni asked him to keep the filenames. Eleni checked the text.",
     "Ηλένη του ζήτησε να κρατήσει τα ονόματα αρχείων. Ελένι έλεγξε το κείμενο.",
     "Ελένη του ζήτησε να κρατήσει τα ονόματα αρχείων. Ελένη έλεγξε το κείμενο."),
    ("Eleni arrived. Eleni spoke.", "Η Ελένη έφτασε. Ελένι μίλησε.",
     "Η Ελένη έφτασε. Ελένη μίλησε."),
    ("Eleni arrived. Eleni spoke.", "Eleni έφτασε. Ελένη μίλησε.",
     "Eleni έφτασε. Ελένη μίλησε."),
    ("Eleni arrived. Eleni spoke.", "Η Ελένη έφτασε. Η Ελένη μίλησε.",
     "Η Ελένη έφτασε. Η Ελένη μίλησε."),
    ("Eleni arrived.", "Ηλένη έφτασε.", "Ηλένη έφτασε."),
    ("Eleni arrived. Helen called Eleni.", "Ηλένη έφτασε. Η Ελένη κάλεσε Ελένι.",
     "Ηλένη έφτασε. Η Ελένη κάλεσε Ελένι."),
    ("Eleni arrived. Elena called Eleni.", "Ηλένη έφτασε. Έλενα κάλεσε Ελένι.",
     "Ηλένη έφτασε. Έλενα κάλεσε Ελένι."),
    ("Eleni arrived. Eleni spoke.", "Ηλένη έφτασε. Μίλησε.", "Ηλένη έφτασε. Μίλησε."),
    ("Eleni arrived. Eleni spoke.", "Ηλένη έφτασε. Ελένι μίλησε στην Ελένι.",
     "Ηλένη έφτασε. Ελένι μίλησε στην Ελένι."),
    ("Eleni arrived. Eleni spoke.", "Ηλένη έφτασε. Η Ελένια μίλησε.",
     "Ηλένη έφτασε. Η Ελένια μίλησε."),
])
def test_source_bound_repeated_name_spelling(before, after, expected):
    assert ai._restore_repeated_eleni(before, after) == expected


def test_complete_projection_preserves_metadata_and_original(monkeypatch):
    source = segments(["Eleni asked him to keep the filenames. Eleni checked the text."])
    original = deepcopy(source)
    observed = "Ηλένη του ζήτησε να κρατήσει τα ονόματα αρχείων. Ελένι έλεγξε το κείμενο."
    calls, controls = install(monkeypatch, [[observed]])
    expected = [{**source[0], "text": observed.replace("Ηλένη", "Ελένη").replace("Ελένι", "Ελένη")}]
    assert ai.translate_segments(source, "el", "en") == expected
    assert source == original and len(calls) == 1 and controls
