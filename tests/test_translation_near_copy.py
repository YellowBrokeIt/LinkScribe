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
    calls = install(monkeypatch, [[BROKEN], [GREEK]])
    assert ai.translate_segments(source, "el", "en") == segments(GREEK)
    assert len(calls) == 2 and source == before
    assert calls[0]["messages"][1] == calls[1]["messages"][1]
    assert calls[0]["response_schema"] == calls[1]["response_schema"]


def test_repeated_near_copy_stops(monkeypatch):
    calls = install(monkeypatch, [[BROKEN], [BROKEN]])
    with pytest.raises(ai.EnhancementError, match="substantially unchanged"):
        ai.translate_segments(segments(SOURCE), "el", "en")
    assert len(calls) == 2


def test_corrected_reply_still_checks_numbers(monkeypatch):
    calls = install(monkeypatch, [[BROKEN], [GREEK.replace("17", "18")]])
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
