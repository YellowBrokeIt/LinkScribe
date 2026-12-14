"""Replay actual 88f1282 native reply (artifact 16740388503, request 6)."""
from copy import deepcopy

import enhancements as ai
import pytest
from test_translation_near_copy import install, segments
from test_translation_spent_interview_sentences import CORRECT, REPLIES, SOURCE

# The preceding four native inference replies in that artifact exactly match
# the existing fixture. This new reply stopped normally, but clipped entry 1.
ACTUAL = [
    'Ο ομαδικός έκτος έκανε την διαίρεση του εργού της ανάλυσης.',
    'Η Μαρία θα ελέγχει την γραμματική των ονομάτων, Νίκος θα ελέγχει τις ημερομηνίες αντίστοιχα με το ημερολόγιο της καταγραφής, και η Ελένι θα συγκρίνει τα μεταφρασμένα κείμενα με το απομαγνητοφωνημένο κείμε...',
    'Η Ελένι δεν ήταν υπεύθυνη για την εγκρίση δημοσίευσης.',
    'Η απόφαση αυτή ανήκε στην Σοφία, η οποία έπρεπε να επιβεβαιώσει ότι κάθε μιλητής είχε δώσει άδεια για την ειδική συνέντευξη που θα δημοσιοποιηθεί.',
]

@pytest.mark.parametrize('reply', [ACTUAL, CORRECT[:1] + [CORRECT[1][:-1] + '…'] + CORRECT[2:],
                                  CORRECT[:1] + [CORRECT[1][:-1] + '...  '] + CORRECT[2:]])
def test_framed_complete_sentence_cannot_end_with_clip(monkeypatch, reply):
    source = segments(SOURCE)
    original = deepcopy(source)
    calls = install(monkeypatch, REPLIES[:4] + [reply])
    with pytest.raises(ai.EnhancementError, match='clipped sentence'):
        ai.translate_segments(source, 'el', 'en')
    assert len(calls) == 5 and source == original


def test_complete_reference_still_passes(monkeypatch):
    calls = install(monkeypatch, REPLIES[:4] + [CORRECT])
    result = ai.translate_segments(segments(SOURCE), 'el', 'en')
    assert result[0]['text'].endswith(' '.join(CORRECT)) and len(calls) == 5


def test_spoken_ellipsis_not_eligible_for_framing():
    assert ai._spent_interview_sentence_parts(
        'The interview being released was approved... They left.', 'en', 'el') is None
