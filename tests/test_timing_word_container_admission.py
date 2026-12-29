"""Malformed optional word evidence must not erase other valid timing."""
from copy import deepcopy

import numpy as np
import pytest

from asr_timing import TimingUnavailable, project_segments, resolve_interval_conflicts


def bound(start, end, duration):
    if not 0 <= start < end <= duration:
        raise ValueError('invalid interval')
    return start, end


@pytest.mark.parametrize('bad', [None, [], (), {}, 'word', 12, False,
    np.array([1, 2]), np.array([{'word': 'Other', 'start': 4, 'end': 5}], dtype=object),
    [{'word': None, 'start': 4, 'end': 5}], [{'word': 'Other'}]])
@pytest.mark.parametrize('damaged_index', [0, 1])
def test_invalid_word_container_keeps_other_segment(bad, damaged_index):
    baseline = [{'start': 1., 'end': 2., 'text': 'Πρώτο'},
                {'start': 4., 'end': 5., 'text': 'Second'}]
    raw = [{**s, 'tokens': [i+1]} for i, s in enumerate(baseline)]
    adjusted = [{**s, 'start': s['start'] - .25, 'end': s['end'] - .25,
                 'words': [{'word': s['text'], 'start': s['start']-.25, 'end': s['end']-.25}]}
                for s in raw]
    adjusted[damaged_index]['words'] = bad
    good_index = 1-damaged_index
    good = deepcopy(adjusted[good_index])
    original = deepcopy(baseline)
    result = project_segments(baseline, raw, adjusted, [True, True], [(0, 6)]*2, 6, bound)
    assert result.segments[damaged_index] == {**baseline[damaged_index], '_words': []}
    assert result.segments[good_index] == {k: good[k] for k in ('start','end','text')} | {'_words': good['words']}
    assert result.provenance['word_timed_segments'] == 1
    assert result.provenance['original_timing_segments'] == 1
    assert result.provenance['status'] == 'partial'
    assert len(result.warnings) == 2
    assert baseline == original and adjusted[good_index] == good


@pytest.mark.parametrize('field', ['start','end'])
def test_unconvertibly_large_interval_fails_as_timing_unavailable(field):
    baseline = [{'start': 0., 'end': 1., 'text': 'Original'}]
    malformed = [{**baseline[0], field: 10**400}]
    with pytest.raises(TimingUnavailable):
        resolve_interval_conflicts(malformed, baseline, 2.)


def test_valid_tuple_still_admitted():
    baseline = [{'start': 1., 'end': 2., 'text': 'Ελληνικά'}]
    raw = [{**baseline[0], 'tokens': [1]}]
    words = ({'word': 'Ελληνικά', 'start': .75, 'end': 1.75},)
    adjusted = [{**raw[0], 'start': .75, 'end': 1.75, 'words': words}]
    result = project_segments(baseline, raw, adjusted, [True], [(0,3)], 3, bound)
    assert result.segments == [{'start': .75, 'end': 1.75, 'text': 'Ελληνικά', '_words': list(words)}]
    assert not result.warnings
