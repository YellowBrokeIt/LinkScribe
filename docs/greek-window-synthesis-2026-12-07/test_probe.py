"""Deterministic controls only; no model is downloaded or contacted."""
from copy import deepcopy
import pytest
import probe as p


@pytest.mark.parametrize('notes', [['α' * 1100, 'β' * 700, 'γ' * 500], ['first', 'second'], ['α' * 1400, 'β' * 1500]])
def test_exact_window_reassembly(notes):
    pair = p.windows(notes)
    assert '\n\n'.join(pair) == '\n\n'.join(notes)
    assert all(len(text.encode()) <= p.BUDGET for text in pair)


@pytest.mark.parametrize('notes', [[], ['only'], ['a', ''], ['α' * 1601, 'b'], ['α' * 1200] * 3])
def test_impossible_windows_fail_without_truncating(notes):
    with pytest.raises(ValueError):
        p.windows(notes)


@pytest.mark.parametrize('response', [{}, {'facts': []}, {'facts': ['α']}, {'facts': ['α.'] * 5}, {'facts': ['Α.', 'α.']}, {'facts': ['α' * 159 + '.']}, {'facts': ['α\nβ.']}, {'facts': ['α..']}, {'facts': [str(i) + '🙂' * 150 + '.' for i in range(4)]}])
def test_invalid_window_rejected(response):
    with pytest.raises((ValueError, p.e.EnhancementError)):
        p.window_text(response)


def test_all_windows_and_final_receive_complete_inputs(monkeypatch):
    notes = ['α' * 1100, 'β' * 700, 'γ' * 500]
    before = deepcopy(notes)
    requests = []
    replies = [{'facts': ['Πρώτο γεγονός.']}, {'facts': ['Δεύτερο γεγονός.']}, {'summary': 'Πρώτο και δεύτερο γεγονός.', 'key_points': ['Πρώτο γεγονός.', 'Δεύτερο γεγονός.']}]
    def respond(system, text, **kwargs):
        requests.append((text, kwargs))
        return replies[len(requests) - 1]
    monkeypatch.setattr(p.e, '_summary_call', respond)
    observed = []
    result = p.experiment(notes, lambda *args: observed.append(args))
    assert [r[0] for r in requests[:2]] == list(p.windows(notes))
    assert requests[2][0] == 'Πρώτο γεγονός.\n\nΔεύτερο γεγονός.'
    assert [r[1].get('num_predict') for r in requests] == [768, 768, None]
    assert [o[0] for o in observed] == ['window', 'window', 'final']
    assert result['key_points'] == replies[2]['key_points'] and notes == before


def test_bad_first_window_stops_before_more_requests(monkeypatch):
    calls = []
    def respond(*args, **kwargs):
        calls.append(args)
        return {'facts': ['unfinished']}
    monkeypatch.setattr(p.e, '_summary_call', respond)
    with pytest.raises(ValueError):
        p.experiment(['a', 'b'], lambda *_: None)
    assert len(calls) == 1
