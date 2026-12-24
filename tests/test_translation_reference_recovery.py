"""Exact retained code corruption, synthetic recoveries, unchanged final guards."""
from copy import deepcopy
import json

import pytest
import enhancements as ai


# Actual final request and response from artifact 15442418808.
SOURCE = ('Στο τέλος συμφώνησαν ότι η καταχώριση B-19 θα έμενε πρόχειρη μέχρι να την εγκρίνει η Ελένη. '
          'Αν δεν απαντούσε μέχρι τις 18:45 της Δευτέρας, θα περίμεναν· δεν θα θεωρούσαν τη σιωπή της αποδοχή. '
          'Το κόκκινο κουτί θα έμενε δίπλα στο παράθυρο και το μπλε βιβλίο θα επέστρεφε στην ιδιοκτήτριά του την Παρασκευή. '
          'Η Άννα θα ενημέρωνε τον κατάλογο μόνο μετά τον τελικό έλεγχο.')
BROKEN = ('At the end, they agreed that the B-1:9 recording would remain provisional until Elena approved it. '
          'If she did not respond by 18:45 on Monday, they would wait; they would not consider her silence as acceptance. '
          'The red box would stay next to the window, and the blue book would return to its owner on Friday. '
          'Anna would update the list only after the final check.')
GOOD = ('At the end, they agreed that entry B-19 would remain provisional until Eleni approved it. '
        'If she did not respond by 18:45 on Monday, they would wait; they would not consider her silence acceptance. '
        'The red box would stay next to the window and the blue book would return to its owner on Friday. '
        'Anna would update the catalog only after the final check.')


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


def test_actual_corruption_retries_with_reversible_mask(monkeypatch):
    calls = install(monkeypatch, [[BROKEN], [GOOD.replace("B-19", "[[LSREF_A]]")]])
    source = segments([SOURCE])
    before = deepcopy(source)
    assert ai.translate_segments(source, "en", "el") == segments([GOOD])
    assert source == before and len(calls) == 2
    assert calls[1]["messages"][1]["content"] == calls[0]["messages"][1]["content"].replace("B-19", "[[LSREF_A]]")
    assert calls[0]["response_schema"] == calls[1]["response_schema"]
    assert "Copy each [[LSREF_...]] marker verbatim" in calls[1]["messages"][0]["content"]
    assert "B-19" not in calls[1]["messages"][0]["content"]


def test_persistent_code_corruption_fails_marker_guard(monkeypatch):
    calls = install(monkeypatch, [[BROKEN], [BROKEN]])
    with pytest.raises(ai.EnhancementError, match="protected reference markers"):
        ai.translate_segments(segments([SOURCE]), "en", "el")
    assert len(calls) == 2


def test_recovered_code_does_not_bypass_other_numbers(monkeypatch):
    calls = install(monkeypatch, [[BROKEN], [GOOD.replace("B-19", "[[LSREF_A]]").replace("18:45", "18:54")]])
    with pytest.raises(ai.EnhancementError, match="numeric value"):
        ai.translate_segments(segments([SOURCE]), "en", "el")
    assert len(calls) == 2


def test_shared_retry_with_copy_and_no_replay(monkeypatch):
    monkeypatch.setattr(ai, "MAX_TRANSLATION_BATCH_ITEMS", 1)
    copied = "Η Άννα μίλησε με τους εθελοντές για την τελική έκδοση του καταλόγου."
    calls = install(monkeypatch, [[BROKEN], [GOOD.replace("B-19", "[[LSREF_A]]")], [copied]])
    with pytest.raises(ai.EnhancementError, match="original text unchanged"):
        ai.translate_segments(segments([SOURCE, copied]), "en", "el")
    assert len(calls) == 3
    assert calls[1]["messages"][1]["content"] == calls[0]["messages"][1]["content"].replace("B-19", "[[LSREF_A]]")
    assert calls[2]["messages"][1] != calls[1]["messages"][1]


def test_copy_first_leaves_no_code_retry(monkeypatch):
    monkeypatch.setattr(ai, "MAX_TRANSLATION_BATCH_ITEMS", 1)
    copied = "Η Άννα μίλησε με τους εθελοντές για την τελική έκδοση του καταλόγου."
    calls = install(monkeypatch, [[copied], ["Anna spoke with the volunteers about the final edition of the catalog."], [BROKEN]])
    with pytest.raises(ai.EnhancementError, match="protected reference markers"):
        ai.translate_segments(segments([copied, SOURCE]), "en", "el")
    assert len(calls) == 3
    assert "[[LSREF_A]]" in calls[-1]["messages"][1]["content"]


@pytest.mark.parametrize("reply, error", [
    (GOOD.replace("B-19", "[[LSREF_A]]"), None),
    (GOOD.replace("B-19", "[[LSREF_A]]").replace("18:45", "18:54"), "numeric value"),
    (GOOD.replace("B-19", "[[LSREF_A]][[LSREF_A]]"), "protected reference markers"),
    (GOOD.replace("B-19", "x[[LSREF_A]]"), "protected reference markers"),
    (GOOD.replace("B-19", "[[LSREF_A]]") + " [[other]]", "protected reference markers"),
    (GOOD, "protected reference markers"),
])
def test_spent_retry_protects_later_code_without_extra_call(monkeypatch, reply, error):
    monkeypatch.setattr(ai, "MAX_TRANSLATION_BATCH_ITEMS", 1)
    copied = "Η Άννα μίλησε με τους εθελοντές για την τελική έκδοση του καταλόγου."
    first = "Anna spoke with the volunteers about the final edition of the catalog."
    records = segments([copied, SOURCE])
    before = deepcopy(records)
    calls = install(monkeypatch, [[copied], [first], [reply]])
    if error:
        with pytest.raises(ai.EnhancementError, match=error):
            ai.translate_segments(records, "en", "el")
    else:
        assert ai.translate_segments(records, "en", "el") == segments([first, GOOD])
    assert records == before and len(calls) == 3
    assert "[[LSREF_A]]" in calls[-1]["messages"][1]["content"]
    assert "B-19" not in calls[-1]["messages"][1]["content"]
    assert calls[-1]["response_schema"] == calls[0]["response_schema"]


