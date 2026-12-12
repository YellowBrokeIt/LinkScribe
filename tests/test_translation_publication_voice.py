"""Development-case regression from actual QA 48397445180, plus controls."""
from copy import deepcopy

import enhancements as ai
import pytest

SOURCE = "Anna will publish the video only if Giannis approves the text."
OBSERVED = "Anna θα δημοσιαστεί το βίντεο μόνο αν Γιάννης εγκρίνει το κείμενο."


def segments(*texts):
    return [{"start": i, "end": i + 1, "text": text} for i, text in enumerate(texts)]


@pytest.mark.parametrize("before,after", [
    (SOURCE, OBSERVED),
    (SOURCE, "Η Άννα θα δημοσιευτεί το βίντεο μόνο αν ο Γιάννης εγκρίνει το κείμενο."),
    ("Maria will publish the article.", "Η Μαρία θα δημοσιευθεί το άρθρο."),
    ("Nina will publish the photo.", "Η Νίνα θα δημοσιοποιηθεί τη φωτογραφία."),
])
def test_active_publisher_passive_object_conflict(before, after):
    original, translated = segments(before), segments(after)
    unchanged = deepcopy((original, translated))
    with pytest.raises(ai.EnhancementError, match="named publisher with the published object"):
        ai._translation_result(original, translated, "en", "el")
    assert (original, translated) == unchanged


@pytest.mark.parametrize("before,after", [
    (SOURCE, "Η Άννα θα δημοσιεύσει το βίντεο μόνο αν ο Γιάννης εγκρίνει το κείμενο."),
    (SOURCE, "Το βίντεο θα δημοσιευτεί από την Άννα μόνο αν ο Γιάννης εγκρίνει το κείμενο."),
    (SOURCE, "Η Άννα θα αναρτήσει το βίντεο μόνο αν ο Γιάννης εγκρίνει το κείμενο."),
    ("Anna said the video will be published.", "Η Άννα είπε ότι θα δημοσιευτεί το βίντεο."),
    ("The video will be published tomorrow.", "Το βίντεο θα δημοσιευτεί αύριο."),
    ("Anna will publish the video. Maria will publish the text.",
     "Η Άννα θα δημοσιεύσει το βίντεο. Η Μαρία θα δημοσιεύσει το κείμενο."),
    ("Anna will publish the video.", "Αύριο θα δημοσιευτεί το βίντεο από την Άννα."),
])
def test_correct_or_ambiguous_passive_paraphrase_not_rejected(before, after):
    assert ai._translation_result(segments(before), segments(after), "en", "el") == segments(after)


def test_request_local_publication_hint_and_actual_bad_response(monkeypatch):
    monkeypatch.delenv("LINKSCRIBE_TRANSLATION_BACKEND", raising=False)
    monkeypatch.delenv("LINKSCRIBE_TRANSLATION_MODEL", raising=False)
    monkeypatch.delenv("LINKSCRIBE_OLLAMA_MODEL", raising=False)
    requests = []
    second = "If Giannis does not answer by Friday, Anna will wait until Monday."
    observed_second = "Αν Γιάννης δεν απαντήσει μέχρι Παρασκευή, η Ανα θα περιμένει μέχρι Δευτέρα."
    corrected = "Η Άννα θα δημοσιεύσει το βίντεο μόνο αν ο Γιάννης εγκρίνει το κείμενο."
    replies = [OBSERVED, observed_second]

    def reply(payload):
        requests.append(deepcopy(payload))
        return {"translations": replies[:]}

    monkeypatch.setattr(ai, "_ollama", reply)
    original = segments(SOURCE, second)
    untouched = deepcopy(original)
    with pytest.raises(ai.EnhancementError, match="named publisher with the published object"):
        ai.translate_segments(original, "el", "en")
    assert len(requests) == 1
    assert "Publication voice:" in requests[0]["messages"][0]["content"]
    assert SOURCE in requests[0]["messages"][1]["content"]
    replies[0] = corrected
    assert ai.translate_segments(original, "el", "en") == segments(corrected, observed_second)
    assert len(requests) == 2 and original == untouched
    for other in ("The video will be published.", "Anna has a publication.", second):
        assert "Publication voice:" not in ai._translation_context_guidance(segments(other), "en", "el")
    assert "Publication voice:" not in ai._translation_context_guidance(segments(SOURCE), "el", "en")
