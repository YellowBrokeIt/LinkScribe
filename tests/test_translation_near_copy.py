"""Near-copy regression from actual ba789cf model output; alternate replies synthetic."""
from copy import deepcopy
import pytest
import enhancements as ai

SOURCE = "At the start of the community archive meeting, Maria counted 17 recorded interviews. Only 3 speakers had agreed to public release; the other recordings were still private. She wrote the number 42 on a yellow label to identify the storage box, not to count the interviews. The group agreed that a person's silence must never be treated as permission to publish.\n\nNikos brought the microphones on Tuesday and checked their cables before anyone began recording. He copied the original files to the local archive, but he did not erase them from the recorder. Eleni asked him to keep the original filenames because several speakers had mentioned those names in their written notes. A new title could be added separately without replacing the old one."
BROKEN = "At the start of the community archive meeting, Maria counted 1:17 recorded interviews. Only 3 speakers had agreed to public release; the other recordings were still private. She wrote the number 42 on a yellow label to identify the storage box, not to count the interviews. The group agreed that a person's silence must never be treated as permission to publish.\n\nNikos brought the microphones on Tuesday and checked their cables before anyone began recording. He copied the original files to the audio archive, but he did not erase them from the recorder. Eleni asked him to keep the original filenames because several speakers had mentioned those names in their written notes. A new title could be added separately without replacing the old one."
GREEK = ("Στην αρχή της συνάντησης του κοινοτικού αρχείου, η Μαρία μέτρησε 17 ηχογραφημένες συνεντεύξεις. "
         "Μόνο 3 ομιλητές είχαν συμφωνήσει στη δημόσια διάθεση· οι υπόλοιπες ηχογραφήσεις παρέμεναν ιδιωτικές. "
         "Έγραψε τον αριθμό 42 σε μια κίτρινη ετικέτα για την αναγνώριση του κουτιού αποθήκευσης, όχι για την καταμέτρηση των συνεντεύξεων. "
         "Η ομάδα συμφώνησε ότι η σιωπή ενός ανθρώπου δεν πρέπει ποτέ να θεωρείται άδεια δημοσίευσης.\n\n"
         "Ο Νίκος έφερε τα μικρόφωνα την Τρίτη και έλεγξε τα καλώδιά τους πριν αρχίσει κανείς να ηχογραφεί. "
         "Αντέγραψε τα αρχικά αρχεία στο τοπικό αρχείο, αλλά δεν τα διέγραψε από τη συσκευή ηχογράφησης. "
         "Η Ελένη του ζήτησε να διατηρήσει τα αρχικά ονόματα των αρχείων, επειδή αρκετοί ομιλητές τα είχαν αναφέρει στις γραπτές σημειώσεις τους. "
         "Ένας νέος τίτλος μπορούσε να προστεθεί χωριστά χωρίς να αντικαταστήσει τον παλιό.")


def segments(*texts):
    return [{"start": i, "end": i + 1, "text": text, "speaker": "Speaker 1"} for i, text in enumerate(texts)]


def install(monkeypatch, replies):
    for key in ("LINKSCRIBE_TRANSLATION_MODEL", "LINKSCRIBE_TRANSLATION_BACKEND", "LINKSCRIBE_OLLAMA_MODEL"):
        monkeypatch.delenv(key, raising=False)
    calls = []
    replies = iter(replies)
    def respond(payload):
        calls.append(deepcopy(payload))
        return {"translations": next(replies)}
    monkeypatch.setattr(ai, "_ollama", respond)
    return calls


def test_actual_near_copy_triggers_bounded_recovery(monkeypatch):
    source = segments(SOURCE)
    before = deepcopy(source)
    calls = install(monkeypatch, [[BROKEN], GREEK.split("\n\n")])
    assert ai.translate_segments(source, "el", "en") == segments(GREEK)
    assert len(calls) == 2 and source == before
    assert calls[1]["messages"][1] == {"role": "user", "content": SOURCE}
    assert "ακριβώς 2 παραγράφους" in calls[1]["messages"][0]["content"]
    assert calls[1]["response_schema"]["properties"]["translations"]["minItems"] == 2


def test_repeated_near_copy_stops(monkeypatch):
    calls = install(monkeypatch, [[BROKEN], BROKEN.split("\n\n")])
    with pytest.raises(ai.EnhancementError, match="substantially unchanged"):
        ai.translate_segments(segments(SOURCE), "el", "en")
    assert len(calls) == 2


