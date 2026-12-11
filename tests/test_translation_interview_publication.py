"""Actual archive request 12 (zero-based), artifact 16489534914.
The original response and restored reference are captured inference evidence;
corrected alternatives and edge cases are synthetic, not new inference.
"""
from copy import deepcopy
import enhancements as ai
import pytest
from test_translation_near_copy import install, segments

SOURCE = 'The final decision concerned folder LA-27. It would remain private until Sofia explicitly approved its release. If she did not respond, the team would postpone publication rather than interpret silence as agreement. The last review session would begin at 16:30, and Maria would bring the yellow box. The meeting ended without approval to publish any additional interviews.'
BAD = 'Το τελικό αποφασισμό αφορούσε το φάκελο [[LSREF_A]]. Θα παραμείνει διακριτικό μέχρι να εγκριθεί από τη Σοφία η αποστολή του. Αν δεν απαντήσει, οι ομάδες θα αποφασίσουν να αναβάλλουν τη δημοσίευση αντί να ερμηνεύσουν τη σιωπή ως συμφωνία. Η τελευταία συνέντευξη θα ξεκινήσει στις 16:30, και η Μαρία θα φέρει το κίτρινο κουτί. Η συνάντηση έληξε χωρίς εγκρίση για δημοσίευση περισσότερων επιστολών.'
RESTORED = 'Το τελικό αποφασισμό αφορούσε το φάκελο LA-27. Θα παραμείνει διακριτικό μέχρι να εγκριθεί από τη Σοφία η αποστολή του. Αν δεν απαντήσει, οι ομάδες θα αποφασίσουν να αναβάλλουν τη δημοσίευση αντί να ερμηνεύσουν τη σιωπή ως συμφωνία. Η τελευταία συνέντευξη θα ξεκινήσει στις 16:30, και η Μαρία θα φέρει το κίτρινο κουτί. Η συνάντηση έληξε χωρίς εγκρίση για δημοσίευση περισσότερων επιστολών.'


def test_actual_final_paragraph_conflict_is_not_hidden_by_other_interview():
    original, result = segments(SOURCE), segments(RESTORED)
    unchanged = deepcopy((original, result))
    with pytest.raises(ai.EnhancementError, match="changed an interview"):
        ai._translation_result(original, result, "en", "el")
    assert (original, result) == unchanged


def test_single_entry_replay_is_rejected(monkeypatch):
    # The recorded full archive used a protected reference after an earlier
    # retry. This isolated entry tests its restored text, not the same request.
    calls = install(monkeypatch, [[RESTORED]])
    original = segments(SOURCE)
    unchanged = deepcopy(original)
    with pytest.raises(ai.EnhancementError, match="changed an interview"):
        ai.translate_segments(original, "el", "en")
    assert original == unchanged and len(calls) == 1
    assert "Keep interviews as the object" in calls[0]["messages"][0]["content"]


def test_synthetic_object_correction_preserves_reference_and_metadata(monkeypatch):
    # Only the observed object substitution is corrected, not the other prose.
    corrected = RESTORED.replace("επιστολών", "συνεντεύξεων")
    calls = install(monkeypatch, [[corrected]])
    original = segments(SOURCE)
    unchanged = deepcopy(original)
    assert ai.translate_segments(original, "el", "en") == segments(corrected)
    assert original == unchanged and len(calls) == 1


@pytest.mark.parametrize("before,after,source,target", [
    ("They checked an interview and would publish additional interviews.",
     "Έλεγξαν μια συνέντευξη και θα προχωρούσαν στη δημοσίευση περισσότερων επιστολών.", "en", "el"),
    ("They would release the interviews after review.",
     "Η συνέντευξη ελέγχθηκε πριν από τη δημοσίευση των επισκέψεων.", "en", "el"),
    ("Η συνέντευξη ελέγχθηκε πριν από τη δημοσίευση περισσότερων συνεντεύξεων.",
     "The interview was reviewed before publication of additional letters.", "el", "en"),
    ("They would publish interviews.\n\nThe other recording was private.",
     "Θα γινόταν δημοσίευση επιστολών.\n\nΗ άλλη συνέντευξη ήταν ιδιωτική.", "en", "el"),
])
def test_publication_relation_conflicts(before, after, source, target):
    with pytest.raises(ai.EnhancementError, match="changed an interview"):
        ai._check_translation_interview_objects(segments(before), segments(after), source, target)


@pytest.mark.parametrize("before,after,source,target", [
    ("They would publish additional interviews.", "Θα γινόταν δημοσίευση περισσότερων συνεντεύξεων.", "en", "el"),
    ("They would publish additional interviews.", "Θα δημοσιεύσουν περισσότερες συνομιλίες.", "en", "el"),
    ("They would publish interviews and letters.", "Η δημοσίευση επιστολών και συνεντεύξεων θα προχωρούσε.", "en", "el"),
    ("They would publish interviews and correspondence.", "Θα γινόταν δημοσίευση επιστολών και συνεντεύξεων.", "en", "el"),
    ("They would publish interviews and correspondence.", "Οι συνεντεύξεις ελέγχθηκαν. Η δημοσίευση επιστολών εγκρίθηκε.", "en", "el"),
    ("They reviewed interviews and planned to publish notes.", "Έλεγξαν συνεντεύξεις και σχεδίαζαν δημοσίευση επιστολών.", "en", "el"),
    ("They planned to publish reports on interviews.", "Οι συνεντεύξεις ελέγχθηκαν και σχεδιάστηκε δημοσίευση επιστολών.", "en", "el"),
    ("They would publish interviews.", "Η συνέντευξη ήταν έτοιμη για δημοσίευση πληροφοριών από επιστολές.", "en", "el"),
    ("Θα γινόταν δημοσίευση συνεντεύξεων και αλληλογραφίας.", "The interview was ready and they would publish letters.", "el", "en"),
    ("They would publish interviews.", "They would publish letters.", "en", "en"),
])
def test_ambiguous_or_nonmatching_publication_objects(before, after, source, target):
    ai._check_translation_interview_objects(segments(before), segments(after), source, target)


def test_publication_hint_is_request_local():
    for source, target, before in [("en", "el", SOURCE), ("el", "en", "Η δημοσίευση συνεντεύξεων θα προχωρούσε.")]:
        assert "Keep interviews as the object" in ai._translation_context_guidance(segments(before), source, target)
    for before in ("The interview was private.", "They would publish a report about the interviews.", "The letters would be published."):
        assert "Keep interviews as the object" not in ai._translation_context_guidance(segments(before), "en", "el")
