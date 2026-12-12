"""Observed distinct-name collapse; synthetic retry, never actual model approval."""
from copy import deepcopy
import json

import pytest
import enhancements as ai

# Actual source and rejected reply from artifact 15484291396.
SOURCE = ["Ο Νίκος έστειλε το κείμενο στην Ελένη, όχι στην Έλενα.",
          "Η Ελένη είναι η μεταφράστρια. Ο Νίκος κάνει την ηχογράφηση και η Έλενα ελέγχει τους υπότιτλους."]
BROKEN = ["Nick sent the text to Elena, not to Elena.",
          "Elena is the translator. Nick does the audio recording and Elena checks the subtitles."]
RECOVERED = ["Nikos sent the text to [[LSNAME_A]], not to [[LSNAME_B]].",
             "[[LSNAME_C]] is the translator. Nikos does the recording and [[LSNAME_D]] checks the subtitles."]
GOOD = ["Nikos sent the text to Eleni, not to Elena.",
        "Eleni is the translator. Nikos does the recording and Elena checks the subtitles."]


def segments(texts):
    return [{"start": i, "end": i + 1, "text": text, "speaker": "Speaker 2"} for i, text in enumerate(texts)]


@pytest.fixture(autouse=True)
def clean_settings(monkeypatch):
    for key in ("LINKSCRIBE_TRANSLATION_MODEL", "LINKSCRIBE_TRANSLATION_BACKEND",
                "LINKSCRIBE_OLLAMA_MODEL", "LINKSCRIBE_OLLAMA_RETAIN_MODELS"):
        monkeypatch.delenv(key, raising=False)


def install(monkeypatch, replies):
    calls = []
    replies = iter(replies)

    def reply(payload):
        calls.append(deepcopy(payload))
        return {"translations": next(replies)}

    monkeypatch.setattr(ai, "_ollama", reply)
    return calls


def test_actual_collapse_recovers_with_exact_source_names(monkeypatch):
    source = segments(SOURCE)
    before = deepcopy(source)
    calls = install(monkeypatch, [BROKEN, RECOVERED])
    assert ai.translate_segments(source, "en", "el") == segments(GOOD)
    assert source == before and len(calls) == 2
    assert calls[0]["response_schema"] == calls[1]["response_schema"]
    assert calls[0]["task"] == calls[1]["task"] == "translation"
    masked = json.loads(calls[1]["messages"][1]["content"].split("JSON input: ", 1)[1])
    assert [entry["text"] for entry in masked] == [
        "Ο Νίκος έστειλε το κείμενο στην [[LSNAME_A]], όχι στην [[LSNAME_B]].",
        "[[LSNAME_C]] είναι η μεταφράστρια. Ο Νίκος κάνει την ηχογράφηση και η [[LSNAME_D]] ελέγχει τους υπότιτλους."]
    assert "never put English 'the' before a name marker" in calls[1]["messages"][0]["content"]


@pytest.mark.parametrize("bad", [
    [RECOVERED[0].replace("[[LSNAME_A]]", "Elena"), RECOVERED[1]],
    [RECOVERED[0] + " [[LSNAME_A]]", RECOVERED[1]],
    [RECOVERED[0].replace("[[LSNAME_A]]", "[[LSNAME_C]]"), RECOVERED[1]],
    [RECOVERED[0].replace("[[LSNAME_A]]", "[[lsname_a]]"), RECOVERED[1]],
    [RECOVERED[0] + " [[LSNAME_Z]]", RECOVERED[1]],
    [RECOVERED[0] + " Elena", RECOVERED[1]],
    [RECOVERED[0], RECOVERED[1] + " Helen"],
])
def test_bad_markers_or_extra_names_fail_closed(monkeypatch, bad):
    calls = install(monkeypatch, [BROKEN, bad])
    source = segments(SOURCE)
    before = deepcopy(source)
    with pytest.raises(ai.EnhancementError, match="protected personal-name markers") as exc:
        ai.translate_segments(source, "en", "el")
    assert "collapsed distinct Greek personal names" in str(exc.value)
    assert source == before and len(calls) == 2


