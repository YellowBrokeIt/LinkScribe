from copy import deepcopy
import pytest
from sparse_word_evidence import word_interval


def result(text='The world changed.'):
    row = dict(start=2., end=8., text=text)
    return dict(status='accepted', segments=[row], raw_segments=[dict(row, words=[
        dict(word=' The', start=3., end=3.5), dict(word=' world', start=3.5, end=4.),
        dict(word=' changed.', start=4., end=5.)])])


def test_literal_native_words_and_immutable_input():
    data = result()
    before = deepcopy(data)
    assert word_interval(data, 'The world changed.', 10.) == (3., 5.)
    assert data == before


@pytest.mark.parametrize('bad', ['missing','duplicate','wrong','overlap','zero','nan','outside','raw_bound','public_bound','rejected','bool','empty'])
def test_reject_bad_evidence(bad):
    data = result()
    raw = data['raw_segments'][0]
    words = raw['words']
    if bad == 'missing': raw['words'] = None
    elif bad == 'duplicate': data['raw_segments'].append(deepcopy(raw))
    elif bad == 'wrong': words[1]['word'] = ' planet'
    elif bad == 'overlap': words[1]['start'] = 3.4
    elif bad == 'zero': words[1]['end'] = 3.5
    elif bad == 'nan': words[1]['start'] = float('nan')
    elif bad == 'outside': words[2]['end'] = 11.
    elif bad == 'raw_bound': raw['end'] = 4.9
    elif bad == 'public_bound': data['segments'][0]['end'] = 4.9
    elif bad == 'rejected': data['status'] = 'rejected'
    elif bad == 'bool': words[0]['start'] = True
    elif bad == 'empty': words[0]['word'] = ' '
    assert word_interval(data, 'The world changed.', 10.) is None


def test_greek_exact_unicode():
    data = result('Γεια σου.')
    data['raw_segments'][0]['words'] = [dict(word=' Γεια',start=3.,end=4.), dict(word=' σου.',start=4.,end=5.)]
    assert word_interval(data, 'Γεια σου.', 10.) == (3.,5.)


def test_projection_preserves_others_and_rejects_competing_overlap():
    from sparse_word_evidence import project_word_evidence
    data = result()
    data['segments'].append(dict(start=6.,end=8.,text='Another cue.'))
    before = deepcopy(data)
    projected = project_word_evidence(data, 'The world changed.', 10.)
    assert projected['segments'] == [dict(start=3.,end=5.,text='The world changed.'), data['segments'][1]]
    assert before == data
    data['segments'][1]['start'] = 4.
    assert project_word_evidence(data, 'The world changed.', 10.) is None


def test_controlled_native_request_uses_word_timestamps():
    from pathlib import Path
    from types import SimpleNamespace
    import numpy as np
    import app
    from probe_asr_temperature_followup import run_arm
    from sparse_word_evidence import project_word_evidence
    audio = np.ones(160000, dtype=np.float32)
    calls = []
    class Engine:
        def transcribe(self, actual, **kwargs):
            assert actual is audio
            calls.append(kwargs)
            row = result()['raw_segments'][0]
            row['no_speech_prob'] = .1
            return iter([SimpleNamespace(**row)]), SimpleNamespace(language='en')
    for enabled in (False, True):
        got = run_arm(app, Engine(), audio, Path('controlled-input'), 'en', 'baseline',
                      lambda _: None, vars, lambda _: None, word_timestamps=enabled)
        assert got['status'] == 'accepted'
        assert got['requests'] == [calls[-1]]
        assert calls[-1]['word_timestamps'] is enabled
        assert project_word_evidence(got, 'The world changed.', 10.)['segments'][0]['start'] == 3.
    assert {k:v for k,v in calls[0].items() if k != 'word_timestamps'} == {k:v for k,v in calls[1].items() if k != 'word_timestamps'}
