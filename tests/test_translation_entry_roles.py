"""A correct reference code must not conceal a changed entity type."""
from copy import deepcopy

import pytest
import enhancements as ai
from test_translation_reference_recovery import SOURCE, GOOD, install, segments


# Actual final passage at d237771, artifact 15750290681.
ACTUAL = ("At the end, they agreed that the recording B-19 would remain provisional until Elena approved it. "
          "If she did not respond by 18:45 on Monday, they would wait; they would not consider her silence as acceptance. "
          "The red box would stay next to the window, and the blue book would return to its owner on Friday. "
          "Anna would update the list only after the final check.")


@pytest.mark.parametrize("reply", [ACTUAL, ACTUAL.replace("recording B-19", "B-19 recording")])
def test_actual_entry_entity_type_change_rejected(reply):
    with pytest.raises(ai.EnhancementError, match="entry into a recording"):
        ai._translation_result(segments([SOURCE]), segments([reply]), "el", "en")


@pytest.mark.parametrize("source, target", [
    ("Η καταχώριση K-12 είναι πρόχειρη.", "The entry K-12 is a draft."),
    ("Η καταχώριση K-12 είναι πρόχειρη.", "Record K-12 is a draft."),
    ("Η καταχώριση K-12 και η ηχογράφηση R-2 ελέγχθηκαν.", "Entry K-12 and recording R-2 were checked."),
    ("Η ηχογράφηση K-12 είναι πρόχειρη.", "Recording K-12 is a draft."),
    ("Η καταχώριση K-12 αφορά την ηχογράφηση K-12.", "Entry K-12 refers to recording K-12."),
    ("Η καταχώριση K-12 αφορά την ηχογράφηση.", "Entry K-12 concerns the recording."),
    ("Η καταχώριση K-12 είναι πρόχειρη και καταγράφει τη συνεδρίαση.",
     "The entry K-12 recording the meeting is a draft."),
])
def test_unambiguous_valid_and_ambiguous_contexts_remain_allowed(source, target):
    before, after = segments([source]), segments([target])
    assert ai._translation_result(before, after, "el", "en") == after


@pytest.mark.parametrize("source, expected", [
    ("Η καταχώριση AB-13 παραμένει πρόχειρη.", True),
    ("Το όνομα της καταχώρισης AB-13 άλλαξε.", True),
    ("Η καταχώριση AB-13 είναι πρόχειρη.", True),
    ("Η ηχογράφηση AB-13 παραμένει πρόχειρη.", False),
    ("Η καταχώριση AB-13 αφορά την ηχογράφηση AB-13.", False),
    ("Η καταχώριση AB-13:2 είναι πρόχειρη.", False),
])
def test_guidance_is_source_scoped(source, expected):
    assert bool(ai._translation_entry_guidance([source], "el", "en")) == expected
    assert not ai._translation_entry_guidance([source], "en", "el")
    assert not ai._translation_entry_guidance([source], None, "en")


def test_spent_retry_hint_survives_masking(monkeypatch):
    for key in ("LINKSCRIBE_TRANSLATION_MODEL", "LINKSCRIBE_TRANSLATION_BACKEND", "LINKSCRIBE_OLLAMA_MODEL"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(ai, "MAX_TRANSLATION_BATCH_ITEMS", 1)
    copied = "Η Άννα μίλησε με τους εθελοντές για την τελική έκδοση του καταλόγου."
    first = "Anna spoke with the volunteers about the final edition of the catalog."
    calls = install(monkeypatch, [[copied], [first], [GOOD.replace("B-19", "[[LSREF_A]]")]])
    before = segments([copied, SOURCE])
    original = deepcopy(before)
    assert ai.translate_segments(before, "en", "el") == segments([first, GOOD])
    assert before == original and len(calls) == 3
    assert all("An explicitly named" not in call["messages"][0]["content"] for call in calls[:2])
    assert "An explicitly named" in calls[2]["messages"][0]["content"]
    assert "[[LSREF_A]]" in calls[2]["messages"][1]["content"]
    assert calls[2]["response_schema"] == calls[0]["response_schema"]