def test_corrected_reply_still_checks_numbers(monkeypatch):
    calls = install(monkeypatch, [[BROKEN], GREEK.replace("17", "18").split("\n\n")])
    with pytest.raises(ai.EnhancementError, match="numeric value"):
        ai.translate_segments(segments(SOURCE), "el", "en")
    assert len(calls) == 2


def test_second_near_copy_shares_existing_retry(monkeypatch):
    calls = install(monkeypatch, [[SOURCE], [GREEK], [BROKEN]])
    with pytest.raises(ai.EnhancementError, match="substantially unchanged"):
        ai.translate_segments(segments(SOURCE, SOURCE), "el", "en")
    assert len(calls) == 3


def test_partial_copy_in_mixed_batch(monkeypatch):
    original = "The meeting starts tomorrow. " + "The room is ready and the team will check the equipment before the first interview begins."
    broken = original.replace("first", "last")
    assert ai._near_copied_translation_batch([original, "Hello"], [broken, "Γεια"], "en", "el")


@pytest.mark.parametrize("original,translated,source,target,expected", [
    (SOURCE, GREEK, "en", "el", False),
    (SOURCE, BROKEN, None, "el", False),
    (SOURCE, SOURCE, "en", "el", False),
    ("Room B-19", "Room B-20", "en", "el", False),
    (SOURCE, SOURCE.replace("17", "18"), "en", "el", True),
    (GREEK, GREEK.replace("Μαρία", "Ελένη"), "el", "en", True),
    (SOURCE, SOURCE.replace("local archive", "τοπικό αρχείο"), "en", "el", True),
    (SOURCE, SOURCE.replace("At the start of the community archive meeting", "Στην αρχή της συνάντησης του κοινοτικού αρχείου"), "en", "el", False),
])
def test_detector_controls(original, translated, source, target, expected):
    assert ai._near_copied_translation(original, translated, source, target) is expected


def test_final_guard_also_rejects_near_copy_from_other_backend():
    with pytest.raises(ai.EnhancementError, match="substantially unchanged"):
        ai._translation_result(segments(SOURCE), segments(BROKEN), "en", "el")

# The actual ad1df213 evaluation (artifact 15501020533) returned only the
# first paragraph of BROKEN on its recovery attempt. Its letter runs are an
# exact prefix of SOURCE, even though its first number changed from 17 to 1:17.
TRUNCATED_COPY = BROKEN.split("\n\n", 1)[0]


def test_actual_truncated_recovery_stops_before_translating_later_segments(monkeypatch):
    # The first segment is the exact observed request. The next segment forces
    # another request, which must not run after the unrecoverable first reply.
    # Keep the historical one-entry request exact, with a second separately
    # timed source segment waiting. Long bilingual segments now use separate
    # paragraph entries, covered by test_long_translation_paragraph_entries.
    source = segments(SOURCE, SOURCE)
    before = deepcopy(source)
    assert next(ai._translation_fragments(source[0]["text"], ai.MAX_JSON_TRANSLATION_INPUT_BYTES)).strip() == SOURCE
    calls = install(monkeypatch, [[BROKEN], [TRUNCATED_COPY, GREEK.split("\n\n")[1]], [GREEK]])
    with pytest.raises(ai.EnhancementError, match="substantially unchanged"):
        ai.translate_segments(source, "el", "en")
    assert len(calls) == 2
    assert source == before


@pytest.mark.parametrize("original,translated,source,target,expected", [
    (SOURCE, TRUNCATED_COPY, "en", "el", True),
    (SOURCE, SOURCE.split("\n\n", 1)[1], "en", "el", True),
    (SOURCE, "The group agreed that a person's silence must never be treated as permission to publish.", "en", "el", False),
    (SOURCE, GREEK.split("\n\n", 1)[0], "en", "el", False),
    (SOURCE, TRUNCATED_COPY + " Η ομάδα συμφώνησε ότι η δημοσίευση εκκρεμεί.", "en", "el", False),
    (GREEK, GREEK.split("\n\n", 1)[0], "el", "en", True),
    (SOURCE, TRUNCATED_COPY, None, "el", False),
    (SOURCE, TRUNCATED_COPY, "en", "en", False),
])
def test_truncated_copy_detector_controls(original, translated, source, target, expected):
    assert ai._near_copied_translation(original, translated, source, target) is expected


