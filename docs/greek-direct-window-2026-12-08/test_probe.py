"""Local source partition and fail-closed controls, no inference claim."""
from copy import deepcopy
import json
import pytest
import probe as p


def fixture():
    return next(c['segments'] for c in json.loads(p.CORPUS.read_text(encoding='utf-8'))['cases'] if c['id'] == p.CASE)


def test_exact_fixture_plan():
    segments = fixture()
    original = deepcopy(segments)
    groups = p.plan(segments)
    assert len(groups) == 7
    assert [len(p.e._summary_excerpt(g).encode()) for g in groups] == [2412, 2435, 2421, 3181, 2420, 2450, 865]
    for i, segment in enumerate(segments):
        assert ''.join(part['text'] for g in groups for part in g if part['source_index'] == i) == segment['text']
    assert segments == original


def test_experiment_one_call_per_direct_window(monkeypatch):
    segments = fixture()
    before = deepcopy(segments)
    calls = []
    def model(system, text, **kwargs):
        calls.append((system, text, kwargs))
        n = len(calls)
        return {'summary': f'Γεγονός {n} με σύντομη εξήγηση.', 'key_points': [f'Ενέργεια {n}.'], 'chapter_title': f'Θέμα {n}'}
    monkeypatch.setattr(p.e, '_summary_call', model)
    result = p.experiment(segments)
    groups = p.plan(segments)
    assert len(calls) == len(groups) == len(result['key_points']) == len(result['chapters'])
    assert [c[1] for c in calls] == [p.e._summary_excerpt(g) for g in groups]
    assert [c['start'] for c in result['chapters']] == [g[0]['start'] for g in groups]
    assert len(result['summary'].split('\n\n')) == 7
    assert segments == before
    assert all(c[2]['response_schema']['properties']['key_points']['maxItems'] == 1 for c in calls)


@pytest.mark.parametrize('bad', [None, {}, {'summary': 'Πρόταση.', 'key_points': [], 'chapter_title': 'Τίτλος'},
    {'summary': 'Ημιτελής', 'key_points': ['Σημείο.'], 'chapter_title': 'Τίτλος'},
    {'summary': 'Πρόταση.', 'key_points': ['Σημείο.'], 'chapter_title': ''},
    {'summary': 'Τίτλος.', 'key_points': ['Σημείο.'], 'chapter_title': 'Τίτλος'},
    {'summary': 'α'*599+'.', 'key_points': ['Σημείο.'], 'chapter_title': 'Τίτλος'},
    {'summary': 'Πρόταση.', 'key_points': ['Σημείο.', 'Δεύτερο.'], 'chapter_title': 'Τίτλος'}])
def test_invalid_window_stops_without_partial_summary(monkeypatch, bad):
    calls = []
    def model(*args, **kwargs):
        calls.append(args)
        return bad
    monkeypatch.setattr(p.e, '_summary_call', model)
    observed = []
    with pytest.raises((ValueError, p.e.EnhancementError)):
        p.experiment(fixture(), lambda *args: observed.append(args))
    assert len(calls) == 1 and not observed


def test_too_many_windows_fail_before_model(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail('must not infer on unsupported window count')
    monkeypatch.setattr(p.e, '_summary_call', forbidden)
    segments = [{'start': i*10, 'end': i*10+9, 'text': 'α'*1500} for i in range(10)]
    with pytest.raises(ValueError, match='at most eight'):
        p.experiment(segments)
