import json
from copy import deepcopy
from pathlib import Path

import pytest
import qa_source_id_summary as q

CASES = [c for c in json.loads((Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_text(encoding='utf-8'))['cases'] if c['id'].startswith('summary-long-')]

@pytest.mark.parametrize('text', ['A complete sentence. Next sentence.', 'Dr. Smith paid €128.40. No payment was made.', 'Αρχική πρόταση. Νέα απόφαση;', 'He said “all are free”. That was false.', 'One.\r\n\tTwo. ', ''])
def test_exact_partition(text):
    pieces = q.split_source(text)
    assert ''.join(pieces) == text
    if '“' in text:
        assert pieces == [text]
    if 'Dr.' in text:
        assert not any(p.strip() == 'Dr.' for p in pieces)

@pytest.mark.parametrize('case', CASES, ids=lambda c: c['id'])
def test_actual_frozen_source_and_selection(case):
    original = deepcopy(case['segments'])
    groups = q.prepare(original, case['source_language'])
    rows = [r for g in groups for r in json.loads(g['input'])]
    assert [r['source_index'] for r in rows] == list(range(len(original)))
    for r, s in zip(rows, original):
        assert ''.join(x['text'] for x in r['spans']) == s['text']
        assert r['start'] == s['start'] and r.get('speaker', '') == s.get('speaker', '')
    rankings = [g['eligible'][:4] for g in groups]
    packed = q.pack(groups, rankings)
    assert len(packed['text'].encode()) <= 3200
    assert set(packed['selected']).isdisjoint(packed['unselected'])
    assert len(packed['selected']) + len(packed['unselected']) == sum(len(g['spans']) for g in groups)
    assert all((i, r[0]) in packed['selected'] for i, r in enumerate(rankings))
    assert packed['selected'] == sorted(packed['selected'])
    for i, ident in packed['selected']:
        s = next(s for s in groups[i]['spans'] if s['id'] == ident)
        assert s['text'].strip() in packed['text']
    assert original == case['segments']
    assert all(len(g['input'].encode()) <= 3200 for g in groups)

@pytest.mark.parametrize('ids', [[], [True], [0], [999], [1, 1], [1,2,3,4,5], '1', [1.0]])
def test_invalid_ids_rejected(ids):
    with pytest.raises(ValueError):
        q.validate({'eligible':[1,2,3,4,5]}, {'ids':ids, 'chapter_title':'Title'}, 'en')

def test_no_partial_budget_admission():
    groups = q.prepare(CASES[0]['segments'], 'en')
    with pytest.raises(ValueError, match='per group'):
        q.pack(groups, [[g['eligible'][0]] for g in groups], budget=1)

@pytest.mark.parametrize('case', CASES, ids=lambda c: c['id'])
def test_pipeline_uses_only_original_spans_and_one_final_call(monkeypatch, case):
    calls=[]
    def respond(system, text, *, response_schema, num_predict=None):
        calls.append((text,response_schema,num_predict))
        props=response_schema['properties']
        if 'ids' in props:
            return {'ids': props['ids']['items']['enum'][:4], 'chapter_title': 'Planning'}
        return {'summary':'Synthetic result.', 'key_points':['Synthetic point.']}
    monkeypatch.setattr(q.ai,'_summary_call',respond)
    state={}
    q.screen(case,state,lambda:None)
    assert len(calls)==len(state['groups'])+1
    assert all(c[2]==384 for c in calls[:-1])
    assert calls[-1][0]==state['selection']['text']
    assert state['source_unmodified']
    assert len(state['result']['chapters'])==len(state['groups'])