def test_initial_truncated_copy_can_use_existing_recovery(monkeypatch):
    calls = install(monkeypatch, [[TRUNCATED_COPY], GREEK.split("\n\n")])
    assert ai.translate_segments(segments(SOURCE), "el", "en") == segments(GREEK)
    assert len(calls) == 2
    assert calls[1]["messages"][1] == {"role": "user", "content": SOURCE}
    assert "ακριβώς 2 παραγράφους" in calls[1]["messages"][0]["content"]


def test_paragraph_retry_rejects_second_paragraph_copy(monkeypatch):
    calls = install(monkeypatch, [[BROKEN], [GREEK.split("\n\n")[0], SOURCE.split("\n\n")[1]]])
    with pytest.raises(ai.EnhancementError, match="substantially unchanged"):
        ai.translate_segments(segments(SOURCE), "el", "en")
    assert len(calls) == 2


def test_paragraph_retry_missing_entry_is_not_saved(monkeypatch):
    calls = install(monkeypatch, [[BROKEN], [GREEK]])
    with pytest.raises(ai.EnhancementError, match="expected number"):
        ai.translate_segments(segments(SOURCE), "el", "en")
    assert len(calls) == 2


def test_paragraph_retry_keeps_exact_separator(monkeypatch):
    separator = " \r\n \t\r\n\t"
    source = SOURCE.replace("\n\n", separator)
    calls = install(monkeypatch, [[BROKEN.replace("\n\n", separator)], GREEK.split("\n\n")])
    assert ai.translate_segments(segments(source), "el", "en") == segments(GREEK.replace("\n\n", separator))
    assert len(calls) == 2
    assert calls[1]["messages"][1]["content"] == source


def test_paragraph_retry_budget_and_boundary_controls():
    assert ai._near_copy_paragraph_retry("a\nb") is None
    assert ai._near_copy_paragraph_retry("a" * 480 + "\n\n" + "b" * 480) is None
    assert ai._near_copy_paragraph_retry("\n\n".join(["word"] * 13)) is None
    assert ai._near_copy_paragraph_retry("a\n\nb") == (["a", "b"], ["\n\n"])


@pytest.mark.parametrize("source,target,original,broken,translated,system_marker", [
    ("en", "el", SOURCE, BROKEN, GREEK, "ακριβώς 2 παραγράφους"),
    ("el", "en", GREEK.split("\n\n")[0].replace(" Η ομάδα", "\n\nΗ ομάδα"),
     GREEK.split("\n\n")[0].replace(" Η ομάδα", "\n\nΗ ομάδα").replace("17", "18"),
     SOURCE.split("\n\n")[0].replace(" The group", "\n\nThe group"), "exactly 2 source paragraphs"),
], ids=["en-el", "el-en"])
def test_raw_retry_real_transport_keeps_strict_schema_and_controls(
        monkeypatch, source, target, original, broken, translated, system_marker):
    import json
    calls = []
    for key in ("LINKSCRIBE_TRANSLATION_MODEL", "LINKSCRIBE_TRANSLATION_BACKEND",
                "LINKSCRIBE_OLLAMA_MODEL", "LINKSCRIBE_OLLAMA_RETAIN_MODELS"):
        monkeypatch.delenv(key, raising=False)
    def respond(path, payload, timeout):
        calls.append(deepcopy(payload))
        assert path == "/api/chat"
        if ai.is_ollama_control_request(payload):
            assert timeout == 5
            return {"done": True, "done_reason": "unload"}
        assert timeout == 240
        reply = [broken] if len(calls) == 1 else translated.split("\n\n")
        return {"done": True, "done_reason": "stop", "message": {
            "content": json.dumps({"translations": reply}, ensure_ascii=False)}}
    monkeypatch.setattr(ai, "local_ollama_json", respond)
    data = segments(original)
    before = deepcopy(data)
    assert ai.translate_segments(data, target, source) == segments(translated)
    assert data == before and len(calls) == 3
    first, retry, unload = calls
    assert retry["messages"][1] == {"role": "user", "content": original}
    assert system_marker in retry["messages"][0]["content"]
    assert "JSON input:" in first["messages"][1]["content"]
    assert first["model"] == retry["model"] == unload["model"]
    assert first["options"] == retry["options"] and first["think"] is retry["think"] is False
    assert retry["format"]["properties"]["translations"] == {
        "type": "array", "items": {"type": "string"}, "minItems": 2, "maxItems": 2}
    assert retry["format"]["required"] == ["translations"]
    assert retry["format"]["additionalProperties"] is False
