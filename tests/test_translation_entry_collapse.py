"""Actual speaker-fragment native reply replay; no new model inference."""
from copy import deepcopy
import json
import pytest
import enhancements as ai

# Actual first request source and raw-retry response from artifact 16573639537
# (run 48888566440, commit 4af0658); source is the retained CC BY 4.0 reading.
SOURCE = ["There", "is no danger of the modern commentators on the Thimeas falling into the absurdities",
          "of the Neoplatonists.", "Jack would become Eva's happy husband", "and", "would remain amidst",
          "the", "hurried duties of", "the eager world.", "In the present day,", "we",
          "are well aware that an ancient philosopher is to be interpreted"]
COLLAPSED = ["Υπάρχει", "δεν υπάρχει", "κίνδυνος", "των", "των", "αναλλοίωτων",
             "των", "των", "μέσω", "των", "αναλλοίωτων", "των"]
# Constructed regression control, not a model-quality result.
GREEK = ["Υπάρχει", "κανένας κίνδυνος οι σύγχρονοι σχολιαστές του Θιμαία να πέσουν στις παραλογίες",
         "των Νεοπλατωνικών.", "Ο Τζακ θα γινόταν ο ευτυχισμένος σύζυγος της Εύας", "και", "θα παρέμενε ανάμεσα",
         "στα", "βιαστικά καθήκοντα του", "ανυπόμονου κόσμου.", "Σήμερα,", "εμείς",
         "γνωρίζουμε καλά ότι ένας αρχαίος φιλόσοφος πρέπει να ερμηνεύεται"]


def segments(texts):
    return [{"start": i, "end": i + 1, "speaker": "Unknown speaker" if i % 2 else "Speaker 1", "text": text}
            for i, text in enumerate(texts)]


def test_native_bad_reply_rejected_even_without_later_copied_batch(monkeypatch):
    calls = []
    replies = iter([SOURCE, COLLAPSED, ["Αυτό το μεταγενέστερο απόσπασμα δεν πρέπει να σταλεί."]])
    def transport(path, payload=None, timeout=1.5):
        calls.append(deepcopy(payload))
        if ai.is_ollama_control_request(payload):
            return {"done": True, "done_reason": "unload"}
        return {"done": True, "done_reason": "stop", "message": {
            "content": json.dumps({"translations": next(replies)})}}
    monkeypatch.setenv("LINKSCRIBE_TRANSLATION_MODEL", "qwen3:4b")
    monkeypatch.setenv("LINKSCRIBE_OLLAMA_THREADS", "4")
    monkeypatch.setenv("LINKSCRIBE_TRANSLATION_BACKEND", "ollama")
    monkeypatch.delenv("LINKSCRIBE_OLLAMA_RETAIN_MODELS", raising=False)
    monkeypatch.setattr(ai, "local_ollama_json", transport)
    source = segments(SOURCE + ["This later source passage must not be sent."])
    before = deepcopy(source)
    with pytest.raises(ai.EnhancementError, match="collapsed multiple substantial"):
        ai.translate_segments(source, "el", "en")
    assert source == before
    inference = [call for call in calls if not ai.is_ollama_control_request(call)]
    assert len(inference) == 2
    assert inference[0]["options"] == inference[1]["options"]
    assert ai.is_ollama_control_request(calls[-1])


def test_whole_result_guard_also_rejects_bad_alternative_backend():
    with pytest.raises(ai.EnhancementError, match="collapsed multiple substantial"):
        ai._translation_result(segments(SOURCE), segments(COLLAPSED), "en", "el")


def test_reverse_direction_rejects_distinct_substantial_entries():
    source = ["Οι σύγχρονοι αναγνώστες δεν πρέπει ποτέ να χάνουν τις λέξεις της αρχικής πρότασης.",
              "Σήμερα γνωρίζουμε πολύ καλά ότι πρέπει να διατηρούμε το νόημα του αρχικού κειμένου."]
    with pytest.raises(ai.EnhancementError, match="collapsed multiple substantial"):
        ai._check_translation_entry_collapse(source, ["the", "yes"], "el", "en")


@pytest.mark.parametrize("source,output,src,dst", [
    (SOURCE, GREEK, "en", "el"),
    ([SOURCE[1], SOURCE[11]], [COLLAPSED[1], GREEK[11]], "en", "el"),
    ([SOURCE[1], SOURCE[1].upper()], ["ναι", "ναι"], "en", "el"),
    (["Good morning", "Thank you", "No problem"], ["Καλημέρα", "Ευχαριστώ", "Εντάξει"], "en", "el"),
    (SOURCE, COLLAPSED, None, "el"),
    (SOURCE, COLLAPSED, "en", "en"),
    ([SOURCE[1], SOURCE[11]], ["123 ναι", "ναι"], "en", "el"),
    ([SOURCE[1] + " ελληνικά", SOURCE[11]], ["ναι", "ναι"], "en", "el"),
])
def test_conservative_negative_controls(source, output, src, dst):
    ai._check_translation_entry_collapse(source, output, src, dst)
