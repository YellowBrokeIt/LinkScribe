"""Bound the actual protected-retry runaway (artifact 16814955592)."""
from copy import deepcopy
import re
import json
import pytest
import enhancements as ai
from test_translation_clipped_satoshi_unit import SOURCE, REFERENCE, segments, install, settings

# Actual a0431b1 initial reply; second request timed out, no response captured.
ACTUAL = ['Η απόδειξη δείχνει €12,50 για 2 προϊόντα. Η αποχώρηση είναι 5.000 sats, όχι 500 s. Το πρόσθετο μεταφορά είναι 5.000 sats, όχι 500 sats.', 'Η σημείωση αναφέρει Βιτκοιν. Δεν λέει ότι οι ευρώ και οι sats είναι ίδια μονάδα.']
# A synthetic successful retry, not a native output.
RECOVERED = 'Η απόδειξη δείχνει [[LSAMT_A]] για 2 είδη. Η ξεχωριστή μεταφορά είναι [[LSAMT_B]], όχι [[LSAMT_C]].'


def test_finite_source_relative_marker_gaps(monkeypatch):
    calls, _ = install(monkeypatch, [ACTUAL, [RECOVERED]])
    source = segments(SOURCE)
    before = deepcopy(source)
    assert ai.translate_segments(source, 'el', 'en') == segments([REFERENCE, ACTUAL[1].replace('Βιτκοιν', 'Bitcoin')])
    assert source == before and len(calls) == 2
    spec = calls[1]['format']['properties']['translations']['items']
    pattern = spec['pattern']
    gaps = ai._FINANCIAL_MARKER.split(calls[1]['messages'][1]['content'])
    limits = [max(64, 4 * len(gap) + 32) for gap in gaps]
    assert list(map(int, re.findall(r'\{0,(\d+)\}', pattern))) == limits
    assert re.fullmatch(pattern, RECOVERED)
    for i, marker in enumerate(['[[LSAMT_A]]', '[[LSAMT_B]]', '[[LSAMT_C]]']):
        assert not re.fullmatch(pattern, RECOVERED.replace(marker, 'α' * (limits[i] + 1) + marker))
    assert not re.fullmatch(pattern, RECOVERED + 'α' * (limits[-1] + 1))
    assert calls[0]['options'] == calls[1]['options']


@pytest.mark.parametrize('extra', [64, 65])
def test_ignored_grammar_and_saturation_fail_closed(monkeypatch, extra):
    # The final source gap is a full stop; replace it with a saturated gap.
    calls, controls = install(monkeypatch, [ACTUAL, [RECOVERED[:-1] + ' ' + 'α' * (extra - 2) + '.']])
    original = segments(SOURCE)
    before = deepcopy(original)
    with pytest.raises(ai.EnhancementError, match='possibly truncated marker context'):
        ai.translate_segments(original, 'el', 'en')
    assert original == before and len(calls) == 2 and controls


def test_long_protected_passage_keeps_existing_unbounded_pattern(monkeypatch):
    core = SOURCE[0] + ' ' + 'A separate note explains the context. ' * 4
    calls, _ = install(monkeypatch, [[RECOVERED + ' Μια ξεχωριστή σημείωση εξηγεί το πλαίσιο. ' * 4]])
    ai._retry_clipped_satoshi_unit(core, 'en', 'el', '', protect_amounts=True)
    assert '{0,' not in calls[0]['format']['properties']['translations']['items']['pattern']


def test_actual_deadline_replay_stays_non_destructive(monkeypatch):
    calls, controls = [], []
    def reply(path, payload, timeout):
        assert path == '/api/chat'
        if ai.is_ollama_control_request(payload):
            controls.append(deepcopy(payload))
            return {'done': True, 'done_reason': 'unload'}
        calls.append(deepcopy(payload))
        assert timeout == 240
        if len(calls) == 1:
            return {'done': True, 'done_reason': 'stop', 'message': {
                'role': 'assistant', 'content': json.dumps({'translations': ACTUAL})}}
        raise TimeoutError('Local Ollama request deadline expired.')
    monkeypatch.setattr(ai, 'local_ollama_json', reply)
    original = segments(SOURCE)
    before = deepcopy(original)
    with pytest.raises(ai.EnhancementError, match='did not finish within 240 seconds'):
        ai.translate_segments(original, 'el', 'en')
    assert original == before and len(calls) == 2 and controls
    assert '{0,' in calls[1]['format']['properties']['translations']['items']['pattern']
