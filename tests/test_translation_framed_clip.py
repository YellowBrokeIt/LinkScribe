"""Replay actual 88f1282 native reply (artifact 16740388503, request 6)."""
from copy import deepcopy

import enhancements as ai
import pytest
from test_translation_near_copy import install, segments
from test_translation_spent_interview_sentences import CORRECT, FRAMING_PREFIX, SOURCE

# The earlier captured prefix now fails the completed-action guard. Use the
# shared explicitly corrected prefix to isolate this real clipped reply.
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
    calls = install(monkeypatch, FRAMING_PREFIX + [reply])
    with pytest.raises(ai.EnhancementError, match='clipped sentence'):
        ai.translate_segments(source, 'el', 'en')
    assert len(calls) == 5 and source == original


def test_complete_reference_still_passes(monkeypatch):
    calls = install(monkeypatch, FRAMING_PREFIX + [CORRECT])
    result = ai.translate_segments(segments(SOURCE), 'el', 'en')
    assert result[0]['text'].endswith(' '.join(CORRECT)) and len(calls) == 5


def test_spoken_ellipsis_not_eligible_for_framing():
    assert ai._spent_interview_sentence_parts(
        'The interview being released was approved... They left.', 'en', 'el') is None


def test_framed_native_schema_excludes_actual_clip_before_generation(monkeypatch):
    import re
    source = segments(SOURCE)
    calls = install(monkeypatch, FRAMING_PREFIX + [CORRECT])
    ai.translate_segments(source, 'el', 'en')
    spec = calls[-1]['response_schema']['properties']['translations']
    pattern = spec['items']['pattern']
    assert spec['minItems'] == spec['maxItems'] == len(CORRECT)
    assert all(re.fullmatch(pattern, sentence) for sentence in CORRECT)
    assert [bool(re.fullmatch(pattern, sentence)) for sentence in ACTUAL] == [True, False, True, True]
    for value in ['Κείμ...', 'Κείμ…', 'Κείμ', 'Κείμ..', 'Κείμ\n.', '.', 'Κείμ .']:
        assert not re.fullmatch(pattern, value)
    for value in ['Η ομάδα έφυγε.', 'Ο κ. Νίκος έφυγε.', 'Ο Α. έφυγε.']:
        assert re.fullmatch(pattern, value)
    assert 'single full stop' in calls[-1]['messages'][0]['content']
    # Only the earlier clipped-paragraph retry has its separate Greek-prose
    # constraint; unrelated ordinary requests remain unconstrained.
    assert [i for i, call in enumerate(calls[:-1])
            if 'pattern' in call['response_schema']['properties']['translations']['items']] == [2]
    prior_pattern = calls[2]['response_schema']['properties']['translations']['items']['pattern']
    assert prior_pattern != pattern and re.fullmatch(prior_pattern, FRAMING_PREFIX[2][0])
    assert calls[2]['messages'][1]['content'] == SOURCE.split('\n\n')[1]


@pytest.mark.parametrize('bad', ['Η ομάδα έφυγε', 'Η ομάδα έφυγε..', 'Η ομάδα\nέφυγε.', 'Η ομάδα έφυγε .'])
def test_ignored_native_ending_schema_fails_closed(monkeypatch, bad):
    source = segments(SOURCE)
    original = deepcopy(source)
    calls = install(monkeypatch, FRAMING_PREFIX + [[bad] + CORRECT[1:]])
    with pytest.raises(ai.EnhancementError, match='framed declarative sentence'):
        ai.translate_segments(source, 'el', 'en')
    assert len(calls) == 5 and source == original

# Actual 1f713a9 native reply, artifact 16801780656, final inference entry 1.
# Unlike the earlier terminal clip, this one appends editorial prose and a dot.
ACTUAL_INTERIOR_CLIP = 'Η Μαρία θα ελέγχει την ορθογραφία των ιδιωτικών όνοματος, Νίκος θα ελέγχει τις ημερομηνίες αντίστοιχα με το ημερολόγιο της καταγραφής, και η Ελένι θα συγκρίνει τα μεταφρασμένα κείμενα με το απομαγνητοφωνημένο κείμε... (truncated due to length limit, but should be full sentence in actual translation) - but wait, the instruction says to translate each input id independently and completely, so I need to make sure the translation is complete and not truncated. Let me re-think this carefully.'


def test_framed_native_schema_excludes_interior_clip(monkeypatch):
    import re
    calls = install(monkeypatch, FRAMING_PREFIX + [CORRECT])
    ai.translate_segments(segments(SOURCE), 'el', 'en')
    pattern = calls[-1]['response_schema']['properties']['translations']['items']['pattern']
    for value in [ACTUAL_INTERIOR_CLIP, 'Ο Νίκος.. έφυγε.', 'Ο Νίκος... έφυγε.', 'Ο Νίκος… έφυγε.']:
        assert not re.fullmatch(pattern, value)
    for value in ['Ο κ. Νίκος έφυγε.', 'Το ποσό ήταν 12.50.', 'Ο Α. Β. έφυγε.', 'Η ομάδα έφυγε.']:
        assert re.fullmatch(pattern, value)


def test_runtime_ignoring_interior_clip_constraint_still_fails(monkeypatch):
    source = segments(SOURCE)
    original = deepcopy(source)
    replies = CORRECT[:1] + [ACTUAL_INTERIOR_CLIP] + CORRECT[2:]
    calls = install(monkeypatch, FRAMING_PREFIX + [replies])
    with pytest.raises(ai.EnhancementError):
        ai.translate_segments(source, 'el', 'en')
    assert len(calls) == 5 and source == original
