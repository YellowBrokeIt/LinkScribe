import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from probe_asr_sparse_cues import RATE, select_windows, propose, anchors, valid_rows
from probe_asr_temperature_followup import run_arm
import check_asr_dailymotion_tail_followup as frozen


def row(a, b, text):
    return dict(start=a, end=b, text=text)


def test_select_rank_limit_and_bounds():
    rows = [row(0, 9, 'one two'), row(12, 21, 'three four'), row(22, 30, 'overlap'),
            row(40, 50, 'five'), row(60, 70, 'six seven eight'), row(80, 110, 'too long'),
            row(112, 120, 'one two three four five six seven eight nine')]
    got = select_windows(rows, 120*RATE)
    assert [w['index'] for w in got] == [3, 2, 0]
    assert got[-1]['start'] == 0
    assert all(w['stop'] - w['start'] <= 28*RATE + 1 for w in got)
    assert sum(w['stop'] - w['start'] for w in got) <= 85*RATE
    assert select_windows([row(0, 1, 'speech')], RATE) == []


@pytest.mark.parametrize('bad', [row(-1, 4, 'x'), row(0, float('nan'), 'x'), row(0, 13, 'x'),
                                 row(True, 4, 'x'), row(0, 4, ' ')])
def test_bad_baseline(bad):
    with pytest.raises(ValueError):
        select_windows([bad], 12*RATE)


def test_unique_exact_timing_contraction_and_source_immutable():
    rows = [row(10, 21, 'A Greek example: γεια σου.')]
    w = select_windows(rows, 30*RATE)[0]
    before = json.dumps(rows)
    local = [row(4, 6, rows[0]['text'])]
    result = dict(status='accepted', language='el', segments=local)
    assert propose(rows, w, result, 'el') == row(12, 14, rows[0]['text'])
    assert json.dumps(rows) == before and local[0]['start'] == 4


@pytest.mark.parametrize('local', [[], [row(4, 6, 'changed')], [row(4, 6, 'hello'), row(7, 9, 'hello')],
    [row(4, 6, 'hello'), row(5, 6, 'other')], [row(0, 6, 'hello')], [row(1, 6, 'hello')],
    [row(4, 15, 'hello')], [row(2, 13, 'hello')], [row(4, float('inf'), 'hello')]])
def test_reject_ambiguous_expanded_or_invalid_candidates(local):
    rows = [row(10, 21, 'hello')]
    w = select_windows(rows, 30*RATE)[0]
    assert propose(rows, w, dict(status='accepted', language='en', segments=local), 'en') is None


def test_status_language_and_chronology():
    rows = [row(10, 21, 'hello')]
    w = select_windows(rows, 30*RATE)[0]
    local = [row(4, 6, 'hello')]
    assert propose(rows, w, dict(status='rejected', language='en', segments=local), 'en') is None
    assert propose(rows, w, dict(status='accepted', language='el', segments=local), 'en') is None
    assert not valid_rows([row(4, 6, 'a'), row(3, 5, 'b')], 10)
    overlapping = [row(10, 21, 'hello'), row(11, 12, 'next')]
    assert propose(overlapping, w, dict(status='accepted', language='en', segments=local), 'en') is None


def test_actual_admission_with_controlled_crop_native_boundary():
    import app
    rows = [row(509.18, 520.18, "The world's changed Celia.")]
    w = select_windows(rows, 11746325)[0]
    audio = np.ones(w['stop']-w['start'], dtype=np.float32)
    calls = []
    class Engine:
        def transcribe(self, actual, **kwargs):
            assert actual is audio
            calls.append(kwargs)
            return iter([SimpleNamespace(start=10.82, end=12.82, text=rows[0]['text'], no_speech_prob=.1)]), SimpleNamespace(language='en')
    result = run_arm(app, Engine(), audio, Path('controlled-input'), 'en', 'baseline', lambda _: None, vars, lambda _: None)
    assert result['status'] == 'accepted'
    assert calls == [dict(language='en', beam_size=5, vad_filter=False, no_speech_threshold=.6,
                          condition_on_previous_text=False, word_timestamps=False)]
    assert not anchors(rows, frozen)['world_changed']
    candidate = propose(rows, w, result, 'en')
    assert candidate == row(518, 520, rows[0]['text'])
    assert anchors([candidate], frozen)['world_changed']
    assert rows[0]['start'] == 509.18
