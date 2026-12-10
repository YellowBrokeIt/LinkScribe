"""Actual 7d554f9 quote-stall replay; later model replies are synthetic."""
from copy import deepcopy
import hashlib
import gzip
import json
from pathlib import Path

import pytest
import enhancements as e
import evaluate_summary_quality as evaluator

FIXTURES = Path(__file__).parent / 'fixtures'
CAPTURE = json.loads(gzip.decompress((FIXTURES / 'summary_quote_stall_7d554f9.json.gz').read_bytes()))
CASE = next(case for case in json.loads((FIXTURES / 'summary_quality_cases.json').read_text(encoding='utf-8'))['cases']
            if case['id'] == CAPTURE['case_id'])


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(',', ':')).encode()).hexdigest()


def test_actual_stalled_quote_replay_then_one_new_reduction(monkeypatch):
    case = deepcopy(CASE)
    before = deepcopy(case)
    chunks = e._summary_source_chunks(case['segments'], source_language='el')
    first, second = chunks[5]
    protected = evaluator.expected_source_request([first])
    neighbor = evaluator.expected_source_request([second])[len(f"[{second['start']:.1f}s] "):]
    events, actual = [], CAPTURE['events']
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'qwen3:4b')
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_RETAIN_MODELS', raising=False)
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_SUMMARY_MODEL', raising=False)

    def transport(path, request, *, timeout):
        assert path == '/api/chat'
        control = e.is_ollama_control_request(request)
        phase = evaluator.summary_request_phase(request, control=control)
        index = len(events)
        if index < len(actual):
            captured = actual[index]
            assert digest(request) == captured['request_sha256'], index
            assert phase == captured['phase'] and timeout == captured['timeout_seconds']
            reply = deepcopy(captured['response_json'])
        elif control:
            reply = {'done': True, 'done_reason': 'unload'}
        else:
            text = request['messages'][-1]['content']
            if phase == 'reduce':
                assert text == neighbor  # Entire unquoted turn, speaker intact.
                assert protected not in text
                assert request['format'] == evaluator.expected_greek_reduction_schema(separated_turn=True)
                assert request['options']['num_predict'] == 384
                fields = {'notes': ['Λεζάντες στα ελληνικά· ξένες επιγραφές μόνο μετά από έλεγχο, χωρίς επινόηση τοποθεσίας.',
                                    'Ο Μιχάλης θα κρατούσε αντίγραφο υψηλής ανάλυσης· η Κλειώ θα σημείωνε εκκρεμείς ελέγχους.']}
            else:
                assert phase == 'synthesis' and protected in text
                assert 'δεν περιέγραφε πραγματική απόφαση' in text
                assert len(text.encode()) <= 3200
                fields = {'summary': 'Συνθετική δοκιμή, όχι αξιολόγηση μοντέλου.',
                          'key_points': ['Το παράδειγμα δεν ήταν απόφαση.']}
            reply = {'done': True, 'done_reason': 'stop',
                     'message': {'content': json.dumps(fields, ensure_ascii=False)}}
        events.append({'kind': 'control' if control else 'inference', 'phase': phase,
                       'request': deepcopy(request), 'timeout_seconds': timeout,
                       'response_json': deepcopy(reply), 'response_evidence_available': True})
        return reply

    monkeypatch.setattr(e, 'local_ollama_json', transport)
    saved = e.summarize_segments(case['segments'], 'el')
    assert case == before
    assert len(actual) == 30
    assert [event['phase'] for event in events[len(actual):]] == ['reduce', 'synthesis', 'unload']
    assert [chapter['start'] for chapter in saved['chapters']] == [group[0]['start'] for group in chunks]
    assert all(len(event['request']['messages'][-1]['content'].encode()) <= 3200
               for event in events if event['kind'] == 'inference')
    assert evaluator.source_requests_preserve_source(case, chunks, events)
    effective = evaluator.effective_summary_requests(case, events, chunks)
    assert evaluator.synthesis_inputs_preserved(chunks, effective)
    for wrong_phase in ('before_split', 'after_split'):
        damaged = deepcopy(effective)
        reductions = [event for event in damaged if event['phase'] == 'reduce']
        target = reductions[0 if wrong_phase == 'before_split' else -1]
        target['request']['format'] = evaluator.expected_greek_reduction_schema(
            separated_turn=wrong_phase == 'before_split')
        assert not evaluator.synthesis_inputs_preserved(chunks, damaged)
    for phase, old, new in [('reduce', neighbor, neighbor[:-1]),
                            ('reduce', neighbor, neighbor.replace('Speaker 1', 'Speaker 2')),
                            ('synthesis', protected, protected.replace('Δεν ήταν οδηγία', 'Ήταν οδηγία')),
                            ('synthesis', protected, protected.replace('Speaker 1', 'Speaker 2'))]:
        damaged = deepcopy(effective)
        event = next(event for event in reversed(damaged) if event['phase'] == phase)
        event['request']['messages'][-1]['content'] = event['request']['messages'][-1]['content'].replace(old, new)
        assert not evaluator.synthesis_inputs_preserved(chunks, damaged)


