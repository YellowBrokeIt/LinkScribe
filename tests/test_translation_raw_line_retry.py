"""Exposed cc27bc5 native errors: artifact 16970596299; reference replies synthetic."""
from copy import deepcopy
import re

import enhancements as ai
import pytest
from test_translation_action_object_conflicts import (
    FOLDER_SOURCE, FOLDER_INITIAL, FOLDER_GOOD, ACTION_SOURCE, ACTION_INITIAL,
    ACTION_SAVED, ACTION_GOOD,
)
from test_translation_near_copy import install, segments
from test_translation_spent_interview_sentences import CASE, PARAGRAPHS, REFERENCES, CORRECT

COPIED = [FOLDER_SOURCE[0],
          'She returned only the folder to Kost: she kept the cable and microphone for the recording.']
# First actual paragraph from the latest retained run; not a reference or approval.
FIRST_ACTUAL = 'Στην αρχή της συνάντησης του κοινωνικού αρχείου, Μαρία έλεξε 17 ηχογραφήσεις. Μόνο 3 ομιλητές έχαθε συμφωνία να δημοσιοποιηθούν; τα άλλα καταγραφήματα ήταν ακόμα προσωπικά. Εγράφει τον αριθμό 42 σε ένα κίτρινο ετικέτα για να αναγνωρίσει το συρματοφορτού, όχι για να αριθμήσει τις ηχογραφήσε: Η ομάδα συμφωνήθηκε ότι η σιωπή ενός άτομου δεν πρέπει να αντισταθεί ως άδεια να δημοσιοποιηθεί.'


def assert_raw(call, expected):
    assert call['messages'][1] == {'role': 'user', 'content': '\n'.join(expected)}
    assert 'όχι JSON' in call['messages'][0]['content']
    assert 'γεγονότα του παρελθόντος' in call['messages'][0]['content']
    spec = call['response_schema']['properties']['translations']
    assert spec['minItems'] == spec['maxItems'] == len(expected)
    pattern = spec['items']['pattern']
    assert all(not re.fullmatch(pattern, line) for line in expected)
    assert re.fullmatch(pattern, 'Nikos έφερε 2 καλώδια.')
    assert not re.fullmatch(pattern, 'Nikos brought 2 cables.')
    return pattern


def test_actual_copied_retry_rejected(monkeypatch):
    source = segments(*FOLDER_SOURCE)
    original = deepcopy(source)
    calls = install(monkeypatch, [FOLDER_INITIAL, COPIED])
    with pytest.raises(ai.EnhancementError, match='Greek prose for every source entry'):
        ai.translate_segments(source, 'el', 'en')
    assert source == original and len(calls) == 2
    assert_raw(calls[1], FOLDER_SOURCE[:2])


def test_reference_recovery_retains_unselected_entry(monkeypatch):
    source = segments(*FOLDER_SOURCE)
    original = deepcopy(source)
    calls = install(monkeypatch, [FOLDER_INITIAL, FOLDER_GOOD[:2]])
    assert ai.translate_segments(source, 'el', 'en') == segments(*FOLDER_GOOD)
    assert source == original and len(calls) == 2
    pattern = assert_raw(calls[1], FOLDER_SOURCE[:2])
    assert all(re.fullmatch(pattern, line) for line in FOLDER_GOOD[:2])
    assert 'pattern' not in calls[0]['response_schema']['properties']['translations']['items']


@pytest.mark.parametrize('bad', [FOLDER_GOOD[0].replace('μπλε', 'πράσινο'),
                                 FOLDER_GOOD[0].replace('φάκελο', 'φακό')])
def test_recovery_still_rejects_bad_object(monkeypatch, bad):
    source = segments(*FOLDER_SOURCE)
    original = deepcopy(source)
    calls = install(monkeypatch, [FOLDER_INITIAL, [bad, FOLDER_GOOD[1]]])
    with pytest.raises(ai.EnhancementError):
        ai.translate_segments(source, 'el', 'en')
    assert source == original and len(calls) == 2
    assert_raw(calls[1], FOLDER_SOURCE[:2])


def test_actual_archive_retry_preserves_completion_guard(monkeypatch):
    source = deepcopy(CASE["segments"])
    original = deepcopy(source)
    calls = install(monkeypatch, [[FIRST_ACTUAL], [ACTION_INITIAL], [ACTION_SAVED]])
    with pytest.raises(ai.EnhancementError, match='completed action into a decision'):
        ai.translate_segments(source, 'el', 'en')
    assert source == original and len(calls) == 3
    assert_raw(calls[2], [ACTION_SOURCE])


def test_reference_archive_recovery_preserves_separator_and_metadata(monkeypatch):
    source = segments("\n\n".join(PARAGRAPHS))
    original = deepcopy(source)
    calls = install(monkeypatch, [[REFERENCES[0]], [ACTION_INITIAL], [ACTION_GOOD], [REFERENCES[2]], CORRECT])
    expected = "\n\n".join([REFERENCES[0], ACTION_GOOD, REFERENCES[2], REFERENCES[3]])
    assert ai.translate_segments(source, 'el', 'en') == segments(expected)
    assert source == original and len(calls) == 5
    assert_raw(calls[2], [ACTION_SOURCE])


def test_standalone_clip_keeps_existing_protocol(monkeypatch):
    calls = install(monkeypatch, [[ACTION_INITIAL], [ACTION_GOOD]])
    assert ai.translate_segments(segments(ACTION_SOURCE), 'el', 'en') == segments(ACTION_GOOD)
    assert len(calls) == 2
    assert 'pattern' not in calls[1]['response_schema']['properties']['translations']['items']
    assert 'JSON input: ' in calls[1]['messages'][1]['content']