def test_long_fragment_retries_only_last_request_and_preserves_separator(monkeypatch):
    prefix = "Η Άννα διάβασε το κείμενο. " * 20
    source = segments([prefix + "\n\n" + SOURCE])
    fragments = [f.strip() for f in ai._translation_fragments(source[0]["text"], ai.MAX_JSON_TRANSLATION_INPUT_BYTES) if f.strip()]
    assert fragments[-1] == SOURCE
    prefix_replies = [["Anna read the text."] for _ in fragments[:-1]]
    calls = install(monkeypatch, prefix_replies + [[BROKEN], [GOOD.replace("B-19", "[[LSREF_A]]")]])
    result = ai.translate_segments(source, "en", "el")
    assert result[0]["text"].endswith("\n\n" + GOOD)
    assert len(calls) == len(fragments) + 1
    assert calls[-1]["messages"][1]["content"] == calls[-2]["messages"][1]["content"].replace("B-19", "[[LSREF_A]]")
    assert len({c["messages"][1]["content"] for c in calls[:-1]}) == len(fragments)


def test_reference_hint_retains_occurrence_counts_and_entry_ids():
    hint = ai._translation_reference_retry_hint(["Keep X-3 twice X-3.", "Keep B-019."],
                                               ["Κράτησε X-3.", "Κράτησε B-19."], [True, True], "en", "el")
    assert json.loads(hint.split("Required codes by input id: ")[1][:-2]) == [
        {"id": 0, "codes": ["X-3", "X-3"]}, {"id": 1, "codes": ["B-019"]}]


def test_no_hint_for_valid_codes_unknown_language_or_partial_edge():
    hint = ai._translation_reference_retry_hint
    assert not hint(["Keep X-3 and Y-4."], ["Κράτησε Y-4 και X-3."], [True], "en", "el")
    assert not hint(["Keep X-3"], ["Κράτησε X-4"], [False], "en", "el")
    assert not hint(["Keep X-3"], ["Κράτησε X-4"], [True], None, "el")
    assert not hint(["Keep 3-4 days."], ["Κράτησε 4 ημέρες."], [True], "en", "el")


def test_hint_size_is_bounded():
    assert not ai._translation_reference_retry_hint([" ".join(["AB-123456789012"] * 40)],
                                                   ["Κράτησε."], [True], "en", "el")


def test_mask_ledger_preserves_repeated_codes_and_entry_boundaries():
    masked, ledger = ai._protect_translation_reference_codes(
        ["Keep X-3 twice X-3.", "Keep B-019."], [True, True])
    assert masked == ["Keep [[LSREF_A]] twice [[LSREF_B]].", "Keep [[LSREF_C]]."]
    assert ai._restore_translation_reference_codes(
        ["Κράτησε [[LSREF_B]] και [[LSREF_A]].", "Κράτησε [[LSREF_C]]."], ledger
    ) == ["Κράτησε X-3 και X-3.", "Κράτησε B-019."]


@pytest.mark.parametrize("first,second", [
    ("missing", "[[LSREF_C]]"),
    ("[[LSREF_A]] [[LSREF_A]] [[LSREF_B]]", "[[LSREF_C]]"),
    ("[[LSREF_A]] [[LSREF_C]]", "[[LSREF_B]]"),
    ("[[LSREF_A]] [[lsref_b]]", "[[LSREF_C]]"),
    ("[[LSREF_A]] [[LSREF_B]] [[LSREF_Z]]", "[[LSREF_C]]"),
    ("[[LSREF_A]] [[LSREF_B]] X-3", "[[LSREF_C]]"),
])
def test_mask_ledger_rejects_lost_duplicated_moved_or_unknown_markers(first, second):
    _, ledger = ai._protect_translation_reference_codes(["X-3 X-3", "B-019"], [True, True])
    with pytest.raises(ai.EnhancementError, match="protected reference markers"):
        ai._restore_translation_reference_codes([first, second], ledger)


def test_masking_declines_source_collision_partial_edge_and_expanded_budget(monkeypatch):
    assert ai._protect_translation_reference_codes(["LSREF_A and X-3"], [True]) is None
    assert ai._protect_translation_reference_codes(["Keep X-3"], [False]) is None
    assert ai._protect_translation_reference_codes(["X-3 " * 27], [True]) is None
    monkeypatch.setattr(ai, "MAX_JSON_TRANSLATION_INPUT_BYTES", 40)
    assert ai._protect_translation_reference_codes(["Keep X-3 and Y-4."], [True]) is None


def test_masking_fallback_retains_original_hint_when_source_uses_reserved_text(monkeypatch):
    source = "Keep B-19 and LSREF documentation."
    good = "Κράτησε B-19 και την τεκμηρίωση LSREF."
    calls = install(monkeypatch, [["Κράτησε B-1:9 και την τεκμηρίωση LSREF."], [good]])
    assert ai.translate_segments(segments([source]), "el", "en") == segments([good])
    assert calls[0]["messages"][1] == calls[1]["messages"][1]
    assert "Required codes by input id:" in calls[1]["messages"][0]["content"]