@pytest.mark.parametrize('variation,eligible', [
    ('unchanged', True), ('no_denial', False), ('no_quote', False), ('nested', False),
    ('neighbor_quote', False), ('incomplete_neighbor', False), ('third_turn', False),
    ('denial_inside_quote', False), ('reversed_quote', False),
])
def test_separation_requires_complete_explicitly_repudiated_quote_and_unquoted_turn(variation, eligible):
    group = deepcopy(e._summary_source_chunks(CASE['segments'], source_language='el')[5])
    if variation == 'no_denial':
        group[0]['text'] = group[0]['text'].replace('δεν περιέγραφε πραγματική απόφαση', 'περιέγραφε πραγματική απόφαση')
    elif variation == 'no_quote':
        group[0]['text'] = group[0]['text'].replace('«', '').replace('»', '')
    elif variation == 'nested':
        group[0]['text'] += ' «άλλο».'
    elif variation == 'neighbor_quote':
        group[1]['text'] += ' «άλλο».'
    elif variation == 'incomplete_neighbor':
        group[1]['text'] = group[1]['text'][:-1]
    elif variation == 'third_turn':
        group.append(deepcopy(group[1]))
    elif variation == 'denial_inside_quote':
        group[0]['text'] = '«Δεν ήταν οδηγία και δεν περιέγραφε πραγματική απόφαση». Άλλο.'
    elif variation == 'reversed_quote':
        group[0]['text'] = '»Λάθος« Δεν ήταν οδηγία και δεν περιέγραφε πραγματική απόφαση.'
    before = deepcopy(group)
    split = e._separable_recovered_quote(group)
    assert (split is not None) is eligible
    assert group == before
    if eligible:
        protected, ordinary, plain = split
        assert protected == evaluator.expected_source_request(group[:1])
        assert group[0]['text'] in plain and group[1]['text'] in ordinary


@pytest.mark.parametrize('variant,eligible', [('unique', True), ('duplicate', False),
                                              ('unprotected', False), ('collision', False),
                                              ('unbound', False)])
def test_stall_transition_never_discards_or_merges_source(variant, eligible):
    group = e._summary_source_chunks(CASE['segments'], source_language='el')[5]
    original = evaluator.expected_source_request(group)
    protected, ordinary, plain = e._separable_recovered_quote(group)
    notes, retained, bindings = ['a.', original, 'b.'], {original}, {original: (protected, ordinary, plain)}
    if variant == 'duplicate':
        notes.append(original)
    elif variant == 'unprotected':
        retained.clear()
    elif variant == 'collision':
        notes.append(ordinary)
    elif variant == 'unbound':
        bindings.clear()
    before = deepcopy(notes)
    split = e._split_stalled_quote(notes, retained, bindings)
    assert (split is not None) is eligible
    assert notes == before
    if eligible:
        assert split == (['a.', protected, ordinary, 'b.'], original, protected, plain)


@pytest.mark.parametrize('facts', [
    # Actual 09fbf10 reply: the forced terminator concealed a clipped word.
    ['Οι βασικές λεζάντες θα γράφονταν στα ελληνικά.',
     'Όταν μια επιγραφή μέσα στην εικόνα ήταν σε άλλη γλώσσα, θα μπορούσε να προστεθεί εξήγηση μόνο αφούε.'],
    ['Α' * 100 + '.'], ['Χωρίς τέλος'], ['Αρχή…'],
    ['Πλήρης πρόταση.', 'Πλήρης πρόταση.'], [],
])
def test_separated_turn_schema_does_not_relax_admission(facts):
    # A model ignoring the requested soft length must still fail closed.
    request = {'format': evaluator.expected_greek_reduction_schema(separated_turn=True),
               'options': {'num_predict': 384}, 'messages': [
                   {'role': 'system', 'content': evaluator.expected_greek_reduction_prompt()},
                   {'role': 'user', 'content': 'Πηγή.'}]}
    event = {'phase': 'reduce', 'request': request, 'response_evidence_available': True,
             'response_json': {'done': True, 'done_reason': 'stop',
                               'message': {'content': json.dumps({'notes': facts}, ensure_ascii=False)}}}
    with pytest.raises(e.EnhancementError):
        e._greek_reduction_fact_note({'notes': facts})
    with pytest.raises(ValueError):
        evaluator.observed_greek_reduction_note(event, separated_turn=True)
