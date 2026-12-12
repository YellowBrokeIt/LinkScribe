"""Synthetic transport controls for the native probe, not model inference."""
import copy
import json
from pathlib import Path

import enhancements as ai
import pytest
import probe_speaker_batch_packing as p


def inference(rows):
    texts = [row['text'] for row in rows]
    return {'kind': 'inference', 'timeout_seconds': 240, 'request': {
        'model': 'qwen3:4b', 'options': {'num_thread': 4},
        'messages': [{'content': 'JSON input: ' + ai._translation_json(texts)}],
        'format': {'properties': {'translations': {'minItems': len(texts), 'maxItems': len(texts)}}}}}


def control():
    return {'kind': 'control', 'response_json': json.dumps({'done': True, 'done_reason': 'unload'})}


def test_exact_candidate_and_source():
    import hashlib
    assert hashlib.sha256((p.ROOT / 'enhancements.py').read_bytes()).hexdigest() == p.CANDIDATE_SHA
    assert len(p.retained_source()) == 21


def test_correct_packing_and_early_failure():
    source = p.retained_source()
    first, second = inference(source[:9]), inference(source[9:])
    report = {}
    p.check_requests(source, [first, second, control()], report)
    assert report['ordinary_batch_counts'] == [9, 12]
    report = {'inference_error': 'synthetic rejected first batch'}
    p.check_requests(source, [first, copy.deepcopy(first), control()], report)
    assert report['ordinary_batch_counts'] == [9]


@pytest.mark.parametrize('defect', ['old-cut', 'missing-second', 'wrong-threads', 'wrong-schema', 'wrong-unload'])
def test_probe_rejects_bad_evidence(defect):
    source = p.retained_source()
    events = [inference(source[:9]), inference(source[9:]), control()]
    if defect == 'old-cut': events[:2] = [inference(source[:12]), inference(source[12:])]
    elif defect == 'missing-second': events.pop(1)
    elif defect == 'wrong-threads': events[0]['request']['options']['num_thread'] = 8
    elif defect == 'wrong-schema': events[0]['request']['format']['properties']['translations']['maxItems'] = 12
    elif defect == 'wrong-unload': events[-1]['response_json'] = '{}'
    with pytest.raises(ValueError):
        p.check_requests(source, events, {})