@pytest.mark.parametrize("bad", [BROKEN, [], ["Incomplete response"]])
def test_failed_name_recovery_retains_both_diagnostics(monkeypatch, bad):
    calls = install(monkeypatch, [BROKEN, bad])
    source = segments(SOURCE)
    before = deepcopy(source)
    with pytest.raises(ai.EnhancementError, match="collapsed distinct Greek personal names") as exc:
        ai.translate_segments(source, "en", "el")
    expected = "protected personal-name markers" if bad == BROKEN else "expected number of translations"
    assert expected in str(exc.value)
    assert source == before and len(calls) == 2


def test_restored_names_still_pass_existing_article_guard(monkeypatch):
    calls = install(monkeypatch, [BROKEN, [RECOVERED[0], "The " + RECOVERED[1]]])
    with pytest.raises(ai.EnhancementError, match="Greek personal-name article as English 'the'"):
        ai.translate_segments(segments(SOURCE), "en", "el")
    assert len(calls) == 2


def test_no_recovery_for_correct_translation_or_non_whole_segments():
    protect = ai._protect_collapsed_greek_names
    assert protect(SOURCE, GOOD, [True, True], "el", "en") is None
    assert protect(SOURCE, BROKEN, [False, True], "el", "en") is None
    assert protect(SOURCE, BROKEN, [True, True], None, "en") is None
    assert protect(SOURCE, BROKEN, [True, True], "en", "el") is None
    assert protect([SOURCE[0] + " Ελένη!", SOURCE[1]], BROKEN, [True, True], "el", "en") is None
    assert protect([SOURCE[0] + " LSNAME", SOURCE[1]], BROKEN, [True, True], "el", "en") is None


def test_masking_declines_expanded_input_budget(monkeypatch):
    monkeypatch.setattr(ai, "MAX_JSON_TRANSLATION_INPUT_BYTES", 10)
    assert ai._protect_collapsed_greek_names(SOURCE, BROKEN, [True, True], "el", "en") is None


def test_single_shared_retry_is_not_available_after_copy_recovery(monkeypatch):
    monkeypatch.setattr(ai, "MAX_TRANSLATION_BATCH_ITEMS", 1)
    copied = "Η Άννα μίλησε με τους εθελοντές για την τελική έκδοση του καταλόγου."
    calls = install(monkeypatch, [[copied], ["Anna spoke with the volunteers about the final edition of the catalog."], [BROKEN[0]]])
    with pytest.raises(ai.EnhancementError, match="collapsed distinct Greek personal names"):
        ai.translate_segments(segments([copied, SOURCE[0]]), "en", "el")
    assert len(calls) == 3


@pytest.mark.parametrize("subject,expected", [
    ("Η Ελένη είναι η μεταφράστρια.", "[[LSNAME_C]] είναι η μεταφράστρια."),
    ("Η Ελένη ήταν η μεταφράστρια.", "[[LSNAME_C]] ήταν η μεταφράστρια."),
    ("Η Ελένη μίλησε.", "Η [[LSNAME_C]] μίλησε."),
    ("Στην Ελένη είναι το γράμμα.", "Στην [[LSNAME_C]] είναι το γράμμα."),
    ("Σήμερα η Ελένη είναι εδώ.", "Σήμερα η [[LSNAME_C]] είναι εδώ."),
    ("Η Ελένη είναιπαράδειγμα.", "Η [[LSNAME_C]] είναιπαράδειγμα."),
])
def test_protected_subject_preserves_case_and_prepositions(subject, expected):
    masked, ledger = ai._protect_collapsed_greek_names(
        [SOURCE[0], subject], [BROKEN[0], "Elena is here."], [True, True], "el", "en")
    assert masked[0] == "Ο Νίκος έστειλε το κείμενο στην [[LSNAME_A]], όχι στην [[LSNAME_B]]."
    assert masked[1] == expected
    assert ledger[1] == [("[[LSNAME_C]]", "Eleni")]
