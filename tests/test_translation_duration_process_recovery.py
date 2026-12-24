"""Actual 3e441ef retry changed the process as well as its duration wording."""
from copy import deepcopy

import enhancements as ai
import pytest
from test_translation_duration_isolation import SOURCE, INITIAL, install, segments

# Actual QA 47513763958, artifact 15930915588.
ACTUAL = ['Η αποδοχή της μετάφρασης έχει διαρκέσει 12 λεπτά.',
          'Η μετάφραση στα ελληνικά δεν έχει ξεκινήσει ακόμα.']
# A canonical duration verb alone must not make the incorrect subject acceptable.
WRONG = ['Η μετάφραση διήρκεσε 12 λεπτά.', ACTUAL[1]]
GOOD = ['Η απομαγνητοφώνηση διήρκεσε 12 λεπτά.', ACTUAL[1]]


def test_isolated_retry_retains_process_distinction(monkeypatch):
    original = segments(SOURCE)
    before = deepcopy(original)
    calls = install(monkeypatch, [INITIAL, GOOD])
    assert ai.translate_segments(original, 'el', 'en') == segments([INITIAL[0], ' '.join(GOOD)])
    assert original == before and len(calls) == 2
    assert calls[1]['messages'][1]['content'] == SOURCE[1]
    prompt = calls[1]['messages'][0]['content']
    assert 'Το ρήμα διάρκειας της απομαγνητοφώνησης' in prompt
    assert 'Original-recording distinction' not in prompt
    assert calls[1]['response_schema']['properties']['translations']['maxItems'] == 2


@pytest.mark.parametrize('bad', [ACTUAL, WRONG])
def test_wrong_process_rejected_without_extra_retry(monkeypatch, bad):
    original = segments(SOURCE)
    before = deepcopy(original)
    calls = install(monkeypatch, [INITIAL, bad])
    with pytest.raises(ai.EnhancementError, match='changed the transcription process'):
        ai.translate_segments(original, 'el', 'en')
    assert original == before and len(calls) == 2


def test_other_transcription_synonym_allowed(monkeypatch):
    alternate = ['Η μεταγραφή διήρκεσε 12 λεπτά.', GOOD[1]]
    calls = install(monkeypatch, [INITIAL, alternate])
    assert ai.translate_segments(segments(SOURCE), 'el', 'en') == segments([INITIAL[0], ' '.join(alternate)])
    assert len(calls) == 2


@pytest.mark.parametrize('parts,source,target', [
    (['The process took 12 minutes.', 'Translation into Greek has not started yet.'], 'en', 'el'),
    (['Transcription took 12 minutes.', 'The recording is ready.'], 'en', 'el'),
    (['Transcription took 12 minutes.', 'Translation of the protein has not started yet.'], 'en', 'el'),
    (['Transcription took 12 minutes.', 'Translation into Greek has not started yet.'], 'el', 'en'),
    (['The transcription was ready.', 'Translation into English took 12 minutes.'], 'en', 'el'),
])
def test_unrelated_context_does_not_get_process_hint(parts, source, target):
    assert ai._duration_sentence_process_hint(parts, source, target) == ''
