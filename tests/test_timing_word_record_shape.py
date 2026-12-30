"""Per-cue optional timing recovery, including retained native output replay."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import numpy as np
import pytest

import asr_timing as timing


def bound(start, end, duration):
    if not (timing._finite(start) and timing._finite(end) and 0 <= start < end and start < duration):
        raise ValueError('invalid interval')
    return float(start), min(float(end), duration)


def project(raw, adjusted):
    baseline = [{"start": s["start"], "end": s["end"], "text": s["text"].strip()} for s in raw]
    result = timing.project_segments(baseline, raw, adjusted, [True] * len(raw),
                                     [(0.0, 60.0)] * len(raw), 60.0, bound)
    return baseline, result


def pair():
    return [{"start": 1.0, "end": 2.0, "text": " Πρώτη πρόταση.", "tokens": [1, 2],
             "words": [{"start": 1.0, "end": 1.5, "word": " Πρώτη"},
                       {"start": 1.5, "end": 2.0, "word": " πρόταση."}]},
            {"start": 3.0, "end": 4.0, "text": " Next phrase.", "tokens": [3, 4],
             "words": [{"start": 3.0, "end": 3.5, "word": " Next"},
                       {"start": 3.5, "end": 4.0, "word": " phrase."}]}]


@pytest.mark.parametrize('bad_word', [np.array([1.0, 1.5]), np.float32(1.0),
                                     np.array(' Πρώτη'), [' Πρώτη'], None,
                                     {'start': 1.0, 'end': 1.5, 'word': [' Πρώτη']},
                                     {'start': 1.0, 'end': 1.5},
                                     {'start': 1.0, 'end': 1.5, 'word': ' Wrong'}],
                         ids=['ndarray', 'numpy-scalar', 'zero-d-array', 'list', 'null',
                              'non-string', 'missing-word', 'different-text'])
@pytest.mark.parametrize('index', [0, 1])
def test_invalid_word_record_only_discards_its_own_cue(bad_word, index):
    raw = pair()
    adjusted = deepcopy(raw)
    # The malformed cue also proposes a changed interval. It must not be used
    # for speaker attribution, but the unaffected cue keeps its evidence.
    adjusted[index]['start'] += 0.1
    adjusted[index]['words'][0] = bad_word
    baseline, result = project(raw, adjusted)
    assert result.segments[index] == {**baseline[index], '_words': []}
    other = 1 - index
    assert result.segments[other] == {**baseline[other], '_words': raw[other]['words']}
    assert result.provenance == {'method': 'fixed_text_postpass', 'status': 'partial',
                                 'segment_count': 2, 'word_timed_segments': 1,
                                 'original_timing_segments': 1}
    assert len(result.warnings) == 2


def test_ordinary_native_dicts_and_tuple_container_still_work():
    raw = pair()
    adjusted = deepcopy(raw)
    adjusted[1]['words'] = tuple(adjusted[1]['words'])
    baseline, result = project(raw, adjusted)
    assert result.segments == [{**s, '_words': r['words']} for s, r in zip(baseline, raw)]
    assert result.provenance['status'] == 'complete'
    assert not result.warnings


def test_retained_native_replay_preserves_neighbor_when_one_word_record_is_damaged():
    path = (Path(__file__).resolve().parents[1] /
            'docs/asr-official-tail-2026-11-28/alignment-only-results/official_tears_of_steel-report.json')
    assert hashlib.sha256(path.read_bytes()).hexdigest() == 'abf6ad93ec75a2a3c95138e3e8c2d9181e2daf52b01edc7a9c8eb5b57a384f17'
    events = json.loads(path.read_text(encoding='utf-8'))['alignment_only_protocol']['events']
    # First three nonoverlapping retained ASR cues; only the timing projection
    # is replayed, and the injected array is not claimed to be a native output.
    raw = [e['segment'] for e in events if e.get('kind') == 'asr_segment_created'][:3]
    for i, row in enumerate(raw):
        row.setdefault('tokens', [i + 1])
    baseline, control = project(raw, deepcopy(raw))
    assert control.provenance['word_timed_segments'] == 3
    adjusted = deepcopy(raw)
    adjusted[1]['words'][0] = np.array([0.0, 1.0])
    _, result = project(raw, adjusted)
    assert result.segments[0] == control.segments[0]
    assert result.segments[2] == control.segments[2]
    assert result.segments[1] == {**baseline[1], '_words': []}
    assert result.provenance['word_timed_segments'] == 2
    assert result.provenance['original_timing_segments'] == 1
    assert result.provenance['status'] == 'partial'
