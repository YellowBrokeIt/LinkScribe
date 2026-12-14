"""Verify the trial's transport, projection, bounds and failure behavior."""
from copy import deepcopy
import json

import pytest
import enhancements as e
import probe_greek_indexed_final as probe

FACTS = ['Επιλέχθηκαν 54 εικόνες για τη συγκεκριμένη παρουσίαση.',
         'Για 6 υπήρχε άρνηση και για 12 εκκρεμούσε απάντηση.',
         'Η ημερομηνία είναι 3 Νοεμβρίου στις 17:30.',
         'Η προσφορά των €128.40 δεν είχε γίνει δεκτή.']


def response():
    return {'sentences': FACTS.copy(), 'summary_ids': [1, 3]}


def test_exact_capture_and_native_budget(tmp_path):
    source = probe.captured_input()
    assert len(source.encode()) == 3140
    assert 'Τελική δημόσια επιλογή: 54 εικόνες.' in source
    modified = tmp_path / 'changed.txt'
    modified.write_bytes(source.encode() + b'\n')
    with pytest.raises(ValueError, match='changed'):
        probe.captured_input(modified)
    assert probe.schema()['properties']['sentences'] == e._greek_compact_synthesis_schema()['properties']['key_points']
    assert len(probe.PROMPT.encode()) < 1883


def test_projection_retains_distinct_facts_and_references():
    source, raw = probe.captured_input(), response()
    before = deepcopy(raw)
    result = probe.project(source, raw)
    assert result == {'summary': FACTS[0] + ' ' + FACTS[2], 'key_points': FACTS, 'chapters': []}
    assert raw == before


@pytest.mark.parametrize('ids', [[], [0], [5], [True], [1.0], ['1'], [1, 1], [3, 1], None, '1'])
def test_invalid_references(ids):
    with pytest.raises(e.EnhancementError, match='references'):
        probe.project(probe.captured_input(), {**response(), 'summary_ids': ids})


@pytest.mark.parametrize('fact', ['Ατελής φράση', 'Μία πρόταση.\nΔεύτερη.', 'Α' * 158 + '.',
                                  'Στοιχεία….', 'Οδηγίες 中文.', 'string.', '   ', None])
def test_invalid_facts(fact):
    raw = response()
    raw['sentences'][0] = fact
    with pytest.raises(e.EnhancementError):
        probe.project(probe.captured_input(), raw)


def test_aggregate_bound_duplicate_and_extra_fields():
    facts = [('Α' * 140) + str(i) + '.' for i in range(1, 4)]
    for raw in ({'sentences': facts, 'summary_ids': [1, 2, 3]},
                {'sentences': [FACTS[0], FACTS[0]], 'summary_ids': [1]},
                {**response(), 'extra': 1},
                {'sentences': FACTS * 3, 'summary_ids': [1]}):
        with pytest.raises(e.EnhancementError):
            probe.project(probe.captured_input(), raw)


@pytest.mark.parametrize('failure', [False, True])
def test_one_inference_and_cleanup(monkeypatch, failure):
    events = []
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', probe.MODEL)
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_SUMMARY_MODEL', raising=False)
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_RETAIN_MODELS', raising=False)
    def transport(path, request, *, timeout):
        events.append((path, deepcopy(request), timeout))
        if e.is_ollama_control_request(request):
            return {'done': True, 'done_reason': 'unload'}
        if failure:
            raise TimeoutError('timed out')
        return {'done': True, 'done_reason': 'stop',
                'message': {'content': json.dumps(response(), ensure_ascii=False)}}
    monkeypatch.setattr(e, 'local_ollama_json', transport)
    source = probe.captured_input()
    if failure:
        with pytest.raises(e.EnhancementError, match='240 seconds'):
            probe.trial(source)
    else:
        assert probe.trial(source)['key_points'] == FACTS
    assert len(events) == 2
    path, body, timeout = events[0]
    assert path == '/api/chat' and timeout == 240
    assert body['messages'][1]['content'] == source
    assert body['options'] == {**probe.OPTIONS, 'num_predict': probe.PREDICT}
    assert body['model'] == probe.MODEL and body['think'] is False
    assert body['format'] == probe.schema()
    assert e.is_ollama_control_request(events[1][1]) and events[1][2] == 5
