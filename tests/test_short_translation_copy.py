"""Short unchanged prose amid translated entries; synthetic model responses."""
from copy import deepcopy

import pytest
import enhancements as ai
from test_translation_partial_copy import install, segments, clean_settings


@pytest.mark.parametrize('source,target,short,good,first,first_good', [
    ('en', 'el', 'It is not ready.', 'Δεν είναι έτοιμο.', 'Hello.', 'Γεια.'),
    ('en', 'el', 'We are waiting.', 'Περιμένουμε.', 'Hello.', 'Γεια.'),
    ('el', 'en', 'Δεν είναι έτοιμο.', 'It is not ready.', 'Γεια.', 'Hello.'),
    ('el', 'en', 'Αυτό είναι σωστό.', 'This is correct.', 'Γεια.', 'Hello.'),
])
def test_short_clause_recovery_isolated(monkeypatch, source, target, short, good, first, first_good):
    inputs = segments([first, short, 'Bitcoin'])
    before = deepcopy(inputs)
    calls = install(monkeypatch, [[first_good, short, 'Bitcoin'], [good]])
    assert ai.translate_segments(inputs, target, source) == segments([first_good, good, 'Bitcoin'])
    assert len(calls) == 2 and inputs == before
    assert calls[1]['response_schema']['properties']['translations']['maxItems'] == 1
    assert short in calls[1]['messages'][1]['content']
    assert first not in calls[1]['messages'][1]['content']


def test_repeated_short_copy_fails_closed(monkeypatch):
    inputs = segments(['Hello.', 'It is not ready.'])
    before = deepcopy(inputs)
    calls = install(monkeypatch, [['Γεια.', 'It is not ready.'], ['It is not ready.']])
    with pytest.raises(ai.EnhancementError, match='unchanged'):
        ai.translate_segments(inputs, 'el', 'en')
    assert len(calls) == 2 and inputs == before


def test_spent_retry_does_not_allow_short_copy(monkeypatch):
    monkeypatch.setattr(ai, 'MAX_TRANSLATION_BATCH_ITEMS', 1)
    inputs = segments(['It is not ready.', 'We are waiting.'])
    before = deepcopy(inputs)
    calls = install(monkeypatch, [['It is not ready.'], ['Δεν είναι έτοιμο.'], ['We are waiting.']])
    with pytest.raises(ai.EnhancementError, match='unchanged'):
        ai.translate_segments(inputs, 'el', 'en')
    assert len(calls) == 3 and inputs == before


@pytest.mark.parametrize('short,source,target', [
    ('New York City', 'en', 'el'), ('Bitcoin Core', 'en', 'el'),
    ('The Who', 'en', 'el'), ('I Am Legend', 'en', 'el'),
    ('"It is not ready."', 'en', 'el'), ('It is 16:30.', 'en', 'el'),
    ('It is έτοιμο.', 'en', 'el'), ('It is ʹ.', 'en', 'el'), ('Αυτό είναι σωστό.', 'en', 'el'),
    ('Δεν είναι έτοιμο.', None, 'en'), ('Δεν είναι έτοιμο.', 'el', 'el'),
    ('Αθήνα Πειραιάς Ελλάδα', 'el', 'en'), ('HTTP API', 'en', 'el'),
])
def test_invariant_or_out_of_scope_not_new_copy_trigger(short, source, target):
    assert not ai._copied_translation_batch([short], [short], source, target)


def test_final_admission_checks_other_backends():
    with pytest.raises(ai.EnhancementError, match='unchanged'):
        ai._translation_result(segments(['Hello.', 'It is not ready.']),
                               segments(['Γεια.', 'It is not ready.']), 'en', 'el')
